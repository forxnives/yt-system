---
tags: [component]
kind: llm
uses_llm: true
status: design
---

# Portfolio manager

**Kind:** LLM step. The second of the two LLM roles, and the single place where all decisions about trades are made.

## Purpose

Look at new opinions, open positions, flags and market conditions together, and propose what to do, each with a plain-language reason.

## Inputs

- New and changed opinions from the [[Opinion store]], from YouTubers the [[Scorer]] has selected.
- The context snapshot from the [[Context builder]].
- The [[Trade engine]], as a tool it can call: "price this spread", "what's my total exposure to gold if I add this?" See [[Trade engine tool interface]].

## Outputs

[[Proposal]]s to the [[Approval app]], each one of a fixed set of actions (D-039):

- **New position:** open
- **Existing position:** close (including taking profit, as a reason), roll (the untested side, or out in time), reduce, flip direction, hold
- **Skip:** with the reason (e.g. "conflicts with an existing position", "Fed meeting tomorrow")

Hold and skip are logged but not sent to you for a decision.

Each proposal carries: the action, the exact trade as priced by the trade engine, the reason, the opinion(s) and quotes behind it, and the risk check result.

## Design notes

- **Replaces two earlier ideas**, the "strategist" and the "position manager". One role with the whole picture avoids two half-informed modules passing messages.
- **It proposes; code disposes.** It never sets final prices, strikes or sizes on its own authority. Every proposal goes through the trade engine, which rejects anything over the [[Risk rules]].
- **Adjustments can never raise max loss.** Defending trades (e.g. rolling the untested side closer) is where small accounts get hurt.
- Every proposal is logged with the snapshot it saw, so decisions can be reviewed after a few months of live use.
- This layer is hard to backtest because it depends on positions and conditions at the time. That's acceptable: YouTubers are graded on opinions, not on this layer's choices.

## Example proposal

> **Close GLD put spread** (currently +$36, 58% of max profit)
> Why: Trader Nick reversed his gold view on Dec 18 ("I'm stepping aside on gold here…", 45:14 in the stream). No other followed YouTuber holds a strong bullish view.
> Risk check: passed. Frees $138 of risk.

The same proposal as data is the example in [[Proposal]].

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Trade engine]], [[Context builder]], [[Approval app]], [[Risk rules]], [[Proposal]]
