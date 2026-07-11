"""Continuous-exposure regime overlay — cycle-14 experiment (see docs/experiments/014-*). The
long-flat engine sizes once at entry and counts round-trips, so it can express neither continuous
vol-targeting nor a slow exposure overlay. This evaluator takes a per-day exposure series ∈ [0,1]
over a single asset's closes and produces the same gate-readable `WalkForwardResult`: daily return =
exposure[t]·(close[t+1]/close[t] − 1) − cost·|Δexposure|, compounded per fold. Trades = exposure
changes (harness prereq #4), so a slow overlay can satisfy ≥5 trades. Pure."""

from __future__ import annotations

from collections.abc import Sequence

from orchestrator.application.metrics import max_drawdown, sharpe, step_returns
from orchestrator.domain.backtest import BacktestConfig, WalkForwardResult

_EPS = 1e-9


def vol_target_exposure(
    closes: Sequence[float],
    target_ann_vol: float,
    window: int,
    periods_per_year: float,
    min_frac: float = 0.05,
    max_frac: float = 1.0,
) -> list[float]:
    """Daily exposure = clip(target / trailing realized vol), causal. `max_frac` until there is
    enough history to measure vol."""
    out: list[float] = []
    for i in range(len(closes)):
        rets = step_returns(closes[max(0, i - window): i + 1])
        if len(rets) < 2:
            out.append(max_frac)
            continue
        mean = sum(rets) / len(rets)
        var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
        rv = (var ** 0.5) * (periods_per_year ** 0.5)
        out.append(max_frac if rv <= 0 else max(min_frac, min(max_frac, target_ann_vol / rv)))
    return out


def mvrv_regime_factor(mvrv: float, high: float, extreme: float) -> float:
    """Long-only derisk multiplier: full below `high`, half in [high, extreme), flat at/above
    `extreme`. Two fixed thresholds."""
    if mvrv >= extreme:
        return 0.0
    if mvrv >= high:
        return 0.5
    return 1.0


def regime_overlay_walk_forward(
    name: str,
    closes: Sequence[float],
    exposure: Sequence[float],
    config: BacktestConfig,
    folds: int = 4,
    cost_per_side: float = 0.0020,
) -> WalkForwardResult:
    """`exposure[t]` is applied to the return close[t]→close[t+1]; turnover |Δexposure| is charged
    at `cost_per_side`. Each fold starts flat (prev exposure 0). Trades = exposure changes."""
    n = min(len(closes), len(exposure))
    size = n // folds
    fold_ranges = [(f * size, (f + 1) * size) for f in range(folds)] if size else []

    curve: list[float] = [1.0]
    level = 1.0
    per_fold_returns: list[float] = []
    positive = 0
    trades = 0
    up_days = 0
    total_days = 0
    n_folds = 0

    for start, end in fold_ranges:
        port = [1.0]
        prev_e = 0.0
        active = False
        for t in range(start, end - 1):
            e = exposure[t]
            turn = abs(e - prev_e)
            if turn > _EPS:
                trades += 1
            ret = e * (closes[t + 1] / closes[t] - 1.0) - cost_per_side * turn
            port.append(port[-1] * (1.0 + ret))
            up_days += 1 if ret > 0 else 0
            total_days += 1
            active = True
            prev_e = e
        if not active:
            continue
        n_folds += 1
        fold_total = port[-1] - 1.0
        per_fold_returns.append(fold_total)
        if fold_total > 0:
            positive += 1
        for x in port[1:]:
            curve.append(level * x)
        level *= port[-1]

    return WalkForwardResult(
        strategy=f"regime:{name}",
        symbol="BTC single-asset",
        folds=n_folds,
        positive_folds=positive,
        oos_return=(curve[-1] - 1.0) if len(curve) > 1 else 0.0,
        oos_sharpe=sharpe(curve, config.periods_per_year),
        oos_max_drawdown=max_drawdown(curve),
        oos_trades=trades,
        oos_win_rate=(up_days / total_days) if total_days else 0.0,
        per_fold_returns=tuple(per_fold_returns),
    )
