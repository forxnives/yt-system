---
tags: [contract]
updated: 2026-12-20
status: final
---

# Transcript file

**Status:** final. The speaker fields (`speakers[].youtuber_id`, `match_score`) are **provisional** until step 3 measures speaker identification.

## Purpose

The [[Transcriber]]'s output, and the handoff from the MacBook to the Mac mini (D-018). One JSON file per transcription attempt of one video. On import, the mini records it as a transcript record (`tr_`) and keeps the file permanently (D-029). A failed attempt uses the same format, so failures reach the mini without the MacBook opening the database.

## Arrows

- [[Transcriber]] → [[Opinion extractor]] (MacBook → the mini's inbox → database)

## Who writes, who reads

- **Writes:** `yts worker` on the MacBook, into the mini's inbox folder over SSH.
- **Reads:** `yts tick` on the mini (import), then the [[Opinion extractor]] and the [[Approval app]] (quotes and video moments).

## Rules

- **Atomic delivery.** The worker writes `<video_id>__<run_id>.json.tmp` and renames it to `.json` when complete. Import ignores `.tmp` files, so the mini never reads half a file.
- **Import** validates the file against `schema_version`, records its SHA-256, moves it from `inbox/` to `transcripts/<channel_id>/`, creates the transcript record and, the first time it sees the `run_id`, a [[Run record]] from the `run` header. Failed files go to `inbox/failed/` and add an attempt in `item_failures`.
- **Segments are speaker turns** with start and end offsets. No word-level timings: quotes are located by segment ([[Opinion record]]).
- **Offsets are seconds from the start of the audio.** For a `was_live` video, `said_at` = `actual_start_at` + offset; for an ordinary upload, it's the publish time ([[Opinion record]]).
- **Speaker identification is per speaker cluster,** not per segment: diarization gives labels (`SPEAKER_00`), then each label is matched against the voice samples. The raw label stays on every segment, so a better match later can relabel speakers without transcribing again.
- **Current transcript:** a video normally has one. Re-transcribing (an explicit command) adds a new one; the latest `ok` transcript is current, and extraction runs again for it.

## File fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `schema_version` | integer | code | `1` |
| `status` | text | code | `ok` or `failed` |
| `video_id`, `channel_id` | text | code | from the [[Transcription pending list]] |
| `run.run_id` | text | code | the worker run, created on the MacBook |
| `run.machine` | text | code | `macbook` (or `mini`, if transcription moves) |
| `run.code_version` | text | code | git commit, with `-dirty` if uncommitted changes |
| `run.started_at`, `run.ended_at` | UTC timestamp | code | for this video |
| `run.models` | object | code | `asr`, `diarization`, `speaker_embedding`: model name and version each |
| `run.settings_hash` | text | code | hash of the transcription settings used |
| `audio.duration_sec` | number | code | |
| `audio.sha256` | text | code | of the downloaded audio |
| `language` | text | code | e.g. `en` |
| `speakers` | list | code | one per diarization label |
| `speakers[].label` | text | code | e.g. `SPEAKER_00` |
| `speakers[].youtuber_id` | text or null | code | **Provisional.** The matched tracked YouTuber, or null for anyone else |
| `speakers[].match_score` | number 0–1 or null | code | **Provisional.** Similarity to the best voice sample. If step 3 shows the tools give no usable score, this is dropped and only the match stays |
| `speakers[].speech_sec` | number | code | total speech by this label |
| `segments` | list | code | in time order; empty when `failed` |
| `segments[].i` | integer | code | 0, 1, 2… The segment's index, used by opinions to cite it |
| `segments[].start_sec`, `segments[].end_sec` | number | code | offsets in the audio |
| `segments[].speaker` | text | code | a `speakers[].label` |
| `segments[].text` | text | code | as transcribed |
| `error` | object or null | code | when `failed`: `kind` (`download`, `transcribe`, `diarize`, `other`) and `message` |

## Transcript record (database, written on import)

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `transcript_id` | text, key | code | `tr_` ID |
| `video_id` | text | code | |
| `status` | text | code | `ok` (failed files don't create a transcript record) |
| `file_path`, `file_sha256` | text | code | relative to the data folder |
| `transcriber_run_id` | text | code | `run.run_id` from the file |
| `tracked_speech_sec` | object | code | seconds per matched `youtuber_id`, e.g. `{"trader_nick": 3190}` |
| `flags` | list of text | code | `no_tracked_speaker`, `low_match_score` (provisional threshold). Flagged transcripts keep their audio (D-029) |
| `imported_at` | UTC timestamp | code | |
| `run_id` | text | code | the import run |

## Example (shortened)

```json
{
  "schema_version": 1,
  "status": "ok",
  "video_id": "Xk3pR8vLq2M",
  "channel_id": "UC4tQe8Yb1nKzR2vJ7wLmP3A",
  "run": {
    "run_id": "run_01MA5PPRA06CQ643DZVMXXQKFB",
    "machine": "macbook",
    "code_version": "4f2a9c1",
    "started_at": "2026-12-18T23:10:21Z",
    "ended_at": "2026-12-18T23:41:52Z",
    "models": {
      "asr": "asr-model@1.0",
      "diarization": "diarization-model@1.0",
      "speaker_embedding": "embedding-model@1.0"
    },
    "settings_hash": "c81e72"
  },
  "audio": { "duration_sec": 4841.2, "sha256": "9b1f…e04a" },
  "language": "en",
  "speakers": [
    { "label": "SPEAKER_00", "youtuber_id": "trader_nick", "match_score": 0.87, "speech_sec": 3190.5 },
    { "label": "SPEAKER_01", "youtuber_id": null, "match_score": 0.21, "speech_sec": 402.0 }
  ],
  "segments": [
    { "i": 311, "start_sec": 2709.8, "end_sec": 2713.9, "speaker": "SPEAKER_01", "text": "So where are you on gold now, after this week?" },
    { "i": 312, "start_sec": 2714.6, "end_sec": 2731.2, "speaker": "SPEAKER_00", "text": "Honestly, I'm stepping aside on gold here. I think it pulls back into January, the dollar's turning and that whole trade got crowded." }
  ],
  "error": null
}
```

Model names are placeholders; the models are chosen in step 4.

Related: [[Contracts index]], [[Transcription pending list]], [[Opinion record]], [[Run record]]
