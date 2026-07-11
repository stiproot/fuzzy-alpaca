# Experiments

The running, human-readable log of what we've tried to make paper money — especially what
**failed**, and why. We operate one loop: **research → document → experiment → validate → document**
(the method lives in [`.claude/conventions.md`](../.claude/conventions.md)). Nothing is
cherry-picked; overfitting is called out, not hidden.

This file is the **log**: one row per experiment, linking the full record in
[`docs/experiments/`](experiments/) (one file per experiment, from
[`TEMPLATE.md`](experiments/TEMPLATE.md)). The prioritized queue of researched candidate
hypotheses lives in [`experiments/backlog.md`](experiments/backlog.md) — pull the next cycle from
there.

**The bar:** a strategy is only worth trading if it clears the walk-forward **gate**
(`GateCriteria`: OOS Sharpe ≥ 0.5, positive OOS return, drawdown ≤ 25%, ≥ 5 trades, ≥ 50% positive
folds) — and holds on data it was **not** selected on. A pass on a single window is a hypothesis,
not an edge.

Tooling: `apps/orchestrator/scripts/sweep.py` (grid → walk-forward gate),
`scripts/backtest.py` (single backtest), `scripts/portfolio.py` (basket evaluator). All reuse the
same pure gate machinery the live workflow uses, so a research pass and a live decision agree by
construction.

## Log

| # | Date | Question | Verdict |
|---|---|---|---|
| [001](experiments/001-naive-ta-crypto.md) | 2026-07-08 | Do any naive TA configs clear the gate on crypto? | **Refuted** — 2/72 short-window passes evaporated on deep data; naive price-TA has no edge |
| [002](experiments/002-beyond-price-signals-crypto.md) | 2026-07-08 | Do signals beyond price clear the gate on crypto? | **Blocked** — real 1Day edge (Sharpe to 0.81) killed solely by 45–78% drawdowns; intraday dead |
| [003](experiments/003-volatility-targeting-crypto.md) | 2026-07-08 | Does volatility targeting clear the gate on crypto? | **Refuted** — sizing trades Sharpe for DD one-for-one; crypto price-TA track closed (0/224 across cycles 1–3) |
| [004](experiments/004-equities-signal-sweep.md) | 2026-07-08 | Do the same signals clear the gate on equities? | **Partial** — 7/260 single-name passes (tails); durable finding: broad weak bollinger-reversion edge (15/18 names positive) |
| [005](experiments/005-diversified-basket.md) | 2026-07-08 | Does a diversified basket lift the weak edge over the gate? | **Near-miss** — 0.43–0.50 OOS Sharpe, DD 6–7%, 100% +folds; gate held at Sharpe < 0.5 |
| [006](experiments/006-vix-regime-overlay.md) | 2026-07-08 | Does a macro risk-regime overlay lift the basket over the gate? | **Refuted** — risk-off filters amputate mean-reversion's profit engine (0.43 → 0.06/0.33); new SPY control shows the basket is only ~0.02 over beta on Sharpe |
| [007](experiments/007-gtja-survivors-us.md) | 2026-07-08 | Do vibe-trading's surviving GTJA alphas work cross-sectionally on US large caps? | **Refuted** — 0/10 trials; costs kill raw turnover, best smoothed variant (0.44) < hold-all control (0.60), which itself gate-passes: absolute Sharpe passes beta in bull windows |
| [008](experiments/008-vol-risk-premium.md) | 2026-07-08 | Does term-structure-timed short-vol (SVXY) clear the gate? | **Refuted** — 0/3; day-lagged timing sells crash bottoms and re-buys after rebounds: timed Sharpe ≈ 0 / DD 57–72% vs unfiltered +37% / 0.23 — the signal subtracts value |
| [009](experiments/009-multifactor-composite.md) | 2026-07-11 | Does a prices-only long-only multi-factor composite (momentum × low-vol) clear the gate *and* beat both controls? | **Near-miss / refuted as edge** — first strategy in 9 cycles to clear the gate + both controls on the primary universe (Sharpe 0.64, DD 12%, 3/3 folds vs SPY 0.34 / hold-all 0.40), but collapses to Sharpe 0.12 on the disjoint universe: the pass is regime-specific (mega-cap momentum), pooled ≈ beta. Only replicated feature: halved drawdown (low-vol) — risk reduction, not return |
| [010](experiments/010-composite-universe-symmetry.md) | 2026-07-11 | Is 009's out-of-universe collapse symmetric (regime artifact) — and are any sleeves universe-stable? | **Confirmed — prices-only large-cap tilts CLOSED.** On defensive ALT, composite (0.12), momentum (0.07), low-vol (0.07) all **lose to ALT's own hold-all (0.39)** — selection subtracts value off-universe; low-vol's DD benefit is universe-specific too. **Headline: found a 6-cycle data bug** — equity backtests use split-*unadjusted* prices (AVGO −89.9% on its 2024-07-15 split; `get_bars` can't request adjustment), so 004–010 factor magnitudes are provisional pending the fix |
| [011](experiments/011-split-adjustment-revalidation.md) | 2026-07-11 | With split-*adjusted* prices, does the 009 BASKET edge survive and does the 010 cross-universe verdict hold? | **Fix shipped; 010 verdict holds.** Default `adjustment=all` end-to-end + smoke guard (AVGO −89.9%→24.2%). Prong 1 **falsified** — the BASKET composite *grew* to 0.83 (contamination was *suppressing* it, not inflating). Prong 2 **confirmed** — still fails on ALT (0.27, loses to ALT hold-all 0.64); prices-only large-cap tilts stay closed as a robust edge. **New:** equal-weight hold-all now passes the gate on *both* universes (0.59 / 0.64) — diversified beta is the one generalizable result, but it's beta not alpha |
| [012](experiments/012-edgar-quality-value.md) | 2026-07-11 | Does a non-price fundamentals tilt (quality × value, SEC EDGAR, PIT) clear the gate, beat both controls, and generalize across universes? | **Refuted.** quality×value blocks on BASKET (0.27, below SPY) and passes on ALT (0.52) but loses to ALT hold-all (0.74) — no edge, no generalization. Clean **inversion** vs prices-only momentum (weak on growth BASKET, stronger on defensive ALT) proves tilt performance is pure universe-style, not alpha. **hold-all beats every tilt — price and fundamental — on both universes.** Non-price signal built & reusable (EDGAR PIT ingest + scorer) |
| [013](experiments/013-deepseek-news-sentiment.md) | 2026-07-11 | Does DeepSeek news sentiment predict next-day returns at all (post-cutoff)? | **Refuted at the plausibility stage** — a cheap pre-build spike (595 post-cutoff headline/return pairs) showed no separation: bullish bucket mean next-day return +0.000%, (+1)−(−1) spread +0.18% at t≈0.77 (noise). Skipped the full gateway-news + pipeline build. DeepSeek cutoff (Apr 2024) leaves only a ~9-month gate-able window anyway. Spike-before-build is now a standing rule |
| [014](experiments/014-mvrv-regime-btc.md) | 2026-07-11 | Does an MVRV regime derisk overlay on BTC beat *vol-targeted* buy-and-hold on Sharpe while holding DD ≤ 25%? | **Refuted** across full history + 2015+/2018+ windows — the overlay *loses* Sharpe (1.33→1.05 / 0.96→0.93 / 0.62→0.59) and leaves DD identical (~72%): BTC's crash post-dates MVRV cooling so the overlay can't cut DD, and derisking at MVRV=3 amputates the top. Nothing clears the DD ≤ 25% gate (BTC DD 71–93%, structural — reconfirms 003). Derisk/timing overlays now 0/3 (006/008/014) |

