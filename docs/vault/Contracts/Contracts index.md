---
tags: [contracts, index]
updated: 2026-12-20
status: decided
---

# Contracts index

The data on every arrow of the [[System diagram]]. Settled in step 2 of the [[Planning order]]; the decisions are D-030 to D-044 in the [[Decision log]]. Each contract is one note in this folder with its purpose, arrows, writers and readers, fields and an example. Rules shared by all of them (IDs, time types, provenance, pending work, failures) are in [[Contract conventions]].

**Rule:** a module design (steps 4 and 5) that needs a contract changed makes the change in the contract note and the Decision log, never silently in the module note.

## Arrows → contracts

Edge IDs are those in `System diagram.canvas`. e12 to e18 were added in step 2 (D-031).

| Edge | Arrow | Contract(s) | Status |
|---|---|---|---|
| e12 | YouTube → [[Watcher]]: new videos | [[Video record]] (what the Watcher keeps of YouTube's listing) | final |
| e1 | [[Watcher]] → [[Transcriber]]: video records | [[Video record]], [[Transcription pending list]] | final |
| e13 | YouTube → [[Transcriber]]: audio, downloaded by the MacBook | Audio is a temporary file inside the worker (D-029), not a contract; its hash and length are recorded in the [[Transcript file]] | final |
| e2 | [[Transcriber]] → [[Opinion extractor]]: transcript files | [[Transcript file]] (and the transcript record made on import) | final, speaker fields provisional |
| e3 | [[Opinion extractor]] → [[Opinion store]]: opinions | [[Opinion record]], [[Extraction record]], [[LLM call record]] | final |
| e5 | [[Opinion store]] ↔ [[Scorer]]: opinions / grades, track record | [[Opinion record]] in; [[Grade record]], [[Track record]] out | final |
| e14 | Price history → [[Scorer]]: daily price bars | [[Daily price bar]] (also sets each opinion's `ref_price`) | final, source provisional |
| e4 | [[Opinion store]] → [[Portfolio manager]]: new opinions, reversals | [[Opinion record]] (current extractions of followed YouTubers, per [[Reference data]]); which ones it saw is in the [[Context snapshot]] | final |
| e15 | [[Opinion store]] → [[Context builder]]: position links, reversals | [[Opinion-to-position link]], [[Opinion record]] | final |
| e10 | [[Interactive Brokers]] → [[Context builder]]: positions, prices | [[Broker data]] | **draft** |
| e8 | [[Context builder]] → [[Portfolio manager]]: context | [[Context snapshot]] | **draft** |
| e7 | [[Portfolio manager]] ↔ [[Trade engine]]: price & risk check | [[Trade engine tool interface]] | **draft** |
| e9 | [[Interactive Brokers]] → [[Trade engine]]: prices, option chains | [[Broker data]] | **draft** |
| e6 | [[Portfolio manager]] → [[Approval app]]: proposals | [[Proposal]], [[LLM call record]] | **draft** |
| e16 | [[Approval app]] → [[Trade engine]]: re-price on confirm | [[Trade engine tool interface]] (`reprice`) | **draft** |
| e17 | [[Approval app]] → [[Opinion store]]: decisions, kill switch | [[Proposal log entry]], [[Kill switch]] | final |
| e11 | [[Approval app]] → [[Interactive Brokers]]: confirmed orders | [[Order]] | **draft** |
| e18 | [[Interactive Brokers]] → [[Opinion store]]: fills, order status | [[Order]] (order events, fills), [[Opinion-to-position link]] | **draft** (events), final (link) |

## Cross-cutting records

| Contract | What it is | Status |
|---|---|---|
| [[Contract conventions]] | IDs and prefixes, time types, provenance, pending work and failures | final |
| [[Reference data]] | YouTubers, channels, followed list, asset list (config files) | final, channel filters provisional |
| [[Run record]] | one row per job run; every derived record carries its `run_id` | final |
| [[LLM call record]] | every LLM request and response | final |
| [[Opinion-to-position link]] | our position record, its events and the opinions behind it | final, legs follow [[Order]] |

## What finalises the drafts

All draft contracts are written in full and are finalised in step 5, when the trade-side modules are designed. Their audit fields (IDs, `run_id`, account, limits in force, snapshot reference, decisions) are already final (D-032).

| Contract | Finalised by |
|---|---|
| [[Broker data]] | IB API choice; market data subscriptions (step 3); whether IB is the price source |
| [[Order]] | IB API choice: status mapping, combo vs. legs, how stops attach |
| [[Context snapshot]] | [[Context builder]] design; subscriptions (IV, greeks); news source (or none) |
| [[Trade engine tool interface]] | [[Trade engine]] and [[Portfolio manager]] design: request fields, strategy menu, hints |
| [[Proposal]] | [[Portfolio manager]] and [[Approval app]] design: action and reason-code lists, expiry time |

## Provisional fields (wait on step 3)

| Field | Contract | What would change it |
|---|---|---|
| `speakers[].youtuber_id`, `match_score` | [[Transcript file]] | Speaker identification on real hours: if it gives no usable score, drop `match_score`; if it can't match reliably per speaker cluster, matching moves to segments |
| `wanted`, channel `filters` | [[Video record]], [[Reference data]] | Content volume: whether titles and descriptions pick out Chris Vecchio's tastylive shows |
| `source`, adjustment rule, metals session | [[Daily price bar]] | Whether IB's history covers 2 years of every asset, or a separate feed is needed |

Related: [[System diagram]], [[Architecture overview]], [[Decision log]], [[Open questions and gaps]]
