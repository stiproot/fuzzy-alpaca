"""Cross-sectional walk-forward — cycle-7 experiment. Rank every name in an aligned universe by a
per-name alpha score each day; hold the top fraction equal-weight from close t to close t+1, with
per-side turnover costs. Same fold structure and gate-readable result shape as `walk_forward`, so
a cross-sectional pass means what a basket pass means. Pure."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from orchestrator.application.alphas import AlphaSeries
from orchestrator.application.metrics import max_drawdown, sharpe
from orchestrator.application.walkforward import _chunks
from orchestrator.domain.backtest import BacktestConfig, WalkForwardResult
from orchestrator.domain.strategy import Bar


def _smoothed(series: Sequence[float | None], window: int) -> list[float | None]:
    """Rolling mean of the last `window` non-None scores (None when none available)."""
    if window <= 1:
        return list(series)
    out: list[float | None] = []
    for i in range(len(series)):
        vals = [v for v in series[max(0, i + 1 - window) : i + 1] if v is not None]
        out.append(sum(vals) / len(vals) if vals else None)
    return out


def cross_sectional_walk_forward(
    name: str,
    symbol_bars: Mapping[str, Sequence[Bar]],
    alpha: AlphaSeries,
    config: BacktestConfig,
    folds: int = 4,
    top_frac: float = 0.2,
    cost_per_side: float = 0.0010,
    smooth: int = 1,
) -> WalkForwardResult:
    """Bars must be time-aligned across symbols. Each fold is evaluated independently (scores
    computed within the fold only, warmup respected), and the OOS curves are stitched exactly like
    `walk_forward`. `top_frac=1.0` is the hold-all control (no selection, cost model intact).
    Costs: each name entering or leaving the book trades 1/k of the portfolio at
    `cost_per_side`. Trades = name-entries. Win rate = fraction of positive portfolio days."""
    symbols = sorted(symbol_bars)
    curve: list[float] = [1.0]
    level = 1.0
    per_fold_returns: list[float] = []
    positive = 0
    trades = 0
    up_days = 0
    total_days = 0
    n_folds = 0

    for f in range(folds):
        fold_closes: dict[str, Sequence[float]] = {}
        fold_scores: dict[str, list[float | None]] = {}
        length: int | None = None
        for sym in symbols:
            chunks = _chunks(symbol_bars[sym], folds)
            if f >= len(chunks) or len(chunks[f]) <= config.warmup + 2:
                continue
            chunk = chunks[f]
            fold_closes[sym] = [b.close for b in chunk]
            fold_scores[sym] = _smoothed(alpha(chunk), smooth)
            length = len(chunk) if length is None else min(length, len(chunk))
        if not fold_closes or length is None:
            continue
        n_folds += 1

        port = [1.0]
        held: set[str] = set()
        for i in range(config.warmup, length - 1):
            scored = {
                s: v for s in fold_closes if (v := fold_scores[s][i]) is not None
            }
            if scored:
                k = max(1, round(top_frac * len(scored)))
                ordered = sorted(scored, key=lambda s: (-scored[s], s))
                top = set(ordered[:k])
            else:
                top = set()
            entries = top - held
            exits = held - top
            trades += len(entries)
            gross = (
                sum(fold_closes[s][i + 1] / fold_closes[s][i] - 1.0 for s in top) / len(top)
                if top
                else 0.0
            )
            cost = ((len(entries) + len(exits)) / len(top)) * cost_per_side if top else 0.0
            net = gross - cost
            port.append(port[-1] * (1.0 + net))
            up_days += 1 if net > 0 else 0
            total_days += 1
            held = top

        fold_total = port[-1] - 1.0
        per_fold_returns.append(fold_total)
        if fold_total > 0:
            positive += 1
        for e in port[1:]:
            curve.append(level * e)
        level *= port[-1]

    return WalkForwardResult(
        strategy=f"xsec:{name}",
        symbol=f"{len(symbols)}-name cross-sectional",
        folds=n_folds,
        positive_folds=positive,
        oos_return=(curve[-1] - 1.0) if len(curve) > 1 else 0.0,
        oos_sharpe=sharpe(curve, config.periods_per_year),
        oos_max_drawdown=max_drawdown(curve),
        oos_trades=trades,
        oos_win_rate=(up_days / total_days) if total_days else 0.0,
        per_fold_returns=tuple(per_fold_returns),
    )


def _fractional_ranks(values: Mapping[str, float]) -> dict[str, float]:
    """Cross-sectional fractional rank in [0, 1] — highest raw value → 1.0, lowest → 0.0. A single
    name (or all-equal) maps to 0.5. Deterministic tie-break by symbol so equal values get
    distinct, stable ranks (matches the evaluator's (-score, symbol) ordering)."""
    ordered = sorted(values, key=lambda s: (values[s], s))
    m = len(ordered)
    if m == 1:
        return {ordered[0]: 0.5}
    return {s: idx / (m - 1) for idx, s in enumerate(ordered)}


def _composite_scores(
    symbols: Sequence[str],
    factor_series: Sequence[Mapping[str, Sequence[float | None]]],
    weights: Sequence[float],
    length: int,
) -> dict[str, list[float | None]]:
    """Blend ≥1 pre-computed per-name factor series into one score series by cross-sectional
    fractional rank. Each `factor_series[a]` maps symbol → a causal daily value series (from a
    prices-only alpha, or from fundamentals). For each day, each factor is ranked across the names
    that have a value for *every* factor; the composite is the weighted mean of those ranks. A name
    with any undefined factor that day is None (drops out). `length` = common aligned length."""
    n = len(factor_series)
    wsum = sum(weights)
    out: dict[str, list[float | None]] = {s: [None] * length for s in symbols}
    for i in range(length):
        # a symbol is eligible at day i iff every factor has a non-None value there
        eligible = [
            s
            for s in symbols
            if all(_at(factor_series[a].get(s), i) is not None for a in range(n))
        ]
        if not eligible:
            continue
        ranks = [
            _fractional_ranks({s: _at(factor_series[a][s], i) for s in eligible})  # type: ignore[misc]
            for a in range(n)
        ]
        for s in eligible:
            out[s][i] = sum(weights[a] * ranks[a][s] for a in range(n)) / wsum
    return out


def _at(series: Sequence[float | None] | None, i: int) -> float | None:
    """Value at index i, or None if the series is missing or too short (ragged fundamentals)."""
    if series is None or i >= len(series):
        return None
    return series[i]


def cross_sectional_composite_walk_forward(
    name: str,
    symbol_bars: Mapping[str, Sequence[Bar]],
    alphas: Sequence[AlphaSeries],
    config: BacktestConfig,
    folds: int = 4,
    top_frac: float = 0.2,
    cost_per_side: float = 0.0010,
    rebalance_every: int = 21,
    weights: Sequence[float] | None = None,
    precomputed: Sequence[Mapping[str, Sequence[float | None]]] | None = None,
) -> WalkForwardResult:
    """Long-only multi-factor tilt — cycle-9 experiment (see docs/experiments/009-*), extended in
    cycle-12 to blend fundamentals (see docs/experiments/012-*).

    Differs from `cross_sectional_walk_forward` in three ways, each forced by a slow factor tilt:
    (1) blends several factors by cross-sectional fractional rank (`_composite_scores`) instead of
    one raw alpha; (2) rebalances only every `rebalance_every` bars — between rebalances the book is
    held and pays no turnover cost; (3) scores over FULL history once, then evaluates folds over the
    score series, so a 252-bar-lookback factor is warmed by prior-fold prices (no lookahead: score
    at t uses only prices ≤ t, and no parameters are tuned across folds). A fold with no valid
    book-day (pure warmup) is skipped and not counted. `top_frac=1.0` is the hold-all control.

    Factors come from `alphas` (each computed per symbol from its bars) and/or `precomputed` (each a
    symbol → causal daily series, e.g. PIT fundamentals). Bars must be time-aligned across symbols.
    Pure."""
    symbols = sorted(symbol_bars)
    length = min(len(symbol_bars[s]) for s in symbols)
    factor_series: list[Mapping[str, Sequence[float | None]]] = [
        {s: fn(symbol_bars[s]) for s in symbols} for fn in alphas
    ]
    if precomputed is not None:
        factor_series.extend(precomputed)
    if weights is None:
        weights = [1.0] * len(factor_series)
    composite = _composite_scores(symbols, factor_series, weights, length)
    closes = {s: [b.close for b in symbol_bars[s]] for s in symbols}

    size = length // folds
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
        held: set[str] = set()
        fold_days = 0
        for i in range(start, end - 1):
            if (i - start) % rebalance_every == 0:
                scored = {s: v for s in symbols if (v := composite[s][i]) is not None}
                if scored:
                    k = max(1, round(top_frac * len(scored)))
                    ordered = sorted(scored, key=lambda s: (-scored[s], s))
                    top = set(ordered[:k])
                else:
                    top = set()
            else:
                top = held
            entries = top - held
            exits = held - top
            trades += len(entries)
            gross = (
                sum(closes[s][i + 1] / closes[s][i] - 1.0 for s in top) / len(top)
                if top
                else 0.0
            )
            cost = ((len(entries) + len(exits)) / len(top)) * cost_per_side if top else 0.0
            net = gross - cost
            port.append(port[-1] * (1.0 + net))
            if top:
                up_days += 1 if net > 0 else 0
                total_days += 1
                fold_days += 1
            held = top

        if fold_days == 0:  # pure-warmup fold — never held anything
            continue
        n_folds += 1
        fold_total = port[-1] - 1.0
        per_fold_returns.append(fold_total)
        if fold_total > 0:
            positive += 1
        for e in port[1:]:
            curve.append(level * e)
        level *= port[-1]

    return WalkForwardResult(
        strategy=f"xsec:{name}",
        symbol=f"{len(symbols)}-name composite",
        folds=n_folds,
        positive_folds=positive,
        oos_return=(curve[-1] - 1.0) if len(curve) > 1 else 0.0,
        oos_sharpe=sharpe(curve, config.periods_per_year),
        oos_max_drawdown=max_drawdown(curve),
        oos_trades=trades,
        oos_win_rate=(up_days / total_days) if total_days else 0.0,
        per_fold_returns=tuple(per_fold_returns),
    )
