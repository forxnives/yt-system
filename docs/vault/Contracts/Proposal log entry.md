---
tags: [contract, trade-side]
updated: 2026-12-20
status: final
---

# Proposal log entry

**Status:** final. The decision record doesn't depend on the IB API; `channel` lists the Approval app forms still being considered and gains the chosen one in step 5.

## Purpose

The audit trail of one [[Proposal]]: what the [[Portfolio manager]] saw, what it proposed, what you decided, what was sent and what came of it. It's a **view** that joins records which are each written once:

1. the [[Proposal]] (with its `snapshot_id`, `limits_in_force` and `account`)
2. the [[Context snapshot]]
3. one or more **decision records** (`dec_`, defined here)
4. the re-priced trades ([[Trade engine tool interface]]), [[Order]]s, order events and fills
5. the resulting position ([[Opinion-to-position link]])

Nothing in the log is edited. A proposal can have more than one decision: for example, you confirm, the re-price finds the price has moved too far, it isn't sent, and you confirm again at the new price.

## Arrows

- [[Approval app]] → [[Opinion store]] ("decisions", added in step 2, D-031)
- The return side of [[Portfolio manager]] → [[Approval app]]

## Who writes, who reads

- **Writes:** the Approval app writes decisions; the tick writes `expired` decisions.
- **Reads:** you (review), the monthly review, the next [[Context snapshot]] (pending proposals), tax records (step 6).

## Decision record (`dec_`)

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `decision_id` | text, key | code | `dec_` ID |
| `proposal_id` | text | code | |
| `decision` | text | you, or code for `expired` | `confirm`, `skip`, `expired` |
| `note` | text or null | you | optional, e.g. why you skipped |
| `channel` | text | code | where you decided: `web`, `telegram`, `cli` (provisional list, step 5) |
| `decided_at` | UTC timestamp | code | |
| `run_id` | text | code | the Approval app run (for `confirm`, the confirm → re-price → send run) |
| `result` | object or null | code | for `confirm` only, written **once** at the end of the same run. Null if the run died before finishing; the [[Order]] rows then show what happened |
| `result.status` | text | code | `sent`, `not_sent` |
| `result.reason` | text or null | code | when `not_sent`: `price_moved`, `risk_check_failed`, `kill_switch`, `expired`, `no_quote`, `send_error` |
| `result.repriced_trade_ids` | list of text | code | the `px_` from `reprice`, in order |
| `result.order_ids` | list of text | code | the `ord_` IDs sent |
| `result.finished_at` | UTC timestamp | code | |

`result` is the one field filled after the row is first written (write-once), so the decision itself is on record before anything is sent.

## Rules

- **Re-price on every confirm** (D-021). The re-priced trade must pass the risk check and stay within a price tolerance (config, set in step 5) of the proposed one, or nothing is sent.
- **Skip notes** go in `note`, so the monthly review can see why you passed.
- **One open decision at a time.** The Approval app won't accept a second confirm while a confirm run for the same proposal is still in progress.

## Example: the decision on the gold close

```json
{
  "decision_id": "dec_01MACK7ZBRWBHP1G201CYFW6VZ",
  "proposal_id": "pr_01MACJ6TT8H3BV4H15G5E4G7X0",
  "decision": "confirm",
  "note": null,
  "channel": "web",
  "decided_at": "2026-12-21T15:24:11Z",
  "run_id": "run_01MACK7YCGNTH82F7AG3BCKKDJ",
  "result": {
    "status": "sent",
    "reason": null,
    "repriced_trade_ids": ["px_01MACK81A8SKDENC8SP3804GVA"],
    "order_ids": ["ord_01MACK838R35RJFJ2XBAHW0GQN"],
    "finished_at": "2026-12-21T15:24:17Z"
  }
}
```

### The whole entry, as the log view shows it

| | |
|---|---|
| Proposal | `pr_01MACJ6T…` close GLD put spread, reason `opinion_changed`, made 10:06 ET |
| Saw | `snap_01MACJ5E…` (flags: opinion changed, 58% of max profit) |
| Opinions | Trader Nick, Dec 18, bearish GLD (reverses Dec 4 bullish) |
| Limits | max loss per trade $200, config `4f2a9c1`, live account |
| Decision | confirm at 10:24 ET, via web |
| Re-priced | `px_01MACK81…` debit 0.28 (was 0.27), within tolerance |
| Order | `ord_01MACK83…` filled 1 at 0.28 at 10:24:31 ET |
| Position | `pos_01M9B51Q…` closed, realised +$31.40 after commissions |

Related: [[Contracts index]], [[Proposal]], [[Order]], [[Approval app]]
