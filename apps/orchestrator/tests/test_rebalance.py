from orchestrator.application.rebalance import (
    basket_gross_exposure,
    plan_rebalance,
    target_notionals,
)
from orchestrator.domain.models import Position
from orchestrator.domain.strategy import Bar


def _pos(sym: str, mv: float) -> Position:
    return Position(symbol=sym, side="long", qty="1", market_value=f"{mv:.2f}")


def test_target_notionals_equal_weight_and_gross() -> None:
    t = target_notionals(["A", "B", "C", "D"], equity=10_000.0, gross_exposure=1.0)
    assert t == {"A": 2500.0, "B": 2500.0, "C": 2500.0, "D": 2500.0}
    half = target_notionals(["A", "B"], 10_000.0, 0.5)
    assert half == {"A": 2500.0, "B": 2500.0}
    assert target_notionals([], 10_000.0, 1.0) == {}
    assert target_notionals(["A"], 0.0, 1.0) == {}


def _ramp(closes: list[float]) -> list[Bar]:
    return [
        Bar(ts=f"t{i}", open=c, high=c, low=c, close=c, volume=1.0)
        for i, c in enumerate(closes)
    ]


def test_basket_gross_exposure_lower_when_basket_is_volatile() -> None:
    calm = {s: _ramp([100.0 * 1.001**i for i in range(200)]) for s in ("A", "B")}
    jag = {s: _ramp([100.0 * 1.001**i * (1.05 if i % 2 else 0.95) for i in range(200)])
           for s in ("A", "B")}
    g_calm = basket_gross_exposure(calm, 0.15, 30, 252.0)
    g_jag = basket_gross_exposure(jag, 0.15, 30, 252.0)
    assert g_calm > g_jag
    assert 0.2 <= g_jag <= 1.0


_FRAC = {s: True for s in ("AAPL", "MSFT", "A", "B", "X", "HON")}  # default fractionable
_PX = {s: 100.0 for s in _FRAC}


def test_plan_rebalance_fresh_account_buys_equal_weight() -> None:
    targets = target_notionals(["AAPL", "MSFT"], 2000.0, 1.0)  # 1000 each
    orders = plan_rebalance("run1", targets, [], _PX, _FRAC, max_order_notional=5000.0)
    assert {o.symbol for o in orders} == {"AAPL", "MSFT"}
    assert all(o.side == "buy" and o.notional == "1000.00" and o.type == "market" for o in orders)
    assert all(o.client_order_id.startswith("run1-buy-") and len(o.client_order_id) <= 48
               for o in orders)


def test_plan_rebalance_skips_within_band() -> None:
    targets = {"AAPL": 1000.0}
    # holding 900 vs target 1000 → 10% delta < 25% band → skip
    assert plan_rebalance("r", targets, [_pos("AAPL", 900.0)], _PX, _FRAC) == []
    # holding 600 → 40% delta > band → buy the 400 delta
    orders = plan_rebalance("r", targets, [_pos("AAPL", 600.0)], _PX, _FRAC,
                            max_order_notional=5000.0)
    assert len(orders) == 1 and orders[0].side == "buy" and orders[0].notional == "400.00"


def test_plan_rebalance_only_touches_universe_not_strays() -> None:
    # a held out-of-universe name is NOT flattened here (the executor closes it via close_position)
    orders = plan_rebalance("r", {"AAPL": 1000.0}, [_pos("TSLA", 500.0)], _PX, _FRAC,
                            max_order_notional=5000.0)
    assert all(o.symbol == "AAPL" for o in orders)


def test_plan_rebalance_non_fractionable_uses_whole_share_qty() -> None:
    # HON non-fractionable, price 100, target 250 → floor(250/100)=2 shares, qty order (no notional)
    frac = {**_FRAC, "HON": False}
    px = {**_PX, "HON": 100.0}
    orders = plan_rebalance("r", {"HON": 250.0}, [], px, frac, max_order_notional=5000.0)
    assert len(orders) == 1 and orders[0].qty == "2" and orders[0].notional is None


def test_plan_rebalance_non_fractionable_below_one_share_skipped() -> None:
    # target 60 at $100/share non-fractionable → floor(60/100)=0 shares → skipped
    frac = {"BIGCO": False}
    px = {"BIGCO": 100.0}
    assert plan_rebalance("r", {"BIGCO": 60.0}, [], px, frac, min_order_notional=10.0) == []


def test_plan_rebalance_non_fractionable_sell_capped_at_held_shares() -> None:
    frac = {"HON": False}
    px = {"HON": 100.0}
    # target 0 within universe → sell; held 3 shares ($300 mv), sell min(floor(amt/px), 3)
    pos = Position(symbol="HON", side="long", qty="3", market_value="300.00")
    orders = plan_rebalance("r", {"HON": 0.0}, [pos], px, frac, max_order_notional=5000.0)
    assert orders[0].side == "sell" and orders[0].qty == "3" and orders[0].notional is None


def test_plan_rebalance_caps_each_order() -> None:
    orders = plan_rebalance("r", {"A": 5000.0}, [], _PX, _FRAC,
                            min_order_notional=10.0, max_order_notional=1000.0)
    assert orders[0].notional == "1000.00"  # capped


def test_plan_rebalance_dust_below_min_is_skipped() -> None:
    assert plan_rebalance("r", {"A": 1005.0}, [_pos("A", 1000.0)], _PX, _FRAC,
                          min_order_notional=10.0) == []


def test_plan_rebalance_aggregate_buy_cap_scales_down() -> None:
    targets = target_notionals(["A", "B"], 4000.0, 1.0)  # 2000 each
    orders = plan_rebalance("r", targets, [], _PX, _FRAC,
                            max_order_notional=5000.0, max_total_buy=1000.0)
    # total desired buy 4000, capped to 1000 → each scaled to 500
    assert all(o.notional == "500.00" for o in orders)
