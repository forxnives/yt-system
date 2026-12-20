---
tags: [component]
kind: code
uses_llm: false
status: design
---

# Trade engine

**Kind:** ordinary code. A tool the [[Portfolio manager]] calls, and the final authority on risk.

## Purpose

Turn a proposed action into an exact, priced trade, and reject anything that breaks the [[Risk rules]].

## What it does

- **Builds trades from a fixed menu:** credit spreads, iron condors, calendars, covered calls, outright stock/ETF/metal positions, long or short.
- **Picks the details by rules:** expiry, strikes (e.g. by probability of finishing in the money), stop-loss level, position size.
- **Prices** with live data from [[Interactive Brokers]].
- **Checks every proposal**, new or adjustment, against the hard limits: max loss per trade, total open risk, exposure per asset, no conflicting positions, no adjustment that raises max loss.
- **Answers questions** from the portfolio manager: current exposure, what a trade would do to total risk. The calls are defined in [[Trade engine tool interface]].
- **Re-prices on confirm,** called by the [[Approval app]] before anything is sent (D-021).

## Design notes

- Deterministic: the same inputs always give the same trade. Strikes, sizes and the max-loss math must never come from an LLM.
- Outright positions are sized from their stop: size = allowed loss ÷ distance to stop, with a buffer for price gaps (a stop can fill well past its level on a weekend or news gap).
- Starts with simple rules; tastylive-style mechanics (e.g. around 45 days to expiry, take profit at 50%) are a natural starting rule set for premium selling.

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Risk rules]], [[Portfolio manager]], [[Interactive Brokers]], [[Trade engine tool interface]]
