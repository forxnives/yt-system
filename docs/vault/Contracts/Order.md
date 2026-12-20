---
tags: [contract, trade-side]
updated: 2026-12-20
status: draft
---

# Order

**Status:** draft. **Final now:** this is our own broker-neutral record (D-032); `order_id` is sent to IB as the order reference and checked before any re-send (D-028); stops on outright positions are standing orders at IB (D-019); order events and fills are append-only. **Finalised in step 5** once the IB API is chosen: the status values (mapped from IB's), how a spread goes to IB (a combo order or legs), and how a stop is attached. That mapping lives only in the `broker` package (D-020), so the API choice changes the mapping, not this record.

## Purpose

What we send to the broker after you confirm, and what the broker tells us back: status changes and fills. Fills are what turn a confirmed proposal into a position ([[Opinion-to-position link]]).

## Arrows

- [[Approval app]] → [[Interactive Brokers]] ("confirmed orders")
- [[Interactive Brokers]] → [[Opinion store]] ("fills, order status", added in step 2, D-031)

## Who writes, who reads

- **Writes:** the Approval app's confirm run writes the order row **before** sending, then calls `broker`. Order events and fills are written by whichever run hears from IB: the confirm run (it waits briefly for a fill) or the tick's broker sync stage, which fetches open orders and executions every run.
- **Reads:** `broker` (to send), the [[Proposal log entry]] view, the [[Context builder]] (positions), tax records (step 6).

## Rules

- **Written before sending.** If the send times out, the order exists with `status: unknown`, and the next sync looks it up at IB by `order_ref` before anything is re-sent. Orders are never re-sent automatically (D-028).
- **One order per priced trade.** A [[Proposal]] with two priced trades (a flip) gives two orders, sent in `sequence` order.
- **Limit orders only** for entries and exits to start. Outright positions carry an attached stop that lives at IB as a standing order (`GTC`), so it protects the position even if the Mac mini is down (D-019).
- **Our sign convention:** `limit_price` positive = debit paid, negative = credit received, per unit, as in the priced trade. `broker` converts to IB's convention.

## Order fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `order_id` | text, key | code | `ord_` ID; also sent to IB as `order_ref` |
| `proposal_id`, `decision_id` | text | code | |
| `priced_trade_id` | text | code | the re-priced `px_` this order sends |
| `position_id` | text or null | code | the position closed, reduced or rolled. Null for an opening order: the position is created from its first fill |
| `account` | text | code | `paper` or `live` |
| `sequence` | integer | code | 1, 2… within the proposal |
| `legs` | list | code | as in the priced trade: `asset_id`, `sec_type`, `conid`, `expiry_on`, `strike`, `right`, `side`, `ratio` |
| `quantity` | integer | code | |
| `order_type` | text | code | `LMT` |
| `limit_price` | number | code | |
| `time_in_force` | text | code | `DAY` |
| `attached_stop` | object or null | code | outright positions: `stop_price`, `time_in_force: GTC` |
| `outside_regular_hours` | bool | code | `false` |
| `created_at` | UTC timestamp | code | |
| `sent_at` | UTC timestamp or null | code | write-once, when `broker` returns |
| `ib_order_id`, `ib_perm_id` | integer or null | code | outside IDs, write-once, as IB assigns them |
| `run_id` | text | code | the confirm run |

## Order events (`order_events`, append-only)

| Field | Type | Values or rules |
|---|---|---|
| `order_id` | text | |
| `at` | UTC timestamp | when IB reported it |
| `status` | text | **Draft list:** `sent`, `submitted`, `partially_filled`, `filled`, `cancelled`, `rejected`, `unknown` |
| `filled_qty`, `remaining_qty` | integer | |
| `avg_fill_price` | number or null | our sign convention |
| `message` | text or null | IB's text, e.g. a rejection reason |
| `run_id` | text | |

The order's current status is its latest event.

## Fills (`fills`, append-only)

| Field | Type | Values or rules |
|---|---|---|
| `exec_id` | text, key | IB execution ID, as given |
| `order_id` | text | matched by `order_ref` |
| `conid` | integer | the leg filled |
| `side` | text | `BUY` / `SELL` |
| `quantity` | integer | |
| `price` | number | per unit, as IB reports it for that leg |
| `commission` | number | dollars |
| `at` | UTC timestamp | execution time |
| `run_id` | text | |

## Example

```json
{
  "order_id": "ord_01MACK838R35RJFJ2XBAHW0GQN",
  "proposal_id": "pr_01MACJ6TT8H3BV4H15G5E4G7X0",
  "decision_id": "dec_01MACK7ZBRWBHP1G201CYFW6VZ",
  "priced_trade_id": "px_01MACK81A8SKDENC8SP3804GVA",
  "position_id": "pos_01M9B51QFGS5AA819X9YP98106",
  "account": "live",
  "sequence": 1,
  "legs": [
    { "asset_id": "GLD", "sec_type": "OPT", "conid": 781203344, "expiry_on": "2027-01-15", "strike": 398, "right": "P", "side": "BUY", "ratio": 1 },
    { "asset_id": "GLD", "sec_type": "OPT", "conid": 781203351, "expiry_on": "2027-01-15", "strike": 396, "right": "P", "side": "SELL", "ratio": 1 }
  ],
  "quantity": 1,
  "order_type": "LMT",
  "limit_price": 0.28,
  "time_in_force": "DAY",
  "attached_stop": null,
  "outside_regular_hours": false,
  "created_at": "2026-12-21T15:24:15Z",
  "sent_at": "2026-12-21T15:24:16Z",
  "ib_order_id": 1187,
  "ib_perm_id": 2093384511,
  "run_id": "run_01MACK7YCGNTH82F7AG3BCKKDJ"
}
```

Then, in `order_events`: `submitted` at 15:24:16Z, `filled` (1, avg 0.28) at 15:24:31Z; and in `fills`, one row per leg with IB's execution IDs. IDs and prices are illustrative.

Related: [[Contracts index]], [[Proposal log entry]], [[Broker data]], [[Opinion-to-position link]]
