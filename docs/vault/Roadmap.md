---
tags: [roadmap]
updated: 2026-12-20
---

# Roadmap

## Done

- [x] High-level design and component boundaries → [[System diagram]], [[Plan overview]]
- [x] Opinion shape → [[Opinion record]] (final since step 2)
- [x] Contracts for every arrow in the diagram → [[Contracts index]]
- [x] Starting risk limits (draft) → [[Risk rules]]

## Next: architecture, stack and deployment

The step-by-step order for this, with what each session reads and produces, is in [[Planning order]].

For each component: language and libraries, where it runs (MacBook vs. a small always-on server), how it's scheduled, how components hand data to each other, how secrets (broker credentials, API keys) are stored, logging and alerting. Record choices in the [[Decision log]] and fill in each component note's "Stack and deployment" section.

## Phases

### Phase 0: Feasibility checks (before building much)

- [ ] Measure content volume: hours per week per channel, and how much of tastylive actually features Chris Vecchio.
- [ ] Time transcription + speaker identification on a few real hours on the MacBook. Estimate how long the 2-year backlog takes.
- [ ] Hand-label 50–100 clips with the opinions they contain, to test the extractor against.
- [ ] Confirm Interactive Brokers API access, market data subscriptions and their cost, and whether spot gold is available.

### Phase 1: Opinion pipeline

- [ ] [[Watcher]], [[Transcriber]], [[Opinion extractor]], [[Opinion store]]
- [ ] Extractor accuracy measured against the hand-labeled clips

### Phase 2: Backtest

- [ ] [[Scorer]] with baseline comparison and hold-out period
- [ ] Run 2 years for both YouTubers; select whom to follow

### Phase 3: Trade side

- [ ] [[Context builder]], [[Trade engine]] (with [[Risk rules]]), [[Portfolio manager]], [[Approval app]]
- [ ] Proposal log and kill switch
- [ ] _Suggested:_ a short run where proposals are generated but not traded, to shake out bugs in pricing and order handling before money moves

### Phase 4: Live, minimal size

- [ ] Real money at $100–200 max loss per trade
- [ ] Monthly review: opinion grades, trade results, proposal log
- [ ] Scale up only on evidence
