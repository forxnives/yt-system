---
tags: [contract]
updated: 2026-12-20
status: final
---

# Video record

**Status:** final. `wanted` is **provisional** (see below).

## Purpose

One row per finished video or live stream on a watched channel. It's how the [[Watcher]] hands work to the transcription side, and the source of truth for **when** something was said (publish time, or stream start time).

## Arrows

- [[Watcher]] → [[Transcriber]] (via the [[Transcription pending list]], since the MacBook never opens the database)
- Also read by the [[Opinion extractor]] (code part) to fill `said_at`

## Who writes, who reads

- **Writes:** the Watcher, on the Mac mini, in `videos`.
- **Reads:** `yts pending-transcripts` (builds the pending list), transcript import, the extractor (code part), the [[Approval app]] (links to the video moment).

## Rules

- **Only finished videos are recorded.** Upcoming and live-in-progress streams are skipped until they've ended, so the row is written once and never changed. The Watcher's own record of what it has already seen is this table.
- **Audio is not the Watcher's job.** Since D-018 the MacBook worker downloads the audio for each video it transcribes.
- Mode (`backtest` or `live`) only affects which videos are found, not the row.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `video_id` | text, key | code | YouTube video ID, as given |
| `channel_id` | text | code | YouTube channel ID; must be in [[Reference data]] |
| `title` | text | code | as published |
| `description` | text | code | as published, kept whole (used by channel filters) |
| `url` | text | code | `https://www.youtube.com/watch?v=<video_id>` |
| `published_at` | UTC timestamp | code | YouTube's publish time |
| `live_status` | text | code | `none` (ordinary upload) or `was_live` (a finished live stream or premiere with a recorded start) |
| `actual_start_at` | UTC timestamp or null | code | for `was_live`: when the stream actually started. Null for `none` |
| `actual_end_at` | UTC timestamp or null | code | for `was_live`: when it ended |
| `duration_sec` | number | code | length of the video |
| `candidate_youtuber_ids` | list of text | code | from the channel's `youtuber_ids` |
| `wanted` | bool | code | **Provisional.** Whether it passes the channel's `filters`. Only wanted videos are transcribed. Today every video on Trader Nick's channel is wanted; for tastylive this depends on step 3 finding a filter that picks out Chris Vecchio's shows |
| `wanted_reason` | text | code | `no_filter`, `filter_match`, `filter_no_match`, `manual` (you forced it) |
| `priority` | text | code | `live` (found in live mode) or `backlog` (found by the backtest walk). Live is transcribed first |
| `discovered_at` | UTC timestamp | code | |
| `run_id` | text | code | the Watcher run |

## Example

```json
{
  "video_id": "Xk3pR8vLq2M",
  "channel_id": "UC4tQe8Yb1nKzR2vJ7wLmP3A",
  "title": "Gold, the Dollar and the Fed: Live Q&A",
  "description": "Weekly live stream. Markets, macro, your questions…",
  "url": "https://www.youtube.com/watch?v=Xk3pR8vLq2M",
  "published_at": "2026-12-18T14:55:02Z",
  "live_status": "was_live",
  "actual_start_at": "2026-12-18T15:00:00Z",
  "actual_end_at": "2026-12-18T16:20:41Z",
  "duration_sec": 4841,
  "candidate_youtuber_ids": ["trader_nick"],
  "wanted": true,
  "wanted_reason": "no_filter",
  "priority": "live",
  "discovered_at": "2026-12-18T19:05:07Z",
  "run_id": "run_01MA58P5T8V37E3S3E28JT97KB"
}
```

Related: [[Contracts index]], [[Transcription pending list]], [[Transcript file]]
