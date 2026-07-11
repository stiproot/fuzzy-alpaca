"""Non-price fundamentals tilt — cycle-12 experiment (docs/experiments/012-edgar-quality-value.md).
Ranks each universe by a point-in-time quality (gross profitability) and value (earnings yield)
composite from SEC EDGAR, monthly, top quintile. The first NON-price signal — whose whole appeal is
that it should not inherit the beta/regime dead-end that closed prices-only tilts (009–011).

Prices: adjusted bars drive returns (011); a separate RAW close series is used only for the value
factor's market cap (shares are as-reported / pre-split, so market cap must use raw price to be
split-consistent). Fundamentals are keyed by filing (`filed`) date — no lookahead. Controls (SPY,
hold-all) and strategies run through the same evaluator/folds. Edge bar: clear the gate AND beat
both controls AND generalize to the OTHER universe. No config-shopping.

  EDGAR_CACHE=/tmp/edgar-cache GATEWAY_URL=http://localhost:3000 \
    uv run python scripts/edgar_quality_value.py
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Sequence

from returns.pipeline import is_successful

from orchestrator.application.cross_sectional import cross_sectional_composite_walk_forward
from orchestrator.application.data_quality import split_artifacts
from orchestrator.application.fundamentals import (
    earnings_yield_series,
    gross_profitability_series,
)
from orchestrator.application.gate import evaluate
from orchestrator.domain.backtest import BacktestConfig, WalkForwardResult, periods_per_year
from orchestrator.domain.gate import GateCriteria
from orchestrator.domain.strategy import Bar
from orchestrator.infrastructure.bars import lookback_start, url_symbol
from orchestrator.infrastructure.edgar import EdgarClient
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
ALT_BASKET = [
    "AVGO", "TSLA", "LIN", "ACN", "TMUS", "VZ", "T", "PM", "MO", "BMY",
    "GILD", "ISRG", "MDT", "SYK", "DE", "LMT", "RTX", "NOC", "FDX", "ADP",
    "MMC", "BLK", "SCHW", "USB", "PNC", "COP", "SLB", "EOG", "NEE", "DUK",
]
TIMEFRAME = "1Day"
BARS = 1000
REBALANCE = 21
TOP_FRAC = 0.2
DECISION_COST = 0.0010


def _hold_all_alpha(bars: Sequence[Bar]) -> list[float | None]:
    return [0.0] * len(bars)  # constant, defined from day 0 → controls use all folds


def _fmt(r: WalkForwardResult, passed: bool) -> str:
    flag = "PASS" if passed else "block"
    return (
        f"ret{r.oos_return * 100:+7.1f}%  sh{r.oos_sharpe:+.2f}  dd{r.oos_max_drawdown * 100:5.1f}%"
        f"  folds+{r.positive_folds}/{r.folds}  trades{r.oos_trades:>5}  {flag}"
    )


async def _fetch_aligned(
    gateway: GatewayClient, symbols: Sequence[str], adjustment: str
) -> dict[str, list[Bar]]:
    # Throttle + retry: a rapid burst of gateway→Alpaca fetches trips Alpaca's rate limit and drops
    # most names silently; ~3 req/s with backoff keeps the whole universe intact.
    symbol_bars: dict[str, list[Bar]] = {}
    for sym in symbols:
        for attempt in range(4):
            await asyncio.sleep(0.30)
            fetched = await gateway.get_bars(
                url_symbol(sym), TIMEFRAME, limit=min(1000, BARS * 2),
                start=lookback_start(TIMEFRAME, BARS), adjustment=adjustment,
            )
            if is_successful(fetched):
                symbol_bars[sym] = fetched.unwrap()[-BARS:]
                break
            if attempt == 3:
                print(f"  drop {sym} ({adjustment}): {fetched.failure().message[:70]}")
            else:
                await asyncio.sleep(1.0 * (attempt + 1))
    if not symbol_bars:
        return {}
    common = min(len(b) for b in symbol_bars.values())
    return {s: b[-common:] for s, b in symbol_bars.items()}


def _build_factor_series(
    adj: dict[str, list[Bar]],
    raw: dict[str, list[Bar]],
    facts: dict[str, dict[str, object]],
) -> tuple[dict[str, list[float | None]], dict[str, list[float | None]]]:
    """Per-symbol PIT quality (no price) and value (raw-price market cap) series, aligned to the
    adjusted-bar dates. Only names with facts get a series; others drop out of the rank."""
    quality: dict[str, list[float | None]] = {}
    value: dict[str, list[float | None]] = {}
    for sym, bars in adj.items():
        if sym not in facts:
            continue
        dates = [b.ts for b in bars]
        raw_close_by_ts = {b.ts: b.close for b in raw.get(sym, [])}
        raw_closes = [raw_close_by_ts.get(b.ts, b.close) for b in bars]  # fallback: adj close
        quality[sym] = gross_profitability_series(facts[sym], dates)
        value[sym] = earnings_yield_series(facts[sym], dates, raw_closes)
    return quality, value


def _report_universe(
    label: str,
    adj: dict[str, list[Bar]],
    quality: dict[str, list[float | None]],
    value: dict[str, list[float | None]],
    config: BacktestConfig,
    criteria: GateCriteria,
) -> dict[str, bool]:
    sample = adj[next(iter(adj))]
    n_fund = len(quality)
    print(
        f"\n== {label}: {len(adj)} names ({n_fund} with EDGAR facts), {len(sample)} bars "
        f"({sample[0].ts[:10]} → {sample[-1].ts[:10]}) =="
    )
    spy_sym = "SPY" if "SPY" in adj else next(iter(adj))
    spy = cross_sectional_composite_walk_forward(
        "spy_hold", {spy_sym: adj[spy_sym]}, [_hold_all_alpha], config,
        top_frac=1.0, cost_per_side=0.0, rebalance_every=REBALANCE,
    )
    hold_all = cross_sectional_composite_walk_forward(
        "hold_all", adj, [_hold_all_alpha], config,
        top_frac=1.0, cost_per_side=DECISION_COST, rebalance_every=REBALANCE,
    )
    print(f"  control: {spy_sym} buy-and-hold   {_fmt(spy, evaluate(spy, criteria).passed)}")
    print(f"  control: hold-all @10bps       {_fmt(hold_all, evaluate(hold_all, criteria).passed)}")

    strategies: dict[str, list[dict[str, list[float | None]]]] = {
        "quality_only": [quality],
        "value_only": [value],
        "quality+value": [quality, value],
    }
    beats: dict[str, bool] = {}
    for name, precomp in strategies.items():
        r = cross_sectional_composite_walk_forward(
            name, adj, [], config, top_frac=TOP_FRAC,
            cost_per_side=DECISION_COST, rebalance_every=REBALANCE, precomputed=precomp,
        )
        gate_ok = evaluate(r, criteria).passed
        beats_both = r.oos_sharpe > spy.oos_sharpe and r.oos_sharpe > hold_all.oos_sharpe
        beats[name] = gate_ok and beats_both
        tag = "EDGE (gate+beats both)" if gate_ok and beats_both else (
            "~beta (gate ok, loses control)" if gate_ok else "blocked"
        )
        print(f"  {name:16} {_fmt(r, gate_ok)}  → {tag}")
    return beats


async def main() -> None:
    gateway = GatewayClient(
        base_url=os.environ.get("GATEWAY_URL", "http://localhost:3000"),
        api_key=os.environ.get("SERVICE_API_KEY", "dev-service-key"),
    )
    edgar = EdgarClient()
    config = BacktestConfig(warmup=45, periods_per_year=periods_per_year(TIMEFRAME, "equity"))
    criteria = GateCriteria()

    print("\n  Cycle 012 — EDGAR quality×value (non-price). Edge bar per universe: clear the gate,")
    print("  beat BOTH controls on identical folds, AND generalize to the other universe.\n")

    for label, universe in (("BASKET (57)", BASKET), ("ALT (30)", ALT_BASKET)):
        adj = await _fetch_aligned(gateway, universe, "all")
        raw = await _fetch_aligned(gateway, universe, "raw")
        if not adj:
            print(f"  {label}: no bars — is the gateway up?")
            continue
        artifacts = split_artifacts(adj)
        if artifacts:
            print(f"  ⚠ {label}: split-contamination in ADJUSTED bars: {artifacts[:3]} — abort")
            return
        facts = await edgar.facts_for(list(universe))
        quality, value = _build_factor_series(adj, raw, facts)
        _report_universe(label, adj, quality, value, config, criteria)


if __name__ == "__main__":
    asyncio.run(main())
