---
tags: [reference, risk]
updated: 2026-12-19
status: draft
---

# Risk rules

Hard limits enforced by the [[Trade engine]] in code. The [[Portfolio manager]] cannot override them, and nothing that breaks them reaches the [[Approval app]].

## Starting limits

Start minimal and scale up later.

- **Max loss per trade:** $100–200.
- **Total open risk:** _to be set_ (cap on the sum of max losses across all open positions).
- **Exposure per asset:** _to be set_ (e.g. no more than N positions or $X at risk on one underlying).
- **No conflicting positions:** don't open a trade against a position already held on the same asset, unless the proposal is to close or flip it.
- **Adjustments never raise max loss.** Any roll or defensive adjustment that would increase the worst-case loss is rejected.

## By instrument

- **Options:** defined-risk only (credit spreads, iron condors, calendars). No naked short options. At this size, favour two-leg spreads: per-contract commissions eat a large share of a small four-leg credit.
- **Outright stocks, ETFs, metals:** every position has a stop-loss, and size = allowed loss ÷ distance to stop. Size to a loss somewhat below the cap at the stop, because prices can gap past a stop (weekends, news).

## Timing rules

- Avoid the first and last 15 minutes of the trading session.
- Hold off on opening short-premium trades right before a major scheduled event (Fed meeting, inflation report, earnings for that underlying).

## Operational safety

- **Kill switch** in the [[Approval app]]: stops all new proposals and orders → [[Kill switch]].
- **Stale price check:** every confirmed proposal is re-priced before sending, and isn't sent if the price has moved beyond a tolerance (D-039, set in step 5).
- _To consider:_ a daily or weekly loss limit that pauses new trades.

Related: [[Trade engine]], [[Portfolio manager]]
