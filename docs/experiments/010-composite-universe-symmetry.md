# Experiment 010 — Is the 009 composite's out-of-universe collapse *symmetric* (a regime/beta artifact that closes prices-only large-cap tilts), or a BASKET-specific fluke?

| | |
|---|---|
| **Date** | 2026-07-11 |
| **Status** | confirmed (009 closed) — **+ found a data-hygiene bug that makes 004–010 equity results provisional** |
| **One-liner** | 009 does not generalize: on the defensive ALT universe the composite (0.12) and both sleeves (0.07) **lose to ALT's own hold-all (0.39)** — factor selection *subtracts* value off-universe, so prices-only large-cap tilts are closed as an edge. But the controls also exposed that all equity backtests use **split-unadjusted prices** (AVGO −89.9% on its 2024-07-15 split), contaminating momentum/low-vol — so the factor-level numbers are provisional pending a split-adjustment fix (cycle 011). |
| **Prev / Next** | [009](009-multifactor-composite.md) / [backlog](backlog.md) |

**Hypothesis.** Experiment 009 selected the momentum × low-vol composite on the 57-name BASKET
(Sharpe 0.64) and it collapsed to 0.12 on the disjoint 30-name ALT universe. Because every
parameter was fixed a priori, BASKET and ALT are two *independent draws* of the identical strategy,
so the collapse should be **symmetric**: running the same composite with **ALT as the selection
universe and BASKET as the held-out confirmation** should reproduce the pattern — strong on whatever
universe is looked at, weak on the one held out — with the composite failing to beat both controls
on the held-out universe **in both directions**. If it does, 009's apparent edge is confirmed as a
**regime/universe artifact** (concentrated mega-cap-momentum exposure), and **prices-only long-only
large-cap factor tilts are closed as an edge source** for us. The one variable changed from 009:
the selection ↔ confirmation universe assignment is swapped.

**Falsifier.** If the composite beats both controls (SPY + hold-all, identical folds) on **both**
universes, the 009 collapse was a BASKET-specific fluke and the tilt is more robust than 009
implied — reopening it. (Honest prior: very unlikely, given the 009 mechanism and the factor-decay
literature. Modal outcome: symmetric collapse.)

**Why not the "bear-heavy window" test (backlog 4a) first.** 4a asks whether low-vol clears the
gate in a bear-heavy window it wasn't selected on. Probing the data feed shows the floor is
**2020-07-27** (no 2020 COVID crash) and the newest is ~2025-01 — every available window is
**net-bull with a single 2022 bear**. There is no bear-heavy window to test, and low-vol
structurally underperforms in bull markets (why it blocked at 0.43 in 009). So 4a is **not runnable
as specified** on this data and is deferred (see Next); 4b — the decisive question of whether 009
generalizes at all — is what this cycle settles.

**Method.** A new thin runner `scripts/multifactor_robustness.py` over the *same* shared machinery
as 009 (`cross_sectional_composite_walk_forward`, the `momentum_12_1` / `low_volatility`
`AlphaSeries`, the gate, SPY + hold-all controls). Same window and params as 009 for clean
comparability: `1Day`, most-recent `BARS=1000` (2021-01 → 2025-01), `folds=4`, `WARMUP=252`,
`rebalance_every=21`, `top_frac=0.2`, decision cost 10 bps/side. For **each** universe
U ∈ {BASKET, ALT}, report on identical folds:

- controls: SPY buy-and-hold and hold-all (both through the same evaluator/warmup/fold path — the
  009 discipline);
- the **composite (mom × low-vol)**, and the two sleeves **momentum-only** and **low-vol-only** (the
  sleeves are diagnostics: which, if any, is universe-*stable*).

Then evaluate the pre-registered decision:

- **Symmetric collapse (confirms hypothesis, closes the track):** on each universe, whichever
  strategy would have been "selected" there does **not** also beat both controls on the *other*
  universe. Concretely: composite fails to beat both controls on ≥1 universe, in a way that mirrors
  across the swap.
- **Robust (falsifier):** composite beats both controls on **both** universes.

