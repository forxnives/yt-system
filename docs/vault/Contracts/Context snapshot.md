---
tags: [contract, trade-side]
updated: 2026-12-20
status: draft
---

# Context snapshot

**Status:** draft. **Final now:** the envelope (`snapshot_id`, `run_id`, `built_at`, `account`, `schema_version`, hash), `opinions_in_view`, `limits_in_force` and `kill_switch`. **Finalised in step 5** when the [[Context builder]] is designed, the IB API is chosen and market data subscriptions are known: the position, market and headline fields. `market.headlines` stays draft until a news source is chosen, or is dropped.

## Purpose

Everything the [[Portfolio manager]] sees in one run, apart from its own calls to the [[Trade engine]]: open positions with their flags, the opinions in view, the market, and the limits in force. The LLM reads this; it doesn't browse (D-009). It's saved and referenced by every proposal, so any decision can be reviewed against exactly what it saw (D-042).

## Arrows

- [[Context builder]] → [[Portfolio manager]] ("context")
- Built from [[Interactive Brokers]] → [[Context builder]] ([[Broker data]]) and [[Opinion store]] → [[Context builder]] ([[Opinion-to-position link]], [[Opinion record]])

## Who writes, who reads

- **Writes:** the Context builder, at the start of each Portfolio manager run on the Mac mini. One JSON document per snapshot, stored in the `snapshots` table with its SHA-256.
- **Reads:** the Portfolio manager (rendered into its prompt), the [[Approval app]] (to show context beside a proposal), you (review).

## Rules

- **One snapshot per Portfolio manager run.** Every proposal of that run references it.
- **Market data is time-stamped per item** (`as_of_at`), so a stale quote is visible.
- **Positions come from our records,** checked against IB's. Anything at IB that doesn't match a position of ours appears in `unmatched_broker_positions` with a `reconcile_mismatch` flag, and is never silently adopted.
- **Flags wake the Portfolio manager for an existing position;** a position without flags is listed but needs no proposal.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `schema_version` | integer | code | `1` |
| `snapshot_id` | text, key | code | `snap_` ID |
| `run_id` | text | code | the Context builder run |
| `built_at` | UTC timestamp | code | |
| `account` | text | code | `paper` or `live` (D-026) |
| `account_summary` | object | code | `net_liquidation`, `cash`, `buying_power`, `as_of_at` (from [[Broker data]]) |
| `kill_switch` | text | code | `on` or `off`. When `on`, the Portfolio manager isn't run at all; the field is recorded for completeness ([[Kill switch]]) |
| `limits_in_force` | object | code | the risk limits from config at build time, with `config_commit` and `config_hash` |
| `open_risk_total` | number | code | sum of `max_loss` across open positions |
| `positions` | list | code | our open positions |
| `positions[].position_id` | text | code | `pos_` ID |
| `positions[].asset`, `strategy`, `direction` | text | code | from the position record |
| `positions[].legs_summary` | text | code | e.g. `-1 GLD 2027-01-15 398P / +1 396P` |
| `positions[].opinion_ids` | list of text | code | linked opinions ([[Opinion-to-position link]]) |
| `positions[].opened_on` | session date | code | |
| `positions[].max_loss`, `max_profit` | number | code | dollars, as at open (after any roll) |
| `positions[].unrealised_pnl` | number | code | dollars |
| `positions[].pct_of_max_profit` | number or null | code | for credit trades |
| `positions[].expiry_on` | session date or null | code | nearest expiry |
| `positions[].dte_calendar_days` | integer or null | code | calendar days to `expiry_on` |
| `positions[].underlying_last` | number | code | |
| `positions[].distance_to_short_strike_pct` | number or null | code | |
| `positions[].stop_price`, `distance_to_stop_pct` | number or null | code | outright positions |
| `flags` | list | code | |
| `flags[].kind` | text | code | `near_short_strike`, `near_stop`, `low_dte`, `profit_target`, `opinion_changed`, `reconcile_mismatch` |
| `flags[].position_id` | text or null | code | |
| `flags[].opinion_id` | text or null | code | for `opinion_changed`: the new opinion |
| `flags[].detail` | text | code | short, human-readable |
| `opinions_in_view` | list | code | the opinions shown to the Portfolio manager |
| `opinions_in_view[].opinion_id` | text | code | full records are rendered from the [[Opinion record]] |
| `opinions_in_view[].why` | text | code | `new` (since the last completed run), `changes_held` (updates or reverses one behind a position), `backing_position` |
| `track_records` | list | code | latest `forward` and `hold_out` [[Track record]] IDs and hit rates per followed YouTuber |
| `unmatched_broker_positions` | list | code | IB positions with no matching position of ours |
| `market.vix` | object | code | `value`, `as_of_at` |
| `market.assets` | list | code | per asset in view: `asset`, `last`, `iv_rank`, `iv_rank_source`, `as_of_at`. Draft: depends on subscriptions |
| `market.events` | list | code | `kind` (`fomc`, `cpi`, `jobs`, `earnings`, …), `on` (session date), `at` (UTC timestamp, if known), `asset` (for earnings). Source decided in step 5 |
| `market.session` | object | code | `session_on`, `is_open`, `open_at`, `close_at`, `minutes_to_close`, `in_open_close_buffer` (the first or last 15 minutes), from the shared calendar |
| `market.headlines` | list | code | **Draft.** `at`, `source`, `title`, `url`. Empty until a news source is chosen |

