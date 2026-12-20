---
tags: [contract]
updated: 2026-12-20
status: final
---

# Extraction record

**Status:** final.

## Purpose

One row each time the [[Opinion extractor]] processes one transcript for one tracked YouTuber. It marks the transcript as done (even when no opinions were found), holds the rejected candidates that make up the review pile, and decides which opinions are **current** when a transcript has been extracted more than once (D-036).

## Arrows

- [[Opinion extractor]] → [[Opinion store]], alongside the [[Opinion record]]s

## Who writes, who reads

- **Writes:** the extractor stage, in `extractions`, in the same transaction as its opinions. You write `extraction_pins` when you pin one.
- **Reads:** the extractor (pending work), the [[Scorer]], [[Context builder]] and [[Portfolio manager]] (through the current-opinions view), you (the review pile).

## Rules

- **One extraction per transcript, YouTuber and run.** The scheduled tick extracts only transcripts that have no complete extraction for that YouTuber. Re-extraction (a new prompt or model) is an explicit command and adds new extractions; nothing is deleted.
- **Current extraction** for a transcript and YouTuber = the pinned one if any, otherwise the latest with `status: complete`. A `current_opinions` view gives readers only opinions from current extractions.
- **Superseded opinions keep their grades.** A [[Track record]] states which extractions it was built on.
- **The review pile** is the `rejected` lists across current extractions. How you mark a rejected candidate as reviewed (or as a reason to add an asset alias) is for step 4; see [[Open questions and gaps]].
- **Order matters for relations.** Re-extracting a YouTuber's backlog runs in `said_at` order, so `relation.prior_id` points at opinions from the same generation. A prior that is later superseded stays as written; readers follow it as recorded.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `extraction_id` | text, key | code | `ext_` ID |
| `transcript_id` | text | code | |
| `video_id` | text | code | |
| `youtuber_id` | text | code | |
| `status` | text | code | `complete` or `failed` (a failed one also counts in `item_failures`) |
| `opinions_count` | integer | code | valid opinions written; `0` is a normal result |
| `rejected` | list | code | candidates that failed validation. Kept as data, never used as opinions |
| `rejected[].reason` | text | code | `invalid_schema`, `unmatched_asset`, `quote_not_found`, `wrong_speaker`, `invalid_relation` |
| `rejected[].message` | text | code | what failed |
| `rejected[].candidate` | object | code | the LLM's output for that candidate, as returned |
| `llm_call_ids` | list of text | code | every [[LLM call record]] of this extraction |
| `run_id` | text | code | the extractor run (records model and prompt version) |
| `created_at` | UTC timestamp | code | |

**Pins** (`extraction_pins`): `transcript_id`, `youtuber_id`, `extraction_id`, `pinned_at` (UTC), `note`. One row per transcript and YouTuber; replacing a pin is the only in-place change.

## Example

```json
{
  "extraction_id": "ext_01MA5XAHN0E0ZBGJ09TQM83XSS",
  "transcript_id": "tr_01MA5X9DGRAWSH8VHTPRE95B9E",
  "video_id": "Xk3pR8vLq2M",
  "youtuber_id": "trader_nick",
  "status": "complete",
  "opinions_count": 2,
  "rejected": [
    {
      "reason": "unmatched_asset",
      "message": "asset 'Bitcoin miners' not in asset list",
      "candidate": { "asset": "Bitcoin miners", "asset_phrase": "the miners", "direction": "bullish", "conviction": 1, "horizon": "months", "source": { "segment_index": 455, "quote": "the miners could rip if bitcoin holds" } }
    }
  ],
  "llm_call_ids": ["llm_01MA5X9PA0SS6YS3C4DWA7N360"],
  "run_id": "run_01MA5X9KC8P1XPA7Z3DJ8FSSZ5",
  "created_at": "2026-12-19T01:05:40Z"
}
```

Related: [[Contracts index]], [[Opinion record]], [[LLM call record]]