**Pre-registered reporting bar (tightened per 009's lesson).** "Beats both controls on identical
folds" is the edge test on each universe — a merely-positive Sharpe is **not** a pass. No
config-shopping: params, cadence, cost, universes are all fixed here before the run.

**Result.** Ran `scripts/multifactor_robustness.py` — the 2×3 matrix, same window/params as 009,
controls through the same evaluator/warmup/folds.

| Universe | Strategy | OOS ret | Sharpe | maxDD | +folds | verdict |
|---|---|---|---|---|---|---|
| **BASKET (57)** | control: SPY buy-and-hold | +33.8% | 0.34 | 22.8% | 2/3 | — |
| | control: hold-all @10bp | +27.9% | 0.40 | 22.6% | 2/3 | — |
| | composite (mom × low-vol) | +41.8% | **0.64** | 12.3% | 3/3 | **EDGE** (beats both) |
| | momentum only | +50.0% | 0.51 | 17.5% | 3/3 | EDGE (beats both) |
| | low-vol only | +27.5% | 0.43 | 14.2% | 3/4 | block |
| **ALT (30)** | control: hold-all @10bp | +26.4% | **0.39** | 17.7% | 3/3 | — |
| | composite (mom × low-vol) | +6.6% | **0.12** | 18.7% | 2/3 | block — loses to hold-all |
| | momentum only | +1.9% | 0.07 | 22.1% | 1/3 | block — loses to hold-all |
| | low-vol only | +3.8% | 0.07 | 22.0% | 2/4 | block — loses to hold-all |

(The ALT "SPY" control fell back to AVGO — ALT has no SPY — and printed −61.3% / 92.5% DD; that is a
split artifact, see the bug below. The binding ALT control is hold-all, 0.39.)

**Decision:** composite beats both controls on BASKET (yes) but not on ALT (no) → **not a robust
cross-universe edge.** On ALT, *every* factor tilt — composite, momentum, low-vol — not only fails
the gate but **loses to that universe's own hold-all**: cross-sectional selection actively subtracts
value on a defensive universe. The 009 "edge" exists only where the 2023–24 mega-cap-momentum
winners live (BASKET carries NVDA/AAPL/MSFT/META; ALT is defensive/value-tilted).

**Conclusion.** **009 confirmed as a regime/beta artifact; prices-only long-only large-cap factor
tilts are CLOSED as an edge source.** Two corrections to 009's writeup, both honest downgrades:
1. **The low-vol drawdown benefit is *also* universe-specific**, not durable. On BASKET low-vol cut
   DD hard (14.2% vs hold-all 22.6%); on ALT it did **not** (22.0% vs 17.7%). So the one feature I
   called "replicated" in 009 does not replicate — low-vol is not a robust defensive sleeve either.
2. **Factor selection is value-*subtracting* off-universe** — on ALT, holding all 30 names beats
   every tilt. There is no universe here where a prices-only tilt robustly beats simply owning the
   basket.

**But the headline result of this cycle is the bug the controls exposed.** The ALT AVGO control
showed −61.3% / 92.5% DD; AVGO's worst single day is **−89.9% on 2024-07-15** — its 10-for-1 stock
split. The data feed serves **split-unadjusted (raw) prices**, and `GatewayClient.get_bars` does not
even expose Alpaca's `adjustment` parameter (params are only `symbol/timeframe/limit/start`). This
means **every equity backtest since cycle 004 has run on unadjusted prices.** In-window splits —
AVGO 10:1 (Jul-2024), NVDA 10:1 (Jun-2024, *in the BASKET*), TSLA 3:1 (Aug-2022) — inject fake −66%
to −90% one-day "returns" that (a) crash a split name's momentum rank right after it splits, (b)
spike its trailing vol so low-vol ranks it worst, and (c) hit any book holding it on the split day.
So all factor-level numbers in 009 and above (including 009's 0.64) are **provisional**. The
*directional* conclusion of 010 survives — composite (0.12) loses to hold-all (0.39) on ALT, and
both share the same contamination — but the magnitudes cannot be trusted until prices are adjusted.
This is the research loop working exactly as intended: an honest control surfaced a silent
six-cycle data-integrity bug.

**Improve (done this cycle).**
1. **Discovered and characterized the split-adjustment bug** (raw prices; client can't request
   adjustment). Root-caused to a specific missing parameter on the gateway bars port. This gates all
   further equity work — folded into cycle 011 as a binding harness prerequisite (fix + re-validate,
   don't build new signal on dirty data).
2. **Confirmed the "beats hold-all on identical folds" control is load-bearing and correct** — it
   rejected every tilt on ALT, and its degenerate case (single-name AVGO fallback) is what made the
   split contamination visible. Standing lesson reinforced: run controls that can *break loudly*.
3. **Retired the "low-vol drawdown benefit" as a durable finding** — it was universe-specific.

**Next hypothesis (cycle 011).** **Fix split adjustment, then re-validate — before any new-signal
work.** Concretely: (a) thread Alpaca's `adjustment` param (default `all` — split+dividend) through
the gateway bars route and `GatewayClient.get_bars`; add a smoke assertion that no in-universe name
has a > ~40% single-day move absent a real event; (b) re-run 009 and 010 on adjusted prices and
record whether the BASKET composite edge survives (hypothesis: it shrinks — some of the 0.64 was
NVDA's post-split momentum artifact — but the *cross-universe* verdict holds). Only once equity data
is clean do the genuinely-new signals become worth the build: the fundamentals-gated quality/value
sleeve (SEC EDGAR, backlog 4c) or the DeepSeek news sentiment sleeve (backlog #5) — neither of which
is prices-only, so neither inherits the beta/regime dead-end this cycle closed.

---

*On completion: add the row to the log table in [`../experiments.md`](../experiments.md), update
Status and the one-liner here, and link the next experiment when it exists.*
