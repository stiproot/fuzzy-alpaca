"""Long-only multi-factor composite backtest — cycle-9 experiment
(docs/experiments/009-multifactor-composite.md). Ranks the 57-name basket each month by an
equal-weighted rank-blend of two prices-only factors (12-1 momentum, low volatility), holds the
top quintile equal-weight, real turnover costs. Pre-registered decision: the momentum×low-vol
COMPOSITE at 10 bps/side; the two single-factor sleeves are diagnostics. Controls: SPY
buy-and-hold and hold-all (top_frac=1.0). A candidate pass must clear the gate AND beat both
controls on OOS Sharpe, then confirm with positive OOS Sharpe on the disjoint 30-name basket. A
gate pass that fails the controls is logged as "~beta, refuted as edge". No config-shopping.

  GATEWAY_URL=http://localhost:3001 uv run python scripts/multifactor.py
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
from orchestrator.infrastructure.bars import lookback_start, url_symbol
from orchestrator.infrastructure.gateway import GatewayClient

BASKET = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "ORCL", "CRM", "ADBE",
    "CSCO", "INTC", "AMD", "QCOM", "TXN", "IBM", "NFLX", "DIS", "CMCSA", "INTU",
    "JPM", "BAC", "WFC", "GS", "MS", "AXP", "C", "V", "MA",
    "JNJ", "UNH", "PFE", "MRK", "ABBV", "TMO", "ABT", "LLY", "AMGN",
    "WMT", "HD", "PG", "KO", "PEP", "MCD", "NKE", "SBUX", "LOW", "COST", "TGT",
    "XOM", "CVX", "CAT", "BA", "HON", "GE", "UPS",
    "SPY", "QQQ",
]
# Confirmation universe — zero overlap with BASKET (disjoint, pre-registered).
ALT_BASKET = [
    "AVGO", "TSLA", "LIN", "ACN", "TMUS", "VZ", "T", "PM", "MO", "BMY",
    "GILD", "ISRG", "MDT", "SYK", "DE", "LMT", "RTX", "NOC", "FDX", "ADP",
    "MMC", "BLK", "SCHW", "USB", "PNC", "COP", "SLB", "EOG", "NEE", "DUK",
]
TIMEFRAME = "1Day"
BARS = 1000
WARMUP = 252  # 12-1 momentum lookback; scores are computed over full history regardless
REBALANCE = 21  # ~monthly
TOP_FRAC = 0.2  # top quintile
COSTS = (0.0005, 0.0010, 0.0020)  # per side; 10 bps is the pre-registered decision cost
DECISION_COST = 0.0010

# Pre-registered strategies. The COMPOSITE is the hypothesis; the sleeves are diagnostics.
STRATEGIES: dict[str, list[AlphaSeries]] = {
    "composite(mom+lowvol)": [momentum_12_1, low_volatility],
    "momentum_only": [momentum_12_1],
    "lowvol_only": [low_volatility],
}
DECISION_STRATEGY = "composite(mom+lowvol)"


def _fmt(r: WalkForwardResult, passed: bool) -> str:
    flag = "PASS" if passed else "block"
    return (
        f"ret{r.oos_return * 100:+7.1f}%  sh{r.oos_sharpe:+.2f}  dd{r.oos_max_drawdown * 100:5.1f}%"
        f"  folds+{r.positive_folds}/{r.folds}  trades{r.oos_trades:>5}  {flag}"
    )


async def _fetch_aligned(
    gateway: GatewayClient, symbols: Sequence[str]
) -> dict[str, list[Bar]]:
    symbol_bars: dict[str, list[Bar]] = {}
    for sym in symbols:
        fetched = await gateway.get_bars(
            url_symbol(sym), TIMEFRAME, limit=min(1000, BARS * 2),
            start=lookback_start(TIMEFRAME, BARS),
        )
        if not is_successful(fetched):
            print(f"  skip {sym}: {fetched.failure().message}")
            continue
        symbol_bars[sym] = fetched.unwrap()[-BARS:]
    if not symbol_bars:
        return {}
    common = min(len(b) for b in symbol_bars.values())
    return {s: b[-common:] for s, b in symbol_bars.items()}


async def main() -> None:
    gateway = GatewayClient(
        base_url=os.environ.get("GATEWAY_URL", "http://localhost:3001"),
        api_key=os.environ.get("SERVICE_API_KEY", "dev-service-key"),
    )
    config = BacktestConfig(warmup=WARMUP, periods_per_year=periods_per_year(TIMEFRAME, "equity"))
    criteria = GateCriteria()

    aligned = await _fetch_aligned(gateway, BASKET)
    if not aligned:
        print("  no bars fetched — is the gateway up?")
        return
    sample = aligned[next(iter(aligned))]
    print(
        f"\n  Universe: {len(aligned)} names, {len(sample)} aligned {TIMEFRAME} bars "
        f"({sample[0].ts[:10]} → {sample[-1].ts[:10]}). Monthly rebalance ({REBALANCE}b), "
        f"top {TOP_FRAC:.0%}. Decision: {DECISION_STRATEGY} @ {DECISION_COST * 1e4:.0f} bps/side.\n"
    )
    artifacts = split_artifacts(aligned)
    if artifacts:
        print("  ⚠ SPLIT-CONTAMINATION: prices look UNADJUSTED (see exp 011) — results invalid:")
        for sym, move, when in artifacts[:5]:
            print(f"      {sym}: {move * 100:.0f}% one-day move on {when[:10]}")
        return
    print("  ✓ data clean: no unexplained >40% one-day move (split-adjusted).\n")

    # Both controls go through the SAME evaluator/warmup/fold structure as the candidates, so the
    # comparison is on identical folds. SPY = a single-name "hold-all" (momentum only gates *when*
    # it's held — after the 252-bar warmup — never selection); buy-and-hold pays no turnover.
    spy = cross_sectional_composite_walk_forward(
        "spy_hold", {"SPY": aligned["SPY"]}, [momentum_12_1], config,
        top_frac=1.0, cost_per_side=0.0, rebalance_every=REBALANCE,
    )
    print(f"  {'control: SPY buy-and-hold':32} {_fmt(spy, evaluate(spy, criteria).passed)}")
    hold_all = cross_sectional_composite_walk_forward(
        "hold_all", aligned, [momentum_12_1], config,
        top_frac=1.0, cost_per_side=DECISION_COST, rebalance_every=REBALANCE,
    )
    print(f"  {'control: hold-all 57 @10bps':32} "
          f"{_fmt(hold_all, evaluate(hold_all, criteria).passed)}\n")

    candidate: tuple[str, list[AlphaSeries]] | None = None
    for label, alphas in STRATEGIES.items():
        decision: WalkForwardResult | None = None
        for cost in COSTS:
            r = cross_sectional_composite_walk_forward(
                label, aligned, alphas, config,
                top_frac=TOP_FRAC, cost_per_side=cost, rebalance_every=REBALANCE,
            )
            marker = "*" if cost == DECISION_COST else " "
            print(f" {marker}{label:24}@{cost * 1e4:2.0f}bp "
                  f"{_fmt(r, evaluate(r, criteria).passed)}")
            if cost == DECISION_COST:
                decision = r
        assert decision is not None
        gate_ok = evaluate(decision, criteria).passed
        beats = decision.oos_sharpe > spy.oos_sharpe and decision.oos_sharpe > hold_all.oos_sharpe
        verdict = (
            "CANDIDATE (gate + beats both controls)" if gate_ok and beats
            else "~beta, refuted as edge (gate ok, loses to a control)" if gate_ok
            else "blocked by gate"
        )
        print(f"    → {label}: {verdict}\n")
        if label == DECISION_STRATEGY and gate_ok and beats:
            candidate = (label, alphas)

    if candidate is None:
        print(
            "  Decision: the pre-registered composite did NOT clear the "
            "gate-and-beat-both-controls\n"
            "  bar at 10 bps → the prices-only multi-factor-tilt hypothesis is refuted for our\n"
            "  universe. (Diagnostics above show whether the failure is beta-dominance or gate.)"
        )
        return

    label, alphas = candidate
    print(f"  Candidate: {label} — confirming on disjoint {len(ALT_BASKET)}-name basket…")
    alt = await _fetch_aligned(gateway, ALT_BASKET)
    r = cross_sectional_composite_walk_forward(
        f"{label}.alt", alt, alphas, config,
        top_frac=TOP_FRAC, cost_per_side=DECISION_COST, rebalance_every=REBALANCE,
    )
    confirmed = r.oos_sharpe > 0
    print(f"  confirm {label:24} {_fmt(r, evaluate(r, criteria).passed)} "
          f"→ {'CONFIRMED (hypothesis, not edge)' if confirmed else 'FAILED confirmation'}")


if __name__ == "__main__":
    asyncio.run(main())