## Example (shortened)

Monday morning after Trader Nick's reversal on gold.

```json
{
  "schema_version": 1,
  "snapshot_id": "snap_01MACJ5EW0GCW8T7SWM4FV4DK7",
  "run_id": "run_01MACJ4X9G3FCH26W14WMCHWYF",
  "built_at": "2026-12-21T15:05:20Z",
  "account": "live",
  "account_summary": { "net_liquidation": 10412.55, "cash": 9870.10, "buying_power": 9512.00, "as_of_at": "2026-12-21T15:05:08Z" },
  "kill_switch": "off",
  "limits_in_force": { "max_loss_per_trade": 200, "total_open_risk": null, "per_asset_risk": null, "config_commit": "4f2a9c1", "config_hash": "a91c07" },
  "open_risk_total": 138,
  "positions": [
    {
      "position_id": "pos_01M9B51QFGS5AA819X9YP98106",
      "asset": "GLD", "strategy": "put_credit_spread", "direction": "bullish",
      "legs_summary": "-1 GLD 2027-01-15 398P / +1 396P",
      "opinion_ids": ["op_01M91VSPQ0YYK596NGYA1DQ91K"],
      "opened_on": "2026-12-08",
      "max_loss": 138, "max_profit": 62,
      "unrealised_pnl": 36, "pct_of_max_profit": 58,
      "expiry_on": "2027-01-15", "dte_calendar_days": 25,
      "underlying_last": 405.10, "distance_to_short_strike_pct": 1.75,
      "stop_price": null, "distance_to_stop_pct": null
    }
  ],
  "flags": [
    { "kind": "opinion_changed", "position_id": "pos_01M9B51QFGS5AA819X9YP98106", "opinion_id": "op_01MA5XAGNR96Q14DR9GPQY77ZX", "detail": "trader_nick reversed GLD bullish → bearish on 2026-12-18" },
    { "kind": "profit_target", "position_id": "pos_01M9B51QFGS5AA819X9YP98106", "opinion_id": null, "detail": "58% of max profit (target 50%)" }
  ],
  "opinions_in_view": [
    { "opinion_id": "op_01MA5XAGNR96Q14DR9GPQY77ZX", "why": "changes_held" },
    { "opinion_id": "op_01M91VSPQ0YYK596NGYA1DQ91K", "why": "backing_position" }
  ],
  "track_records": [
    { "youtuber_id": "trader_nick", "hold_out": "trk_01M8N70700K2W8XQ0D7HNB3TCR", "hold_out_hit_rate_pct": 59.0, "forward": null }
  ],
  "unmatched_broker_positions": [],
  "market": {
    "vix": { "value": 17.8, "as_of_at": "2026-12-21T15:05:10Z" },
    "assets": [ { "asset": "GLD", "last": 405.10, "iv_rank": 34, "iv_rank_source": "ib_52w", "as_of_at": "2026-12-21T15:05:11Z" } ],
    "events": [
      { "kind": "cpi", "on": "2027-01-13", "at": "2027-01-13T13:30:00Z", "asset": null },
      { "kind": "fomc", "on": "2027-01-27", "at": "2027-01-27T19:00:00Z", "asset": null }
    ],
    "session": { "session_on": "2026-12-21", "is_open": true, "open_at": "2026-12-21T14:30:00Z", "close_at": "2026-12-21T21:00:00Z", "minutes_to_close": 354, "in_open_close_buffer": false },
    "headlines": []
  }
}
```

Numbers and event dates are illustrative.

Related: [[Contracts index]], [[Context builder]], [[Proposal]], [[Broker data]]