## Where we stand

Across fourteen cycles, 300+ configs and baskets on crypto + equities: **price/vol/volume TA is
exhausted as an edge source**, macro risk-off overlays on a dip-buyer are refuted (006), external
claimed winners failed to transfer as US PnL (007, 0/10), daily-lagged term-structure timing of vol
ETPs *subtracts* value (008), and the prices-only multi-factor composite (009→010) is now **closed**:
its BASKET pass (0.64) was a regime artifact, and on a defensive universe every tilt (composite,
momentum, low-vol) **loses to that universe's own hold-all** — prices-only long-only large-cap
selection subtracts value off-universe. Standing decision rules: long-only equity candidates must
**beat SPY and hold-all on identical folds** — through the *same* evaluator/warmup/fold path (009
caught a control that silently degenerated to 0 folds; 010's degenerate control caught a data bug) —
**and hold up on a universe they weren't selected on**; timing overlays must **beat the untimed
instrument on Sharpe and drawdown**. The gate + controls have refused every strategy, correctly.

**Data integrity — FIXED (011).** The split-unadjusted-prices bug 010 exposed is fixed: bars now
default to `adjustment=all` (split+dividend) end-to-end, with a smoke guard that halts any run
showing an unexplained > 40% one-day move. Re-running 009/010 on clean data *raised* every number
(splits had been dragging returns down) but left 010's verdict intact — prices-only large-cap factor
tilts still fail to generalize (composite 0.83 on BASKET, 0.27 on ALT where it loses to hold-all).
Caveat: equity magnitudes in 004–010 were understated; anything within ~0.1 Sharpe of a threshold
there deserves a re-check on adjusted data.

**Long-only cross-sectional selection on large caps is a closed book (011–012).** Two independent
signal families — prices (009–011) and fundamentals (012) — both reduce to universe-style beta with
no cross-universe edge, in a clean mirror: momentum wins on the growth BASKET, value/quality does
relatively better on the defensive ALT, and **diversified equal-weight hold-all beats them both on
both universes** (0.59–0.69 BASKET, 0.64–0.74 ALT). The edge, if any, is not in *which large caps to
weight*.

**Equity alpha is now exhausted across three independent signal families** — prices (009–011),
fundamentals (012), and LLM-news (013, killed by a cheap pre-build spike showing no next-day
separation, t≈0.77). All three are beaten by diversified hold-all beta.

**Crypto is closed too (014):** the MVRV overlay loses Sharpe and can't cut drawdown, and **single-
asset crypto structurally cannot clear the DD ≤ 25% gate** (BTC drawdowns are 71–93% in every
construction — a standing constraint, reconfirming 003). **Daily derisk/timing overlays are now
0-for-3** (006 VIX, 008 vol-timing, 014 MVRV) — treat the family as researched-and-declined.

**The one thing that generalizes is beta.** After 14 cycles across equities and crypto, **no signal
has produced a gate-clearing edge**, and diversified equal-weight **hold-all beta is the only
construction that robustly passes** (on equities). Recommended next ([backlog](experiments/backlog.md)):
**ship the equal-weight large-cap hold-all + vol-target as the deployable multi-day beta baseline**
(labelled beta, never alpha) — it directly serves the "run over an extended period" goal, with alpha
research continuing on top. Funding-rate #7 is the last cheap crypto probe but is the same 0/3
overlay family on a DD-ungate-able market — low value. Standing rules: **spike-before-build** (013)
and **controls on identical folds through the same evaluator** (009/010).
