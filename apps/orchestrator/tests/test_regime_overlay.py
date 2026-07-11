import math

from orchestrator.application.regime_overlay import (
    mvrv_regime_factor,
    regime_overlay_walk_forward,
    vol_target_exposure,
)
from orchestrator.domain.backtest import BacktestConfig

CFG = BacktestConfig(warmup=5, periods_per_year=365.0)


def test_mvrv_regime_factor_bands() -> None:
    assert mvrv_regime_factor(0.9, 3.0, 3.7) == 1.0
    assert mvrv_regime_factor(3.0, 3.0, 3.7) == 0.5
    assert mvrv_regime_factor(3.5, 3.0, 3.7) == 0.5
    assert mvrv_regime_factor(3.7, 3.0, 3.7) == 0.0
    assert mvrv_regime_factor(5.0, 3.0, 3.7) == 0.0


def test_vol_target_exposure_is_lower_when_vol_is_higher() -> None:
    calm = [100.0 * 1.001**i for i in range(200)]
    jagged = [100.0 * 1.001**i * (1.06 if i % 2 else 0.94) for i in range(200)]
    e_calm = vol_target_exposure(calm, 0.5, 30, 365.0)
    e_jag = vol_target_exposure(jagged, 0.5, 30, 365.0)
    assert e_calm[-1] > e_jag[-1]  # calmer series earns more exposure
    assert 0.05 <= e_jag[-1] <= 1.0


def test_vol_target_exposure_causal_prefix_invariant() -> None:
    closes = [100.0 + 5.0 * math.sin(i / 4.0) for i in range(120)]
    full = vol_target_exposure(closes, 0.5, 20, 365.0)
    assert vol_target_exposure(closes[:60], 0.5, 20, 365.0) == full[:60]


def test_full_exposure_reproduces_buy_and_hold_return() -> None:
    closes = [100.0 * 1.01**i for i in range(40)]
    exp = [1.0] * len(closes)
    r = regime_overlay_walk_forward("hold", closes, exp, CFG, folds=1, cost_per_side=0.0)
    # exposure 1, no cost → compounds close[0]→close[-1]
    assert math.isclose(r.oos_return, closes[-1] / closes[0] - 1.0, rel_tol=1e-9)
    assert r.oos_trades == 1  # one entry (0→1) at fold start; never changes after


def test_lower_exposure_cuts_both_return_and_drawdown() -> None:
    # a series with a crash: half-exposure should roughly halve the drawdown
    closes = [100.0] * 20 + [50.0] * 20  # -50% crash midway
    full = regime_overlay_walk_forward("f", closes, [1.0] * 40, CFG, folds=1, cost_per_side=0.0)
    half = regime_overlay_walk_forward("h", closes, [0.5] * 40, CFG, folds=1, cost_per_side=0.0)
    assert half.oos_max_drawdown < full.oos_max_drawdown


def test_turnover_costs_reduce_return() -> None:
    closes = [100.0 * 1.005**i for i in range(30)]
    exp = [1.0 if i % 2 else 0.5 for i in range(30)]  # flip-flop → constant turnover
    free = regime_overlay_walk_forward("free", closes, exp, CFG, folds=1, cost_per_side=0.0)
    paid = regime_overlay_walk_forward("paid", closes, exp, CFG, folds=1, cost_per_side=0.002)
    assert paid.oos_return < free.oos_return
    assert paid.oos_trades > 5  # exposure changes counted as trades
