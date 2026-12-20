---
tags: [contract, schema]
updated: 2026-12-20
status: final
---

# Opinion record

**Status:** final. Moved here from `Reference/Opinion schema` in step 2 and brought in line with D-024 and D-025 (changes listed at the end).

An opinion is a record with a strict, fixed shape. It is the contract between the LLM side and the code side: the [[Opinion extractor]] fills it, code validates it, and the [[Scorer]] and [[Portfolio manager]] read it. Anything that doesn't fit is rejected, not guessed at (D-003).

## Arrows

- [[Opinion extractor]] → [[Opinion store]]
- [[Opinion store]] → [[Portfolio manager]] (new opinions and reversals, followed YouTubers only, current extractions only)
- [[Opinion store]] ↔ [[Scorer]] (opinions in)
- [[Opinion store]] → [[Context builder]] (reversal of an opinion behind a position)

## Who writes, who reads

- **Writes:** the extractor stage, on the Mac mini, in `opinions`. The LLM proposes the interpreted fields; code fills the rest, validates, and writes the record together with its [[Extraction record]] in one transaction.
- **Reads:** Scorer, Portfolio manager, Context builder, [[Approval app]] (quote and video link).

## Rules the shape must satisfy

1. **Gradable.** Every opinion is a claim that can turn out true or false: an asset, a direction, a time window and a starting price. "Gold looks interesting" is no opinion.
2. **Fixed lists of values, not free text,** wherever code acts on the field.
3. **Split by who fills what.** The LLM fills only what needs interpretation. Code fills anything it can look up or compute (prices, timestamps, offsets, IDs, expiry), so the LLM can't get a number wrong.
4. **Immutable.** A changed view is a new record with `relation` `updates` or `reverses` (D-004). Grades live in the [[Grade record]].
5. **Only current extractions count.** Readers use the opinions of the current extraction of each transcript ([[Extraction record]]); superseded ones are kept for audit.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `opinion_id` | text, key | code | `op_` ID |
| `run_id` | text | code | the extractor run |
| `extraction_id` | text | code | the [[Extraction record]] it belongs to |
| `llm_call_id` | text | code | the [[LLM call record]] that produced it |
| `youtuber_id` | text | code | the tracked YouTuber whose speaker label is on the cited segment ([[Transcript file]]). Must be the YouTuber being extracted, or the candidate is rejected (`wrong_speaker`) |
| `source.video_id`, `source.channel_id` | text | code | from the [[Video record]] |
| `source.transcript_id` | text | code | the `tr_` transcript |
| `source.segment_index` | integer | **LLM** | the transcript segment (`segments[].i`) where the quote starts |
| `source.quote` | text | **LLM** | the exact words. Code checks it occurs in the cited segment or the next two segments by the same speaker, ignoring case, punctuation and spacing; otherwise rejected (`quote_not_found`) |
| `source.timestamp_sec` | number | code | `start_sec` of the cited segment |
| `asset` | text | **LLM** | an `asset_id` from [[Reference data]]. No match means rejected as `unmatched_asset`, which feeds the review pile |
| `asset_phrase` | text | **LLM** | the words used for it, e.g. `gold`, `the dollar` |
| `direction` | text | **LLM** | `bullish`, `bearish`, `neutral_range` |
| `conviction` | integer | **LLM** | `1` mentioned, `2` stated clearly, `3` pounding the table |
| `horizon` | text | **LLM** | `days`, `weeks`, `months`, `quarters` |
| `path` | text or null | **LLM** | `grind`, `sharp_move`, `range_bound`, `chop_then_move` |
| `vol_view` | text or null | **LLM** | `options_cheap`, `options_expensive` |
| `catalyst` | text or null | **LLM** | short label of a named event, e.g. `FOMC Jan 27` |
| `levels.target` | number or null | **LLM** | only if stated, and only in the asset's own price units |
| `levels.invalidation` | number or null | **LLM** | same rule. A level stated on another instrument (DXY when the asset is UUP) stays in the quote only |
| `levels.entry_zone` | text or null | **LLM** | short words, e.g. `dips`, `under 400` |
| `condition` | text or null | **LLM** | e.g. `if it breaks 420`. Stored, not graded in the first version |
| `relation.type` | text | **LLM** | `new`, `reaffirms`, `updates`, `reverses` |
| `relation.prior_id` | text or null | **LLM** | null for `new`; otherwise an earlier current opinion of the same YouTuber on the same asset, from those shown to the LLM. Otherwise rejected (`invalid_relation`) |
| `said_at` | UTC timestamp | code | `actual_start_at` + `timestamp_sec` for a `was_live` video, otherwise `published_at` ([[Video record]]). Truncated to the second |
| `said_at_basis` | text | code | `stream_start_plus_offset` or `publish_time` |
| `ref_price` | number | code | close of `ref_price_on` for `asset`, from the [[Daily price bar]]s |
| `ref_price_on` | session date | code | the last session whose close is before `said_at`. Uses only prices known when it was said, and needs only daily bars |
| `horizon_days` | integer (trading days) | code | from config at the time: `days` 5, `weeks` 20, `months` 60, `quarters` 120 (to be tuned). Stored, so tuning later doesn't change old records |
| `expires_on` | session date | code | `horizon_days` sessions after `ref_price_on`, by the shared exchange calendar |
| `created_at` | UTC timestamp | code | |

