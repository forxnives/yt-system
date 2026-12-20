---
tags: [reference, testing]
updated: 2026-12-20
status: draft
---

# Backtest and forward test

## Backtest: picking whom to follow

1. The [[Watcher]] replays **2 years** of each channel's videos.
2. The [[Transcriber]] and [[Opinion extractor]] turn them into opinion records, exactly as they would live.
3. The [[Scorer]] grades every opinion against price history and builds a track record per YouTuber.
4. Select the YouTubers worth following.

### What makes the backtest trustworthy

- **No hindsight.** Every opinion is stamped with when it was said (publish time, or stream start plus offset), never with when it was processed. Its reference price is the close of the last session before that moment, and grading only uses prices after it ([[Opinion record]], [[Grade record]]).
- **Grade opinions, not trades.** Only underlying price history is needed. This avoids buying historical options data and keeps the grade about the YouTuber, not about trade selection.
- **Check the extractor first.** Before trusting any grades, compare the extractor's output against a hand-labeled set of clips (say 50–100). If extraction is wrong, the grades are meaningless.
- **Compare against a baseline.** Grade a naive "always bullish S&P 500" caller over the same period ([[Track record]] stores it beside each YouTuber's). In a rising market, everyone who is usually bullish looks good.
- **Hold out recent data.** Pick YouTubers using the first ~18 months, then check the choice on the last ~6 months. Choosing the best of several on the same data you grade them on overstates how good they are.
- **Enough opinions.** Macro calls on longer horizons are infrequent; note how many graded opinions each track record rests on.

## Forward test: live use

- Same front half of the pipeline on new videos, plus the [[Context builder]], [[Portfolio manager]], [[Trade engine]] and [[Approval app]].
- **Real money from the start, at minimal size** ($100–200 max loss per trade). See [[Risk rules]].
- Every proposal is logged with its context snapshot and your decision.
- Track two things separately: **opinion grades** (are the YouTubers still right?) and **trade results** (is the trade side expressing those opinions well?).

Related: [[Scorer]], [[Opinion record]], [[Track record]]
