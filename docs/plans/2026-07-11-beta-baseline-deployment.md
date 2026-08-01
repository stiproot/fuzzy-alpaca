# Plan — Ship the equal-weight beta baseline for a multi-day paper run

**HISTORICAL (completed 2026-08-01).** Durable knowledge extracted to
`apps/orchestrator/README.md` ("Beta baseline — the multi-day paper loop"). The loop runs as the
`beta-rebalancer` compose service; never cite this plan as current truth.

## Why

Fourteen research cycles ([`docs/experiments.md`](../experiments.md)) established that **no signal
family** we tested — price TA, cross-sectional factor tilts, fundamentals, LLM-news, on-chain
regime — produces a gate-clearing *edge*; every long-only tilt reduces to universe-style beta, and
single-asset crypto can't clear the drawdown gate at all. The **one construction that robustly clears
the walk-forward gate** is **equal-weight hold-all of a liquid large-cap universe** (OOS Sharpe
0.59–0.74 across both test universes on split-adjusted data, cycles 011–012). It is **beta, not
alpha** — and that is exactly what we are shipping: an honest, diversified beta baseline that
actually *runs over an extended period* (the user's stated goal), with alpha research continuing on
top of it.

**This is not presented as edge.** The gate passes on hold-all, so it is a legitimate deployable
strategy under the "gate is binding" rule — but every artifact must label it **beta baseline**, never
alpha.

## What (scope of the MVP)

A **paper-mode** rebalance executor that, on a schedule, moves the account toward equal-weight,
vol-targeted target weights over a fixed large-cap allowlist, running for multiple days.

- **Universe:** the 57-name `BASKET` allowlist (cycles 007–012), liquid US large caps. Fixed,
  allowlisted.
- **Target weights:** equal weight across the universe, scaled by the existing vol-target layer
  (`application/sizing.py`) at the *portfolio* level (a single gross-exposure multiplier from
  realized portfolio vol), so gross exposure falls in turbulent regimes.
- **Rebalance:** periodic (daily at/after the open, or every N hours — TBD from what scheduling
  exists). Diff current positions → target notional; place idempotent orders for the deltas only.
- **Safety (non-negotiable, from the orchestration guide §4):** assert `tradingMode=paper` at start;
  deterministic `clientOrderId = {runId}-{step}`; per-order + per-day spend caps; symbol allowlist;
  drawdown halt (cut new entries at −10%, flatten at −15%); fresh account/positions read before every
  sizing; manual kill switch (cancel-all + flatten). Never trade on a cached account/position read.
- **Journal:** mirror every order + each rebalance decision (target vs actual) for later
  realized-vs-expected evaluation.

**Out of scope for the MVP:** live capital (paper only), intraday signals, the LLM tiers, webhooks.
Weeks of paper before any live consideration, per the validation pipeline.

## Design (to be finalized after execution-path recon)

- **`compute_target_weights(universe, bars, equity) → {symbol: target_notional}`** — pure: equal
  weight × portfolio vol-target multiplier, capped at no leverage. Reuses `sizing.realized_vol`.
- **`plan_rebalance(targets, positions, account) → [OrderIntent]`** — pure: diff to orders, apply
  spend caps + allowlist + min-order floor, skip dust.
- **`execute_rebalance(...)`** — the eff--ful edge: fresh account/positions → compute → plan →
  place idempotent orders via the gateway → poll fills → journal. Paper-asserted; drawdown-gated.
- **Runner / schedule:** hang `execute_rebalance` on whatever periodic mechanism exists (Dapr
  workflow, cron, or a simple long-running loop with a sleep + halt conditions).

## Progress

| Step | Status | Notes |
|---|---|---|
| Recon execution path | ✅ done | Reuse: place_order/get_order/get_account, ids.client_order_id, Dapr workflow host, DecisionsJournal. Build: multi-symbol rebalance, positions reader, safety rails, scheduler. |
| Plan doc (this) | ✅ done | |
| Pure core: `target_notionals` + `basket_gross_exposure` + `plan_rebalance` + tests | ✅ done | `application/rebalance.py`, 9 tests. Equal-weight × portfolio vol-target; diff→orders with band/caps/allowlist/flatten. |
| Typed positions reader | ✅ done | `Position` model + `GatewayClient.get_positions` / `_to_positions`. |
| Dry-run rebalancer + verify against paper | ✅ done | `scripts/rebalance.py` (dry-run default, `--execute` guarded). Verified: reads real paper acct ($100k equity), plans 55 equal-weight buys + flattens stray BTC/USD, deterministic idempotent clientOrderIds. |
| Drawdown governor (halt −10% / flatten −15%) | ✅ done | `application/governor.py` pure + 5 tests; peak persisted across ticks in a state file; integrated into the tick. |
| Kill switch (cancel-all + flatten) | ✅ done | `GatewayClient.cancel_all_orders` + `close_position`; `--kill` mode. Dry-run verified. |
| Scheduled multi-day loop | ✅ done | `--loop SECS` mode in `scripts/rebalance.py` (re-reads account/positions each tick, governor-gated). Deploy via a long-running process / docker; Ctrl-C to stop. |
| Dry-run verify governor + kill | ✅ done | Verified against paper: dd 0.0% [normal], 56 orders; kill dry-run reports flatten intent. |
| `--execute` a real paper rebalance | ✅ done (2026-07-12) | 54/56 accepted + queued (market closed Sun → fill Mon open; ~$97k buying power reserved). 2 failures → follow-ups below. |
| Fix non-fractionable + crypto orders | ✅ done | Fractionable→notional, non-fractionable→whole-share qty (`get_asset` fractionability); strays closed via `close_position`. Only HON is non-fractionable in the universe. |
| Sparing capital use ($300k paper) | ✅ done | `CAPITAL_BUDGET` (default $30k) caps deployed dollars; deploy = min(equity, budget). Dry-run: $545/name × 55 = ~$30k, leaving ~$270k headroom. |
| Cancel first-execute's queued orders | ✅ done | Cancelled (unfilled); buying power restored $302k → $400k. Clean slate for the sparing book. |
| Fix idempotency scope (unique rebalance id) | ✅ done | Fixed literal `beta-baseline` id made re-runs replay prior/cancelled orders (place nothing). Now `bb-{UTC timestamp}` per rebalance — fresh clientOrderIds across runs, still deterministic within a run. |
| Re-execute the corrected sparing book | ✅ done (2026-07-12) | 55 orders (54 buys + 1 NVDA trim), **0 replays, 0 failures**, ~$29.3k reserved (sparing), HON→qty 2, BTC/USD closed. Queued for Monday's open. |
| **Verify fills at Monday open** | ✅ done (2026-07-13) | Book fully materialized: **55/55 names filled, 0 open orders**, invested $29,854 (~$30k budget), per-name min $443 / median $545 / max $573, NVDA trimmed $832→$530, HON = 2 whole shares, no strays. On-target equal-weight beta book, live on paper. |
| Journal orders + decisions | ✅ done (2026-08-01) | `RebalanceJournal` (`infrastructure/journal.py`) + `rebalance_ticks`/`rebalance_orders` tables (`db.py`); one row per tick (dry runs + governor verdicts included), one per placed/failed order; journal failures warn, never crash the loop. |
| Enable `--loop` for the multi-day run | ✅ done (2026-08-01) | `beta-rebalancer` compose service (orchestrator image + `COPY scripts`), `--execute --loop 21600`, `PYTHONUNBUFFERED=1`, peak state on a `beta-state` volume. `restart: on-failure` + paper-assert exits 1: gateway-down retries, **governor flatten exits 0 and stays down** (resume is a human decision). Verified live: first two ticks journaled (equity $100,129, dd 0.0%, 0 orders — book within band). |

## Deltas from plan

- Recon: `adjustment` split-fix (cycle 011) already applies to the live path — `get_bars` defaults
  to `all`, so the deployment gets split-adjusted bars for free.
- Portfolio vol-target implemented at the **basket** level (equal-weight index realized vol → one
  gross multiplier), not per-name — simpler and matches "delever the whole book in turbulence."
- Dry-run surfaced a stray **BTC/USD** paper position; the planner correctly flattens out-of-universe
  holdings (target 0). Confirms the allowlist-flatten behavior on real data.
- Paper account has **$400k buying power vs $100k equity** (margin enabled); the aggregate buy cap
  keys off buying power × 0.95, and gross exposure keys off equity, so the book stays ~1× net.
- **First execute (2026-07-12, Sunday):** 54/56 orders accepted; buying power fell ~$97k (reserved),
  confirming they queued for the next open (equities don't fill on weekends). Two failures to fix
  before the loop runs:
  1. **Non-fractionable names reject notional orders** — `HON` failed "asset is not fractionable".
     Notional (fractional-dollar) orders only work for fractionable assets. Fix: for a
     non-fractionable name, place a whole-share `qty = floor(target_notional / price)` order (needs
     a price, i.e. the latest close or snapshot), or drop it from the allowlist. Several large caps
     (BRK, some industrials) are non-fractionable.
  2. **Crypto sell via notional fails schema** — flattening `BTC/USD` by notional errored; crypto
     mutations want `qty`. The stray crypto position is out-of-universe anyway; either close it via
     `close_position` (the kill path already does) or handle crypto legs by qty. Low priority (a
     $27 stray).
  Neither blocks the equity book (54 large caps queued); both should be fixed before enabling
  `--loop` so a non-fractionable name isn't retried-and-rejected every tick.
- **Idempotency-scope bug (found on the sparing re-execute):** a fixed literal `rebalance_id`
  ("beta-baseline") gives every rebalance the SAME `clientOrderId`s. After cancelling the first
  book and re-executing, 53/55 orders came back as `idempotentReplay=true` (replaying the cancelled
  orders) and placed nothing — only the 2 genuinely-new ids (NVDA sell, HON qty) landed. Idempotency
  is meant to be *within* one rebalance (retry-safe), not across rebalances. Fix: `rebalance_id =
  bb-{UTC YYYYMMDDHHMMSS}`, unique per tick. After the fix + a clean cancel, the re-execute placed
  all 55 with 0 replays / 0 failures. Lesson: the idempotency key must derive from a *per-run*
  identity (workflow instance / timestamp), never a constant — exactly the guide's
  `{workflowInstanceId}-{step}` rule.
