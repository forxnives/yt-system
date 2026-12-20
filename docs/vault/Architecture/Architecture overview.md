---
tags: [architecture]
updated: 2026-12-20
status: decided
---

# Architecture overview

The cross-cutting choices every module inherits. Settled in step 1 of the [[Planning order]]; the decisions are D-017 to D-029 in the [[Decision log]]. Module internals are not here (step 4). The data on each arrow is in [[Contracts index]] (step 2).

Anything marked **provisional** depends on the feasibility checks (step 3) and says what result would change it.

## At a glance

- **Two machines.** The Mac mini is always on and is the system's home. The MacBook does the transcription.
- **One Python codebase**, one repo, one package with a sub-package per module. The vault lives in the repo.
- **Modules hand off through database tables and files on disk,** run by the operating system's scheduler. No network services, queues or workflow engines.
- **One SQLite database,** owned by the Mac mini. No other machine opens it.
- **UTC everywhere;** times are displayed in New York time.
- **Prefixed, time-sortable IDs;** every job run gets a `run_id`.
- **Config in a TOML file in the repo** (risk limits included). Secrets sit in one file outside the repo. Our code never holds the IB password.
- **The database is the record; logs are for debugging.** No third-party logging or LLM-observability service for now.
- **Audio is temporary.** Transcripts are kept forever.

## What runs where

| Machine | Role | Runs |
|---|---|---|
| **Mac mini** (M1, 8 GB) | Home, always on | Database, scheduler, [[Watcher]] (finding new videos), [[Opinion extractor]], [[Scorer]], [[Context builder]], [[Portfolio manager]], [[Trade engine]], [[Approval app]], IB Gateway |
| **MacBook Air** (M5, 24 GB) | Transcription worker | Audio download for the videos it transcribes, [[Transcriber]] |
| Windows mini PC | Not used | — |

```mermaid
flowchart LR
    subgraph MINI["Mac mini (always on)"]
        DB[(SQLite database)]
        SCHED[launchd: yts tick]
        INBOX[/transcript inbox/]
        GW[IB Gateway]
        APP[Approval app]
    end
    subgraph MBA["MacBook Air (when awake)"]
        WK[yts worker: download → transcribe → delete audio]
    end
    YT[(YouTube)]
    IB[(Interactive Brokers)]
    YOU([You])

    SCHED --> DB
    WK -->|"pending list (SSH)"| MINI
    YT -->|audio| WK
    WK -->|transcript files| INBOX
    INBOX --> DB
    GW <--> IB
    APP <--> YOU
```

**Why the Mac mini:** it's already owned, it's at home, and it runs macOS. IB Gateway runs on macOS. Downloads from a home connection are far less likely to be blocked by YouTube than downloads from a data centre. 8 GB is enough for SQLite, IB Gateway and short Python jobs.

**Why transcription stays on the MacBook:** that's D-013. **Provisional:** running transcription on the Mac mini as well would put everything on one machine. It would also mean new videos keep moving when the MacBook is away or asleep. That would change D-013, so it's an open question. It's settled by timing transcription and speaker identification on the mini in step 3. See [[Open questions and gaps]].

### Rules

- **One owner for the database.** Only the Mac mini opens it. The MacBook exchanges files, never database connections.
- **An outage must never be dangerous.** Stops on outright positions live at IB as standing orders, and options are defined-risk (D-015). If the mini is down, you get no proposals for a while, and that's all.
- **No ports open to the internet.** The machines reach each other over SSH on a private network (Tailscale), which works both at home and away. The approval app is reached the same way, or through an outbound-only chat bot. Its form is still open.

### The transcription handoff

1. The Mac mini's `tick` marks videos that need transcribing.
2. When the MacBook is awake and on power, its scheduled `yts worker` job asks the mini (over SSH) for the pending list.
3. For each video, the worker downloads the audio and transcribes it. It then writes the transcript file to the mini's inbox folder.
4. The mini's next `tick` imports the inbox into the database and the pipeline carries on.

The audio never needs to exist on the mini. The pending list and the file format are defined in [[Transcription pending list]] and [[Transcript file]].

## Language and repo layout

- **Python** (3.13 or newer; the exact version is pinned to what the transcription libraries support). **uv** manages the environment and dependencies.
- The heavy transcription libraries (torch, pyannote and similar) are an **optional dependency group**, installed only on the machine that transcribes.
- **Each stage is a command** that can be run by hand: `yts watch`, `yts extract`, `yts score` and so on. `yts tick` runs the scheduled stages in order.
- **One package talks to IB:** `broker`. No other module imports the IB library.
- **One shared package**, `common`, holds config, database access, IDs, time and logging, so modules don't each make their own.

```
yts/                         repo (private Git)
├── pyproject.toml, uv.lock
├── config/settings.toml      non-secret config, incl. risk limits
├── src/yts/
│   ├── common/               config, db, ids, time, logging
│   ├── watcher/
│   ├── transcriber/
│   ├── extractor/
│   ├── store/                database schema and migrations
│   ├── scorer/
│   ├── context/
│   ├── portfolio/
│   ├── trade_engine/
│   ├── approval/
│   ├── broker/               the only code that talks to IB
│   └── cli.py
├── tests/
└── docs/vault/               this Obsidian vault
```

Data lives **outside the repo**, in a data folder on each machine (database, transcripts, inbox, logs on the mini; temporary audio on the MacBook). `.obsidian/workspace.json` is git-ignored, because it changes every time the vault is opened.

