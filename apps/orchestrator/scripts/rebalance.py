"""Beta-baseline rebalancer — one rebalance of the paper account toward equal-weight, vol-targeted
target weights over a fixed large-cap allowlist (docs/plans/2026-07-11-beta-baseline-deployment.md).

DRY-RUN BY DEFAULT: reads the account/positions/bars and PRINTS the exact plan, placing nothing.
Pass --execute to actually place the orders (paper mode is asserted and required either way).
This ships diversified BETA, not alpha — never presented as edge.

  GATEWAY_URL=http://localhost:3000 uv run python scripts/rebalance.py            # dry run
  GATEWAY_URL=http://localhost:3000 uv run python scripts/rebalance.py --execute  # place orders
"""

from __future__ import annotations

import asyncio
import os
import sys

from returns.pipeline import is_successful

from orchestrator.application.rebalance import (
    basket_gross_exposure,
    plan_rebalance,
    target_notionals,
)
from orchestrator.domain.backtest import periods_per_year
from orchestrator.domain.strategy import Bar
from orchestrator.infrastructure.bars import lookback_start, url_symbol
from orchestrator.infrastructure.gateway import GatewayClient

# Fixed large-cap allowlist — 55 single names (the research BASKET minus the SPY/QQQ ETFs, which
# would double-count market beta in an equal-weight book).
UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "ORCL", "CRM", "ADBE",
    "CSCO", "INTC", "AMD", "QCOM", "TXN", "IBM", "NFLX", "DIS", "CMCSA", "INTU",
    "JPM", "BAC", "WFC", "GS", "MS", "AXP", "C", "V", "MA",
    "JNJ", "UNH", "PFE", "MRK", "ABBV", "TMO", "ABT", "LLY", "AMGN",
    "WMT", "HD", "PG", "KO", "PEP", "MCD", "NKE", "SBUX", "LOW", "COST", "TGT",
    "XOM", "CVX", "CAT", "BA", "HON", "GE", "UPS",
]
TIMEFRAME = "1Day"
VOL_TARGET = 0.15      # ~15% annualized portfolio vol
VOL_WINDOW = 30
MIN_ORDER = 10.0       # Alpaca ≥ $10 practical minimum
MAX_ORDER = 5000.0     # per-order safety ceiling
REBALANCE_BAND = 0.25  # don't churn a name within 25% of its target


async def _fetch_aligned(gw: GatewayClient, symbols: list[str]) -> dict[str, list[Bar]]:
    out: dict[str, list[Bar]] = {}
    for sym in symbols:
        r = await gw.get_bars(url_symbol(sym), TIMEFRAME, limit=90,
                              start=lookback_start(TIMEFRAME, 90), adjustment="all")
        if is_successful(r):
            out[sym] = r.unwrap()
    if not out:
        return {}
    common = min(len(b) for b in out.values())
    return {s: b[-common:] for s, b in out.items()}


async def main() -> None:
    execute = "--execute" in sys.argv
    gw = GatewayClient(
        base_url=os.environ.get("GATEWAY_URL", "http://localhost:3000"),
        api_key=os.environ.get("SERVICE_API_KEY", "dev-service-key"),
    )

    # 1. Assert paper mode — a live-mode surprise must abort (guide §4 guardrail 1).
    who = await gw.get_whoami()
    if not is_successful(who):
        print(f"  whoami failed: {who.failure().message}")
        return
    if who.unwrap().trading_mode != "paper":
        print(f"  REFUSING: trading_mode={who.unwrap().trading_mode}, this baseline is paper-only.")
        return

    # 2. Fresh account + positions (never cached for sizing — guide §4 guardrail 7).
    acct = await gw.get_account()
    pos = await gw.get_positions()
    if not is_successful(acct) or not is_successful(pos):
        print(f"  account/positions read failed: {acct}/{pos}")
        return
    equity = float(acct.unwrap().equity)
    buying_power = float(acct.unwrap().buying_power)
    positions = pos.unwrap()

    # 3. Bars → portfolio vol-target gross exposure.
    aligned = await _fetch_aligned(gw, UNIVERSE)
    if not aligned:
        print("  no bars fetched — is the gateway up?")
        return
    gross = basket_gross_exposure(aligned, VOL_TARGET, VOL_WINDOW,
                                  periods_per_year(TIMEFRAME, "equity"))

    # 4. Targets → plan.
    targets = target_notionals(list(aligned), equity, gross)
    rebalance_id = "beta-baseline"  # deterministic; per-symbol steps make clientOrderIds unique
    orders = plan_rebalance(
        rebalance_id, targets, positions,
        min_order_notional=MIN_ORDER, max_order_notional=MAX_ORDER,
        rebalance_band=REBALANCE_BAND, max_total_buy=buying_power * 0.95,
    )

    def notional(o: object) -> float:
        n = getattr(o, "notional", None)
        return float(n) if n else 0.0

    held = {p.symbol: float(p.market_value) for p in positions}
    per = equity * gross / len(aligned) if aligned else 0.0
    print(f"\n  BETA BASELINE rebalance ({'EXECUTE' if execute else 'DRY RUN'}) — paper")
    print(f"  equity ${equity:,.0f}  buying_power ${buying_power:,.0f}  gross {gross:.0%}  "
          f"{len(aligned)} names  target ${per:,.0f}/name")
    print(f"  current positions: {len(positions)}  |  orders planned: {len(orders)}")
    buys = sum(notional(o) for o in orders if o.side == "buy")
    sells = sum(notional(o) for o in orders if o.side == "sell")
    print(f"  planned buys ${buys:,.0f}  sells ${sells:,.0f}\n")
    for o in orders:
        cur = held.get(o.symbol, 0.0)
        tgt = targets.get(o.symbol, 0.0)
        print(f"    {o.side:4} {o.symbol:6} ${notional(o):>8,.2f}  "
              f"(held ${cur:,.0f} → ${tgt:,.0f})  [{o.client_order_id}]")

    if not execute:
        print("\n  DRY RUN — no orders placed. Re-run with --execute to place these paper orders.")
        return

    print("\n  Placing orders (paper)…")
    placed = replayed = failed = 0
    for o in orders:
        r = await gw.place_order(o)
        if is_successful(r):
            res = r.unwrap()
            placed += 1
            replayed += 1 if res.idempotent_replay else 0
            print(f"    {res.side:4} {res.symbol:6} → {res.status}"
                  f"{' (idempotent replay)' if res.idempotent_replay else ''}")
        else:
            failed += 1
            print(f"    {o.side:4} {o.symbol:6} → FAILED {r.failure().message[:60]}")
    print(f"\n  Done: {placed} placed ({replayed} idempotent replays), {failed} failed.")


if __name__ == "__main__":
    asyncio.run(main())
