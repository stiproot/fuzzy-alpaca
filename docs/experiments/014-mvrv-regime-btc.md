# Experiment 014 — Does an MVRV regime derisk overlay on long-only BTC beat *vol-targeted* buy-and-hold on Sharpe while holding drawdown ≤ 25%?

| | |
|---|---|
| **Date** | 2026-07-11 |
| **Status** | refuted — the overlay costs Sharpe and doesn't cut drawdown; BTC can't clear the DD gate |
| **One-liner** | Across the full history and both liquid-era windows, the MVRV derisk overlay slightly *reduces* Sharpe (1.33→1.05 full, 0.96→0.93 in 2015+, 0.62→0.59 in 2018+) and leaves max drawdown **identical** to vol-targeted buy-and-hold (~72%) — because BTC's worst drawdowns unfold *after* MVRV has cooled below the threshold, so the overlay never touches them, while derisking at MVRV=3 amputates the top of the run. Nothing clears the DD ≤ 25% gate (BTC DD is 71–93%, structural — reconfirming Exp 003). |
| **Prev / Next** | [013](013-deepseek-news-sentiment.md) / [backlog](backlog.md) |

**Context.** Equity alpha is exhausted across three signal families (prices 009–011, fundamentals
012, LLM-news 013). This cycle pivots to crypto and to the only non-price crypto signal with
peer-reviewed multi-cycle evidence: on-chain **MVRV** (market-value ÷ realized-value). Experiment
003 showed vol-targeting alone trades Sharpe for drawdown roughly one-for-one on crypto; the
question is whether a slow valuation regime filter adds the drawdown control vol-targeting couldn't.

**Hypothesis.** Scaling BTC exposure *down* when MVRV is historically extreme (overvalued) — on top
of a vol-targeted base — beats **vol-targeted buy-and-hold** on OOS Sharpe **and** holds max
drawdown ≤ 25%, across multiple BTC cycles. The one variable vs the benchmark is the MVRV derisk
overlay.

**Honest prior (pre-registered).** Low confidence by construction. There are only ~3–4 independent
BTC cycles in all of history, so a multi-fold "pass" is a *hypothesis, not an edge* — the effective
N is tiny and one lucky cycle can carry it. MVRV marks tops/bottoms *in hindsight*; the tradeable
question is whether *fixed, non-tuned* thresholds derisk early enough to help and not so early they
amputate the bull run (the exact failure mode that killed the VIX overlay in 006). Modal outcome:
either a genuine DD improvement at some Sharpe cost (does not clear "beats benchmark on Sharpe"), or
a wash. A real Sharpe+DD win on non-tuned thresholds would be the first crypto result worth a
low-confidence flag.

**Method.**

