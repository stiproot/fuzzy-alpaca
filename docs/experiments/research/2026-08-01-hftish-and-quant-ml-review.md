# Research: review of `example-hftish` and `Awesome-Quant-Machine-Learning-Trading` (2026-08-01)

*Reviews of two local clones — `~/code/trading/example-hftish` (Alpaca's order-book-imbalance
example bot) and `~/code/trading/Awesome-Quant-Machine-Learning-Trading` (curated ML-for-trading
resource list) — judged against the fuzzy-alpaca gate, Alpaca execution, the daily-bar harness,
and the standing kill list. Feeds [the backlog](../backlog.md). Per the core principle, nothing
here is accepted on its claims; anything promoted would enter as a pre-registered experiment.
**Outcome: zero new gated candidates — one infrastructure idea, two families onto the declined
list.** A clean "nothing to leverage" is a result, not a failure of the review.*

## 1. `example-hftish` — order-book imbalance scalper (Alpaca official example)

**What it is.** One ~260-line script (`tick_taker.py`, ~2019): stream quotes for a single
high-volume stock; when the spread sits at exactly 1¢ and a ≥100-share trade prints at the
ask/bid with book imbalance ≥1.8×, chase it with a 100-share limit order (IOC approximated by
submit-then-cancel), tracking pending/partial fills off the `trade_updates` stream. Based on
Shen (2015), order-book imbalance.

**As a strategy: declined, structurally.** Three independent kills, any one sufficient:

1. **Cannot be gated.** Our binding rule is walk-forward validation before money, and this needs
   historical *tick/quote* data — we have daily bars, and Alpaca's free IEX feed covers only a
   small single-digit-percent slice of consolidated volume, so even live quotes under-represent
   the book the signal reads. An ungate-able strategy never trades here, whatever its merits.
2. **It's a latency game.** Penny-spread scalping competes with professional market makers on
   co-located infrastructure; at retail websocket latency the fills you win are adversely
   selected (you get filled exactly when the level breaks against you).
3. **Operationally out of scope:** hundreds of round trips/day trips PDT rules (needs $25k+
   equity dedicated), and the intraday-timing family is adjacent to our 0-for-3 daily-timing
   record with far worse cost structure.

**As code: dead.** Deprecated `alpaca-trade-api` SDK, Polygon stream names, float money
arithmetic, mutable shared state — nothing meets our conventions; nothing to port.

**The one durable idea — push-based order updates.** The bot's `trade_updates` handler
(fill/partial_fill/canceled/rejected events maintaining pending vs filled counts) is the
streaming alternative to our gateway's poll-based `get_order` loop. If a future strategy ever
needs prompt fill reaction (e.g. the earnings-premium candidate #8 exiting after reports), an
`order-updates` streaming pass-through in the gateway is the right shape — an *infrastructure*
note, not an experiment, and worthless until a gated strategy actually needs sub-tick fill
awareness. Recorded here; not queued.

## 2. `Awesome-Quant-Machine-Learning-Trading` — ML-for-trading resource list

**What it is.** A single README (~2019 vintage, lightly touched since): books, courses, videos,
~40 papers, and ~30 "Code" repos — overwhelmingly LSTM/RNN/GAN/RL price-prediction hobby
projects, most abandoned for 5+ years.

**Triage.**

- **The code list: declined wholesale.** LSTM-predicts-prices and RL-agent-learns-to-trade
  repos are the textbook overfit class — in-sample curve-fitting, no cost model, no OOS
  validation, unmaintained. Our own base-rate note (Quantopian: backtest Sharpe barely predicts
  live, R² < 0.025 over 888 algos) is precisely about this population. Nothing meets the bar of
  "claimed result worth spending a cycle to refute."
- **ML-predicts-returns as a family: declined for now, with a recorded re-entry trigger.** After
  15 cycles, no *linear/simple* signal in prices, fundamentals, news, or on-chain data has shown
  edge on our universe; fitting higher-capacity models on the same feature sets multiplies the
  multiple-testing problem without new information. López de Prado's own "10 Reasons Most ML
  Funds Fail" ([SSRN 3104816](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3104816)) —
  the list's star item — argues the failure is structural (non-stationarity, backtest
  overfitting, tiny effective sample sizes). **Re-entry trigger:** revisit ML only in de Prado's
  *meta* role (bet sizing / regime classification *on top of* a proven signal) once we have ≥1
  gate-passing alpha sleeve to size — never as a primary return predictor on features we've
  already refuted.
- **The skeptic's shelf: already load-bearing here.** The genuinely good content — de Prado
  (deflated Sharpe, backtest overfitting), Aronson's *Evidence-Based Technical Analysis* — is
  the intellectual basis of rules this repo already enforces (pre-registration, trial counting,
  the gate itself). Nothing new to adopt; useful citations when explaining *why* the gate is
  strict.

## What changes

- Backlog researched-and-declined gains: **intraday microstructure scalping** (hftish family)
  and **ML/DL price prediction on refuted feature sets** (with the meta-ML re-entry trigger).
- No new queue entries, no harness changes, no steering changes beyond the standing
  external-sources rule already in `.claude/conventions.md`.
- Gateway wishlist note (not queued): streaming `order-updates` pass-through, only if a gated
  strategy someday needs prompt fill awareness.
