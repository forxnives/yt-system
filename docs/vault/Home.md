---
tags: [home]
updated: 2026-12-20
---

# YouTube Trading System

Find YouTubers whose market opinions hold up, turn their opinions into structured records, and turn those into small, risk-capped trade proposals that I approve by hand.

This vault is the handover documentation for the project. Each stage of planning adds notes here, so later steps (architecture, stack, deployment, build) start from what's already decided.

## Start here

- [[Plan overview]]: the goal, principles and how the pieces fit
- [[System diagram]]: the agreed high-level diagram (open `System diagram.canvas` for the visual version)
- [[Roadmap]]: phases and what comes next
- [[Planning order]]: the order for planning the architecture, one session per step
- [[Architecture overview]]: what runs where, repo layout, hand-offs, time, IDs, config, logging
- [[Contracts index]]: the data on every arrow of the diagram, one note per contract
- [[Open questions and gaps]]: things not yet decided or not yet covered

## Components

| Component | Kind | Role |
|---|---|---|
| [[Watcher]] | Code | Finds new videos and finished streams |
| [[Transcriber]] | ML, local | Downloads audio on the MacBook; speech to text with speaker labels |
| [[Opinion extractor]] | **LLM** | Turns a speaker's words into opinion records |
| [[Opinion store]] | Database | Immutable opinion records in a fixed schema; also grades, proposal log, orders, positions |
| [[Scorer]] | Code | Grades opinions against price history |
| [[Context builder]] | Code | Positions, flags and market snapshot |
| [[Portfolio manager]] | **LLM** | Decides what to propose, with reasons |
| [[Trade engine]] | Code | Prices proposals and enforces hard risk limits |
| [[Approval app]] | Code + you | Confirm or skip each proposal |
| [[Interactive Brokers]] | External | Market data, account, order routing |

## Reference

- [[Contracts index]] and [[Opinion record]]: the data each stage hands on, and the shape of an opinion
- [[Risk rules]]: hard limits the trade engine enforces
- [[Backtest and forward test]]: how YouTubers are graded and selected
- [[Decision log]]: decisions made so far, and why

## Adding to this vault

- New component: copy [[Component template]] into `Components/`
- New decision: copy [[Decision template]] into `Decisions/` and add a line to [[Decision log]]
- New planning session: fill in [[Session prompt template]] for the next step in [[Planning order]]
