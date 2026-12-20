---
tags: [diagram]
updated: 2026-12-20
status: locked
---

# System diagram

The agreed high-level design. The visual version is `System diagram.canvas` (each box links to its component note). Below is the same diagram as text, which renders in Obsidian's reading view.

The data on every arrow is defined in [[Contracts index]]. Step 2 added the arrows the system needed but the first version didn't draw (D-031): where videos and audio come from, price history for the Scorer, position links to the Context builder, re-pricing on confirm, your decisions and the kill switch, and fills coming back from IB.

![[System diagram.canvas]]

```mermaid
flowchart LR
    YT[(YouTube)] -->|new videos| W[Watcher]
    YT -->|"audio (downloaded by the MacBook)"| T
    W -->|video records| T[Transcriber]
    T -->|transcript files| X["Opinion extractor (LLM)"]
    X -->|opinions| S[(Opinion store)]
    S <-->|opinions / grades, track record| SC[Scorer]
    PH[(Price history)] -->|daily price bars| SC
    S -->|new opinions, reversals| PM["Portfolio manager (LLM)"]
    S -->|position links, reversals| CB
    CB[Context builder] -->|context| PM
    PM <-->|price & risk check| TE[Trade engine]
    PM -->|proposals| A["Approval app (you)"]
    A -->|re-price on confirm| TE
    A -->|decisions, kill switch| S
    A -->|confirmed orders| IB[(Interactive Brokers)]
    IB -->|prices, option chains| TE
    IB -->|positions, prices| CB
    IB -->|fills, order status| S

    classDef llm fill:#f5a35c,stroke:#c46a1c,color:#000
    classDef human fill:#b48ce0,stroke:#7a4fb0,color:#000
    class X,PM llm
    class A human
```

**Key:** orange = LLM step, purple = human decision, everything else = ordinary code or external service.

## Reading it

- **Front half (Watcher → Opinion store):** shared by backtest and live use. Backtest feeds it old videos; live mode feeds it new ones. The Watcher only records videos; the MacBook downloads the audio for the videos it transcribes (D-018).
- **Scorer:** grades opinions after the fact against daily price history and builds each YouTuber's track record. You decide whom the portfolio manager listens to, from those track records (D-041).
- **Back half (Context builder → Interactive Brokers):** live use only. One LLM role decides; code prices and enforces limits; you approve. When you confirm, the trade is re-priced before it's sent, and fills from IB are recorded against our own position records.
- **The Opinion store is the database:** besides opinions it holds grades, the proposal log, orders, fills and positions (D-023).
