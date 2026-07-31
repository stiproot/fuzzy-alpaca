# Research: review of `awesome-systematic-trading` (2026-07-31)

*A review of the local clone at `~/code/trading/awesome-systematic-trading` (the
[paperswithbacktest/awesome-systematic-trading](https://github.com/paperswithbacktest/awesome-systematic-trading)
curated list): what in it we can leverage — insights, components, strategy candidates — judged
against the fuzzy-alpaca gate (OOS Sharpe ≥ 0.5, positive OOS return, max DD ≤ 25%, ≥5
trades/exposure changes, ≥50% positive folds), Alpaca execution (commission-free equities + ETFs,
15–25 bps/side spot crypto, no futures/FX/mutual funds), our 2020-07 data floor, and the standing
kill list in [`docs/experiments.md`](../../experiments.md). Feeds [the backlog](../backlog.md).*

## What the repo is

A **catalog, not a system**: 97 libraries/packages, 40+ strategy papers each with claimed Sharpe /
volatility / rebalance frequency and a ~30–60-line QuantConnect reference implementation under
`static/strategies/*.py`, plus books/videos/blogs. There is no engine to run and no data — the
leverageable assets are (a) the **strategy catalog with primary-source papers**, and (b) the
**reference implementations** as portable signal recipes.

## Meta-insight: the catalog confirms our base rates

The list orders strategies by claimed (pre-decay, often pre-cost) Sharpe. Even so, the **median
claimed Sharpe is ~0.3–0.5**, several published strategies are listed at *negative* Sharpe
(momentum factor −0.008, accrual anomaly −0.272, earnings quality −0.18), and only a handful clear
0.7. This independently confirms the calibration note in our backlog: published edges are priors
that decay ~50% post-publication, our gate at 0.5 OOS is set about right, and the modal outcome of
any candidate is a fail. Nothing in the catalog suggests we are missing an obvious high-Sharpe
family within our tradable universe.

## Components: verdict per category

**Adopt nothing wholesale.** Our core rule — a research pass and a live decision must agree by
construction, so both run through the *same* evaluator — forbids swapping in an external
backtester. Selective take-aways:

| Category (examples) | Verdict | Why |
|---|---|---|
| Backtesting frameworks (zipline, backtrader, vectorbt, bt, Lean) | **Decline** | Replacing `application/backtest.py`/`walkforward.py` breaks research↔live agreement; our harness is small, tested, and fits the gate. |
| `static/strategies/*.py` reference implementations | **Leverage as recipes** | Simple QC scripts; signal logic ports directly into our pure `application/signals.py` / `alphas.py` style. Use when pulling a catalog hypothesis into a cycle. |
| Analytics: quantstats, ffn, pyfolio | **Optional, reporting only** | A tearsheet on the *paper-book journal* (realized vs expected, observation track) is cheap value. Never on the money path; our gate metrics stay the arbiter. |
| pysystemtrade (Rob Carver) | **Reference, already aligned** | Its core ideas — portfolio vol targeting, position buffering to cut turnover — are exactly our `sizing.py` vol target and the 25% rebalance band. Useful to consult when extending either; nothing to import. |
| Portfolio optimization (PyPortfolioOpt, Riskfolio) | **Decline for now** | 14 cycles showed our edge (if any) is not in weighting schemes; equal-weight beat every tilt we tried. Revisit only if a multi-sleeve book emerges. |
| ML/RL (qlib, FinRL, mlfinlab), HFT, orderbook infra | **Decline** | Data/latency/complexity out of proportion to a daily-bar retail system; contradicts "start small". |
| Data sources (yfinance, OpenBB, ccxt…) | **Decline** | Alpaca bars via the gateway are our single source of truth (split-adjustment lesson, cycle 011 — a second uncontrolled data path is how that class of bug returns). |
| Books/blogs | Reference | Carver's *Systematic Trading* and López de Prado (deflated Sharpe, multiple testing) underpin rules we already enforce. |

## Strategy catalog triage

Filtered against our kill list first — **most of the catalog is already adjudicated here**:

- **Already refuted or declined by our own cycles (do not re-open without new evidence):**
  equity momentum / low-vol / composite tilts (009–011), value & quality fundamentals (012),
  short-term reversal (the exhausted 0.43 mean-reversion family, plus weekly turnover costs),
  pairs trading in any wrapper (declined; Do & Faff), PEAD/earnings-surprise variants (declined;
  #8 covers the surviving premium version), 52-week high / residual momentum / consistent momentum
  (momentum family, 009–010), sector momentum rotation (same family, and the list itself shows
  0.401), volatility-risk-premium via timed vol ETPs (008).
- **Untradable on Alpaca or for us:** commodities/futures (skewness, term structure, WTI/Brent),
  FX carry/value/momentum, mutual-fund momentum, dispersion/option strategies (options complexity
  + margin; not in scope), short-interest and lexical-density data we don't have point-in-time.
- **Cost-doomed at our fee schedule (spike-before-build arithmetic, no build needed):**
  *Rebalancing premium in cryptocurrencies* (daily rebalance × 15–25 bps/side ≈ 8–25%/yr drag vs
  0.698 claimed pre-cost) and *overnight seasonality in Bitcoin* (daily round trip ≈ 30–50 bps ×
  365 — the claimed 0.892 cannot survive; kill on paper unless fee math is redone and disagrees).

**Genuinely new, tradable, cheap candidates** (none in our five 2026-07-08 research reports):

1. **Paired switching SPY vs TLT/AGG** (Maewal & Bock 2011, [SSRN 1917044](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1917044);
   claimed 0.691, quarterly). Hold whichever of one equity ETF / one long-bond ETF outperformed
   over the prior quarter; ~4 switches/yr so costs are ~nil. This is the first **cross-asset
   allocation** candidate in our queue — every prior equity cycle chose *among stocks*; this
   chooses *between asset classes*, which our closed-book conclusion (011–012) does not cover.
   Honest priors: stock–bond correlation flipped positive in 2022 (the paper's diversification
   premise weakened); our 2020-07 data floor gives only ~6y containing one bond bear; quarterly
   signals give few exposure changes per fold (harness prereq #4 — count exposure changes — is
   already folded in). Controls: SPY buy-and-hold *and* static 60/40 on identical folds.
2. **Calendar-anomaly bundle on SPY: turn-of-month ([SSRN 917884](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=917884), 0.305) /
   option-expiration week ([SSRN 1571786](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1571786), 0.452) /
   payday ([SSRN 3257064](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3257064), 0.269).**
   Zero build (day-of-month windows over bars we have), same family as backlog #3
   (overnight-only). Pre-register all three in one cycle file *as three trials* (multiple-testing
   counted), expect kills — claimed Sharpes sit below our gate even pre-decay. Worth running only
   because refutation is nearly free and closes the calendar family for good alongside #3.
3. **Asset-class trend following, ETF version** (Faber-style, [SSRN 962461](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=962461);
   claimed 0.502, monthly) — only *if* paired switching passes: it is the N-asset generalization
   (10-month MA gate per ETF sleeve). Known severe post-2013 decay; do not run it first.

Not carried forward: everything else in the catalog falls into a bucket above. *Betting against
beta* needs shorting + beta-ranked breadth we've shown doesn't transfer (007); *asset growth /
R&D / ROA* are annual-rebalance fundamentals variants of the closed 012 book; *trend-following in
stocks* (0.569, daily) is the declined daily-timing family (006/008/014, 0-for-3).

## What changes

- Backlog: paired switching and the calendar bundle added to the queue (entries 10–11); crypto
  cost-kills recorded under researched-and-declined so they aren't re-litigated.
- Steering: `.claude/conventions.md` now names this repo as a standing idea source with the
  binding rule — external claims are priors; port the signal into our harness; never adopt an
  external backtesting framework.
- Nothing here touches the money path: the beta baseline keeps running; every candidate above
  still enters through research → document → experiment → validate → document.
