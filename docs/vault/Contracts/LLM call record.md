---
tags: [contract, cross-cutting]
updated: 2026-12-20
status: final
---

# LLM call record

**Status:** final.

## Purpose

One record per request to an LLM provider, so every opinion and proposal can be traced to the exact prompt and response behind it, and costs can be added up (D-027). The metadata is a database row; the full request and response are a compressed JSON file, because two years of backtest prompts would otherwise bloat the database (D-021, D-038).

## Arrows

Not a diagram arrow. Written by the two LLM steps: [[Opinion extractor]] → [[Opinion store]] and [[Portfolio manager]] → [[Approval app]].

## Who writes, who reads

- **Writes:** the extractor and Portfolio manager runs, on the Mac mini. The body file is written first, then the row.
- **Reads:** you (debugging, tuning the extractor against the hand-labelled clips), cost reports, step 4 evaluation.

## Rules

- **One record per API request.** A Portfolio manager run that calls the [[Trade engine]] as a tool makes several requests; they share `run_id` and are numbered by `turn`. Tool results inside the body reference `px_` IDs.
- **Failed requests are recorded too** (`status: error`), as are responses that didn't fit the schema (`status: invalid_output`).
- **Links:** outputs point back to the call (`opinion.llm_call_id`, `proposal.llm_call_id`, `extraction.llm_call_ids`). The call points to its input (`subject_kind` + `subject_id`).
- **Cost** is computed when the call is made, from a price table in config, and stored, so later price changes don't rewrite history.
- **Body files** live in the data folder at `llm_calls/YYYY/MM/<llm_call_id>.json.gz` and are kept as long as the records they explain. Backups are step 6.

## Row fields (`llm_calls`)

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `llm_call_id` | text, key | code | `llm_` ID |
| `run_id` | text | code | |
| `purpose` | text | code | `extract` or `portfolio` |
| `turn` | integer | code | 1, 2… within the run's conversation for one subject |
| `subject_kind`, `subject_id` | text | code | `transcript` + `tr_` ID (with `youtuber_id` in the body), or `snapshot` + `snap_` ID |
| `provider` | text | code | |
| `model` | text | code | exact model ID returned by the provider |
| `prompt_version` | text | code | |
| `started_at`, `ended_at` | UTC timestamp | code | |
| `input_tokens`, `output_tokens`, `cached_input_tokens` | integer | code | as reported |
| `cost_usd` | number | code | |
| `status` | text | code | `ok`, `error`, `invalid_output` |
| `error` | text or null | code | |
| `body_path`, `body_sha256` | text | code | the body file |

## Body file

| Field | Type | Values or rules |
|---|---|---|
| `schema_version` | integer | `1` |
| `llm_call_id` | text | |
| `request` | object | exactly as sent: system prompt, messages, tool definitions, parameters |
| `response` | object | exactly as received, including tool calls and usage |

## Example (row)

```json
{
  "llm_call_id": "llm_01MA5X9PA0SS6YS3C4DWA7N360",
  "run_id": "run_01MA5X9KC8P1XPA7Z3DJ8FSSZ5",
  "purpose": "extract",
  "turn": 1,
  "subject_kind": "transcript",
  "subject_id": "tr_01MA5X9DGRAWSH8VHTPRE95B9E",
  "provider": "<provider>",
  "model": "<model id>",
  "prompt_version": "extract-v7",
  "started_at": "2026-12-19T01:05:12Z",
  "ended_at": "2026-12-19T01:05:37Z",
  "input_tokens": 21480,
  "output_tokens": 912,
  "cached_input_tokens": 3100,
  "cost_usd": 0.081,
  "status": "ok",
  "error": null,
  "body_path": "llm_calls/2026/12/llm_01MA5X9PA0SS6YS3C4DWA7N360.json.gz",
  "body_sha256": "5d0e…7a1c"
}
```

Provider and model are chosen in step 4; token counts and cost are illustrative.

Related: [[Contracts index]], [[Run record]], [[Opinion record]], [[Proposal]]
