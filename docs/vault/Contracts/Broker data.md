---
tags: [contract, trade-side]
updated: 2026-12-20
status: draft
---

# Broker data

**Status:** draft. **Final now:** only the `broker` package talks to IB (D-020); it returns these broker-neutral objects, with UTC timestamps and session dates, never IB's own types. **Finalised in step 5** once the IB API is chosen and market data subscriptions are known (step 3): which fields are actually available (greeks, IV, IV rank), whether quotes are real-time or delayed, and whether IB is also the [[Daily price bar]] source.

## Purpose

What the rest of the system can ask the broker: quotes, option chains, positions, account balances, and order status and executions. These are in-memory results, not stored records; what matters from them is stored by the caller (in a priced trade, a snapshot, order events, fills).

## Arrows

- [[Interactive Brokers]] → [[Trade engine]] ("prices, option chains")
- [[Interactive Brokers]] → [[Context builder]] ("positions, prices")
- [[Interactive Brokers]] → [[Opinion store]] ("fills, order status"): the order-status and execution calls, stored as described in [[Order]]

## Who writes, who reads

- **Produces:** the `broker` package on the Mac mini, through IB Gateway on the same machine.
- **Reads:** the Trade engine, the Context builder, the broker sync stage, the price-fetch stage (if IB is the price source).

## Rules

- **Every result carries `as_of_at`** and whether it is `delayed`. Callers decide what's too old (e.g. the trade engine's `quote_fresh` check).
- **Errors are raised, never papered over.** No cached or guessed value is returned in place of a failed call; on the trade side that means no proposal and no order (D-028).
- **Contracts are identified by IB `conid`** plus our readable fields.

## Objects

**Quote**

| Field | Type | Values or rules |
|---|---|---|
| `conid` | integer | |
| `asset_id` | text or null | ours, when it's an underlying in [[Reference data]] |
| `bid`, `ask`, `last`, `mark` | number or null | |
| `delayed` | bool | |
| `as_of_at` | UTC timestamp | |

**Option chain** for one underlying

| Field | Type | Values or rules |
|---|---|---|
| `asset_id` | text | |
| `underlying` | Quote | |
| `expiries` | list of session date | |
| `contracts` | list | per contract: `conid`, `expiry_on`, `strike`, `right`, `bid`, `ask`, `iv`, `delta`, `theta`, `vega`, `open_interest` (any may be null, **draft**: depends on subscriptions), `as_of_at` |

**Broker position**

| Field | Type | Values or rules |
|---|---|---|
| `account` | text | IB account ID |
| `conid` | integer | |
| `sec_type`, `symbol`, `expiry_on`, `strike`, `right` | | as applicable |
| `quantity` | number | signed: negative = short |
| `avg_cost` | number | |
| `market_price`, `market_value`, `unrealised_pnl` | number or null | |
| `as_of_at` | UTC timestamp | |

**Account summary:** `account`, `net_liquidation`, `cash`, `buying_power`, `maintenance_margin`, `as_of_at`.

**Order status** and **execution:** the fields stored in `order_events` and `fills` ([[Order]]), plus `order_ref`, which links them to our `order_id`.

**Daily bars** (only if IB is the price source): the fields of [[Daily price bar]].

## Example: a broker position

```json
{
  "account": "U0000000",
  "conid": 781203344,
  "sec_type": "OPT",
  "symbol": "GLD",
  "expiry_on": "2027-01-15",
  "strike": 398,
  "right": "P",
  "quantity": -1,
  "avg_cost": 81.30,
  "market_price": 0.41,
  "market_value": -41.00,
  "unrealised_pnl": 40.30,
  "as_of_at": "2026-12-21T15:05:08Z"
}
```

Values are illustrative.

Related: [[Contracts index]], [[Interactive Brokers]], [[Order]], [[Context snapshot]]
