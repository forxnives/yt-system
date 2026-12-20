---
tags: [component]
kind: ml-local
uses_llm: false
status: design
---

# Transcriber

**Kind:** machine learning models run locally (not an LLM).

## Purpose

Turn audio into text, split by speaker, and label which speaker is the tracked YouTuber.

## Inputs

- Videos to transcribe from the [[Transcription pending list]]. The worker downloads each video's audio itself (D-018).
- A short **voice sample** of each tracked YouTuber, recorded once.

## Outputs

- A [[Transcript file]]: timestamps, one segment per speaker turn, each with its diarization label; each label matched to a tracked YouTuber or none.

## Design notes

- Three steps: speech to text (e.g. Whisper), speaker separation ("diarization", e.g. pyannote), and speaker identification by matching each speaker's voice against the stored samples.
- Speaker separation alone only says "Speaker A, Speaker B". The voice samples are what turn that into "Chris Vecchio". Essential for tastylive, where shows have several hosts and guests.
- Runs on the M5 MacBook Air (24 GB). Memory is enough; the Air has no fan, so long jobs slow down as it heats. Run the backlog and long streams as overnight batches.
- Keep the raw transcript even after extraction, so opinions can be re-extracted later with a better prompt or model.

## Open questions

- How fast is it on the MacBook in practice? Measure on a few real hours of tastylive before committing to transcribing 2 years of backlog. See [[Roadmap]] Phase 0.
- How accurate is speaker identification on crosstalk-heavy shows?

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Watcher]], [[Opinion extractor]], [[Transcript file]]
