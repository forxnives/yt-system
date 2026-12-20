---
tags: [overview]
updated: 2026-12-20
---

# Plan overview

## Goal

1. Identify YouTubers whose market opinions I can trust, based on evidence rather than impressions.
2. Extract their opinions from videos and live streams, including multi-hour shows with several speakers.
3. Turn those opinions into actionable trade proposals that fit my risk tolerance and my current positions.
4. Keep a human in the loop: nothing is traded or adjusted without my confirmation.

## Two stages

- **Backtest:** replay 2 years of past videos, extract opinions, and grade each YouTuber on whether their calls came true. Pick the ones worth following. See [[Backtest and forward test]].
- **Forward test:** run the same pipeline on new videos, with real money at minimal size, following only the selected YouTubers.

## Principles

- **Simplest architecture that works.** A pipeline, not a swarm of agents.
- **LLMs only where judgment is needed.** Two LLM steps: the [[Opinion extractor]] and the [[Portfolio manager]]. Everything else is ordinary code.
- **Code has the final say on money.** The [[Trade engine]] prices every proposal and rejects anything over the [[Risk rules]], however good the LLM's reasoning.
- **A fixed contract between stages.** Opinions are stored in a strict [[Opinion record]], so the scorer and the trade side never read loose language. The data on every arrow is defined in [[Contracts index]].
- **Grade opinions, not trades.** YouTubers are judged on whether their calls came true, using price history alone, so no historical options data is needed to pick who to follow.
- **Everything is auditable.** Opinion records are immutable and link to the exact quote and video timestamp. Every proposal is logged with the context it was based on.

## How it flows

1. The [[Watcher]] finds new videos and finished streams and records them for transcription.
2. The [[Transcriber]], on the MacBook, downloads the audio, turns it into text split by speaker, and labels the tracked YouTuber.
3. The [[Opinion extractor]] reads that YouTuber's lines and writes opinion records to the [[Opinion store]].
4. The [[Scorer]] grades past opinions against daily price history and keeps each YouTuber's track record. You choose whom to follow from it.
5. The [[Context builder]] gathers open positions, flags and a market snapshot.
6. The [[Portfolio manager]] sees new opinions, positions and context together and proposes actions, using the [[Trade engine]] to price and risk-check them.
7. The [[Approval app]] shows each proposal with its reason. Confirmed orders are re-priced and go to [[Interactive Brokers]]; fills come back and are recorded against the opinions behind them.

## Starting parameters

- YouTubers: Chris Vecchio (tastylive) and Trader Nick ([@TraderNick](https://www.youtube.com/@TraderNick)). Mostly macro, longer-horizon, conversational.
- Each YouTuber is a separate signal; opinions are not blended.
- Cadence: review proposals once to a few times a day. Live streams are processed after they end.
- Instruments: options (mostly selling premium), stocks, ETFs, spot gold or other metals, long or short.
- Risk: start minimal, $100–200 max loss per trade, scale up later. See [[Risk rules]].
- Transcription runs locally on an M5 MacBook Air (24 GB).
- Backtest over 2 years; forward test with real money.
