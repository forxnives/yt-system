---
tags: [contract]
updated: 2026-12-20
status: final
---

# Daily price bar

**Status:** final shape. `source` and the adjustment rule are **provisional** until the price-history source is chosen (step 3 checks whether IB's historical data covers 2 years of every asset; otherwise a free or cheap daily feed).

## Purpose

One daily bar per asset per trading session. It's what the [[Scorer]] grades against and what sets each opinion's `ref_price`. No intraday data and no options history are needed (D-005, D-035).

## Arrows

- **Price history → [[Scorer]]** (added to the diagram in step 2, D-031)
- Also read by the [[Opinion extractor]]'s code part, to fill `ref_price`

## Who writes, who reads

- **Writes:** a price-fetch stage on the Mac mini (`yts prices`, run by the tick before extraction and scoring), in `price_bars`.
- **Reads:** the extractor (code part), the Scorer.

## Rules

- **Key:** `asset_id` + `session_on` + `source`. One source is active at a time (config); keeping the source in the key means switching sources never overwrites history.
- **Adjusted for splits; dividends not added back** (provisional). Over horizons of weeks to months, dividends barely move a grade; splits would wreck one.
- **A session's bar is written once the session has closed.** A correction from the source is a new row with a later `fetched_at`; readers use the latest per key.
- **Spot metals** trade almost round the clock. Their session date and close follow whatever the shared exchange calendar defines for them (provisional: the New York 17:00 close used by most data sources).

## Fields

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `asset_id` | text | code | from [[Reference data]] |
| `session_on` | session date | code | the trading session the bar belongs to |
| `source` | text | code | **Provisional**, e.g. `ib` |
| `open`, `high`, `low`, `close` | number | code | split-adjusted |
| `volume` | number or null | code | null for spot metals |
| `fetched_at` | UTC timestamp | code | |
| `run_id` | text | code | the price-fetch run |

## Example

```json
{
  "asset_id": "GLD",
  "session_on": "2026-12-17",
  "source": "ib",
  "open": 409.80,
  "high": 413.10,
  "low": 408.95,
  "close": 412.35,
  "volume": 8120400,
  "fetched_at": "2026-12-18T22:05:12Z",
  "run_id": "run_01MA5JZQQ0R4T7N1D9HZ2BQX6M"
}
```

Prices are illustrative.

Related: [[Contracts index]], [[Grade record]], [[Opinion record]]
