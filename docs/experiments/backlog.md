# Hypothesis backlog

The researched, prioritized queue of candidate strategies. Each entry is one falsifiable
hypothesis, ready to be pulled into a `docs/experiments/NNN-<slug>.md` file (from
[`TEMPLATE.md`](TEMPLATE.md)) at the start of a cycle. Full evidence and citations live in the
four research reports under [`research/`](research/):
[equity factors](research/2026-07-08-equity-factors.md) ·
[LLM/news sentiment](research/2026-07-08-llm-news-sentiment.md) ·
[event-driven/structural](research/2026-07-08-event-driven-structural.md) ·
[crypto non-price + base rates](research/2026-07-08-crypto-nonprice-signals.md) ·
[vibe-trading exploration](research/2026-07-08-vibe-trading.md) ·
[awesome-systematic-trading review](research/2026-07-31-awesome-systematic-trading-review.md) ·
[hftish + quant-ML review](research/2026-08-01-hftish-and-quant-ml-review.md).

**Context.** Five cycles established that price/vol/volume TA tops out at OOS Sharpe ≈ 0.43
(diversified equity mean-reversion basket, DD ~7%, 100% positive folds). The base-rate literature
says our gate (OOS Sharpe ≥ 0.5) is well calibrated for retail systematic trading — realistic
single-sleeve ceilings are ~0.4–0.8, published edges decay ~50% post-publication, and backtest
Sharpe barely predicts live Sharpe (Quantopian: R² < 0.025 over 888 algos). So the modal outcome
of every entry below is a *fail*, and that's fine — the queue is ordered so the cheap, high-odds
tests run first and every kill is cheap.

## The queue

