---
tags: [contract]
updated: 2026-12-20
status: final
---

# Transcription pending list

**Status:** final for one worker. Would need a claim step if transcription also runs on the mini (see "Only one worker" below).

## Purpose

What the MacBook worker asks the Mac mini for over SSH: which videos to transcribe next, and which already-imported videos' audio it may delete. It's how [[Video record]]s reach the MacBook without the MacBook opening the database (D-018).

## Arrows

- [[Watcher]] → [[Transcriber]], the cross-machine part

## Who writes, who reads

- **Writes:** the mini, when the worker runs `ssh mini yts pending-transcripts --json [--limit N]`. It's computed on request and not stored.
- **Reads:** `yts worker` on the MacBook.

## Rules

- **Pending** = wanted videos with no current transcript and not set aside after failures ([[Contract conventions]]).
- **Order:** `live` priority first, newest first; then `backlog`, oldest first, so the backtest fills in chronologically.
- **Deleting audio (D-029):** the worker deletes a video's audio only when it appears in `imported` with `keep_audio: false` and `imported_at` is at least `audio_retention_days` ago. Anything else is kept, including audio for failed transcriptions, which never appear in `imported`.
- **Only one worker.** There's no claim or lease: if the same video were transcribed twice, the second file would import as a second transcript and the latest would become current, which is wasteful but not wrong. If step 3 leads to transcription on the mini as well (the "split" option in [[Open questions and gaps]]), add a claim (`yts claim-transcript <video_id>`) before two workers run at once.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `schema_version` | integer | code | `1` |
| `generated_at` | UTC timestamp | code | |
| `audio_retention_days` | integer (calendar days) | code | from config, starting at 7 |
| `pending` | list | code | in the order to process |
| `pending[].video_id` | text | code | |
| `pending[].url` | text | code | |
| `pending[].channel_id` | text | code | |
| `pending[].title` | text | code | for logs |
| `pending[].duration_sec` | number | code | |
| `pending[].live_status` | text | code | `none` or `was_live` |
| `pending[].priority` | text | code | `live` or `backlog` |
| `pending[].candidate_youtuber_ids` | list of text | code | whose voice samples to match against |
| `pending[].attempts` | integer | code | failures so far ([[Contract conventions]]) |
| `imported` | list | code | videos imported within the last `audio_retention_days` + 7 days |
| `imported[].video_id` | text | code | |
| `imported[].transcript_id` | text | code | the `tr_` ID |
| `imported[].imported_at` | UTC timestamp | code | |
| `imported[].keep_audio` | bool | code | `true` if the import was flagged as doubtful (e.g. no tracked speaker found), so you can check it |

## Example

```json
{
  "schema_version": 1,
  "generated_at": "2026-12-18T23:10:04Z",
  "audio_retention_days": 7,
  "pending": [
    {
      "video_id": "Xk3pR8vLq2M",
      "url": "https://www.youtube.com/watch?v=Xk3pR8vLq2M",
      "channel_id": "UC4tQe8Yb1nKzR2vJ7wLmP3A",
      "title": "Gold, the Dollar and the Fed: Live Q&A",
      "duration_sec": 4841,
      "live_status": "was_live",
      "priority": "live",
      "candidate_youtuber_ids": ["trader_nick"],
      "attempts": 0
    }
  ],
  "imported": [
    {
      "video_id": "bT9nW2qYc5H",
      "transcript_id": "tr_01M91VKQ2R8D4XJ6W0T7BCNZ5H",
      "imported_at": "2026-12-05T01:05:03Z",
      "keep_audio": false
    }
  ]
}
```

Related: [[Contracts index]], [[Video record]], [[Transcript file]], [[Architecture overview]]
