"""Composite universe-symmetry check — cycle-10 experiment
(docs/experiments/010-composite-universe-symmetry.md). Runs the SAME machinery as cycle 9 (the
composite evaluator, the momentum/low-vol AlphaSeries, SPY + hold-all controls) on BOTH the 57-name
BASKET and the disjoint 30-name ALT universe, reporting a 2×3 matrix (universe × {composite,
momentum-only, low-vol-only}) with per-universe controls on identical folds. Tests whether 009's
0.64→0.12 out-of-universe collapse is symmetric (a regime/beta artifact) or a BASKET fluke. No
config-shopping: params/cadence/cost/universes are fixed. The edge bar is "beats both controls on
identical folds" per universe.

  GATEWAY_URL=http://localhost:3000 uv run python scripts/multifactor_robustness.py
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Sequence

from returns.pipeline import is_successful

from orchestrator.application.alphas import AlphaSeries, low_volatility, momentum_12_1
from orchestrator.application.cross_sectional import cross_sectional_composite_walk_forward
from orchestrator.application.data_quality import split_artifacts
from orchestrator.application.gate import evaluate
from orchestrator.domain.backtest import BacktestConfig, WalkForwardResult, periods_per_year
from orchestrator.domain.gate import GateCriteria
from orchestrator.domain.strategy import Bar

BASKET = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "ORCL", "CRM", "ADBE",
    "CSCO", "INTC", "AMD", "QCOM", "TXN", "IBM", "NFLX", "DIS", "CMCSA", "INTU",
    "JPM", "BAC", "WFC", "GS", "MS", "AXP", "C", "V", "MA",
    "JNJ", "UNH", "PFE", "MRK", "ABBV", "TMO", "ABT", "LLY", "AMGN",
    "WMT", "HD", "PG", "KO", "PEP", "MCD", "NKE", "SBUX", "LOW", "COST", "TGT",
    "XOM", "CVX", "CAT", "BA", "HON", "GE", "UPS",
    "SPY", "QQQ",
]
ALT_BASKET = [
    "AVGO", "TSLA", "LIN", "ACN", "TMUS", "VZ", "T", "PM", "MO", "BMY",
    "GILD", "ISRG", "MDT", "SYK", "DE", "LMT", "RTX", "NOC", "FDX", "ADP",
    "MMC", "BLK", "SCHW", "USB", "PNC", "COP", "SLB", "EOG", "NEE", "DUK",
]
TIMEFRAME = "1Day"
BARS = 1000
WARMUP = 252
REBALANCE = 21
TOP_FRAC = 0.2
DECISION_COST = 0.0010

STRATEGIES: dict[str, list[AlphaSeries]] = {
    "composite(mom+lowvol)": [momentum_12_1, low_volatility],
    "momentum_only": [momentum_12_1],
    "lowvol_only": [low_volatility],
}


def _fmt(r: WalkForwardResult, passed: bool) -> str:
    flag = "PASS" if passed else "block"
    return (
        f"ret{r.oos_return * 100:+7.1f}%  sh{r.oos_sharpe:+.2f}  dd{r.oos_max_drawdown * 100:5.1f}%"
        f"  folds+{r.positive_folds}/{r.folds}  trades{r.oos_trades:>5}  {flag}"
    )


async def _fetch_aligned(
    gateway_url: str, api_key: str, symbols: Sequence[str]
) -> dict[str, list[Bar]]:
    from orchestrator.infrastructure.bars import lookback_start, url_symbol
    from orchestrator.infrastructure.gateway import GatewayClient

    gateway = GatewayClient(base_url=gateway_url, api_key=api_key)
    symbol_bars: dict[str, list[Bar]] = {}
    for sym in symbols:
        fetched = await gateway.get_bars(
            url_symbol(sym), TIMEFRAME, limit=min(1000, BARS * 2),
            start=lookback_start(TIMEFRAME, BARS),
        )
        if not is_successful(fetched):
            continue
        symbol_bars[sym] = fetched.unwrap()[-BARS:]
    if not symbol_bars:
        return {}
    common = min(len(b) for b in symbol_bars.values())
    return {s: b[-common:] for s, b in symbol_bars.items()}


def _report_universe(
    label: str, aligned: dict[str, list[Bar]], config: BacktestConfig, criteria: GateCriteria
) -> dict[str, bool]:
    """Print controls + all strategies for one universe; return {strategy: beats_both_controls}."""
    sample = aligned[next(iter(aligned))]
    print(
        f"\n== {label}: {len(aligned)} names, {len(sample)} bars "
        f"({sample[0].ts[:10]} → {sample[-1].ts[:10]}) =="
    )
    spy_sym = "SPY" if "SPY" in aligned else next(iter(aligned))
    spy = cross_sectional_composite_walk_forward(
        "spy_hold", {spy_sym: aligned[spy_sym]}, [momentum_12_1], config,
        top_frac=1.0, cost_per_side=0.0, rebalance_every=REBALANCE,
    )
    hold_all = cross_sectional_composite_walk_forward(
        "hold_all", aligned, [momentum_12_1], config,
        top_frac=1.0, cost_per_side=DECISION_COST, rebalance_every=REBALANCE,
    )
    print(f"  control: {spy_sym} buy-and-hold   {_fmt(spy, evaluate(spy, criteria).passed)}")
    print(f"  control: hold-all @10bps       {_fmt(hold_all, evaluate(hold_all, criteria).passed)}")

    beats: dict[str, bool] = {}
    for name, alphas in STRATEGIES.items():
        r = cross_sectional_composite_walk_forward(
            name, aligned, alphas, config,
            top_frac=TOP_FRAC, cost_per_side=DECISION_COST, rebalance_every=REBALANCE,
        )
        gate_ok = evaluate(r, criteria).passed
        beats_both = r.oos_sharpe > spy.oos_sharpe and r.oos_sharpe > hold_all.oos_sharpe
        beats[name] = gate_ok and beats_both
        tag = "EDGE (gate+beats both)" if gate_ok and beats_both else (
            "~beta (gate ok, loses control)" if gate_ok else "blocked"
        )
        print(f"  {name:22} {_fmt(r, gate_ok)}  → {tag}")
    return beats


async def main() -> None:
    gateway_url = os.environ.get("GATEWAY_URL", "http://localhost:3000")
    api_key = os.environ.get("SERVICE_API_KEY", "dev-service-key")
    config = BacktestConfig(warmup=WARMUP, periods_per_year=periods_per_year(TIMEFRAME, "equity"))
    criteria = GateCriteria()

    print("\n  Cycle 010 — composite universe-symmetry. Edge bar per universe: clears the gate AND")
    print("  beats BOTH controls (SPY + hold-all) on identical folds. Decision cost 10 bps/side.")

    basket = await _fetch_aligned(gateway_url, api_key, BASKET)
    alt = await _fetch_aligned(gateway_url, api_key, ALT_BASKET)
    if not basket or not alt:
        print("  no bars fetched — is the gateway up?")
        return

    artifacts = split_artifacts({**basket, **alt})
    if artifacts:
        print("  ⚠ SPLIT-CONTAMINATION: prices look UNADJUSTED (see exp 011) — results invalid:")
        for sym, move, when in artifacts[:5]:
            print(f"      {sym}: {move * 100:.0f}% one-day move on {when[:10]}")
        return
    print("  ✓ data clean: no unexplained >40% one-day move (split-adjusted).")

    b_beats = _report_universe("BASKET (57)", basket, config, criteria)
    a_beats = _report_universe("ALT (30)", alt, config, criteria)

    comp = "composite(mom+lowvol)"
    both = b_beats[comp] and a_beats[comp]
    print("\n  --- Decision ---")
    print(f"  composite beats both controls on BASKET: {b_beats[comp]};  on ALT: {a_beats[comp]}")
    if both:
        print("  → FALSIFIER met: composite is an EDGE on BOTH universes. 009 collapse was a")
        print("    fluke; prices-only large-cap tilts reopened for further testing.")
    else:
        print("  → SYMMETRIC COLLAPSE confirmed: composite is NOT a robust cross-universe edge.")
        print("    009's pass was a regime/beta artifact → prices-only long-only large-cap")
        print("    factor tilts are CLOSED as an edge. Universe-stable sleeves (if any) above.")


if __name__ == "__main__":
    asyncio.run(main())
