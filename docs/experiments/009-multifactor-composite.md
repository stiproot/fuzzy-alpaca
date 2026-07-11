# Experiment 009 — Does a long-only, prices-only multi-factor composite (momentum × low-vol) clear the gate *and* beat the SPY and hold-all controls?

| | |
|---|---|
| **Date** | 2026-07-11 |
| **Status** | near-miss — refuted as a *generalizable* edge |
| **One-liner** | First strategy in 9 cycles to clear the gate **and** beat both controls on the primary universe (Sharpe 0.64, DD 12%, 3/3 folds) — but Sharpe collapses to 0.12 on the disjoint universe: the apparent edge is universe/regime-specific (mega-cap momentum), not a robust factor premium. The one feature that replicates is halved drawdown (low-vol), i.e. risk reduction, not return. |
| **Prev / Next** | [008](008-vol-risk-premium.md) / [backlog](backlog.md) |

**Hypothesis.** A monthly-rebalanced, long-only tilt that ranks a liquid large-cap universe by an
**equal-weighted blend of two prices-only factors** — 12-1 cross-sectional momentum and trailing
low volatility — and holds the top quintile equal-weight, clears the walk-forward gate (OOS
Sharpe ≥ 0.5, positive OOS return, DD ≤ 25%, ≥ 5 trades, ≥ 50% positive folds) on a universe it
was **not** tuned on, **and its OOS Sharpe beats both the SPY buy-and-hold and the hold-all
equal-weight controls on identical folds.** The one-variable change from cycle 007 is the signal:
same cross-sectional evaluator and 57-name universe, but a *slow, economically-motivated factor
composite* instead of the fast GTJA microstructure alphas.

The blend is the point. Each factor alone nets ~0.2–0.4 after decay and costs
([equity-factors research](research/2026-07-08-equity-factors.md)); their low/negative mutual
correlation (momentum and low-vol diversify each other) is the one free lunch the
post-publication literature still supports (McLean–Pontiff; Chen–Velikov). Value and quality are
deferred to a later cycle because they require a fundamentals ingest (SEC EDGAR) that does not
exist yet — **this cycle is prices-only, shippable now with zero new data integration.**

**Honest prior (pre-registered).** The modal outcome is *refuted-or-near-miss*, for a specific
reason we already proved in cycles 006–007: **a long-only equity tilt can clear an absolute
Sharpe ≥ 0.5 gate on beta alone.** SPY buy-and-hold scores ~0.4 and the hold-all equal-weight of
this same 57-name universe scored **0.60 and passed the gate outright** in the cycle-007 bull
window. So a gate pass here is *necessary but not sufficient* — the composite only counts as an
edge if it beats *both* controls on the same folds. Realistic expectation from the live-fund
record: MTUM ≈ market Sharpe with higher vol; SPLV/USMV *underperformed* SPY over the last 5–10
years while delivering lower drawdowns. The most likely honest result is "passes the gate, does
**not** beat hold-all on Sharpe" — i.e. the tilt is ~beta with a better drawdown profile, which
is a refutation of *edge*, not necessarily of *usefulness*.

**Method.**