*Data.* Coin Metrics community API (free, no key), BTC daily **PriceUSD** and **CapMVRVCur**
(the MVRV ratio), 2010-07 → present (~5,800 points, ~4 cycles; current to 2026-07 — deeper and
fresher than Alpaca's 2020-floor crypto bars, which cannot cover multiple cycles). Live execution
would be on Alpaca; this is a research-history source, and a pass must be re-checked on the tradeable
window before it could ever trade. Ingest: `infrastructure/coinmetrics.py`, disk-cached.

*Harness build (prerequisite).* The existing long-flat backtest engine sizes once at entry and
counts round-trips, so it cannot express continuous vol-targeting or count exposure changes as
trades (harness prereq #4). Build a small pure **continuous-exposure** evaluator
`application/regime_overlay.py`:
- `vol_target_exposure(closes, target_ann_vol, window, ppy, min, max)` → daily exposure ∈ [min,max]
  = clip(target / trailing_realized_vol), causal;
- `mvrv_regime_factor(mvrv, high, extreme)` → 1.0 if mvrv < high, 0.5 if high ≤ mvrv < extreme, 0.0
  if mvrv ≥ extreme (**two fixed thresholds**, pre-registered, literature-anchored — *not* tuned on
  our data);
- `regime_overlay_walk_forward(name, closes, exposure, config, folds, cost_per_side)` → daily
  portfolio return = exposure[i-1] × (close[i]/close[i-1] − 1) − cost×|Δexposure|, compounded per
  fold, stitched into the same gate-readable `WalkForwardResult` the gate reads. **Trades = count of
  exposure changes** (prereq #4), so a slow overlay can satisfy ≥5 trades.

*Pre-registered parameters (fixed before running; no shopping).* Two MVRV thresholds **high = 3.0,
extreme = 3.7** (classic overvaluation bands; BTC cycle tops printed MVRV ≈ 3.9–4.7, bottoms < 1 —
these are round, non-tuned). MVRV **lagged 1 day** (avoid same-day on-chain lookahead). Vol-target:
target 50% ann vol, 30-day window, exposure ∈ [0.05, 1.0]. `folds = 4` (~4 years / ~1 cycle each),
crypto `periods_per_year = 365`, decision cost **20 bps/side** (sweep 10/20/30). No NUPL/CVDD/SOPR
variants — one metric, two thresholds, as pre-registered.

*The run.* `scripts/mvrv_regime.py` computes three exposure series over the same BTC closes and runs
each through the evaluator + gate:
- **raw hold** (exposure ≡ 1) — context;
- **vol-target** (the binding benchmark);
- **vol-target × MVRV overlay** (the strategy).

**Pre-registered pass criterion.** The overlay is a candidate only if it (a) clears the gate
(OOS Sharpe ≥ 0.5, positive return, DD ≤ 25%, ≥ 5 exposure-changes, ≥ 50% positive folds) **and**
(b) beats the vol-target benchmark on **both** OOS Sharpe **and** max drawdown on identical folds. A
DD-only improvement at a Sharpe cost is logged as "risk reduction, not edge" (the 009/010 low-vol
lesson). Any pass is explicitly **low-confidence** (≤4 cycles).

**Result.** Ran `scripts/mvrv_regime.py` over Coin Metrics BTC (5,837 daily points, 2010-07 →
2026-07). Exposure = vol-target × MVRV factor, MVRV lagged 1 day, thresholds high=3.0/extreme=3.7,
decision 20 bps, 4 folds. The pre-registered window is full history; two liquid-era windows are
diagnostics (the 2010–2014 nascent era spikes MVRV to 146 with untradeable returns).

| Window | Strategy | OOS Sharpe | maxDD | +folds | gate |
|---|---|---|---|---|---|
| **Full 2010+** (pre-registered) | raw buy-and-hold | 1.40 | 92.7% | 4/4 | block |
| | vol-target (benchmark) | **1.33** | 72.1% | 4/4 | block |
| | vol-target × MVRV | **1.05** | 72.1% | 4/4 | block |
| **2015+** (diagnostic) | vol-target (benchmark) | 0.96 | 72.6% | 4/4 | block |
| | vol-target × MVRV | 0.93 | 72.6% | 4/4 | block |
| **2018+** (diagnostic) | vol-target (benchmark) | 0.62 | 71.2% | 3/4 | block |
| | vol-target × MVRV | 0.59 | 71.2% | 3/4 | block |

Cost-insensitive (overlay Sharpe 1.06 / 1.05 / 1.04 at 10 / 20 / 30 bps — it is a slow signal).

**Conclusion.** **Refuted, robustly and across every window.** The MVRV overlay fails the
pre-registered bar on both counts: it does **not** beat the vol-target benchmark on Sharpe (it
*loses*, in all three windows), and it does **not** cut drawdown (max DD is identical to the
benchmark to the rounding, ~72%, everywhere). The mechanism is clean and is the through-line of every
timing-overlay we've killed:
- **MVRV can't reduce the drawdown because the drawdown post-dates the signal.** MVRV is extreme *at
  the top*; by the time price actually collapses (the −70%+ leg that sets max DD), MVRV has already
  fallen below 3.0 and the overlay is back to full exposure — buying the falling knife. Same lag
  pathology as the day-lagged vol timing in [008](008-vol-risk-premium.md).
- **Derisking at MVRV=3 amputates the top of the bull run** (price often keeps rising for months
  past MVRV 3 before the true top), costing Sharpe — same amputation that killed the VIX overlay in
  [006](006-vix-regime-overlay.md).
- **BTC cannot clear a DD ≤ 25% gate, full stop.** Every construction — raw (83–93%), vol-targeted
  (71–72%), MVRV-overlaid (71–72%) — blows through the 25% cap. Vol-targeting shaves ~10–20 pts off
  the raw drawdown at a small Sharpe cost but gets nowhere near 25%. This reconfirms
  [Exp 003](003-volatility-targeting-crypto.md): single-asset crypto's drawdowns are structural and
  our gate (correctly, for a money path) refuses it. This is now a **standing constraint**, not a
  per-cycle finding.
- **Timing/derisk overlays are 0-for-3** (006 VIX, 008 vol-timing, 014 MVRV): a slow valuation/regime
  signal cannot both keep the upside and dodge the crash at daily resolution. Treat the whole family
  as researched-and-declined unless new evidence appears.

Honest note: any MVRV "pass" was pre-registered as low-confidence (~4 cycles); the result is a
refutation, so the low-N caveat is moot. The verdict is consistent from full history through the
fully-modern 2018+ window, so it is not an artifact of the early nascent-asset data.

**Improve (done this cycle).**
1. **Continuous-exposure research harness built and reusable** — `application/regime_overlay.py`
   (vol-target exposure series, regime factor, `regime_overlay_walk_forward` counting exposure
   changes as trades per prereq #4) and `infrastructure/coinmetrics.py` (free on-chain ingest,
   disk-cached). Any future crypto exposure/overlay strategy plugs straight in.
2. Fixed a Coin Metrics **pagination hang** (the community API returns a `next_page_token` past the
   last page → an infinite loop; a single `page_size=10000` request returns the full BTC history) and
   an accidental **O(n²)** in the runner (vol-target recomputed per index). Standing lesson: compute
   the exposure series once, outside the per-bar loop.
3. Folded in the two standing constraints above: **single-asset crypto can't clear the DD gate**, and
   **daily derisk/timing overlays are a closed family (0/3)**.

**Next hypothesis (cycle 015).** The evidence now points hard toward one honest conclusion: across
13 equity and crypto cycles, **no signal has produced a gate-clearing edge, and diversified
equal-weight hold-all beta is the only construction that robustly passes** (on equities; crypto
can't pass the DD gate at all). Options, in recommended order:
(a) **Ship the equal-weight large-cap hold-all + vol-target as the deployable multi-day beta
    baseline** (labelled beta, never alpha) — it is the one thing 13 cycles have shown to clear the
    gate, and it directly serves the user's "run over an extended period" goal; continue alpha
    research on top of it.
(b) Funding-rate derisk (backlog #7) is the last cheap crypto overlay — but it is the *same
    derisk-overlay family that is now 0/3*, and single-asset crypto can't clear the DD gate anyway,
    so the honest prior is another refutation. Low value.

---

*On completion: add the row to the log table in [`../experiments.md`](../experiments.md), update
Status and the one-liner here, and link the next experiment when it exists.*
