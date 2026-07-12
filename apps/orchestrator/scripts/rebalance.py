"""Beta-baseline rebalancer — moves a PAPER account toward equal-weight, vol-targeted target weights
over a fixed large-cap allowlist, under a drawdown governor + kill switch
(docs/plans/2026-07-11-beta-baseline-deployment.md).

DRY-RUN BY DEFAULT: reads account/positions/bars and PRINTS the plan, placing nothing.
  --execute     actually place the orders (paper mode asserted + required either way)
  --loop SECS   run a rebalance tick every SECS seconds (the multi-day run); Ctrl-C to stop
  --kill        cancel all orders + flatten all positions, then exit (manual kill switch)

Ships diversified BETA, not alpha — never presented as edge.

  GATEWAY_URL=http://localhost:3000 uv run python scripts/rebalance.py               # dry run once
  GATEWAY_URL=http://localhost:3000 uv run python scripts/rebalance.py --execute
  GATEWAY_URL=http://localhost:3000 uv run python scripts/rebalance.py --execute --loop 21600
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import UTC, datetime

from returns.pipeline import is_successful

from orchestrator.application.governor import governor_decision
from orchestrator.application.rebalance import (
    basket_gross_exposure,
    plan_rebalance,
    target_notionals,
)
from orchestrator.domain.backtest import periods_per_year
from orchestrator.domain.strategy import Bar
from orchestrator.infrastructure.bars import lookback_start, url_symbol
from orchestrator.infrastructure.gateway import GatewayClient

# Fixed large-cap allowlist — 55 single names (research BASKET minus the SPY/QQQ ETFs, which would
# double-count market beta in an equal-weight book).
UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "ORCL", "CRM", "ADBE",
    "CSCO", "INTC", "AMD", "QCOM", "TXN", "IBM", "NFLX", "DIS", "CMCSA", "INTU",
    "JPM", "BAC", "WFC", "GS", "MS", "AXP", "C", "V", "MA",
    "JNJ", "UNH", "PFE", "MRK", "ABBV", "TMO", "ABT", "LLY", "AMGN",
    "WMT", "HD", "PG", "KO", "PEP", "MCD", "NKE", "SBUX", "LOW", "COST", "TGT",
    "XOM", "CVX", "CAT", "BA", "HON", "GE", "UPS",
]
TIMEFRAME = "1Day"
VOL_TARGET = 0.15
VOL_WINDOW = 30
MIN_ORDER = 10.0
MAX_ORDER = 5000.0
REBALANCE_BAND = 0.25
# Sparing capital use: deploy at most this many dollars (paper account is ~$300k; keep headroom).
CAPITAL_BUDGET = float(os.environ.get("CAPITAL_BUDGET", "30000"))
STATE_FILE = os.environ.get("BETA_STATE", "/tmp/beta-baseline-state.json")


def _load_peak() -> float:
    try:
        with open(STATE_FILE) as f:
            return float(json.load(f)["peak_equity"])
    except (OSError, KeyError, ValueError):
        return 0.0


def _save_peak(peak: float) -> None:
    with open(STATE_FILE, "w") as f:
        json.dump({"peak_equity": peak}, f)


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


async def _fractionability(gw: GatewayClient, symbols: list[str]) -> dict[str, bool]:
    """Which names accept notional orders. Fetched once per run (static), lightly throttled."""
    out: dict[str, bool] = {}
    for sym in symbols:
        await asyncio.sleep(0.15)
        r = await gw.get_asset(url_symbol(sym))
        out[sym] = r.unwrap().fractionable if is_successful(r) else True
    return out


async def _kill(gw: GatewayClient) -> None:
    print("  KILL SWITCH — cancelling all orders + flattening positions…")
    c = await gw.cancel_all_orders()
    print(f"    cancel-all: {'ok' if is_successful(c) else c.failure().message[:50]}")
    pos = await gw.get_positions()
    if is_successful(pos):
        for p in pos.unwrap():
            r = await gw.close_position(url_symbol(p.symbol))
            ok = "ok" if is_successful(r) else r.failure().message[:40]
            print(f"    close {p.symbol:8} {ok}")


async def _assert_paper(gw: GatewayClient) -> bool:
    who = await gw.get_whoami()
    if not is_successful(who):
        print(f"  whoami failed: {who.failure().message}")
        return False
    if who.unwrap().trading_mode != "paper":
        print(f"  REFUSING: trading_mode={who.unwrap().trading_mode}; this baseline is paper-only.")
        return False
    return True


async def tick(gw: GatewayClient, execute: bool, fractionable: dict[str, bool]) -> bool:
    """One rebalance. Returns False if the governor flattened the book (stop the loop)."""
    acct = await gw.get_account()
    pos = await gw.get_positions()
    if not is_successful(acct) or not is_successful(pos):
        print(f"  account/positions read failed: {acct}/{pos}")
        return True
    equity = float(acct.unwrap().equity)
    buying_power = float(acct.unwrap().buying_power)
    positions = pos.unwrap()

    gov = governor_decision(_load_peak(), equity)
    _save_peak(gov.peak_equity)

    if gov.action == "flatten":
        print(f"  DRAWDOWN {gov.drawdown:.1%} ≥ flatten threshold → FLATTEN "
              f"(peak ${gov.peak_equity:,.0f} → ${equity:,.0f})")
        if execute:
            await _kill(gw)
        else:
            print("    DRY RUN — would cancel all + flatten.")
        return False

    # Flatten any out-of-universe holdings (e.g. stray crypto) via close_position — uniform for
    # equities and crypto, and sidesteps notional/qty asymmetries.
    universe = set(UNIVERSE)
    strays = [p for p in positions if p.symbol not in universe]
    for p in strays:
        print(f"    stray {p.symbol} (${float(p.market_value):,.2f}) → "
              f"{'closing' if execute else 'would close'}")
        if execute:
            await gw.close_position(url_symbol(p.symbol))

    aligned = await _fetch_aligned(gw, UNIVERSE)
    if not aligned:
        print("  no bars fetched — skipping tick.")
        return True
    prices = {s: b[-1].close for s, b in aligned.items()}
    gross = basket_gross_exposure(aligned, VOL_TARGET, VOL_WINDOW,
                                  periods_per_year(TIMEFRAME, "equity"))
    deployable = min(equity, CAPITAL_BUDGET)  # sparing capital use
    targets = target_notionals(list(aligned), deployable, gross)
    # Unique per rebalance so clientOrderIds are fresh across runs (idempotency is within a run,
    # not across them — a fixed id would replay a prior/cancelled order and place nothing).
    rebalance_id = f"bb-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
    orders = plan_rebalance(
        rebalance_id, targets, positions, prices, fractionable,
        min_order_notional=MIN_ORDER, max_order_notional=MAX_ORDER,
        rebalance_band=REBALANCE_BAND, max_total_buy=buying_power * 0.95,
    )
    if gov.action == "halt_buys":
        orders = [o for o in orders if o.side == "sell"]  # no new risk under drawdown

    per = deployable * gross / len(aligned) if aligned else 0.0
    print(f"  {'EXECUTE' if execute else 'DRY RUN'} — equity ${equity:,.0f}  "
          f"deploy ${deployable:,.0f}  gross {gross:.0%}  dd {gov.drawdown:.1%} [{gov.action}]  "
          f"{len(aligned)} names  ${per:,.0f}/name → {len(orders)} orders")
    if not execute:
        for o in orders[:6]:
            amt = f"${o.notional}" if o.notional else f"{o.qty}sh"
            print(f"    would {o.side} {o.symbol} {amt}")
        if len(orders) > 6:
            print(f"    … +{len(orders) - 6} more (run --execute to place)")
        return True

    placed = replayed = failed = 0
    for o in orders:
        r = await gw.place_order(o)
        if is_successful(r):
            placed += 1
            replayed += 1 if r.unwrap().idempotent_replay else 0
        else:
            failed += 1
            print(f"    {o.side} {o.symbol} FAILED: {r.failure().message[:50]}")
    print(f"    placed {placed} ({replayed} idempotent replays), {failed} failed")
    return True


async def main() -> None:
    argv = sys.argv
    execute = "--execute" in argv
    gw = GatewayClient(
        base_url=os.environ.get("GATEWAY_URL", "http://localhost:3000"),
        api_key=os.environ.get("SERVICE_API_KEY", "dev-service-key"),
    )
    if not await _assert_paper(gw):
        return

    if "--kill" in argv:
        if execute:
            await _kill(gw)
        else:
            print("  DRY RUN — would cancel all orders + flatten all positions. Add --execute.")
        return

    loop_secs = 0
    if "--loop" in argv:
        loop_secs = int(argv[argv.index("--loop") + 1])

    mode = "EXECUTE" if execute else "DRY RUN"
    loop_note = f", loop every {loop_secs}s" if loop_secs else ""
    print(f"\n  BETA BASELINE — paper, {mode}{loop_note}. Governor: halt −10% / flatten −15%.")
    print(f"  Fetching fractionability for {len(UNIVERSE)} names…")
    fractionable = await _fractionability(gw, UNIVERSE)
    non_frac = [s for s, f in fractionable.items() if not f]
    if non_frac:
        print(f"  non-fractionable (whole-share qty orders): {non_frac}")
    while True:
        keep_going = await tick(gw, execute, fractionable)
        if not loop_secs or not keep_going:
            break
        await asyncio.sleep(loop_secs)


if __name__ == "__main__":
    asyncio.run(main())