**What "new" means for the portfolio manager:** opinions created since its last completed run, from followed YouTubers, in current extractions, whose `expires_on` hasn't passed. Which of them it was shown is recorded in the [[Context snapshot]].

## Example

The reversal behind the example proposal in [[Portfolio manager]]. Trader Nick had been bullish on gold since Dec 4 (`op_01M91VSP…`).

```json
{
  "opinion_id": "op_01MA5XAGNR96Q14DR9GPQY77ZX",
  "run_id": "run_01MA5X9KC8P1XPA7Z3DJ8FSSZ5",
  "extraction_id": "ext_01MA5XAHN0E0ZBGJ09TQM83XSS",
  "llm_call_id": "llm_01MA5X9PA0SS6YS3C4DWA7N360",
  "youtuber_id": "trader_nick",
  "source": {
    "video_id": "Xk3pR8vLq2M",
    "channel_id": "UC4tQe8Yb1nKzR2vJ7wLmP3A",
    "transcript_id": "tr_01MA5X9DGRAWSH8VHTPRE95B9E",
    "segment_index": 312,
    "quote": "I'm stepping aside on gold here. I think it pulls back into January",
    "timestamp_sec": 2714.6
  },
  "asset": "GLD",
  "asset_phrase": "gold",
  "direction": "bearish",
  "conviction": 2,
  "horizon": "weeks",
  "path": null,
  "vol_view": null,
  "catalyst": null,
  "levels": { "target": null, "invalidation": null, "entry_zone": null },
  "condition": null,
  "relation": { "type": "reverses", "prior_id": "op_01M91VSPQ0YYK596NGYA1DQ91K" },
  "said_at": "2026-12-18T15:45:14Z",
  "said_at_basis": "stream_start_plus_offset",
  "ref_price": 412.35,
  "ref_price_on": "2026-12-17",
  "horizon_days": 20,
  "expires_on": "2027-01-19",
  "created_at": "2026-12-19T01:05:39Z"
}
```

Prices are illustrative.

## Supporting choices

- **Asset list.** The LLM picks from a fixed list of about 100 tradable assets plus common themes, each theme mapped to one tradable stand-in ("the dollar" → UUP, "small caps" → IWM). See [[Reference data]]. Anything it can't match goes into the review pile, which shows what to add to the list.
- **Conviction on 1–3, not 0–100.** An LLM can reliably tell "mentioned" from "said clearly" from "pounding the table", but not 70 from 75.
- **Horizon to trading days,** applied by code, starting values above.
- **The review pile** is the rejected candidates in [[Extraction record]]s: output that didn't validate, unmatched assets, quotes not found, invalid relations. Nothing rejected is ever stored as an opinion.
- **Validation** with Pydantic models, which are also the single definition of this schema in code.

## Changes from the earlier draft

| Was | Now | Why |
|---|---|---|
| `id: "op_0412"` | `opinion_id` as `op_` + ULID; `prior_id` likewise | D-025 |
| `speaker` (a name) | `youtuber_id` (a key from [[Reference data]]) | names change; keys don't |
| `source.timestamp_sec` filled by the LLM | LLM cites `segment_index`; code fills `timestamp_sec` and checks the quote | the LLM can't get a number wrong (D-003, D-034) |
| — | `run_id`, `extraction_id`, `llm_call_id`, `transcript_id` | provenance (D-025, D-027) and re-extraction (D-036) |
| `expires_at` | `expires_on`, a session date, plus `horizon_days` | it's counted in trading days, so it's a session, not a moment (D-024) |
| `ref_price` "at `said_at`" | close of the last session before `said_at`, with `ref_price_on` | no hindsight, daily bars only (D-035) |
| `levels` as free values | `target` and `invalidation` numeric, in the asset's own units; `entry_zone` text | gradable "which came first" |
| — | `asset_phrase`, `said_at_basis` | audit: what was said, and how the time was set |
| "unmatched" pile | rejected candidates on the [[Extraction record]] | one review pile; the opinions table holds only valid opinions |

Related: [[Contracts index]], [[Extraction record]], [[Grade record]], [[Opinion store]], [[Opinion extractor]]
