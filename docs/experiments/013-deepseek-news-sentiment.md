# Experiment 013 — Does DeepSeek news sentiment predict next-day returns at all (post-cutoff)? A pre-build plausibility spike.

| | |
|---|---|
| **Date** | 2026-07-11 |
| **Status** | refuted at the plausibility stage — full build skipped |
| **One-liner** | On 595 post-cutoff (headline, next-day-return) pairs, DeepSeek sentiment does not separate returns: the bullish bucket's mean next-day return is +0.000%, the (+1)−(−1) spread is +0.18% at t≈0.77 (noise). No signal → the gateway news endpoint + scoring pipeline build was not undertaken. |
| **Prev / Next** | [012](012-edgar-quality-value.md) / [backlog](backlog.md) |

**Hypothesis (backlog #5).** Nightly DeepSeek scoring of financial news headlines produces a
cross-sectional signal that predicts next-period returns (tilt or standalone). The whole appeal:
an event-driven, higher-frequency, non-price signal that uses the LLM asymmetrically — the one
remaining non-exhausted equity idea after prices (009–011) and fundamentals (012) both collapsed to
universe-style beta.

**Why a spike before the build.** Three feasibility facts, probed first:
1. **DeepSeek's knowledge cutoff is April 2024** (confirmed live: the endpoint reports it and scores
   test headlines). Per the contamination literature, gate evidence is valid only on
   **post-cutoff** news (before it, the model may "remember" the outcome). Our price data ends
   ~2025-01-08, so the uncontaminated window is only **~9 months** — too short for a robust
   walk-forward gate. A pass could only ever be a *hypothesis*, not an edge.
2. **No gateway news endpoint exists** — Alpaca access is gateway-only (hexagonal rule), so a real
   build means a new Effect-TS route + adapter + schema, plus the LLM scoring pipeline and
   post-cutoff protocol. The largest build of any cycle.
3. **The honest prior is poor** — the one paper testing DeepSeek specifically found its news signals
   *don't* forecast (unlike GPT).

Given (1)–(3), a cheap plausibility spike gates the build: if DeepSeek sentiment doesn't even
separate next-day returns at the crudest level on post-cutoff data, the full pipeline is not worth
building.

**Method (spike — throwaway, `apps/orchestrator/scripts/news_spike.py`, deliberately outside the gateway).**
Fetch Alpaca news (Benzinga) and split-adjusted daily bars directly from Alpaca for 10 newsy large
caps (AAPL, NVDA, TSLA, AMZN, META, MSFT, AMD, GOOGL, NFLX, JPM) over the **post-cutoff** window
2024-04-15 → 2025-01-08. Score each headline with DeepSeek (`deepseek-chat` → `deepseek-v4-flash`,
temperature 0, output ∈ {−1, 0, 1}, disk-cached). Attribute a headline to a symbol when that symbol
is among its first three tags. Map each (symbol, headline date) to the symbol's **next-day
close-to-close return**. Bucket returns by sentiment and test whether bullish (+1) beats bearish
(−1). Simplifications (spike-only): no ticker anonymization (post-cutoff is the primary
contamination guard); crude next-day-return mapping; single scorer. A real build would add all of
these — but only if the spike showed a pulse.

**Result.**

| Sentiment | n | mean next-day return | ±SE |
|---|---|---|---|
| +1 (bullish) | 427 | **+0.000%** | ±0.135% |
| 0 (neutral) | 19 | −0.244% | ±0.682% |
| −1 (bearish) | 149 | −0.182% | ±0.195% |

595 (headline, next-day-return) pairs total. **(+1) − (−1) spread = +0.182%, t ≈ 0.77** — not
significant (a real signal needs t ≳ 2). The bullish bucket has essentially *zero* mean next-day
return; the sign is weakly in the right direction (bearish slightly negative) but the separation is
indistinguishable from noise — and this is *before* costs, with generous (non-anonymized,
non-cost-adjusted) assumptions that could only weaken it.

**Conclusion.** **Refuted at the plausibility stage; the full build was not undertaken.** DeepSeek
news sentiment carries no next-day return signal on clean post-cutoff data for this universe —
matching the honest prior (DeepSeek news ≠ GPT news). Spending a multi-day gateway-endpoint +
scoring-pipeline build to gate a signal with no detectable pulse would have been the exact mistake
the research loop exists to prevent. The spike cost a few hundred DeepSeek calls (cents) and
returned a clean null. Note this does *not* refute LLM-news signals in general (GPT-based signals
have published net edge), nor DeepSeek on a longer post-cutoff window someday — it refutes *this*
signal, *this* model, on the *only* window we can currently gate on.

**Improve (done this cycle).** **Spike-before-build is now the standing rule for any
expensive-to-integrate signal** (LLM pipelines, new data vendors, new gateway endpoints): a cheap,
throwaway "does the raw signal separate returns at all?" check gates the integration. Codify the
three feasibility probes used here — reachability, contamination window vs data window, and a
crude-separation test — before committing engineering to any new signal source.

**Next hypothesis (cycle 014).** Equity alpha is now exhausted across three independent families —
prices (009–011), fundamentals (012), and LLM-news (013) — all beaten by diversified hold-all beta.
The honest remaining fork:
(a) **Pivot to crypto non-price signals** (backlog #6 MVRV regime filter, #7 funding-rate derisk) —
    a different market with peer-reviewed multi-cycle evidence, free data, no split/cutoff issues
    (low-N, so any pass is explicitly low-confidence); or
(b) **Ship the equal-weight hold-all beta baseline** with vol-targeting for the user's multi-day
    live run — the one construction that has robustly cleared the gate across 12 cycles — labelled
    as beta, never alpha, with the search for real alpha continuing on top of it.

---

*On completion: add the row to the log table in [`../experiments.md`](../experiments.md), update
Status and the one-liner here, and link the next experiment when it exists.*
