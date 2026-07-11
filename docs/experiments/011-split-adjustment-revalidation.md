# Experiment 011 — With split/dividend-**adjusted** prices, does the 009 BASKET composite edge survive, and does the 010 cross-universe verdict hold?

| | |
|---|---|
| **Date** | 2026-07-11 |
| **Status** | done — fix shipped; 010's verdict **holds** on clean data (prong 1 falsified, prong 2 confirmed) |
| **One-liner** | Split-adjustment fixed (gateway defaults `adjustment=all` + orchestrator explicit + smoke guard). On clean data the BASKET composite *grew* to 0.83 (not shrank — contamination was suppressing it, prong 1 falsified), but it **still fails to generalize** (ALT 0.27, loses to ALT hold-all 0.64) — prices-only large-cap tilts stay closed as a robust edge (prong 2 confirmed). New robust baseline: equal-weight **hold-all now passes the gate on both universes** (0.59 / 0.64) — diversified beta is the most generalizable thing in 11 cycles. |
| **Prev / Next** | [010](010-composite-universe-symmetry.md) / [backlog](backlog.md) |

**Context.** [Experiment 010](010-composite-universe-symmetry.md) discovered that every equity
backtest since cycle 004 ran on **split-unadjusted (raw) prices**: `GatewayClient.get_bars` never
sent Alpaca's `adjustment` parameter, so in-window splits (AVGO 10:1 Jul-2024, **NVDA 10:1 Jun-2024
— in the BASKET**, TSLA 3:1 Aug-2022) injected fake −66% to −90% one-day "returns" that corrupt
momentum (a split name looks crashed) and low-vol (fake vol spike). All equity factor *magnitudes*
in 004–010 are therefore provisional. This cycle fixes the data and re-validates.

