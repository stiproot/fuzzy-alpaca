# Experiment 012 — Does a non-price fundamentals tilt (quality × value, from SEC EDGAR) clear the gate, beat both controls, *and generalize across universes* where every prices-only tilt failed?

| | |
|---|---|
| **Date** | 2026-07-11 |
| **Status** | refuted — non-price fundamentals are also ~beta and don't generalize; hold-all still wins |
| **One-liner** | The quality×value composite blocks on BASKET (0.27, below SPY) and passes on ALT (0.52) but loses to ALT hold-all (0.74) — no edge, no generalization. Notable **inversion**: fundamentals do *relatively better* on the defensive universe and worse on growth — the exact mirror of prices-only momentum — proving tilt performance is pure universe-style exposure, not alpha. Equal-weight **hold-all beats every tilt (price and fundamental) on both universes**; diversified beta remains the only robust result. |
| **Prev / Next** | [011](011-split-adjustment-revalidation.md) / [backlog](backlog.md) |

**Context.** Cycles 009–011 closed prices-only long-only large-cap factor tilts as a robust edge:
momentum/low-vol/composite clear the gate on the BASKET but fail to beat hold-all on the disjoint
ALT universe — the "edge" is concentrated mega-cap-momentum exposure, universe/regime-specific. The
only robust equity result is diversified beta (equal-weight hold-all passes on both universes). This
cycle tests the first **non-price** signal, whose whole appeal is that it should *not* inherit that
beta/regime dead-end.

**Hypothesis.** A monthly-rebalanced, long-only tilt that ranks the universe by an equal-weighted
rank-blend of two **fundamentals** factors — **quality** (gross profitability = (Revenue − COGS) /
Assets) and **value** (earnings yield = annual net income / market cap) — sourced point-in-time from
SEC EDGAR, holds the top quintile, and (a) clears the gate, (b) beats both the SPY and hold-all
controls on identical folds, **and (c) generalizes: it also beats hold-all on the *other* universe**
(the test every prices-only tilt failed at in 010/011). The one variable changed from 011 is the
**signal source: fundamentals, not prices.**

**Honest prior (pre-registered).** Modal outcome is still *fail or ~beta.* The
[equity-factors research](research/2026-07-08-equity-factors.md): long-only value/quality tilts net
~0.2–0.4 after decay; value suffered a −55% drawdown 2007–2020 and decade-long stretches below
market (fails the positive-folds criterion in many windows); quality/low-vol is defensive with
pedestrian return. Over our short bull-heavy window (2021→2025, data floor 2020-07) a value tilt is
likely to *lag* the mega-cap-growth market, so a BASKET gate-pass is *not* the expected result. The
genuinely interesting, hypothesis-confirming outcome is **(c) generalization** — even a sub-hold-all
Sharpe that is *consistent across both universes* would be the first sign of a non-price signal that
behaves differently from beta. Value + quality are chosen because their low mutual correlation is the
most robust pairing in the literature.

**Method.**

*Harness build (prerequisites, not tweaks):*
1. **EDGAR companyfacts ingest** (`infrastructure/edgar.py`): ticker→CIK via SEC's
   `company_tickers.json`; fetch `data.sec.gov/api/xbrl/companyfacts/CIK…json` per name with a
   proper `User-Agent` and polite rate limiting; Result-typed; disk-cached under the scratchpad so a
   re-run doesn't refetch. (EDGAR reachability + tag availability were probed before building:
   Revenues / CostOfGoodsAndServicesSold / Assets / NetIncomeLoss / shares all present, each fact
   carries a `filed` date.)
2. **PIT fundamentals scorer** (`application/fundamentals.py`, pure): from raw facts, build a
   per-symbol **daily** factor series aligned to the bar timeline, where each day uses only
   fundamentals whose **`filed` (acceptance) date ≤ that day** — the lookahead trap is using a value
   before it was public, and using restated figures. **Deliberate simplification (logged):** use the
   most-recent **annual (10-K)** figures, forward-filled from their filing date, rather than
   TTM-summing quarters — quality/value are slow, annual is standard, and it avoids TTM-assembly
   bugs on a first pass. Market cap = shares-outstanding (latest PIT) × close (from bars). Quality
   needs no price; value needs price. Causal by construction; unit-tested via the prefix invariant.
3. **Evaluator extension**: let `cross_sectional_composite_walk_forward` blend **precomputed
   per-symbol score series** (the fundamentals) as well as prices-only `AlphaSeries`, reusing the
   same cross-sectional rank-blend, monthly rebalance, slow-signal fold handling, and controls. The
   prices-only path stays intact (009–011 must still reproduce).

*The run* — a runner over **both** universes (BASKET 57, ALT 30), same window/params as 009–011
(`1Day`, 1000 bars, folds=4, WARMUP=252, rebalance 21, top quintile, decision 10 bps), split-adjusted
prices (011) with the split-contamination guard, SPY + hold-all controls on identical folds. Report
three strategies — **quality-only**, **value-only**, **quality × value composite** — per universe.

**Pre-registered pass criterion.** The composite is an edge only if it clears the gate **and** beats
both controls **and** does so (or at least beats hold-all) on **both** universes — the generalization
bar 010/011 established. A BASKET-only pass is logged as "~beta / non-generalizing," exactly as the
prices-only tilts were. No config-shopping: factors, cadence, cost, universes fixed here before the
run.

