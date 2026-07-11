import math

from orchestrator.application.alphas import (
    GTJA_SURVIVORS,
    PRICE_FACTORS,
    gtja_002,
    low_volatility,
    momentum_12_1,
)
from orchestrator.domain.strategy import Bar


def _bars(n: int) -> list[Bar]:
    # deterministic, wiggly, positive OHLCV with H > L on every bar
    out = []
    for i in range(n):
        close = 100.0 + 10.0 * math.sin(i / 3.0) + 0.5 * (i % 5)
        spread = 1.0 + 0.3 * (i % 3)
        out.append(
            Bar(
                ts=f"2024-{1 + i // 28:02d}-{1 + i % 28:02d}T05:00:00Z",
                open=close - 0.2 * spread,
                high=close + spread,
                low=close - spread,
                close=close,
                volume=1_000.0 + 37.0 * (i % 11),
            )
        )
    return out


def test_every_alpha_is_causal_prefix_invariant() -> None:
    # scores over a prefix must equal the prefix of scores over the full series — no lookahead
    bars = _bars(60)
    for name, fn in GTJA_SURVIVORS.items():
        full = fn(bars)
        for k in (25, 40, 59):
            assert fn(bars[:k]) == full[:k], f"{name} not causal at prefix {k}"


def test_every_alpha_returns_one_value_per_bar() -> None:
    bars = _bars(50)
    for name, fn in GTJA_SURVIVORS.items():
        series = fn(bars)
        assert len(series) == len(bars), name
        assert any(v is not None for v in series[30:]), f"{name} all-None after warmup"


def test_gtja_002_known_value() -> None:
    # close position within range: bar0 mid (raw 0), bar1 at high (raw 1) -> delta 1, score -1
    b0 = Bar(ts="t0", open=10, high=11, low=9, close=10, volume=1)
    b1 = Bar(ts="t1", open=10, high=11, low=9, close=11, volume=1)
    series = gtja_002([b0, b1])
    assert series[0] is None
    assert series[1] is not None and math.isclose(series[1], -1.0)


def test_degenerate_bar_yields_none_not_crash() -> None:
    flat = Bar(ts="t0", open=10, high=10, low=10, close=10, volume=100)  # H == L
    for name, fn in GTJA_SURVIVORS.items():
        series = fn([flat] * 15)
        assert len(series) == 15, name  # undefined days are None, never an exception


# --- prices-only slow factors (cycle 9) -------------------------------------------------------


def _ramp(closes: list[float]) -> list[Bar]:
    return [
        Bar(ts=f"t{i:03d}", open=c, high=c * 1.01, low=c * 0.99, close=c, volume=100.0)
        for i, c in enumerate(closes)
    ]


def test_price_factors_are_causal_prefix_invariant() -> None:
    bars = _bars(400)
    for name, fn in PRICE_FACTORS.items():
        full = fn(bars)
        for k in (130, 260, 399):
            assert fn(bars[:k]) == full[:k], f"{name} not causal at prefix {k}"


def test_momentum_warmup_and_known_value() -> None:
    # steady +0.1%/bar ramp for 300 bars: momentum defined only from i=252
    closes = [100.0 * 1.001**i for i in range(300)]
    series = momentum_12_1(_ramp(closes))
    assert all(v is None for v in series[:252])
    assert series[252] is not None
    # 12-1 return at i=252 == close[231]/close[0] - 1 == 1.001**231 - 1
    assert math.isclose(series[252], 1.001**231 - 1.0, rel_tol=1e-9)


def test_low_vol_warmup_and_orders_by_volatility() -> None:
    n = 200
    calm = low_volatility(_ramp([100.0 * 1.0005**i for i in range(n)]))
    # a jagged series: same drift, big alternating wiggles
    jag = low_volatility(
        _ramp([100.0 * 1.0005**i * (1.10 if i % 2 else 0.90) for i in range(n)])
    )
    assert all(v is None for v in calm[:126]) and calm[126] is not None
    # low_volatility is negated stdev: the calmer series scores higher (less negative)
    assert calm[199] > jag[199]