*Harness changes made first (prerequisites, not tweaks — see backlog prerequisite #4 "slow-signal
fold handling"):*

1. **Two prices-only `AlphaSeries`** in `application/alphas.py`, causal by construction (tested via
   the prefix invariant, like the GTJA alphas):
   - `momentum_12_1` — `close[i-21] / close[i-252] - 1`; defined for `i ≥ 252` (12-month return
     skipping the most recent month, the standard construction that avoids short-term-reversal
     contamination).
   - `low_volatility` — `-stdev(daily returns over trailing 126 bars)`; defined for `i ≥ 126`
     (negated so *lower* realized vol ranks *higher*).
2. **A composite cross-sectional evaluator** `cross_sectional_composite_walk_forward` in
   `application/cross_sectional.py` (the existing `cross_sectional_walk_forward` is left untouched;
   cycle 007 depends on it). Two changes it makes over the cycle-007 evaluator, each forced by the
   nature of a slow multi-factor tilt:
   - **Cross-sectional rank-blend of ≥1 factors.** Each day, each factor is ranked cross-sectionally
     across the names that have a value for *every* factor (fractional rank in [0,1], higher raw
     value → higher rank); the composite score is the weighted mean of those ranks. Ranking makes
     the incomparable raw scales (a momentum return vs a negative vol) combinable — the standard
     multi-factor construction. A name is scored only if all factors are defined that day.
   - **Monthly rebalance** (`rebalance_every=21`). The book is re-selected only every 21 bars;
     between rebalances it is held fixed and pays **no** turnover cost. Daily rebalancing (what the
     cycle-007 evaluator does) would grossly overstate the turnover cost of a monthly factor tilt
     and misstate the strategy.
   - **Slow-signal fold handling.** Factor scores are computed **causally over the full aligned
     history once**, then folds are evaluated over the score series — so a later fold's early days
     are warmed up by prior-fold *prices* (never prior-fold *returns* or any future data). This is
     required because 12-1 momentum needs 252 bars of lookback, which a within-fold (~250-bar)
     scoring window cannot supply. It introduces **no lookahead**: the score at day *t* uses only
     prices ≤ *t*, and there are no tuned parameters to leak across folds (lookbacks are fixed by
     the hypothesis). A fold with zero valid book-days (pure warmup, e.g. fold 0) is skipped and
     does not count toward `folds`.

*The run* — a new script `scripts/multifactor.py`, a clone of cycle-007's `scripts/alphas_gtja.py`
(same 57-name `BASKET`, disjoint 30-name `ALT_BASKET`, SPY + hold-all controls, cost-sensitivity
loop, confirmation logic), on `1Day` bars, `BARS=1000` (~4y), `folds=4`, `WARMUP=252`,
`rebalance_every=21`, `top_frac=0.2` (top quintile). Pre-registered:

- **Primary decision strategy (the hypothesis):** the **momentum × low-vol composite**, equal
  weights, at the **10 bps/side decision cost**.
- **Diagnostics (reported, not the hypothesis):** the two single-factor sleeves — momentum-only and
  low-vol-only — same cadence/universe/cost, to see whether the blend beats its parts and whether a
  lone low-vol tilt is independently interesting (backlog #2 shortlist).
- **Controls (binding):** SPY buy-and-hold; hold-all equal-weight (top_frac=1.0, monthly, 10 bps).
- **Cost sensitivity:** {5, 10, 20} bps/side on the composite (5/20 are sensitivity only; 10 bps is
  the decision).
- **Pre-registered pass criterion.** The composite is a candidate pass **iff** at 10 bps it (a)
  clears the gate, **and** (b) its OOS Sharpe exceeds *both* SPY and hold-all on the identical
  folds. A candidate is only an **edge hypothesis** if it then holds positive OOS Sharpe on the
  disjoint `ALT_BASKET`. Anything short of (a)∧(b) on the primary universe is a **refutation** of
  the multi-factor-tilt hypothesis for our universe; a gate pass that fails (b) is logged as
  **"~beta, refuted as edge."** No config-shopping: the decision strategy, weights, factor
  lookbacks, cadence, and cost are all fixed here, before the run.

**Multiple-testing note.** The decision rests on **one** pre-registered config (composite @ 10 bps).
The two sleeves and the ±cost points are diagnostics, not additional shots at a pass — a sleeve
passing does not rescue the composite hypothesis, and would itself need the same controls +
confirmation before it counted.

**Result.** Ran `scripts/multifactor.py` over 57 names × 1000 `1Day` bars (2021-01-19 → 2025-01-08;
after the 252-bar momentum warmup, 3 OOS folds ≈ 2022 / 2023 / 2024, so the 2022 bear is stressed).
Both controls run through the *same* evaluator, warmup and fold structure as the candidates
(identical folds).

*Harness-bug caught and fixed mid-cycle (before reading any verdict):* the first run computed the
SPY control via the single-name `walk_forward`, which requires each fold `> warmup+2 = 254` bars;
with 250-bar folds it silently produced **0 folds / Sharpe 0.00**, making "beats SPY" trivially
true. Fixed by routing SPY through the composite evaluator as a one-name hold-all (identical
warmup/folds). Numbers below are post-fix.

| Strategy (top quintile, monthly) | cost | OOS ret | Sharpe | maxDD | +folds | entries | gate |
|---|---|---|---|---|---|---|---|
| **control: SPY buy-and-hold** | — | +33.8% | **0.34** | 22.8% | 2/3 | — | block |
| **control: hold-all 57** | 10bp | +27.9% | **0.40** | 22.6% | 2/3 | 171 | block |
| **composite (mom × low-vol)** | 5bp | +43.0% | 0.66 | 12.2% | 3/3 | 110 | PASS |
| **composite (mom × low-vol)** | **10bp** | +41.8% | **0.64** | **12.3%** | **3/3** | 110 | **PASS** |
| **composite (mom × low-vol)** | 20bp | +39.4% | 0.61 | 12.4% | 3/3 | 110 | PASS |
| _diag: momentum only_ | 10bp | +50.0% | 0.51 | 17.5% | 3/3 | 116 | PASS |
| _diag: low-vol only_ | 10bp | +27.5% | 0.43 | 14.2% | 3/4 | 94 | block |
| **confirm: composite on disjoint 30-name ALT** | 10bp | +6.6% | **0.12** | 18.7% | 2/3 | 67 | **block** |

On the primary universe the composite is the **first strategy across all 9 cycles to clear the gate
AND beat both controls** (0.64 vs hold-all 0.40 vs SPY 0.34) — and it does so with **roughly half
the drawdown** (12.3% vs ~22.7%). The blend behaves exactly as the low-correlation thesis predicts:
vs momentum-alone (0.51 / DD 17.5%) the low-vol sleeve cuts drawdown by ~5pts for a *higher* Sharpe.
**But the disjoint confirmation universe kills it as an edge:** Sharpe collapses from 0.64 to
**0.12** and fails the gate.

**Conclusion.** **Refuted as a generalizable edge; the primary-universe pass does not replicate.**
The parameters were fixed a priori (252/21 momentum, 126-day vol, equal weights, top quintile,
monthly), so BASKET and ALT are two *independent* large-cap draws of the identical strategy — and it
scores 0.64 on one and 0.12 on the other. That dispersion is the tell: pooled across universes the
composite is ≈ **beta** (mean ≈ 0.38, right on top of SPY/hold-all), and the 0.64 is substantially
sample-specific. The mechanism is legible: the BASKET carries the 2023–24 mega-cap-momentum winners
(AAPL/MSFT/NVDA/META), the ALT basket is defensive/value-tilted (VZ/T/MO/PM/DUK/NEE), so a momentum
tilt earns in one and not the other — the "edge" is concentrated exposure to a **regime**, not a
robust cross-sectional premium. This is exactly the honest prior: a long-only tilt clears an
*absolute* gate on beta plus a favourable window, and the controls-on-identical-folds discipline is
what exposes it. **One durable, replicated finding:** the mom × low-vol blend **halves drawdown vs
beta on both universes** (12–19% vs 22–23%) — the low-vol signature is real, but it is *risk
reduction, not return*, and does not by itself clear a Sharpe gate (low-vol-only: 0.43, block).

**Note on the pre-registered confirmation bar.** My pre-registration set confirmation at merely
"positive OOS Sharpe on ALT" — which 0.12 technically clears. That bar is too weak: a near-zero
positive Sharpe "confirming" is precisely the rationalization the loop exists to prevent. I am *not*
moving the goalpost for this cycle's verdict (I report 0.12 for what it is — a failure to
generalize), and I am tightening the bar going forward (see Improve).

**Improve (done this cycle).**
1. **Slow-signal fold handling shipped** (backlog prerequisite #4): factors now score causally over
   full history, then folds evaluate the score series, so a 252-bar-lookback factor is warmable —
   the cycle-007 within-fold evaluator could not have run this at all. Pure-warmup folds are skipped,
   not counted as losing folds.
2. **Monthly rebalance + cross-sectional rank-blend** added (`cross_sectional_composite_walk_forward`),
   so a multi-factor tilt's turnover is stated honestly (daily rebalance would have inflated cost).
3. **Control-on-identical-folds is now load-bearing, and caught a real bug** — the SPY control must
   go through the *same* evaluator/warmup/folds as the candidate, or it silently degenerates (0
   folds → Sharpe 0.00 → false "beats SPY"). Standing lesson: **never compute a control with a
   different fold/warmup path than the strategy it gates.**
4. **Confirmation bar tightened for future cycles:** "positive Sharpe on the disjoint universe" is
   insufficient; a candidate only counts as an edge if it **beats its controls (or clears the gate)
   on the disjoint universe too**, not merely posts a positive sign. Fold this into the next
   cross-sectional cycle's decision rule.

**Next hypothesis (cycle 010).** The replicated signal here is *drawdown reduction*, not return —
and the return "edge" was regime/universe-specific momentum. Two honest follow-ups, in order:
(a) **Is the low-vol drawdown benefit itself a tradeable edge on the DD-shaped gate?** Re-run
low-vol-only across *both* universes and a longer window — it may pass the gate in a bear-heavy
window it wasn't selected on precisely because its virtue is DD, not Sharpe (backlog #2 shortlist).
(b) **Does the composite's non-generalization reverse the universe dependence** — i.e. run the
identical composite where ALT is the selection universe and BASKET the confirmation, to confirm the
0.64/0.12 split is regime-driven and symmetric, not a BASKET artifact. If (b) shows the split flips
with the universe, that closes the book on prices-only large-cap factor tilts as an edge (they are
beta + regime) and points research at the fundamentals-gated factors (value/quality, EDGAR ingest)
or the DeepSeek news sleeve (backlog #5) as the next genuinely-new signal.

---

*On completion: add the row to the log table in [`../experiments.md`](../experiments.md), update
Status and the one-liner here, and link the next experiment when it exists.*
