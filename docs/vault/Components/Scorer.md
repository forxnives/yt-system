---
tags: [component]
kind: code
uses_llm: false
status: design
---

# Scorer

**Kind:** ordinary code.

## Purpose

Grade each opinion against what prices actually did, and build each YouTuber's track record.

## Inputs

- Opinion records from the [[Opinion store]].
- [[Daily price bar]]s for each asset (stocks, ETFs, metals). No historical options data needed.

## Outputs

- A [[Grade record]] per opinion, once its window has closed.
- A [[Track record]] per YouTuber, stored per run, which you use to decide whom the [[Portfolio manager]] listens to (and later, how much size to give them).

## What it measures per opinion

Over the window from `ref_price_on` to `expires_on` (session dates), against `ref_price`:

- **Return at expiry:** did the price move the called way?
- **Biggest move against the call:** how far it went the wrong way at any point. This matters most for premium selling, where a trade can be right in the end and still get stopped out.
- **Which came first:** the target or the invalidation level, if any were given.

"Right" means the price moved in the called direction by more than a small band scaled to the asset's normal volatility, so a 0.1% drift doesn't count as a win. `neutral_range` opinions are right if the price stayed inside the band.

## Design notes

- Conditional opinions ("if X breaks, then Y") are stored but not graded in the first version.
- Compare every YouTuber against a simple baseline (e.g. "always bullish S&P 500"), or a rising market makes everyone look smart. See [[Backtest and forward test]].

## Stack and deployment

_To be decided in the architecture phase._

Related: [[Backtest and forward test]], [[Opinion record]], [[Grade record]], [[Track record]]
