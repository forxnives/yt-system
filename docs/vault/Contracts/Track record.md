---
tags: [contract]
updated: 2026-12-20
status: final
---

# Track record

**Status:** final. How the baseline caller's opinions are generated is open for step 4; its track record uses this same shape.

## Purpose

A stored summary of one YouTuber's grades over one period, written by each Scorer run. It's the evidence you choose whom to follow from, so it is a snapshot that can be cited later (`selection_track_record_id` in [[Reference data]]), not a live query (D-040).

## Arrows

- [[Scorer]] → [[Opinion store]] ("track record")
- Into the [[Portfolio manager]] only through your choice of `followed` in [[Reference data]] (D-041). The diagram's "new opinions" arrow carries only followed YouTubers' opinions.

## Who writes, who reads

- **Writes:** the Scorer, in `track_records`.
- **Reads:** you (choosing whom to follow), the monthly review, later the Portfolio manager (via the [[Context snapshot]]) if track records come to set size.

## Rules

- **One record per YouTuber (or baseline), sample and Scorer run.** Samples follow [[Backtest and forward test]]: `in_sample` (the first ~18 months), `hold_out` (the last ~6), `forward` (live, from `followed_since_on`), `all`.
- **The period is by `said_at`.** An opinion belongs to the period it was said in, even if its window ends later.
- **Built on current extractions and latest grades.** The record lists the extraction runs it used, so a re-extraction later doesn't change what an old track record meant.
- **Baselines** use the same shape with a `youtuber_id` starting `baseline_`, e.g. `baseline_spy_bull` (always bullish SPY, as in [[Backtest and forward test]]).

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `track_record_id` | text, key | code | `trk_` ID |
| `youtuber_id` | text | code | a tracked YouTuber or a `baseline_` ID |
| `sample` | text | code | `in_sample`, `hold_out`, `forward`, `all` |
| `period_start_on`, `period_end_on` | session date | code | the `said_at` sessions included |
| `extraction_run_ids` | list of text | code | the extractor runs whose opinions were counted |
| `counts` | object | code | `opinions`, `graded`, `not_graded`, `right`, `wrong`, `flat`, `still_open` (window not yet closed) |
| `hit_rate_pct` | number or null | code | right ÷ (right + wrong + flat); null below `min_graded` (config, starting at 20) |
| `mean_return_with_call_pct` | number | code | |
| `median_max_adverse_pct` | number | code | |
| `by_horizon` | list | code | the same counts and rates per `horizon` |
| `by_asset` | list | code | the same per asset, for assets with at least 5 graded |
| `baseline_track_record_id` | text or null | code | the baseline record for the same sample and run |
| `vs_baseline` | object or null | code | `hit_rate_diff_pct`, `mean_return_diff_pct` |
| `created_at` | UTC timestamp | code | |
| `run_id` | text | code | the Scorer run |

## Example (shortened)

```json
{
  "track_record_id": "trk_01MA64HW00H7QEZZS1A0ZWSK9T",
  "youtuber_id": "trader_nick",
  "sample": "hold_out",
  "period_start_on": "2026-06-01",
  "period_end_on": "2026-11-30",
  "extraction_run_ids": ["run_01M9VPV580EXZR4YJ2C49NGK80"],
  "counts": { "opinions": 74, "graded": 61, "not_graded": 6, "right": 36, "wrong": 17, "flat": 8, "still_open": 7 },
  "hit_rate_pct": 59.0,
  "mean_return_with_call_pct": 1.4,
  "median_max_adverse_pct": -2.9,
  "by_horizon": [
    { "horizon": "weeks", "graded": 38, "right": 21, "wrong": 12, "flat": 5, "hit_rate_pct": 55.3 },
    { "horizon": "months", "graded": 23, "right": 15, "wrong": 5, "flat": 3, "hit_rate_pct": 65.2 }
  ],
  "by_asset": [
    { "asset": "GLD", "graded": 14, "right": 10, "wrong": 3, "flat": 1, "hit_rate_pct": 71.4 }
  ],
  "baseline_track_record_id": "trk_01MA64HWZ8PRM7N0MNS7C0JGQ4",
  "vs_baseline": { "hit_rate_diff_pct": 6.8, "mean_return_diff_pct": 0.5 },
  "created_at": "2026-12-19T03:12:00Z",
  "run_id": "run_01MA63VWW09J92V81E5128Q6RW"
}
```

Numbers are illustrative.

Related: [[Contracts index]], [[Grade record]], [[Reference data]], [[Backtest and forward test]]
