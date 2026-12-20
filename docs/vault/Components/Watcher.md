---
tags: [component]
kind: code
uses_llm: false
status: design
---

# Watcher

**Kind:** ordinary code, runs on a schedule.

## Purpose

Find new videos and finished live streams on the tracked channels and record them for the [[Transcriber]].

## Inputs

- The channel list in [[Reference data]] (starting with tastylive for Chris Vecchio, and [@TraderNick](https://www.youtube.com/@TraderNick)).
- In backtest mode: a date range (2 years back) to replay.

## Outputs

- A [[Video record]] per finished video: channel, video ID, title, **publish time**, duration, whether it was a live stream, and for streams the actual start time.
- No audio: since D-018 the MacBook worker downloads the audio for each video it transcribes, via the [[Transcription pending list]].

## Design notes

- Two modes, same code: **backtest** walks a channel's history; **live** checks a few times a day.
- Live streams are processed after they end. No real-time transcription is needed at this cadence.
- Publish time (or stream start time plus offset) is the source of truth for *when* something was said. The backtest depends on this; see [[Backtest and forward test]].
- Likely tools: YouTube Data API or channel RSS feeds for discovery. (Audio downloading is on the MacBook worker's side.)
- Only finished videos are recorded, so each row is written once; the video table is its record of what's already been seen.

## Open questions

- How many hours per week does each channel publish? tastylive in particular streams for many hours a day, and only some of it features Chris Vecchio. See [[Open questions and gaps]].
- Can we filter tastylive shows to the ones Chris appears on before downloading (by show name or description)?
- YouTube's terms of service restrict downloading; acceptable for personal use? Fallback: YouTube's own captions where available (no speaker labels).

## Stack and deployment

_To be decided in the architecture phase._

Related: [[System diagram]], [[Transcriber]], [[Video record]]
