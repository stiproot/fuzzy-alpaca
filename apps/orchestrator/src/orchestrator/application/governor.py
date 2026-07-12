"""Drawdown governor — pure. The one control that saves an automated book (orchestration guide §4).
Turns (prior peak equity, current equity) into an action: `normal`, `halt_buys` (stop adding risk),
or `flatten` (kill the book). The loop persists the peak across ticks; the decision is pure."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

GovernorAction = Literal["normal", "halt_buys", "flatten"]


class GovernorState(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    peak_equity: float
    drawdown: float  # fraction below peak, ≥ 0
    action: GovernorAction


def governor_decision(
    prior_peak: float,
    equity: float,
    halt_pct: float = 0.10,
    flatten_pct: float = 0.15,
) -> GovernorState:
    """Ratchet the peak up to `equity`; if drawdown from peak ≥ `flatten_pct` → flatten, ≥
    `halt_pct` → halt new buys, else normal. Tiered per the guide (cut risk before flattening)."""
    peak = max(prior_peak, equity)
    drawdown = (peak - equity) / peak if peak > 0 else 0.0
    if drawdown >= flatten_pct:
        action: GovernorAction = "flatten"
    elif drawdown >= halt_pct:
        action = "halt_buys"
    else:
        action = "normal"
    return GovernorState(peak_equity=peak, drawdown=drawdown, action=action)
