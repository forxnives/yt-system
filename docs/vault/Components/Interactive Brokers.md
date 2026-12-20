---
tags: [component, external]
kind: external
uses_llm: false
status: design
---

# Interactive Brokers

**Kind:** external service. The broker.

## Used for

- Live prices for stocks, ETFs and metals; option chains and greeks → [[Trade engine]], [[Context builder]]
- Open positions and account balances → [[Context builder]]
- Placing confirmed orders → from [[Approval app]] ([[Order]])
- Order status and fills → back into the database, where they create and change positions ([[Opinion-to-position link]])

What the `broker` package returns is defined in [[Broker data]] (draft until the API is chosen).

## Notes to check during the architecture phase

- Which API to use (TWS API via IB Gateway, or the Client Portal web API), and its session and re-login requirements for a system that runs unattended.
- Which market data subscriptions are needed for real-time options data, and their monthly cost.
- Whether spot gold is available on this account and region. If not, use a gold ETF (e.g. GLD) or gold futures.
- Historical data for expired options is limited, which is one reason the [[Scorer]] grades opinions using underlying prices only.
- Commissions per options contract matter at $100–200 risk per trade; favour two-leg spreads over four-leg structures at first.

Related: [[Trade engine]], [[Risk rules]]
