---
tags: [contract, trade-side]
updated: 2026-12-20
status: final
---

# Kill switch

**Status:** final for the record. What else switching it on does (for example cancelling working entry orders) is decided in step 5; standing stops are never cancelled by it, because they protect open positions.

## Purpose

One action in the [[Approval app]] that stops all new proposals and orders ([[Risk rules]]). It's stored as a list of changes, so you can see when it was switched and why.

## Arrows

- [[Approval app]] → [[Opinion store]] ("decisions, kill switch", added in step 2, D-031), read by the [[Portfolio manager]] run, the [[Trade engine]] and the send step

## Who writes, who reads

- **Writes:** the Approval app, when you switch it. Later, possibly a loss-limit check (step 6, see [[Open questions and gaps]]).
- **Reads:** the tick (doesn't run the Portfolio manager while `on`), the Trade engine (rejects every `price_trade` and `reprice` with the `kill_switch` check), the confirm run (sends nothing while `on`).

## Rules

- **The current state is the latest change.** With no rows, it's `off`.
- **Fails closed:** if the state can't be read, it's treated as `on`.

## Fields (`kill_switch_changes`, append-only)

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `change_id` | text, key | code | `ks_` ID |
| `state` | text | you | `on` or `off` |
| `reason` | text | you or code | e.g. `travelling, no trades this week` |
| `by` | text | code | `you` or `loss_limit` |
| `at` | UTC timestamp | code | |
| `run_id` | text | code | the Approval app run |

## Example

```json
{
  "change_id": "ks_01MAD4QYA0MF2KDPB0NR5YHCF0",
  "state": "on",
  "reason": "Away until Jan 4; no new trades.",
  "by": "you",
  "at": "2026-12-21T20:30:00Z",
  "run_id": "run_01MAD4QYA05G59S2S1KKE59RMZ"
}
```

Related: [[Contracts index]], [[Approval app]], [[Risk rules]]