**Hypothesis.** Re-running 009 and 010 with `adjustment=all` (split + dividend adjusted) prices:
1. **The 009 BASKET composite edge shrinks** — part of its Sharpe 0.64 was NVDA's post-split
   momentum artifact (a split makes a name look like it crashed, so momentum *shorts the winner*;
   removing that should reduce, not raise, momentum's measured edge). It **may or may not** still
   clear the gate + both controls; either way is logged.
2. **The 010 cross-universe verdict holds** — on the disjoint ALT universe the composite still fails
   to beat that universe's own hold-all, because the contamination is shared by both the tilt and
   the control and the off-universe weakness is structural (defensive names, no mega-cap momentum),
   not a data artifact.

The single variable changed from 009/010 is the **price adjustment** (raw → adjusted). Falsifiable
both ways: if the BASKET edge *grows* on clean data, prong 1 is wrong and prices-only tilts reopen;
if the composite *beats* hold-all on ALT with clean data, prong 2 (and 010's "closed" verdict) is
wrong.

**Method.**

*Harness fix (prerequisite, not a tweak):*
1. Thread Alpaca's `adjustment` param (`"raw" | "split" | "dividend" | "all"`, **default `all`**)
   from the gateway bars HTTP route → request schema → `AlpacaClient` port → Alpaca adapter's SDK
   call (which currently omits it, defaulting to raw). Keep the SDK-import quarantine and hexagonal
   port rule intact (lint-enforced). Regenerate `apps/gateway/openapi.json`.
2. Add `adjustment` to `GatewayClient.get_bars` (orchestrator), default split+dividend adjusted, and
   send it on the bars fetch used by the research scripts.
3. **Split-contamination smoke guard:** a check that no in-universe name shows an unexplained
   > ~40% single-day move over the fetched window, so raw-price contamination cannot silently return
   (it is what a split leaves behind). Wire it into the runners / a smoke script.

*Re-validation (the experiment):* re-run `scripts/multifactor.py` (009) and
`scripts/multifactor_robustness.py` (010) unchanged except for adjusted prices — same universe,
window (most-recent 1000 `1Day` bars), `folds=4`, `WARMUP=252`, `rebalance_every=21`,
`top_frac=0.2`, decision cost 10 bps, SPY + hold-all controls on identical folds. Report the
adjusted-vs-raw delta for every cell and re-evaluate both pre-registered prongs against the standing
bar (clear the gate **and** beat both controls on identical folds).

**Result.** The fix was smaller than feared: `adjustment` was *already* threaded through the whole
gateway (schema → route → service → port → adapter → openapi) — it was just declared optional with
no default, so an omitted value became `undefined`, was dropped from the querystring, and Alpaca
fell back to `raw`. Fix = default it to `all` in the application service (`query.adjustment ?? "all"`,
matching the existing `limit ?? 100` idiom one line above) + make the orchestrator client send it
explicitly + a smoke guard. Verification that adjustment took effect (worst single-day move, raw →
adjusted): **AVGO −89.9% → 24.2%**, **NVDA (in BASKET) split-day artifact → 24.3%**, **TSLA →
21.9%** — all now real earnings moves under the 40% guard.

Re-run of 009 and 010 on adjusted prices (same universe/window/params), raw → **adjusted**:

| Universe | Strategy | Sharpe (raw → adj) | maxDD (adj) | +folds (adj) | gate (adj) |
|---|---|---|---|---|---|
| **BASKET** | control: SPY buy-and-hold | 0.34 → **0.39** | 22.1% | 2/3 | block |
| | control: hold-all @10bp | 0.40 → **0.59** | 19.2% | 2/3 | **PASS** |
| | composite (mom × low-vol) | 0.64 → **0.83** | 11.6% | 3/3 | PASS — beats both |
| | momentum only | 0.51 → **0.70** | 18.2% | 3/3 | PASS — beats both |
| | low-vol only | 0.43 → **0.61** | 13.0% | 4/4 | **PASS** — beats both |
| **ALT** | control: hold-all @10bp | 0.39 → **0.64** | 13.9% | 3/3 | **PASS** |
| | composite (mom × low-vol) | 0.12 → **0.27** | 19.4% | 3/3 | block — loses to hold-all |
| | momentum only | 0.07 → **0.42** | 21.7% | 3/3 | block — loses to hold-all |
| | low-vol only | 0.07 → **0.24** | 19.9% | 2/4 | block — loses to hold-all |

**Conclusion.** The data fix was material — every number rose once splits stopped reading as −50% to
−90% crashes — but **010's verdict is fully robust to it.**
- **Prong 1 falsified (honestly logged).** I predicted the BASKET composite edge would *shrink*
  (some of 0.64 being NVDA's post-split momentum artifact). The opposite happened: it *grew* to
  **0.83**. The contamination was *suppressing* measured performance — an unadjusted split makes a
  huge *winner* (NVDA, +) look like it crashed −90%, so momentum wrongly *dropped* it right after
  its June-2024 split. Removing the artifact let momentum correctly hold the mega-cap winners. The
  contamination hurt the strategies (and the controls) rather than flattering them.
- **Prong 2 confirmed.** The composite still beats both controls on BASKET (0.83 vs hold-all 0.59)
  but **not on ALT** (0.27 vs hold-all 0.64). On the defensive ALT universe *every* tilt —
  composite, momentum, low-vol — still **loses to that universe's own hold-all.** Prices-only
  long-only large-cap factor tilts remain **closed as a robust edge**: the tilt earns only where the
  mega-cap momentum winners live and subtracts value elsewhere. 010's "closed" call stands, now on
  trustworthy magnitudes.
- **The one thing that generalizes is beta.** Equal-weight **hold-all now passes the gate on both
  universes** (BASKET 0.59, ALT 0.64, DD 14–19%), and on ALT it beats every factor tilt. Owning the
  whole large-cap basket, equal-weight, is the most robust, generalizable result in 11 cycles — but
  it is diversified *beta*, not alpha. Under the standing rule (an unproven edge never trades) the
  composite still does not qualify; but hold-all-as-beta-baseline is a legitimate, honest thing to
  *run* (with vol-targeting) while the search for real alpha continues — see Next.

**Caveat carried forward.** All equity experiments *before* 011 (004–010) ran on contaminated
prices, so their equity magnitudes were **understated** (splits dragged returns down). Directional
refutations mostly stand, but any equity result within ~0.1 Sharpe of a threshold pre-011 is worth
re-checking on adjusted data before being trusted.

**Improve (done this cycle).**
1. **Split/dividend adjustment is now the default** (`adjustment=all`) end-to-end — gateway service
   default + explicit orchestrator client param. Raw equity bars can no longer silently reach a
   backtest.
2. **Split-contamination smoke guard** (`application/data_quality.py`, unit-tested) wired into both
   research runners: any name with an unexplained > 40% one-day move halts the run with a loud
   error. Contamination cannot silently return.
3. **Standing lesson:** verify a data-layer default end-to-end against a *known* event (AVGO's
   split) — not just that the code compiles. A schema can name a parameter and still never send it.
4. Minor harness debt logged (not blocking): the robustness runner's single-name "SPY control"
   falls back to an arbitrary symbol when a universe lacks SPY (ALT → AVGO); the binding control is
   hold-all, but the fallback line is misleading and should fetch SPY/QQQ separately.

**Next hypothesis (cycle 012).** Prices-only large-cap equity alpha is exhausted *and* now cleanly
disproven on trustworthy data; the only robust equity result is diversified beta. Two honest
directions, and they are different in kind:
(a) **Genuinely-new signal** — the fundamentals-gated quality/value sleeve (SEC EDGAR, backlog 4c)
    or the DeepSeek news-sentiment sleeve (backlog #5). Neither is prices-only, so neither inherits
    the beta/regime dead-end; both are the first real test of *non-price* alpha. This is the path to
    an actual edge.
(b) **Ship the honest beta baseline for the multi-day run the user wants** — an equal-weight
    large-cap hold-all with the existing vol-target layer clears the gate on both universes; it is
    beta, not alpha, and must be labelled as such (never presented as edge), but it is a defensible
    thing to run live while (a) is built. Recommend (a) for research, with (b) available as the
    baseline-to-beat.

---

*On completion: add the row to the log table in [`../experiments.md`](../experiments.md), update
Status and the one-liner here, and link the next experiment when it exists.*
