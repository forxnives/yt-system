---
tags: [contract]
updated: 2026-12-20
status: final
---

# Opinion-to-position link

**Status:** final for the position record, its events and the opinion links. The leg fields follow [[Order]] and [[Broker data]], which are draft: if step 5 changes those, the legs here change with them.

## Purpose

Our own record of each position, and which opinions it came from (D-033). IB holds legs, not strategies: a put spread is two IB positions with nothing tying them together. The position record groups the legs, ties them to the proposal, orders and fills behind them, and links the opinions, so the [[Context builder]] can flag "the reason for this trade has changed".

## Arrows

- [[Interactive Brokers]] → [[Opinion store]] (fills create and change positions)
- [[Opinion store]] → [[Context builder]] ("position links, reversals", added in step 2, D-031)

## Who writes, who reads

- **Writes:** whichever run records a fill (the confirm run or the broker sync stage), in the same transaction as the fill.
- **Reads:** the Context builder, the [[Trade engine]] (exposure, conflicts), the [[Proposal log entry]] view, the monthly review (trade results by YouTuber).

## Rules

- **A position is created from the first fill of an opening order,** never before. Its opinion links come from the proposal's `opinion_ids`.
- **Changes are events.** A partial fill, reduce, roll or close adds a `position_events` row with the legs after the change. The position's current state is its latest event. A roll keeps the same `position_id`.
- **Linked opinions are fixed at opening;** a roll may add links (`role: added_on_roll`). Links are never removed.
- **Opinion changed:** the Context builder raises `opinion_changed` when a current opinion from the same YouTuber on the same asset has `relation.type` `updates` or `reverses` and its `prior_id` chain reaches a linked opinion.
- **Reconciliation:** each Context builder run compares the open legs of our positions with IB's positions by `conid`. Differences become `reconcile_mismatch` flags. A position you open by hand at IB stays outside the system and shows up as unmatched.

## Position (`positions`)

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `position_id` | text, key | code | `pos_` ID |
| `account` | text | code | `paper` or `live` |
| `asset` | text | code | the underlying |
| `strategy` | text | code | as in the [[Trade engine tool interface]] menu |
| `direction` | text | code | `bullish`, `bearish`, `neutral` |
| `opened_by_proposal_id`, `opened_by_order_id` | text | code | |
| `opened_at` | UTC timestamp | code | first fill |
| `opened_on` | session date | code | |
| `max_loss_at_open` | number | code | dollars |
| `run_id` | text | code | |

## Position events (`position_events`, append-only)

| Field | Type | Values or rules |
|---|---|---|
| `position_id` | text | |
| `event` | text | `opened`, `filled_more`, `reduced`, `rolled`, `closed`, `expired`, `assigned` |
| `order_id` | text or null | null for `expired` and `assigned` |
| `legs_after` | list | `conid`, `sec_type`, `expiry_on`, `strike`, `right`, `quantity` (signed) |
| `max_loss_after` | number | dollars; for a roll this must not exceed the value before (D-008) |
| `stop_price_after` | number or null | outright positions |
| `realised_pnl` | number or null | dollars, after commissions, for this event |
| `at` | UTC timestamp | |
| `run_id` | text | |

## Opinion links (`position_opinions`)

| Field | Type | Values or rules |
|---|---|---|
| `position_id` | text | |
| `opinion_id` | text | |
| `role` | text | `opened_on`, `added_on_roll` |
| `proposal_id` | text | the proposal that made the link |
| `linked_at` | UTC timestamp | |
| `run_id` | text | |

## Example

The gold spread, opened on Trader Nick's Dec 4 opinion and closed after his reversal.

```json
{
  "position": {
    "position_id": "pos_01M9B51QFGS5AA819X9YP98106",
    "account": "live",
    "asset": "GLD",
    "strategy": "put_credit_spread",
    "direction": "bullish",
    "opened_by_proposal_id": "pr_01M9B3D7SGF5KZNWJ47TAN9ZT2",
    "opened_by_order_id": "ord_01M9B518TRDY0YP57RCYBVN5SX",
    "opened_at": "2026-12-08T15:41:10Z",
    "opened_on": "2026-12-08",
    "max_loss_at_open": 138,
    "run_id": "run_01M9B513YG8VCD1GDJFMGT83PX"
  },
  "position_opinions": [
    { "position_id": "pos_01M9B51QFGS5AA819X9YP98106", "opinion_id": "op_01M91VSPQ0YYK596NGYA1DQ91K", "role": "opened_on", "proposal_id": "pr_01M9B3D7SGF5KZNWJ47TAN9ZT2", "linked_at": "2026-12-08T15:41:10Z", "run_id": "run_01M9B513YG8VCD1GDJFMGT83PX" }
  ],
  "position_events": [
    { "event": "opened", "order_id": "ord_01M9B518TRDY0YP57RCYBVN5SX", "max_loss_after": 138, "realised_pnl": null, "at": "2026-12-08T15:41:10Z",
      "legs_after": [ { "conid": 781203344, "sec_type": "OPT", "expiry_on": "2027-01-15", "strike": 398, "right": "P", "quantity": -1 },
                      { "conid": 781203351, "sec_type": "OPT", "expiry_on": "2027-01-15", "strike": 396, "right": "P", "quantity": 1 } ] },
    { "event": "closed", "order_id": "ord_01MACK838R35RJFJ2XBAHW0GQN", "max_loss_after": 0, "realised_pnl": 31.40, "at": "2026-12-21T15:24:31Z", "legs_after": [] }
  ]
}
```

(`position_id` and `run_id` omitted from the events for brevity.)

Related: [[Contracts index]], [[Order]], [[Opinion record]], [[Context snapshot]]
