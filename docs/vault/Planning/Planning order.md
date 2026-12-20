---
tags: [planning]
updated: 2026-12-20
---

# Planning order

The order in which the architecture is planned. Each step runs in its own session from a prompt built with [[Session prompt template]]. A session reads what the step lists, writes its outputs back into this vault, and is done when the "done when" line is true.

**Approach:** a thin top-down pass first (skeleton and contracts), then modules one by one, then deployment. Modules mostly talk through data, so settling how they connect first means each module can be designed on its own without making its own assumptions about formats, timestamps or storage.

**Rule for every step:** if a module design needs to change a contract or an earlier decision, the change goes through the contract note and the [[Decision log]], never silently into the module note.

## Always read

Every session reads these, in addition to its step's own list:

- [[Home]]
- [[Plan overview]]
- [[System diagram]]
- [[Decision log]]
- [[Architecture overview]] and the `Contracts/` folder, once it exists

## Steps

### 1. Architecture skeleton
- [x] Status (done 2026-12-20 → [[Architecture overview]], D-017 to D-029)

Settle the cross-cutting choices every module inherits:

- what runs where (MacBook vs. a small always-on machine for the broker connection)
- language and repo layout
- how modules hand off: proposed default is one Python codebase, modules as packages, handing off through database tables and a scheduler, not network services
- time conventions (UTC everywhere) and ID formats
- config and secrets
- logging and error handling

**Also read:** [[Open questions and gaps]], [[Roadmap]], all component notes (skim).
**Outputs:** new note `Architecture/Architecture overview`; new entries in the [[Decision log]].
**Done when:** each cross-cutting choice is decided or listed as an open question with the options and what would settle it.

### 2. Contracts
- [x] Status (done 2026-12-20 → [[Contracts index]], D-030 to D-044)

Define the data on every arrow in the [[System diagram]]:

- opinion: existed as `Reference/Opinion schema`, reviewed and moved to [[Opinion record]]
- transcript format
- context snapshot
- proposal
- trade engine tool interface (what the portfolio manager can ask it)
- order sent to the broker
- grade record and proposal log entry

**Also read:** all component notes, [[Opinion record]], [[Risk rules]].
**Outputs:** `Contracts/` folder, one note per contract, each with fields, who writes it, who reads it, and an example.
**Done when:** every arrow in the diagram maps to a contract note.

### 3. Feasibility checks (alongside steps 1–2)
- [ ] Status

- Content volume: hours per week per channel; how much of tastylive features Chris Vecchio.
- Transcription and speaker identification speed on the MacBook, on a few real hours. Also time it on the Mac mini (M1, 8 GB): it decides whether transcription moves there (see [[Open questions and gaps]]).
- Interactive Brokers API access, market data subscriptions and cost, spot gold availability.

**Also read:** [[Watcher]], [[Transcriber]], [[Interactive Brokers]].
**Outputs:** findings note `Planning/Feasibility findings`; updates to [[Open questions and gaps]]; any change to step 1's decisions logged in the [[Decision log]].
**Done when:** each check has a measured answer or a clear reason it can't be measured yet.

Note: results here can change step 1. If transcription is too slow locally, "what runs where" changes.

### 4. Module deep-dives: front half
Design each module's internals against the contracts. Can run in parallel once step 2 is done, one session per module.

- [ ] [[Watcher]]
- [ ] [[Transcriber]]
- [ ] [[Opinion extractor]]
- [ ] [[Opinion store]]
- [ ] [[Scorer]]

**Also read:** that module's note, the contracts it reads and writes (see [[Contracts index]]), the "For step 4" section of [[Open questions and gaps]], [[Feasibility findings]] if it exists.
**Outputs:** that module's note filled in, especially "Stack and deployment"; new entries in the [[Decision log]].
**Done when:** the module could be built from its note without further design questions, or the remaining questions are listed.

**Then:** a consistency review in a fresh session that hasn't seen the module work. It checks every module note against the contracts and the decision log and lists mismatches.

### 5. Module deep-dives: trade side (deferred)
- [ ] [[Context builder]]
- [ ] [[Trade engine]]
- [ ] [[Portfolio manager]]
- [ ] [[Approval app]]

Deliberately held until the backtest shows which YouTubers are worth following, since that may change what the trade side needs. Same pattern and consistency review as step 4. This step also finalises the draft trade-side contracts; what finalises each is listed in [[Contracts index]].

### 6. Deployment and operations
- [ ] Status

Pull together what each module needs:

- scheduling
- monitoring and alerts
- backups
- kill switch and loss limits
- secrets
- Interactive Brokers session handling
- records for taxes

**Also read:** all module notes, [[Risk rules]], [[Open questions and gaps]].
**Outputs:** `Architecture/Deployment and operations`; updates to [[Risk rules]] and [[Decision log]].
**Done when:** someone could set the system up on its machines from the vault alone.