**Result.** Ran `scripts/edgar_quality_value.py` — non-price PIT fundamentals from EDGAR, split-
adjusted bars for returns, raw prices for the value factor's market cap, both universes, controls on
identical folds (4 folds; fundamentals are available from day 0, so unlike the momentum tilts there
is no warmup-dropped fold). SPY/QQQ (ETFs, no 10-Ks) correctly drop out of the fundamental rank
(55/57 BASKET names have facts; 29/30 ALT).

| Universe | Strategy | OOS ret | Sharpe | maxDD | +folds | verdict |
|---|---|---|---|---|---|---|
| **BASKET (57)** | control: SPY buy-and-hold | +66.5% | 0.45 | 23.5% | 3/4 | — |
| | control: hold-all @10bp | +79.0% | **0.69** | 22.1% | 3/4 | PASS |
| | quality only | +55.7% | 0.41 | 29.8% | 3/4 | block |
| | value only | +34.6% | 0.28 | 28.8% | 3/4 | block |
| | quality × value | +31.2% | **0.27** | 22.4% | 3/4 | block — below SPY |
| **ALT (30)** | control: hold-all @10bp | +85.3% | **0.74** | 13.9% | 4/4 | PASS |
| | quality only | +62.5% | 0.45 | 23.9% | 3/4 | block |
| | value only | +123.7% | **0.70** | 14.5% | 4/4 | PASS — loses to hold-all |
| | quality × value | +85.1% | **0.52** | 16.0% | 3/4 | PASS — loses to hold-all |

(The ALT "SPY" line fell back to AVGO — no SPY in ALT — and is not a meaningful control; hold-all
0.74 is the binding one.)

**Conclusion.** **Refuted: non-price fundamentals are no more an edge than prices were.** The
quality × value composite fails the pre-registered bar on **both** universes — it blocks on BASKET
(0.27, *below even SPY*) and, while it passes the gate on ALT (0.52), it **loses to ALT's own
hold-all** (0.74). No sleeve beats hold-all on either universe. Three things worth recording:

1. **A clean, interpretable inversion.** Prices-only momentum was *strong on BASKET, weak on ALT*
   (011); fundamentals value/quality is the mirror — *weak on BASKET (growth-led), stronger on ALT
   (defensive/value-tilted)*. Each tilt simply expresses the style that happened to pay in that
   universe. This is now direct evidence that **tilt performance is a function of the universe's
   style composition, not of any tilt carrying alpha** — exactly what the beta/regime diagnosis
   predicted, now confirmed from the opposite (non-price) direction.
2. **hold-all is the robust winner, again.** Equal-weight diversified beta beats *every* tilt —
   price and fundamental — on ALT, and every fundamental tilt on BASKET. Across cycles 011–012 it is
   the only construction that clears the gate on both universes. It is beta, not alpha, but it is
   real and it generalizes.
3. **Value is not worthless, just not an edge.** value-only on ALT (0.70, DD 14.5%, 4/4 folds) is a
   genuinely decent standalone number — it simply doesn't beat owning the whole basket. On the
   growth BASKET the same factor is punished (0.28). Style, not skill.

**Honest caveats (do not over-read the magnitudes).** Deliberate simplifications: **annual (10-K)
fundamentals** (no TTM), a **short bull-heavy window** (2021→2025, the worst backdrop for value),
and equal factor weights. A TTM refinement or a longer/value-friendly window could raise the
fundamental numbers — but the *binding* result (loses to hold-all, no cross-universe edge) is a
generalization failure that better magnitudes would not repair. The PIT construction is clean (keyed
by filing date; lookahead-tested), so this is a fair test of the signal as specified.

**Improve (done this cycle).**
1. **Non-price signal path is now built and reusable** — EDGAR PIT ingest (`infrastructure/edgar.py`,
   disk-cached), the pure fundamentals scorer (`application/fundamentals.py`, lookahead-tested), and
   a composite evaluator that blends **precomputed** per-symbol series alongside prices-only alphas.
   Any future fundamentals factor (or a TTM refinement) plugs straight in.
2. **Split-consistent market cap** — the value factor uses *raw* prices for market cap (shares are
   as-reported/pre-split) while returns use adjusted bars; mixing the two silently 10×'d market caps
   around splits (caught in the AAPL smoke test before the run).
3. **Fetch reliability** — a rapid burst of gateway→Alpaca bar fetches trips Alpaca's rate limit and
   *silently* drops most of the universe (first run returned 9/57 BASKET names). Added throttle +
   retry-with-backoff and a loud per-name drop log. Standing lesson: a research fetch that can
   partially fail must fail *loudly* and report universe size — a 7-name "57-name" run is worthless.

**Next hypothesis (cycle 013).** Two independent long-only signal families — prices (009–011) and
fundamentals (012) — both reduce to universe-style beta with no cross-universe edge, and diversified
hold-all beats them both. That strongly suggests **long-only cross-sectional selection on liquid US
large caps is a closed book for us**; the edge, if any, is not in *which large caps to weight*. The
honest next directions, in order: (a) the **DeepSeek news-sentiment sleeve** (backlog #5) — a
genuinely different, higher-frequency, event-driven signal that uses the LLM asymmetrically, and the
one remaining non-exhausted equity idea; or (b) **pivot to crypto non-price signals** (MVRV #6,
funding-rate #7) — a different market entirely. If neither produces an edge, the honest deliverable
for the user's multi-day-run goal is the **equal-weight hold-all beta baseline with vol-targeting**,
shipped and labelled as beta — the one thing 11+ cycles have shown to robustly clear the gate.

---

*On completion: add the row to the log table in [`../experiments.md`](../experiments.md), update
Status and the one-liner here, and link the next experiment when it exists.*
