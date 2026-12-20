---
tags: [contract, conventions]
updated: 2026-12-20
status: final
---

# Contract conventions

Rules every contract note follows, so each note only has to describe its own fields. Settled in step 2 (D-030, D-043), building on [[Architecture overview]] (D-024, D-025, D-028).

## Status of a contract

- **final:** modules can be built against it. Changes go through the contract note and the [[Decision log]].
- **draft:** fully written, but expected to change. The note says what would finalise it.
- A field marked **provisional** depends on a feasibility check (step 3). The note says what result would change it.

## IDs

Our IDs are a lowercase type prefix, an underscore and a [ULID](https://github.com/ulid/spec) (26 characters, Crockford base 32, sorts by creation time), e.g. `op_01MA5XAGNR96Q14DR9GPQY77ZX`.

| Prefix | Record | Contract |
|---|---|---|
| `run_` | Job run | [[Run record]] |
| `tr_` | Imported transcript | [[Transcript file]] |
| `ext_` | Extraction of one transcript for one YouTuber | [[Extraction record]] |
| `op_` | Opinion | [[Opinion record]] |
| `llm_` | One LLM API request and its response | [[LLM call record]] |
| `gr_` | Grade of one opinion | [[Grade record]] |
| `trk_` | Track record snapshot | [[Track record]] |
| `snap_` | Context snapshot | [[Context snapshot]] |
| `px_` | Priced trade (trade engine output) | [[Trade engine tool interface]] |
| `pr_` | Proposal | [[Proposal]] |
| `dec_` | Your decision on a proposal | [[Proposal log entry]] |
| `ord_` | Order we send to the broker | [[Order]] |
| `pos_` | Position (our grouping of IB legs) | [[Opinion-to-position link]] |
| `ks_` | Kill switch change | [[Kill switch]] |

Not every table needs one of our IDs:

- **Outside IDs are kept as given** and used as the key where they are naturally unique: YouTube `video_id` and `channel_id`, IB contract ID (`conid`), IB order and permanent IDs, IB execution ID (`exec_id`).
- **Hand-written keys** in config files are short lowercase slugs: `youtuber_id` (e.g. `trader_nick`), `asset_id` (e.g. `GLD`, upper case as traded). See [[Reference data]].
- Rows that are just a pair of keys (e.g. a position–opinion link) or a value per key (e.g. a price bar per asset and session) use the pair as the key.

## Time

Every time field is one of these types, and its name says which:

| Name ends in | Type | Format | Example |
|---|---|---|---|
| `_at` | **UTC timestamp** | ISO 8601 with `Z`, always timezone-aware | `2026-12-18T15:45:15Z` |
| `_on` | **Exchange session date**: a New York trading session, per the shared exchange calendar | `YYYY-MM-DD` | `2026-12-17` |
| `_sec` | Offset or duration in seconds (e.g. position in a video) | number | `2715.4` |
| `_days` | Count of trading sessions, unless the note says calendar days | integer | `20` |

- No field holds a local time. Display converts UTC to New York time (D-024).
- Option expiry is a session date (`expiry_on`).
- Session dates and trading-day counts are only computed by the shared calendar module.

## Provenance

- **Every derived record carries `run_id`,** the run that wrote it, and `created_at` (UTC). The [[Run record]] holds the code version, and for LLM steps the model and prompt version.
- Records written on the MacBook (transcripts) carry the MacBook run's `run_id` in the file. The mini creates the run row when it imports the file.
- **Records are immutable** unless a note says otherwise (D-004). A change is a new row: a new opinion, a new decision, a new grade, a position event. The few exceptions are named in their notes (e.g. a run's `ended_at` and counts, an item failure's attempt count).

## Numbers and money

- Prices and money are decimals in code (Python `Decimal`), stored as text in SQLite so nothing is rounded by floating point. In JSON they are numbers. Currency is USD unless a field says otherwise.
- Percentages are stored as plain percent numbers (`2.4` means 2.4%), and field names end in `_pct`.
- Option prices are per share, as quoted. Money amounts (`max_loss`, P&L) are in dollars for the whole position.

## Files

Files that cross a boundary (the [[Transcript file]], the [[LLM call record]] body, the [[Context snapshot]] document) carry `schema_version`, an integer starting at 1. A reader rejects a version it doesn't know. The database row that refers to a file records its path, relative to the machine's data folder, and its SHA-256 hash.

## Pending work and failures

How each stage finds its work (D-022) and records failures (D-028).

- **Pending = input with no output from this stage, and not set aside.** For example, the extractor's pending work is current transcripts that have a tracked YouTuber and no [[Extraction record]] yet.
- **A stage always writes an output marker, even when the result is empty.** An extraction that finds no opinions still writes an extraction record with `opinions_count: 0`, so the transcript isn't pending again.
- **Deliberate re-runs are explicit commands** (e.g. `yts extract --redo`), never a side effect of the scheduled tick.
- **Failures** go in one shared `item_failures` table:

| Field | Type | Filled by | Values or rules |
|---|---|---|---|
| `stage` | text | code | `transcribe`, `import`, `extract`, `score`, `context`, `portfolio`, … |
| `item_id` | text | code | the input's key (e.g. a `video_id` or `tr_` ID) |
| `attempts` | integer | code | incremented on each failure |
| `last_error` | text | code | short message; details are in the log |
| `last_run_id` | text | code | the run of the last failure |
| `last_attempt_at` | UTC timestamp | code | |
| `set_aside_at` | UTC timestamp or null | code | set when `attempts` reaches `max_attempts` (config, starting at 3). Set-aside items are no longer pending |
| `resolved_at` | UTC timestamp or null | code or you | set when the item later succeeds, or when you clear it for another try |

This is one of the few tables that is updated in place: one row per stage and item.

## Code definition

Each contract is a Pydantic model in `yts.common` (shared) or in the module that owns it. That model is the single definition in code. Database tables follow the models, with migrations in `yts.store`.

Related: [[Contracts index]], [[Architecture overview]], [[Decision log]]
