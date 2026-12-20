---
tags: [component]
kind: llm
uses_llm: true
status: design
---

# Opinion extractor

**Kind:** LLM step. One of only two in the system.

## Purpose

Read the tracked YouTuber's lines from a transcript and write structured opinion records, or decide there is no actionable opinion.

## Inputs

- Speaker-labeled [[Transcript file]] from the [[Transcriber]], filtered to the tracked YouTuber (with surrounding context so questions from co-hosts make sense).
- The fixed list of tradable assets and themes (see [[Reference data]]).
- That YouTuber's recent opinions on the same assets, so it can tell a reversal from a repeat.

## Outputs

- Zero or more [[Opinion record]]s, written to the [[Opinion store]] with an [[Extraction record]] (which also holds rejected candidates for review) and an [[LLM call record]] per request.

## Design notes

- **The hard part of the whole system.** These YouTubers are macro and conversational; most of what they say isn't a clean trade call. How well this step decides "actionable opinion vs. no opinion" matters more than anything else.
- Fills only the fields that need interpretation: asset, direction, conviction, time frame, volatility view, expected path, catalyst, levels, conditions, and how this relates to earlier opinions. Code fills prices, timestamps and expiry dates.
- Output is validated against the schema. Anything that doesn't validate is rejected and logged, not guessed at.
- Flags when a new opinion **updates or reverses** an earlier one on the same asset. This is what drives "close position: opinion changed" proposals.
- Always stores the exact quote, citing the transcript segment it came from; code fills the video timestamp from the segment and checks the quote is really there (D-034). Every opinion can be checked by listening to the moment it came from.

## Open questions

- Accuracy needs measuring against a hand-labeled set of clips before the backtest is trusted. See [[Open questions and gaps]].
- Which model, and what it costs over 2 years of backlog.

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Opinion record]], [[Extraction record]], [[Opinion store]]
