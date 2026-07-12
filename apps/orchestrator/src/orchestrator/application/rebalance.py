"""Beta-baseline rebalancing — pure core (see docs/plans/2026-07-11-beta-baseline-deployment.md).
Turns an equal-weight, vol-targeted target for a fixed large-cap allowlist into concrete orders
that move the account toward it. This is the deterministic "math that turns targets into orders"
tier — no I/O; the executor supplies fresh account/positions/bars. Money is computed in float and
emitted as 2-dp decimal strings at the `PlaceOrder` edge (never floats on the wire).

Honest framing: this ships diversified **beta**, not alpha — equal-weight hold-all is the one
construction that clears the gate across 14 research cycles. Never presented as edge."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from orchestrator.application.sizing import realized_vol
from orchestrator.domain.ids import client_order_id
from orchestrator.domain.models import OrderSide, PlaceOrder, Position
from orchestrator.domain.strategy import Bar


def basket_gross_exposure(
    symbol_bars: Mapping[str, Sequence[Bar]],
    target_ann_vol: float,
    window: int,
    periods_per_year: float,
    min_gross: float = 0.2,
    max_gross: float = 1.0,
) -> float:
    """Portfolio-level vol target: gross exposure = clip(target / realized vol of the equal-weight
    basket), so the whole book delevers in turbulent regimes. Falls back to `max_gross` until there
    is enough aligned history to measure basket vol. Bars must be time-aligned across symbols."""
    series = [b for b in symbol_bars.values() if len(b) > window + 1]
    if not series:
        return max_gross
    length = min(len(b) for b in series)
    # equal-weight basket close index (rebased), from each name's last `length` closes
    basket: list[float] = []
    for i in range(length):
        basket.append(sum(b[len(b) - length + i].close / b[len(b) - length].close for b in series))
    rv = realized_vol(
        [Bar(ts="", open=v, high=v, low=v, close=v, volume=0.0) for v in basket],
        window, periods_per_year,
    )
    if rv is None or rv <= 0:
        return max_gross
    return max(min_gross, min(max_gross, target_ann_vol / rv))


def target_notionals(
    universe: Sequence[str], equity: float, gross_exposure: float
) -> dict[str, float]:
    """Equal-weight target dollar exposure per name: equity × gross / N."""
    n = len(universe)
    if n == 0 or equity <= 0:
        return {}
    per = equity * max(0.0, gross_exposure) / n
    return {sym: per for sym in universe}


def plan_rebalance(
    rebalance_id: str,
    targets: Mapping[str, float],
    positions: Sequence[Position],
    prices: Mapping[str, float],
    fractionable: Mapping[str, bool],
    *,
    min_order_notional: float = 10.0,
    max_order_notional: float = 1000.0,
    rebalance_band: float = 0.25,
    max_total_buy: float | None = None,
) -> list[PlaceOrder]:
    """Diff current market values against `targets` (the universe) into market orders. Skips deltas
    below `min_order_notional` or within `rebalance_band` of a name's target (anti-churn), caps each
    at `max_order_notional`, and scales buys down proportionally if they exceed `max_total_buy`
    (aggregate spend cap). Order form depends on the asset: **fractionable → a notional (dollar)
    order**; **non-fractionable → a whole-share `qty` order** (`floor(amount / price)`, skipped if
    < 1 share, and never more than the held shares on a sell) — Alpaca rejects notional orders on
    non-fractionable assets. Out-of-universe holdings are NOT flattened here; the executor closes
    them via `close_position` (uniform for equities and crypto). Deterministic
    `clientOrderId = {rebalance_id}-{side}-{symbol}`."""
    held_value = {p.symbol: float(p.market_value) for p in positions}
    held_qty = {p.symbol: float(p.qty) for p in positions}

    raw: list[tuple[str, OrderSide, float]] = []  # (symbol, side, dollar amount)
    for sym in sorted(targets):
        target = float(targets[sym])
        current = held_value.get(sym, 0.0)
        delta = target - current
        if abs(delta) < min_order_notional:
            continue
        if target > 0 and abs(delta) < rebalance_band * target:
            continue  # within tolerance — don't churn
        side: OrderSide = "buy" if delta > 0 else "sell"
        amount = min(abs(delta), max_order_notional)
        if side == "sell":
            amount = min(amount, current)  # never sell more than held value
        if amount >= min_order_notional:
            raw.append((sym, side, amount))

    total_buy = sum(a for _, side, a in raw if side == "buy")
    scale = (max_total_buy / total_buy) if (max_total_buy is not None and total_buy > max_total_buy
                                            and total_buy > 0) else 1.0

    orders: list[PlaceOrder] = []
    for sym, side, amount in raw:
        amt = amount * scale if side == "buy" else amount
        if amt < min_order_notional:
            continue
        if fractionable.get(sym, True):
            orders.append(PlaceOrder(
                symbol=sym, side=side, type="market", time_in_force="day",
                client_order_id=client_order_id(rebalance_id, f"{side}-{sym}"),
                notional=f"{amt:.2f}",
            ))
            continue
        price = prices.get(sym, 0.0)
        if price <= 0:
            continue
        qty = int(amt / price)  # whole shares only
        if side == "sell":
            qty = min(qty, int(held_qty.get(sym, 0.0)))
        if qty < 1:
            continue
        orders.append(PlaceOrder(
            symbol=sym, side=side, type="market", time_in_force="day",
            client_order_id=client_order_id(rebalance_id, f"{side}-{sym}"),
            qty=str(qty),
        ))
    return orders
