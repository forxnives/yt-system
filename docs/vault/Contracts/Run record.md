---
tags: [contract, cross-cutting]
updated: 2026-12-20
status: final
---

# Run record

**Status:** final.

## Purpose

One row per job run (D-025, D-027). Every record a run writes carries its `run_id`, so any opinion, grade or proposal can be traced to the code, config, model and prompt that produced it. The runs table is also what monitoring queries (step 6): "no new transcripts for 3 days", "the extractor produced nothing for a week".

## Arrows

Not a diagram arrow. Written by every stage; referenced by every derived record.

## Who writes, who reads

- **Writes:** each command on the Mac mini, in `runs`, when it starts, and again when it ends. MacBook runs are written by the mini when it imports their first [[Transcript file]] (`recorded_from: transcript_file`), since the MacBook never opens the database.
- **Reads:** you, monitoring (step 6), anything that needs provenance.

## Rules

- **`yts tick` is a run, and each stage it runs is a child run** (`parent_run_id`). A stage run by hand has no parent.
- **Updated in place only when the run ends:** `ended_at`, `status`, counts and `error`. Everything else is written at start.
- **A run that dies** stays `running`. The next tick marks runs older than a set limit as `abandoned`.
- **Model and prompt version** are recorded for LLM stages as configured; each [[LLM call record]] stores what was actually used.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `run_id` | text, key | code | `run_` ID |
| `command` | text | code | `tick`, `watch`, `prices`, `import`, `extract`, `score`, `context`, `portfolio`, `sync`, `approve`, `worker`, … |
| `parent_run_id` | text or null | code | |
| `machine` | text | code | `mini` or `macbook` |
| `mode` | text or null | code | `backtest` or `live`, for front-half stages |
| `account` | text or null | code | `paper` or `live`, for trade-side stages |
| `started_at` | UTC timestamp | code | |
| `ended_at` | UTC timestamp or null | code | |
| `status` | text | code | `running`, `ok`, `partial` (some items failed), `failed`, `abandoned` |
| `code_version` | text | code | git commit, `-dirty` suffix if uncommitted changes |
| `config_hash` | text | code | hash of settings and the [[Reference data]] files |
| `llm_model` | text or null | code | e.g. the extractor's configured model |
| `prompt_version` | text or null | code | e.g. `extract-v7` |
| `transcription_models` | object or null | code | for MacBook runs, from the transcript file |
| `items_processed`, `items_failed` | integer | code | |
| `error` | text or null | code | short message, for `failed` |
| `recorded_from` | text | code | `self` or `transcript_file` |

## Example

```json
{
  "run_id": "run_01MA5X9KC8P1XPA7Z3DJ8FSSZ5",
  "command": "extract",
  "parent_run_id": "run_01MA5X9AK0F5KZNWJ47TAN9ZT2",
  "machine": "mini",
  "mode": "live",
  "account": null,
  "started_at": "2026-12-19T01:05:09Z",
  "ended_at": "2026-12-19T01:06:02Z",
  "status": "ok",
  "code_version": "4f2a9c1",
  "config_hash": "a91c07",
  "llm_model": "<extractor model>",
  "prompt_version": "extract-v7",
  "transcription_models": null,
  "items_processed": 1,
  "items_failed": 0,
  "error": null,
  "recorded_from": "self"
}
```

Related: [[Contracts index]], [[Contract conventions]], [[LLM call record]]
