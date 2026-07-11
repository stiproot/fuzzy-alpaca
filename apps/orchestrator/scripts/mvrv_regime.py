"""MVRV regime derisk overlay on BTC — cycle-14 experiment (see docs/experiments/014-*).
Scales a vol-targeted BTC position down when MVRV is historically extreme. The binding benchmark is
VOL-TARGETED buy-and-hold (not raw — else we rediscover vol-targeting, harness prereq #1). The
overlay is a candidate only if it beats that benchmark on OOS Sharpe AND holds DD <= 25%, across
BTC cycles. Two fixed MVRV thresholds, MVRV lagged 1 day, no variant-shopping. Low-N by
construction (~4 cycles) -> any pass is an explicitly low-confidence hypothesis.

  COINMETRICS_CACHE=/tmp/cm-cache uv run python scripts/mvrv_regime.py
"""

from __future__ import annotations

import asyncio

from returns.pipeline import is_successful

from orchestrator.application.gate import evaluate
from orchestrator.application.regime_overlay import (
    mvrv_regime_factor,
    regime_overlay_walk_forward,
    vol_target_exposure,
)
from orchestrator.domain.backtest import BacktestConfig, WalkForwardResult, periods_per_year
from orchestrator.domain.gate import GateCriteria
from orchestrator.infrastructure.coinmetrics import CoinMetricsClient, aligned_price_mvrv

# Pre-registered (fixed before running; see the experiment doc).
MVRV_HIGH = 3.0
MVRV_EXTREME = 3.7
VOL_TARGET = 0.5
VOL_WINDOW = 30
FOLDS = 4
COSTS = (0.0010, 0.0020, 0.0030)  # per side; 20 bps is the decision cost
DECISION_COST = 0.0020


def _fmt(r: WalkForwardResult, passed: bool) -> str:
    flag = "PASS" if passed else "block"
    return (
        f"ret{r.oos_return * 100:+9.1f}%  sh{r.oos_sharpe:+.2f}  dd{r.oos_max_drawdown * 100:5.1f}%"
        f"  folds+{r.positive_folds}/{r.folds}  chg{r.oos_trades:>5}  {flag}"
    )


async def main() -> None:
    cm = CoinMetricsClient()
    config = BacktestConfig(warmup=VOL_WINDOW, periods_per_year=periods_per_year("1Day", "crypto"))
    criteria = GateCriteria()

    rows = await cm.asset_metrics("btc", ["PriceUSD", "CapMVRVCur"])
    if not is_successful(rows):
        print(f"  Coin Metrics fetch failed: {rows.failure()}")
        return
    all_dates, all_closes, all_mvrv = aligned_price_mvrv(rows.unwrap())

    def run_window(
        dates: list[str], closes: list[float], mvrv: list[float]
    ) -> dict[str, WalkForwardResult]:
        print(
            f"\n  BTC {len(closes)} pts ({dates[0]} → {dates[-1]}), MVRV "
            f"[{min(mvrv):.2f}, {max(mvrv):.2f}]. high={MVRV_HIGH}/extreme={MVRV_EXTREME}, "
            f"vol-target {VOL_TARGET:.0%}, folds={FOLDS}, {DECISION_COST * 1e4:.0f} bps."
        )
        vt = vol_target_exposure(closes, VOL_TARGET, VOL_WINDOW, config.periods_per_year)
        # MVRV lagged 1 day (avoid same-day on-chain lookahead); day 0 uses its own value.
        factor = [mvrv_regime_factor(mvrv[max(0, i - 1)], MVRV_HIGH, MVRV_EXTREME)
                  for i in range(len(closes))]
        overlay = [vt[i] * factor[i] for i in range(len(closes))]
        out: dict[str, WalkForwardResult] = {}
        for label, exposure in (
            ("raw buy-and-hold", [1.0] * len(closes)),
            ("vol-target (benchmark)", vt),
            ("vol-target × MVRV", overlay),
        ):
            r = regime_overlay_walk_forward(label, closes, exposure, config, folds=FOLDS,
                                            cost_per_side=DECISION_COST)
            out[label] = r
            print(f"  {label:24} {_fmt(r, evaluate(r, criteria).passed)}")
        return out

    print("\n  === PRE-REGISTERED: full available history ===")
    results = run_window(all_dates, all_closes, all_mvrv)

    # DIAGNOSTIC (not the pre-registered window): the liquid era, excluding the nascent-asset
    # 2010-2014 regime where MVRV spikes to ~146 and returns are astronomical/untradeable.
    i0 = next(i for i, d in enumerate(all_dates) if d >= "2015-01-01")
    print("\n  === DIAGNOSTIC: liquid era 2015+ (characterizes, does NOT set the verdict) ===")
    run_window(all_dates[i0:], all_closes[i0:], all_mvrv[i0:])

    bench = results["vol-target (benchmark)"]
    strat = results["vol-target × MVRV"]
    # Rebuild the full-window overlay once (compute vol-target ONCE, not per index) for the
    # cost-sensitivity sweep and decision below.
    vt_full = vol_target_exposure(all_closes, VOL_TARGET, VOL_WINDOW, config.periods_per_year)
    overlay = [vt_full[i] * mvrv_regime_factor(all_mvrv[max(0, i - 1)], MVRV_HIGH, MVRV_EXTREME)
               for i in range(len(all_closes))]
    closes = all_closes
    print("\n  --- cost sensitivity (vol-target × MVRV) ---")
    for cost in COSTS:
        r = regime_overlay_walk_forward("overlay", closes, overlay, config, folds=FOLDS,
                                        cost_per_side=cost)
        mark = "*" if cost == DECISION_COST else " "
        print(f" {mark}@{cost * 1e4:2.0f}bp {_fmt(r, evaluate(r, criteria).passed)}")

    gate_ok = evaluate(strat, criteria).passed
    beats_sharpe = strat.oos_sharpe > bench.oos_sharpe
    beats_dd = strat.oos_max_drawdown < bench.oos_max_drawdown
    print("\n  --- Decision (vs vol-target benchmark, identical folds) ---")
    print(f"  gate: {gate_ok};  beats Sharpe: {beats_sharpe} "
          f"({strat.oos_sharpe:+.2f} vs {bench.oos_sharpe:+.2f});  "
          f"lower DD: {beats_dd} ({strat.oos_max_drawdown * 100:.1f}% vs "
          f"{bench.oos_max_drawdown * 100:.1f}%)")
    if gate_ok and beats_sharpe and beats_dd:
        print("  → CANDIDATE (low-confidence, ~4 cycles): beats the benchmark on Sharpe AND DD.")
    elif beats_dd and not beats_sharpe:
        print("  → risk reduction, not edge: lower DD but does NOT beat benchmark Sharpe.")
    else:
        print("  → refuted: the MVRV overlay does not beat vol-targeted buy-and-hold.")


if __name__ == "__main__":
    asyncio.run(main())
