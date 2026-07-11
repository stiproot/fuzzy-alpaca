"""Data-quality guards for the research path. Pure. Cycle-11 (experiment 011) added the
split-contamination check after discovering equity backtests had run on split-*unadjusted* prices
(a 10:1 split reads as a ~-90% one-day move, corrupting momentum/low-vol). Run this on a fetched,
aligned universe before backtesting so raw-price contamination can never silently return."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from orchestrator.domain.strategy import Bar

# A real single-name equity move rarely exceeds ~40% in a day without a discrete event; a split
# leaves a -50% to -90% artifact. 0.40 cleanly separates the two for large-cap universes.
SPLIT_MOVE_THRESHOLD = 0.40


def max_abs_daily_move(bars: Sequence[Bar]) -> tuple[float, str]:
    """Largest absolute close-to-close move and the bar it occurred on ((0.0, "") if <2 bars)."""
    worst = 0.0
    when = ""
    for i in range(1, len(bars)):
        prev = bars[i - 1].close
        if prev <= 0:
            continue
        move = abs(bars[i].close / prev - 1.0)
        if move > worst:
            worst, when = move, bars[i].ts
    return worst, when


def split_artifacts(
    symbol_bars: Mapping[str, Sequence[Bar]], threshold: float = SPLIT_MOVE_THRESHOLD
) -> list[tuple[str, float, str]]:
    """Names whose largest one-day move exceeds `threshold` — the signature of unadjusted prices
    across a split. Returns (symbol, move, date) sorted worst-first; empty means the universe is
    clean. A non-empty result on adjusted data means the adjustment did not take effect."""
    hits = [
        (sym, move, when)
        for sym in symbol_bars
        for move, when in [max_abs_daily_move(symbol_bars[sym])]
        if move > threshold
    ]
    return sorted(hits, key=lambda h: -h[1])
