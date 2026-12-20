---
tags: [component]
kind: code
uses_llm: false
status: design
---

# Context builder

**Kind:** ordinary code, runs on a schedule. Replaces the earlier separate "monitor".

## Purpose

Assemble everything the [[Portfolio manager]] needs to know besides the opinions themselves, as one snapshot.

## Outputs: the [[Context snapshot]]

- **Open positions** from [[Interactive Brokers]], each with its linked opinion(s), current P&L, days to expiry and distance to short strikes or stop.
- **Flags** on positions that need attention:
  - price nearing a short strike or stop
  - time running low before expiry
  - profit target reached
  - a new opinion that updates or reverses the one behind the position
- **Market snapshot:**
  - VIX level
  - how expensive each asset's options are (e.g. IV rank)
  - upcoming events: Fed meetings, inflation reports, earnings for held or proposed underlyings
  - time of day and time to the close
  - headlines from a news feed (source to be chosen)

## Design notes

- The LLM reads this snapshot; it does not browse for its own information. That keeps its decisions reproducible and auditable.
- The snapshot is saved alongside every proposal in the proposal log.
- Flags are what wake the portfolio manager up for an existing position, so it isn't re-reviewing every position every run.

## Open questions

- Which news source, and is it worth the cost at first?
- Which market data subscriptions Interactive Brokers requires for real-time options data.

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Portfolio manager]], [[Interactive Brokers]], [[Context snapshot]], [[Opinion-to-position link]]
