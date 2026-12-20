---
tags: [contract, trade-side]
updated: 2026-12-20
status: draft
---

# Trade engine tool interface

**Status:** draft. **Final now:** that the engine is an in-process function (D-007, D-021), that every call returns a stored priced trade or rejection with a `px_` ID, and the risk-check result shape. **Finalised in step 5** when the [[Portfolio manager]] and [[Trade engine]] are designed: the request fields, the strategy menu and any hints the Portfolio manager may give.

## Purpose

What the [[Portfolio manager]] can ask the [[Trade engine]], and what comes back. The Portfolio manager states intent (which position or asset, which strategy, which opinions); the engine picks expiry, strikes, stop and size by rules, prices with live data and checks the [[Risk rules]]. Strikes, sizes and max-loss math never come from the LLM.

## Arrows

- [[Portfolio manager]] ↔ [[Trade engine]] ("price & risk check")
- [[Approval app]] → [[Trade engine]] ("re-price on confirm", D-021). Uses `reprice` only.
- Reads [[Interactive Brokers]] → [[Trade engine]] through [[Broker data]]

## Who writes, who reads

- **Writes:** the engine, a `px_` row in `priced_trades` for every `price_trade` and `reprice` call, including rejections. So the log shows everything the Portfolio manager tried, not just what it proposed.
- **Reads:** the Portfolio manager (as LLM tools), the Approval app (`reprice`), [[Proposal]]s (by `px_` ID).

## Calls

| Call | Offered to the LLM | Input | Returns |
|---|---|---|---|
| `get_exposure` | yes | `asset_id` (optional) | open risk total and by asset, the limits, and the headroom left under each |
| `price_trade` | yes | a trade request (below) | a priced trade, `status: ok` or `rejected` |
| `reprice` | no | `priced_trade_id` | a new priced trade for the same request with fresh prices, linked by `repriced_from` |

### Trade request

| Field | Type | Values or rules |
|---|---|---|
| `action` | text | `open`, `close`, `reduce`, `roll` |
| `position_id` | text or null | required for `close`, `reduce`, `roll` |
| `asset_id` | text | for `open`; must be `tradable` in [[Reference data]] |
| `strategy` | text | for `open`: `put_credit_spread`, `call_credit_spread`, `iron_condor`, `calendar`, `covered_call`, `outright_long`, `outright_short` |
| `bias` | text | `bullish`, `bearish`, `neutral` |
| `opinion_ids` | list of text | the opinions behind it; the engine may use their `levels` (e.g. an invalidation level as a stop) |
| `reduce_fraction` | number or null | for `reduce`, e.g. `0.5` |
| `roll_variant` | text or null | for `roll`: `untested_side`, `out_in_time` |

### Priced trade (`px_`)

| Field | Type | Values or rules |
|---|---|---|
| `priced_trade_id` | text, key | `px_` ID |
| `status` | text | `ok` or `rejected` |
| `request` | object | the request, as received |
| `repriced_from` | text or null | the earlier `px_` for a `reprice` |
| `legs` | list | `asset_id`, `sec_type` (`STK`, `OPT`, `CMDTY`), `conid`, `expiry_on`, `strike`, `right` (`C`/`P`), `side` (`BUY`/`SELL`), `ratio` |
| `quantity` | integer | number of spreads or shares |
| `limit_price` | number | net per unit: positive = debit paid, negative = credit received |
| `mid`, `bid`, `ask` | number | net, at pricing time |
| `quotes_as_of_at` | UTC timestamp | oldest quote used |
| `stop` | object or null | outright positions: `stop_price`, and the gap buffer applied |
| `max_loss`, `max_profit` | number or null | dollars for the whole trade; `max_profit` null for outrights |
| `breakevens` | list of number | |
| `commission_est` | number | dollars |
| `risk_check.passed` | bool | |
| `risk_check.checks` | list | per rule: `rule` (`max_loss_per_trade`, `total_open_risk`, `per_asset_risk`, `no_conflict`, `no_max_loss_increase`, `kill_switch`, `quote_fresh`, `tradable_asset`), `limit`, `value`, `passed` |
| `open_risk_before`, `open_risk_after` | number | dollars |
| `rejection_reasons` | list of text | when `rejected`, human-readable |
| `limits_in_force` | object | values with `config_commit` and `config_hash` |
| `created_at` | UTC timestamp | |
| `run_id` | text | the Portfolio manager or Approval app run that called it |

## Example: closing the gold spread

```json
{
  "priced_trade_id": "px_01MACJ62D0E65GH2BH8VGS9ZM5",
  "status": "ok",
  "request": { "action": "close", "position_id": "pos_01M9B51QFGS5AA819X9YP98106", "bias": "neutral", "opinion_ids": ["op_01MA5XAGNR96Q14DR9GPQY77ZX"] },
  "repriced_from": null,
  "legs": [
    { "asset_id": "GLD", "sec_type": "OPT", "conid": 781203344, "expiry_on": "2027-01-15", "strike": 398, "right": "P", "side": "BUY", "ratio": 1 },
    { "asset_id": "GLD", "sec_type": "OPT", "conid": 781203351, "expiry_on": "2027-01-15", "strike": 396, "right": "P", "side": "SELL", "ratio": 1 }
  ],
  "quantity": 1,
  "limit_price": 0.27,
  "mid": 0.26, "bid": 0.22, "ask": 0.30,
  "quotes_as_of_at": "2026-12-21T15:05:38Z",
  "stop": null,
  "max_loss": null, "max_profit": null,
  "breakevens": [],
  "commission_est": 1.30,
  "risk_check": {
    "passed": true,
    "checks": [
      { "rule": "kill_switch", "limit": "off", "value": "off", "passed": true },
      { "rule": "no_max_loss_increase", "limit": 138, "value": 0, "passed": true },
      { "rule": "quote_fresh", "limit": "60s", "value": "2s", "passed": true }
    ]
  },
  "open_risk_before": 138,
  "open_risk_after": 0,
  "rejection_reasons": [],
  "limits_in_force": { "max_loss_per_trade": 200, "total_open_risk": null, "per_asset_risk": null, "config_commit": "4f2a9c1", "config_hash": "a91c07" },
  "created_at": "2026-12-21T15:05:40Z",
  "run_id": "run_01MACJ5KR89Q9G8XE6SZAEAVSN"
}
```

Contract IDs and prices are illustrative.

Related: [[Contracts index]], [[Trade engine]], [[Proposal]], [[Risk rules]]