## How modules hand off

- **Through database tables and files on disk.** Small structured records go in tables. Large items (transcripts, and audio while it exists) are files, and the database row records each file's path and hash.
- **Stages fetch their own work and are safe to re-run.** Each stage asks the database what upstream records have no output from it yet, then processes them. A crash or a second run never processes anything twice. This fits immutable records (D-004).
- **Scheduling uses the operating system:** launchd on both Macs. On the mini, `yts tick` runs the stages in order a few times a day, with a lock so two runs never overlap. On the MacBook, `yts worker` runs when the machine is awake and on power.
- **Two places where the hand-off is direct instead of through the database:**
  - The [[Trade engine]] is a function the [[Portfolio manager]] calls in the same process (D-007).
  - **Confirm → re-price → send** runs immediately when you confirm, without waiting for the scheduler.
- **Not used:** network services between modules, message queues, and workflow engines (Airflow, Prefect, Dagster). They add moving parts without solving anything that comes up a few times a day.

## Time

- **UTC everywhere** in storage and code. Datetimes always carry a timezone and are written as ISO 8601 with `Z` (e.g. `2026-12-18T15:45:15Z`).
- **Exchange session dates are a separate type.** A daily price bar belongs to a trading session (a New York date), not a UTC date. Fields say which they are.
- **One shared module owns the exchange calendar.** It handles trading days (for `expires_at`), session open and close, the "first and last 15 minutes" rule and time to the close. No module does its own calendar arithmetic.
- **Display in New York time** (America/New_York), labelled as ET.

## IDs and provenance

- **Our IDs are a type prefix plus a time-sortable unique ID** (ULID or UUIDv7), e.g. `op_01JFZ8Q2X3…`. They're unique across machines, sort in creation order and are easy to search for in logs. The full prefix list is in [[Contract conventions]].
- **Outside IDs are kept as given**, next to ours: YouTube video and channel IDs, IB contract IDs and order IDs.
- **Every job run gets a `run_id`.** Every record a run writes, and every log line, carries it. The run itself records the code version (git commit), and for LLM steps the model and prompt version. Any opinion or proposal can then be traced to exactly what produced it, and records made by a re-extraction are distinguishable.

## Config and secrets

- **Config:** `config/settings.toml` in the repo, loaded into a Pydantic settings model. A small untracked override file on each machine holds things like paths. Lists such as channels and the asset list can sit in their own files beside it.
- **Risk limits are config in the repo.** Every change shows up in git history. Each proposal records the limits in force when it was made.
- **Secrets** (LLM API keys, YouTube API key, Hugging Face token, any bot token) go in **one file outside the repo**, `~/.config/yts/secrets.env`, readable only by you. They're loaded at startup and never logged.
- **Our code never holds your IB password.** It connects to IB Gateway on the same machine; only the Gateway logs in. How the Gateway logs in and how often you re-authenticate is a step 3 and step 6 question.
- **Paper or live** is an explicit setting, defaulting to paper.
- **Spending caps** are set at each LLM provider.

## Logging

- **The database is the record.** Proposals, the context snapshot each one saw, your decisions, and every LLM call (model, prompt, response, tokens, cost) are stored as data. That's what makes the system auditable, and it's the only place this information has to live.
- **Logs are for debugging.** They're JSON lines with `run_id`, stage and item ID, one file per day, kept for a set period, plus readable console output when a command is run by hand. They use Python's standard logging.
- **A runs table** records each job run: start, end, status, items processed and failed, and the error. Monitoring (step 6) becomes simple queries on it, such as "no new transcripts for 3 days" or "the extractor produced nothing for a week".
- **No third-party logging or observability service** (e.g. PostHog, Braintrust, Langfuse) for now. One person, a few runs a day: a table and a log file cover it, and transcripts don't leave the machines unnecessarily. An LLM evaluation tool is worth reconsidering in step 4 if tuning the extractor against the hand-labelled clips gets painful.

## Error handling

- **One bad item doesn't stop the batch.** A failed item records its error and attempt count. It's retried on later runs up to a set limit, then set aside for you to review.
- **LLM output that doesn't fit the schema is rejected and logged, never guessed at** (already in [[Opinion extractor]]).
- **Money paths fail closed.** Any error on the trade side means no proposal and no order, never a fallback.
- **Orders are never re-sent automatically.** Each order carries our own reference. Before any re-send, the system checks IB's open orders for that reference, so a timeout can't turn into a duplicate order.
- **Each stage writes in a transaction,** so a crash leaves either the whole result or none of it.

## Audio and storage

- **Audio is temporary.** The worker deletes a video's audio a set number of days after its transcript has been imported (`audio_retention_days`, starting at 7). Audio for failed or doubtful transcriptions is kept until the problem is resolved.
- **Kept permanently:** transcripts (so opinions can be re-extracted later with a better prompt or model) and the voice samples used for speaker identification.
- If audio is ever needed again, it can be downloaded again from YouTube while the video is still up. Every opinion's quote links to the video moment there.

## Still open

Listed with options and what settles them in [[Open questions and gaps]]:

- Whether transcription moves to the Mac mini (would change D-013)
- Whether the Mac mini's 8 GB and disk are enough
- IB API choice and Gateway login routine
- Approval app form, now with the "no open ports" constraint

Related: [[System diagram]], [[Plan overview]], [[Decision log]], [[Planning order]]
