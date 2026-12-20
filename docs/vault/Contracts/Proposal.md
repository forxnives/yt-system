---
tags: [contract, trade-side]
updated: 2026-12-20
status: draft
---

# Proposal

**Status:** draft. **Final now:** IDs and provenance, `account`, `snapshot_id`, `limits_in_force`, `opinion_ids`, `priced_trade_ids`, `needs_approval`, `expires_at`, and that a proposal is never edited (D-039). **Finalised in step 5** when the [[Portfolio manager]] and [[Approval app]] are designed: the action and reason-code lists, and how long a proposal stays open.

## Purpose

One thing the [[Portfolio manager]] proposes, with its reason, the opinions behind it and the exact trade priced by the [[Trade engine]]. It's what you confirm or skip.

## Arrows

- [[Portfolio manager]] → [[Approval app]] ("proposals"), through the `proposals` table (D-021)

## Who writes, who reads

- **Writes:** the Portfolio manager run, on the Mac mini. Code builds the record from the LLM's structured output; the trade itself is only ever a `px_` from the engine.
- **Reads:** the Approval app, the [[Proposal log entry]] view, the next [[Context snapshot]] (so the Portfolio manager knows what is already waiting for you).

## Rules

- **Actions.** `open`, `close`, `reduce`, `roll`, `flip` (close, then open the other way) need your approval. `hold` and `skip` are logged with their reason but never sent to you for a decision (`needs_approval: false`); the Approval app can show them in a digest.
- **"Take profit" is a `close`** with `reason_code: take_profit`. The two kinds of roll are one `roll` with a `roll_variant`.
- **A proposal can hold several priced trades, in order.** A `flip` is a close then an open. On confirm they're sent in order, and sending stops at the first one that fails its re-price or isn't sent (fails closed, D-028). Ending up flat is always safe.
- **Each priced trade passed its risk check** when proposed. A rejected `px_` can't be in `priced_trade_ids`; it can appear as the reason for a `skip`.
- **A proposal is never edited.** Your decisions and what happened are separate records ([[Proposal log entry]]).
- **After `expires_at`** it can no longer be confirmed, and the tick records it as `expired`. Starting value: the end of the session it was made in.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `proposal_id` | text, key | code | `pr_` ID |
| `run_id` | text | code | the Portfolio manager run (records model and prompt version) |
| `llm_call_id` | text | code | the [[LLM call record]] whose output this came from |
| `snapshot_id` | text | code | the [[Context snapshot]] it saw |
| `account` | text | code | `paper` or `live` |
| `action` | text | **LLM** | `open`, `close`, `reduce`, `roll`, `flip`, `hold`, `skip` |
| `reason_code` | text | **LLM** | `new_opinion`, `opinion_changed`, `take_profit`, `threatened` (near a short strike or stop), `time_exit`, `conflict`, `event_risk`, `risk_limit`, `other` |
| `roll_variant` | text or null | **LLM** | for `roll`: `untested_side`, `out_in_time` |
| `position_id` | text or null | **LLM**, checked by code | the position acted on; must be open |
| `asset` | text | code | from the position or the priced trade |
| `opinion_ids` | list of text | **LLM**, checked by code | must be in the snapshot's `opinions_in_view` |
| `youtuber_ids` | list of text | code | from the opinions |
| `reason` | text | **LLM** | plain language, a few sentences |
| `priced_trade_ids` | list of text | code | ordered `px_` IDs, all `status: ok`. Empty for `hold` and `skip` |
| `risk_summary` | object | code | from the priced trades: `max_loss`, `open_risk_before`, `open_risk_after` |
| `limits_in_force` | object | code | values with `config_commit` and `config_hash` (D-026) |
| `needs_approval` | bool | code | `false` for `hold` and `skip` |
| `expires_at` | UTC timestamp | code | |
| `created_at` | UTC timestamp | code | |

## Example

The example in [[Portfolio manager]], as data.

```json
{
  "proposal_id": "pr_01MACJ6TT8H3BV4H15G5E4G7X0",
  "run_id": "run_01MACJ5KR89Q9G8XE6SZAEAVSN",
  "llm_call_id": "llm_01MACJ5MQGTCPM5Q1NXW1RNJ47",
  "snapshot_id": "snap_01MACJ5EW0GCW8T7SWM4FV4DK7",
  "account": "live",
  "action": "close",
  "reason_code": "opinion_changed",
  "roll_variant": null,
  "position_id": "pos_01M9B51QFGS5AA819X9YP98106",
  "asset": "GLD",
  "opinion_ids": ["op_01MA5XAGNR96Q14DR9GPQY77ZX", "op_01M91VSPQ0YYK596NGYA1DQ91K"],
  "youtuber_ids": ["trader_nick"],
  "reason": "Trader Nick reversed his gold view on Dec 18 (\"I'm stepping aside on gold here…\", 45:14 in the stream). The spread is already at 58% of max profit and no other followed YouTuber holds a bullish gold view.",
  "priced_trade_ids": ["px_01MACJ62D0E65GH2BH8VGS9ZM5"],
  "risk_summary": { "max_loss": 0, "open_risk_before": 138, "open_risk_after": 0 },
  "limits_in_force": { "max_loss_per_trade": 200, "total_open_risk": null, "per_asset_risk": null, "config_commit": "4f2a9c1", "config_hash": "a91c07" },
  "needs_approval": true,
  "expires_at": "2026-12-21T21:00:00Z",
  "created_at": "2026-12-21T15:06:05Z"
}
```

Related: [[Contracts index]], [[Proposal log entry]], [[Trade engine tool interface]], [[Order]]