| Pri | Candidate | Family | Expected net Sharpe | Gate odds | Build cost | Data |
|---|---|---|---|---|---|---|
| ~~1~~ | ~~VIX term-structure overlay on the 0.43 basket~~ — ran as [006](006-vix-regime-overlay.md), **refuted** | regime overlay | — | — | — | ingest built ✓ |
| ~~1b~~ | ~~GTJA-survivor alphas on US large caps~~ — ran as [007](007-gtja-survivors-us.md), **refuted** (0/10) | cross-sectional | — | — | evaluator built ✓ | — |
| ~~2~~ | ~~Vol-risk-premium sleeve (SVXY timed by VIX3M/VIX)~~ — ran as [008](008-vol-risk-premium.md), **refuted** (timing subtracts value) | structural premium | — | — | — | — |
| 3 | Overnight-only SPY/QQQ (+ weekend / post-earnings variants) | calendar anomaly | 0.0–0.3 | 10–20% | ~zero | already have |
| ~~4~~ | ~~Long-only multi-factor composite (momentum × low-vol)~~ — ran prices-only as [009](009-multifactor-composite.md), **near-miss / refuted as edge** (0.64 on primary, 0.12 on disjoint universe) | cross-sectional | — | — | evaluator built ✓ | — |
| ~~0~~ | ~~Fix split-adjustment data bug + re-validate~~ — ran as [011](011-split-adjustment-revalidation.md), **fixed** (default `adjustment=all` + smoke guard); 010's verdict held on clean data, equity magnitudes now trustworthy | — | — | — | — | — |
| ~~4a~~ | ~~Low-vol-only on a bear-heavy OOS window~~ — **not runnable**: data floor is 2020-07-27 (no COVID), every window is net-bull; and 010 showed low-vol's DD benefit is universe-specific anyway | — | — | — | — | — |
| ~~4b~~ | ~~009 universe-dependence symmetry check~~ — ran as [010](010-composite-universe-symmetry.md), **confirmed** (tilts subtract value off-universe → prices-only large-cap tilts closed) | — | — | — | — | — |
| ~~4c~~ | ~~Quality/value sleeve via SEC EDGAR~~ — ran as [012](012-edgar-quality-value.md), **refuted** (blocks on BASKET 0.27, passes ALT 0.52 but loses to hold-all 0.74; ~beta, no generalization) | — | — | ingest built ✓ | — |
| ~~5~~ | ~~DeepSeek news-sentiment signal~~ — ran a pre-build plausibility spike as [013](013-deepseek-news-sentiment.md), **refuted** (595 post-cutoff pairs, no next-day separation, t≈0.77); full build skipped | — | — | spike only | — |
| ~~6~~ | ~~MVRV regime filter on long-only BTC~~ — ran as [014](014-mvrv-regime-btc.md), **refuted** (loses Sharpe vs vol-target, DD unchanged; BTC can't clear the DD≤25% gate; derisk overlays now 0/3) | — | — | ingest + evaluator built ✓ | — |
| 7 | Funding-rate extreme derisk overlay (BTC/ETH) | derivatives positioning | 0.3–0.6 | coin-flip | S | Binance fapi, free |
| 8 | Earnings-announcement premium / liquid-universe surprise L/S | event-driven | 0.2–0.6 | 25–35% | M (calendar ingest, PIT-hygiene) | Finnhub/FMP free tiers |
| 9 | Stablecoin supply-growth regime filter | flow | 0.3–0.5 | likely fail | S | DefiLlama, free |
| 10 | Paired switching SPY vs TLT/AGG (quarterly relative momentum) | cross-asset allocation | 0.3–0.6 | 20–30% | S (bars only) | already have |
| 11 | Calendar bundle on SPY: turn-of-month / OpEx week / payday (3 pre-registered trials) | calendar anomaly | 0.0–0.4 | 10–20% | ~zero | already have |

\* odds of a *meaningful* pass — see the beta caveat in "Harness prerequisites".

### ~~0. Fix split-adjustment data bug + re-validate~~ — done (cycle 011)

**Ran as [experiment 011](011-split-adjustment-revalidation.md): fixed.** Bars now default to
`adjustment=all` end-to-end (gateway service default + explicit orchestrator client param) with a
split-contamination smoke guard (`application/data_quality.py`). Re-running 009/010 on clean data
*raised* every number (contamination had been suppressing performance — a split makes a winner look
crashed) but **left 010's verdict intact**: the composite grew to 0.83 on BASKET yet still fails on
ALT (0.27, loses to hold-all 0.64). Equity magnitudes are now trustworthy; 004–010 numbers were
understated. Net-new: equal-weight hold-all now passes the gate on both universes (diversified beta,
not alpha).

### ~~1. VIX term-structure regime overlay on the existing basket~~ — refuted

**Ran as [experiment 006](006-vix-regime-overlay.md) (2026-07-08): refuted on both pre-registered
variants** — a risk-off filter removes exactly the panic days a mean-reversion book earns on
(0.43 → 0.06 vix_ts / 0.33 hy_oas), and the new SPY beta control revealed the basket is only
~0.02 Sharpe over buy-and-hold. Keep the lesson: regime filters belong on long-beta/carry books,
not dip-buyers. The macro ingest (`infrastructure/macro.py`) and regime layer
(`application/regime.py`) are built and reusable — #2 consumes them directly.

### ~~1b. GTJA-survivor alphas on US large caps~~ — refuted

**Ran as [experiment 007](007-gtja-survivors-us.md) (2026-07-08): refuted, 0/10 pre-registered
trials.** Raw variants die on turnover×costs; the best smoothed variant (0.44) sits below the
hold-all control (0.60). Standing lessons: (a) IC-level claims from other repos are priors, not
edges — they must transfer as PnL on our universe; (b) **hold-all equal-weight passes the gate in
bull windows**, so long-only equity candidates must beat the SPY *and* hold-all controls, not
just 0.5. The cross-sectional evaluator (`application/cross_sectional.py`) and causal alpha layer
(`application/alphas.py`) are built, tested, and ready for #4.

### ~~2. Volatility-risk-premium sleeve via vol ETPs~~ — refuted

**Ran as [experiment 008](008-vol-risk-premium.md) (2026-07-08): refuted, 0/3 — the timing signal
subtracts value.** Day-lagged contango timing is structurally late: it sells the crash bottom
(backwardation appears after the spike) and re-buys after the rebound (contango restored late).
Timed Sharpe ≈ 0 with DD *worse* than unfiltered SVXY (+37%, 0.23). The refutation covers
daily-close term-structure timing of vol ETPs generally — the failure is the lag structure, not
the threshold. Standing lesson: **a timing overlay must beat the untimed instrument on Sharpe and
drawdown** (null-instrument control, now a standard decision-rule element).

### 3. Overnight-only SPY/QQQ

**Hypothesis.** Holding SPY/QQQ close→open only (flat intraday) clears the gate; variants:
weekend-only, post-earnings-window only. **Why.** Zero integration — open and close are already in
our bars; refutation is nearly free and the gross effect is huge and well documented. **Honest
prior.** Net-of-cost evidence is bad (the NightShares ETFs liquidated in 2023 trying exactly
this); ~500 round trips/yr means 1–2 bps of auction slippage per side is 5–10%/yr drag. Expect a
kill; log it. [Details](research/2026-07-08-event-driven-structural.md) §1.

### ~~4. Long-only multi-factor composite on liquid large caps~~ — prices-only variant ran, near-miss

**Ran prices-only as [experiment 009](009-multifactor-composite.md) (2026-07-11): near-miss,
refuted as a generalizable edge.** The momentum × low-vol composite was the first strategy in 9
cycles to clear the gate *and* beat both controls on the primary 57-name universe (Sharpe 0.64, DD
12%, 3/3 folds vs SPY 0.34 / hold-all 0.40) — but Sharpe collapsed to **0.12** on the disjoint
30-name universe, failing the gate. Fixed a priori params → BASKET and ALT are independent draws;
0.64→0.12 dispersion means the pass is regime-specific (mega-cap momentum, 2023–24), ≈ beta pooled.
The composite/rank-blend/monthly-rebalance/slow-signal evaluator
(`cross_sectional_composite_walk_forward`) and the momentum/low-vol `AlphaSeries` are **built,
tested, and reusable**. Standing lessons folded in: (a) controls must run through the *same*
evaluator/warmup/fold path as the candidate (009 caught one that silently gave 0 folds); (b)
out-of-universe confirmation requires beating controls / clearing the gate, not merely positive
Sharpe. **Still open (didn't run):** the *fundamentals* half — quality (gross profitability) and
value (earnings/FCF yield) via SEC EDGAR companyfacts ingest (free, no key; PIT via filing
acceptance dates, the lookahead trap is restated data). A quality/value sleeve is genuinely new
signal (not prices), so it does not inherit 009's beta/regime problem by construction — this is the
live remnant of #4. Long-short variants remain researched-and-declined (momentum L/S: −81% DD
post-2006). [Details](research/2026-07-08-equity-factors.md).

### 5. DeepSeek news-sentiment signal (equities)

**Hypothesis.** Nightly DeepSeek scoring of Alpaca/Benzinga headlines (fixed prompt, temperature
0, {-1,0,1} per anonymized headline, averaged per symbol) produces a daily cross-sectional signal
that (a) tilts the existing basket for +Sharpe, or (b) clears the gate as a standalone long tilt.
**Why.** The one direction that uses our LLM asymmetrically; anchor paper (Lopez-Lira & Tang) plus
a post-cutoff replication showing net Sharpe 1.06 vs 0.79 baseline as a *tilt*. Data is free
(Alpaca News API, Benzinga, history to 2015, crypto included); scoring the full archive is
~$100–400 of DeepSeek once. **Hard constraints (binding, from the contamination literature).**
Gate evidence only on **post-model-cutoff data** (~2025→now for current DeepSeek — short!); pin
the model version; anonymize tickers/company names in prompts; key strictly on `created_at`;
trade next open. Pre-cutoff backtests are plausibility checks, never gate evidence. **Prior
caveat.** The one paper testing DeepSeek specifically found its news signals *don't* forecast
(unlike GPT) — validate DeepSeek score quality against a small GPT sample (~$5) before building
the full pipeline. [Details](research/2026-07-08-llm-news-sentiment.md).

### 6. MVRV regime filter on long-only BTC

**Hypothesis.** Scaling BTC exposure by MVRV Z-score bands (full when cheap/neutral, reduced when
extreme) beats vol-targeted buy-and-hold on Sharpe *and* holds DD ≤ 25% — the drawdown control
vol-targeting couldn't deliver without killing Sharpe (Exp 003). **Why.** The only non-price
crypto signal with peer-reviewed multi-cycle evidence; slow enough to survive 15–25 bps fees;
free verified data (Coin Metrics community API, `CapMVRVCur`). **Honesty.** ~3 independent cycle
observations ever — a pass is a low-confidence hypothesis by construction; benchmark against
vol-targeted (not raw) buy-and-hold; max two thresholds, no NUPL/CVDD/SOPR variant-shopping.
[Details](research/2026-07-08-crypto-nonprice-signals.md) §2.

### 7. Funding-rate extreme derisk/contrarian overlay

**Hypothesis.** Derisking BTC/ETH spot when perp funding is percentile-extreme positive (and
confirming longs at extreme negative) improves on the vol-targeted baseline. Continuous funding→
return prediction is provably ~zero (Presto); only the tail version is defensible. Free Binance
fapi history to 2019. Few events → wide CIs; check it isn't momentum in a hat.
[Details](research/2026-07-08-crypto-nonprice-signals.md) §1.

### 8. Earnings-announcement premium / liquid-universe surprise portfolio

**Hypothesis.** (a) Long-only premium: hold names with confirmed announcements in the next 1–10
days, exit after the report; (b) surprise L/S in the top-500-liquidity universe, entered T+1,
held 20–60 days. **Why deferred.** The one real data integration in the equity queue (earnings
calendar + surprises; point-in-time consensus is the classic leakage trap — prefer the
announcement-day abnormal-return SUE proxy computable from bars + calendar alone). Classic PEAD
is dead in the tradeable universe; the *premium* variant is the alive large-cap version.
[Details](research/2026-07-08-event-driven-structural.md) §3.

### 9. Stablecoin supply-growth regime filter

**Hypothesis.** 30/90d aggregate stablecoin supply growth > 0 as risk-on gate for BTC/ETH beats
the vol-targeted baseline. Serious reverse-causality evidence and a likely post-2025 structural
decoupling; one cheap cycle (DefiLlama, single curl), expect refutation.
[Details](research/2026-07-08-crypto-nonprice-signals.md) §3.

### 10. Paired switching SPY vs TLT/AGG

**Hypothesis.** Holding whichever of one equity ETF (SPY) / one long-bond ETF (TLT, AGG variant)
outperformed over the prior quarter, rebalanced quarterly, clears the gate and beats SPY
buy-and-hold *and* static 60/40 on identical folds. **Why.** First **cross-asset** candidate —
the 011–012 "closed book" verdict covers choosing among large caps, not between asset classes;
~4 switches/yr survives any cost assumption; zero integration (bars we have). **Honesty.**
Stock–bond correlation flipped positive in 2022, weakening the premise; ~6y of data (floor
2020-07) holds one bond bear; quarterly signals → few exposure changes per fold (use the
exposure-change trade count, prereq #4). Source: Maewal & Bock,
[SSRN 1917044](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1917044), claimed 0.691.
[Details](research/2026-07-31-awesome-systematic-trading-review.md).

### 11. Calendar bundle on SPY (turn-of-month / OpEx week / payday)

**Hypothesis.** One (any) of three pre-registered day-of-month window longs on SPY —
turn-of-month, option-expiration week, payday — clears the gate. **Why.** Zero build (calendar
windows over existing bars), closes the calendar family alongside #3; refutation nearly free.
**Honesty.** Claimed Sharpes (0.27–0.45) sit *below* our gate pre-decay; three trials counted
against the multiple-testing budget in one cycle file; expect three kills.
[Details](research/2026-07-31-awesome-systematic-trading-review.md).

## Observation track (not gated candidates)

- **Sub-threshold basket observation run** — the 0.43 basket, clearly labelled sub-threshold,
  paper-only, for live-behavior data (slippage, fill quality, operational bugs). Never presented
  as gate-cleared (Exp 005 conclusion).
- **BTC ETF flow pipeline** — flows predict next-day returns in the 2024–25 sample, but ~2.5y of
  data can't support a multi-fold gate. Build the ingest cheaply, observe on paper, revisit 2027.

## Harness prerequisites (fold in before/with the first cycles)

1. **Benchmark controls on identical folds** — report SPY buy-and-hold Sharpe next to every
   equity result (a long-only tilt can pass on beta alone), and *vol-targeted* buy-and-hold next
   to every crypto overlay (or we rediscover vol-targeting in disguise).
2. **Trial-count logging + deflated-Sharpe sanity check** in `sweep.py` — ~100 configs/cycle
   means one nominal pass per cycle *by luck* (Bailey–López de Prado; Harvey-Liu-Zhu t ≥ 3).
3. **Per-side cost parameter** (sweep 5/10/20 bps equities) — several candidates live or die on
   costs; the harness must make that visible, not assumed.
4. **Slow-signal fold handling** — count exposure changes (not round trips) toward the ≥5-trades
   criterion and support ≥1–2y folds, or regime-filter candidates (#1, #6, #7, #9) can never
   satisfy the gate as written.
5. **LLM signal protocol** (for #5) — pinned model version, anonymized prompts, `created_at`
   keying, post-cutoff-only gate windows, raw prompt/output logging.

## Researched and declined (kills on record — don't re-litigate without new evidence)

- **Classic PEAD (SUE-based)** — dead in non-microcaps since ~2006 (Martineau); 2025 "revival" is
  a microcap artifact; costs consume 63–100% of paper profits.
- **Pairs trading / ETF stat-arb / GOOG-GOOGL** — net-unprofitable post-2002 (Do & Faff); same
  mean-reversion family as our exhausted 0.43 track; share-class edge is basis points at low
  frequency.
- **Index add/delete events** — classic effect dead (Greenwood-Sammon); retail-revival version is
  low-N, latency-sensitive, and historical announcement data isn't freely available (un-backtestable).
- **Standalone value L/S** — decade-scale drawdowns vs market; fails the folds criterion; only as
  a sleeve inside #4.
- **Crypto exchange flows / active addresses** — retroactive wallet-relabeling rewrites history
  (unfixable lookahead); no credible OOS evidence.
- **Crypto breadth** — price-derived; adjacent to the exhausted TA track.
- **Crypto news/social sentiment as standalone timing** — returns lead sentiment, not the reverse
  (Fear & Greed Granger study); at best a risk-off filter someday, expect ~0.
- **GDELT / macro news indices** — engineering cost out of proportion to daily-equity value.
- **Crypto daily-turnover anomalies (BTC overnight seasonality, crypto rebalancing premium)** —
  killed on fee arithmetic alone: daily round trips at Alpaca's 15–25 bps/side cost 8–50%/yr,
  swamping the claimed pre-cost Sharpes (0.698–0.892). No build unless the fee math is redone and
  disagrees ([review](research/2026-07-31-awesome-systematic-trading-review.md)).
- **Intraday microstructure scalping (order-book imbalance, penny-spread chasing)** — cannot be
  gated (needs tick/quote history; free IEX feed is a sliver of consolidated volume), latency
  arms race at retail, PDT-bound. Structural, not empirical — no new evidence can reopen it
  without a data+latency stack we won't build
  ([review](research/2026-08-01-hftish-and-quant-ml-review.md)).
- **ML/DL price prediction on already-refuted feature sets (LSTM/RL stock predictors)** — the
  textbook overfit class; higher-capacity models on featureless data multiply multiple-testing
  risk without new information (de Prado, SSRN 3104816). **Re-entry trigger:** meta-ML (bet
  sizing / regime classification) only once ≥1 gate-passing alpha sleeve exists
  ([review](research/2026-08-01-hftish-and-quant-ml-review.md)).
