---
tags: [contract]
updated: 2026-12-20
status: final
---

# Grade record

**Status:** final.

## Purpose

What prices did after one opinion, and whether the call came true. Grades sit in their own table so opinions stay immutable (D-004). They grade the YouTuber, using underlying daily prices only (D-005).

## Arrows

- [[Scorer]] → [[Opinion store]] (the "track record" side of the two-way arrow)

## Who writes, who reads

- **Writes:** the Scorer, in `grades`.
- **Reads:** the Scorer (to build [[Track record]]s), you (review), later the [[Portfolio manager]] through the track record, never grade by grade.

## Rules

- **Graded once the window has closed:** when a [[Daily price bar]] exists for `expires_on`. Before that, the opinion has no grade. No interim grades.
- **Re-grading adds a row.** New Scorer code, a new band method or corrected prices mean a new grade with a new `run_id`. Readers use the latest grade per opinion; old ones stay for comparison.
- **Every opinion that reaches its window gets a row,** even if it can't be graded (`status: not_graded` with a reason), so it isn't pending again and the track record can count it.
- **This contract defines the measurements, not the rules.** How the band is sized and exactly when an outcome counts as `right` are the Scorer's design (step 4); the starting definitions are in [[Scorer]]. The grade records which method it used.

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `grade_id` | text, key | code | `gr_` ID |
| `opinion_id` | text | code | |
| `youtuber_id` | text | code | copied from the opinion, for track-record queries |
| `status` | text | code | `graded` or `not_graded` |
| `not_graded_reason` | text or null | code | `conditional` (not graded in the first version), `missing_prices`, `asset_not_priced` |
| `window_start_on` | session date | code | the opinion's `ref_price_on` |
| `window_end_on` | session date | code | the opinion's `expires_on` |
| `ref_price` | number | code | copied from the opinion |
| `end_price` | number | code | close on `window_end_on` |
| `return_pct` | number | code | (end − ref) ÷ ref, as a percent |
| `return_with_call_pct` | number | code | `return_pct` signed so positive means the called way (bearish flips the sign). For `neutral_range`: minus the absolute return |
| `band_pct` | number | code | the "too small to count" band for this asset and window |
| `band_method` | text | code | name and version of the band rule, e.g. `vol20_sqrt_h_v1` |
| `outcome` | text | code | `right`, `wrong`, `flat` (moved less than the band). For `neutral_range`, only `right` or `wrong` |
| `max_adverse_pct` | number | code | biggest move against the call at any point in the window, from daily highs and lows. Always ≤ 0 |
| `max_adverse_on` | session date | code | when it happened |
| `max_favorable_pct` | number | code | biggest move with the call. Always ≥ 0 |
| `max_favorable_on` | session date | code | |
| `first_level_hit` | text | code | `target`, `invalidation`, `both_same_session` (daily bars can't tell which came first), `neither`, `no_levels` |
| `first_level_hit_on` | session date or null | code | |
| `graded_at` | UTC timestamp | code | |
| `run_id` | text | code | the Scorer run |

## Example

A backtest opinion: Trader Nick, bullish SPY over weeks, with a target and an invalidation level.

```json
{
  "grade_id": "gr_01MA63Y360Y1JX4WHRDD459GQ8",
  "opinion_id": "op_01M9VQET5031FZG0X454YG4GFD",
  "youtuber_id": "trader_nick",
  "status": "graded",
  "not_graded_reason": null,
  "window_start_on": "2025-03-10",
  "window_end_on": "2025-04-07",
  "ref_price": 560.00,
  "end_price": 504.40,
  "return_pct": -9.93,
  "return_with_call_pct": -9.93,
  "band_pct": 1.9,
  "band_method": "vol20_sqrt_h_v1",
  "outcome": "wrong",
  "max_adverse_pct": -13.96,
  "max_adverse_on": "2025-04-07",
  "max_favorable_pct": 2.68,
  "max_favorable_on": "2025-03-25",
  "first_level_hit": "invalidation",
  "first_level_hit_on": "2025-03-13",
  "graded_at": "2026-12-19T03:01:12Z",
  "run_id": "run_01MA63VWW09J92V81E5128Q6RW"
}
```

Prices are illustrative.

Related: [[Contracts index]], [[Track record]], [[Opinion record]], [[Daily price bar]]
