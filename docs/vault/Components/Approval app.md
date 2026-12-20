---
tags: [component]
kind: code-human
uses_llm: false
status: design
---

# Approval app

**Kind:** ordinary code; the human-in-the-loop step.

## Purpose

Show each proposal from the [[Portfolio manager]] with its reason, and send it to [[Interactive Brokers]] only if I confirm.

## What each proposal shows

- The action and the exact trade (instrument, strikes or stop, size, limit price)
- The reason, in plain language
- The opinion(s) behind it, with the quote and a link to the video moment
- The risk check result from the [[Trade engine]], and what it does to total open risk

Buttons: **Confirm** or **Skip** (optionally with a note on why, which goes into the proposal log as a decision record; see [[Proposal log entry]]).

## Design notes

- No LLM. It displays and sends; it never changes a trade.
- Prices go stale: every confirm re-prices through the [[Trade engine]] before sending, and nothing is sent if the price has moved too far (D-039). What's sent is an [[Order]].
- A **kill switch** belongs here: one action that stops all new proposals and orders ([[Kill switch]]).

## Open questions

- What form: phone notifications, a small web page, a chat app like Telegram?

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Portfolio manager]], [[Interactive Brokers]], [[Proposal]], [[Proposal log entry]], [[Order]]
