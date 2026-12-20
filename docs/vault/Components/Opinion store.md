---
tags: [component]
kind: database
uses_llm: false
status: design
---

# Opinion store

**Kind:** database. The hub every other part reads from or writes to.

## Purpose

Hold every opinion record, every grade, and the links between positions and the opinions they came from. In practice it's the one SQLite database (D-023), so it also holds the other records in [[Contracts index]].

## Contents

- **Opinions:** one row per opinion, in the [[Opinion record]] shape, with their [[Extraction record]]s. Never edited after writing.
- **Grades and track records:** written by the [[Scorer]], in separate tables ([[Grade record]], [[Track record]]).
- **Positions and opinion links:** our own position records, their events, and the opinion(s) each came from, so the [[Portfolio manager]] knows when the reason for a trade has changed ([[Opinion-to-position link]]).
- **Proposal log:** every proposal the portfolio manager makes, with the context snapshot it saw, what you decided, and the orders and fills that followed ([[Proposal log entry]]).

## Design notes

- **Immutable records.** A changed view is a new record with `relation: reverses` (or `updates`) pointing back to the old one. This keeps the backtest honest: you always know exactly what was said and when.
- Starting point: SQLite, with Pydantic models as the single definition of the schema. Revisit in the architecture phase if the system moves off one machine.

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Opinion record]], [[Scorer]], [[Portfolio manager]], [[Contracts index]]
