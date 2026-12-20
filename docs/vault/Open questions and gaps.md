---
tags: [open-questions]
updated: 2026-12-20
---

# Open questions and gaps

Things not yet decided, or not yet covered by the design. Move items to the [[Decision log]] as they're settled.

## Could change the plan

- **Content volume.** tastylive streams many hours a day, and Chris Vecchio appears in only part of it. Two years of backlog could be thousands of hours. Measure before committing; filter by show where possible. → [[Watcher]], [[Transcriber]]
- **Extractor accuracy.** Everything downstream depends on it. Needs a hand-labeled test set before the backtest is trusted. → [[Opinion extractor]]
- **Overfitting the selection.** Picking the best of a few YouTubers on the same 2 years you grade them on flatters them. Use a baseline and a hold-out period. → [[Backtest and forward test]]

## Architecture (from step 1)

- **Transcribe on the Mac mini instead of the MacBook?** _Would change D-013, so it's raised here, not decided._ Today the MacBook transcribes (D-018), so new videos wait whenever the MacBook is away or asleep. Moving transcription to the mini puts everything on one machine and keeps live processing going.
  - Options: keep it on the MacBook; move it to the mini; split it (MacBook for the backlog, mini for new videos).
  - Settled by step 3: time transcription plus speaker identification on a few real hours **on both machines**. The mini has 8 GB, so check that the models fit alongside IB Gateway. If the mini keeps up with a typical day's new videos within a few hours, the split option becomes attractive.
- **Is the Mac mini big enough?** 8 GB of memory for IB Gateway, the scheduled jobs and (maybe) transcription; disk space for transcripts, logs and the database. Settled by checking its free disk and measuring memory during step 3 runs.
- **How to reach the approval app.** The architecture rules out ports open to the internet (D-018). That leaves a web page reached over Tailscale or an outbound-only chat bot (e.g. Telegram), whose server sees the proposal text. Settled when the [[Approval app]] is designed (step 5). → also listed under Practical.
- **LLM evaluation tool.** No third-party logging or observability service for now (D-027). Revisit in step 4 if tuning the extractor against the hand-labeled clips gets painful. Options: a script plus a table (default), Braintrust, Langfuse (can be self-hosted). Settled by how many prompt iterations the extractor needs.
- **How long to keep audio and logs.** Audio starts at 7 days after import (D-029); during the backlog it could be shorter to save MacBook disk. Log retention period not yet set. Settled in step 6.

## From step 2 (contracts)

Newly open after the contracts were written. Each is noted where it's settled.

- **Speaker identification output.** The [[Transcript file]] matches each diarization speaker to a tracked YouTuber with a score. _Provisional._ Settled by step 3 on real hours: whether the score is usable (else drop it), and whether matching per speaker cluster is reliable on crosstalk-heavy tastylive shows (else match per segment).
- **Which tastylive videos are wanted.** `wanted` on the [[Video record]] and the channel `filters` in [[Reference data]] are _provisional_ until step 3's content-volume check shows whether titles and descriptions pick out Chris Vecchio's shows. If not: transcribe everything, or add a cheap pre-check (e.g. YouTube's captions) in step 4.
- **Price-history source.** [[Daily price bar]] has its shape but not its source. Settled by step 3: does IB's historical data cover 2 years of daily bars for every asset on the list? If not, choose a daily feed. Also confirm the split-adjusted, no-dividend rule and how spot metals' session close is defined in the shared calendar.
- **Stream timing.** `said_at` for streams is `actual_start_at` plus the audio offset. If the recording includes a pre-show countdown or is trimmed, times shift by minutes. That barely matters for daily grading, but check it on a few streams in step 3 or 4.
- **A second transcription worker.** The [[Transcription pending list]] has no claim step because only the MacBook transcribes. If step 3 leads to the "split" option, add a claim before two workers run at once.

## For step 4 (module deep-dives)

Things step 2 settled or noticed that the module designs need to respect:

- **Tick order on the mini:** price fetch → transcript import → extraction → scoring → (live) broker sync → context → portfolio manager. Extraction needs the previous session's close to fill `ref_price`.
- **Extractor:** process a YouTuber's backlog in `said_at` order, so `relation.prior_id` can point to opinions already extracted in the same generation. Show it that YouTuber's recent current opinions on the assets it mentions. It returns `segment_index` and `quote`, never timestamps.
- **Extractor review pile:** how you review rejected candidates (especially `unmatched_asset`) and turn them into new asset aliases. A command plus a query may be enough; decide in step 4.
- **Re-extraction and relations:** when an extraction is superseded, opinions in other transcripts may still point at its opinions through `prior_id`. Readers follow the link as recorded. Decide in step 4 whether a re-extraction of one video should also re-run later videos of the same YouTuber.
- **Scorer:** the band rule and the exact meaning of `right` for `neutral_range` (close at expiry, or the whole path) are module design. Record the method in `band_method`. Daily bars can't order two levels hit on the same day (`both_same_session`).
- **Baseline caller:** how its synthetic opinions are generated (on the same dates and horizons as the YouTuber's, or on a fixed schedule) so the comparison is fair. Its track records use the normal [[Track record]] shape.
- **Transcriber:** write to a temporary name and rename; report failures as `status: failed` files; record `settings_hash`. Deleting audio follows the `imported` list.
- **Watcher:** record only finished videos; skip upcoming and in-progress streams until they end.

## For step 5 (trade side)

The draft contracts are listed with what finalises each in [[Contracts index]]. Also open:

- **Re-price tolerance on confirm:** how far the re-priced limit may move before the order isn't sent and you're asked again.
- **Proposal expiry:** starting value is the end of the session it was made in.
- **Kill switch and working orders:** whether switching it on also cancels working entry orders (never stops).
- **Orders at IB:** a spread as one combo order or separate legs; how stops attach; the status mapping. Depends on the IB API choice.
- **Positions opened by hand at IB:** they show as unmatched in the [[Context snapshot]]. Decide whether there's ever a way to adopt one.

## Practical

- **YouTube terms of service** restrict downloading videos. Acceptable for personal use? Fallback: YouTube's own captions where available (no speaker labels).
- **Interactive Brokers:** which API (TWS API via IB Gateway, or the Client Portal web API), how often the Gateway needs a manual two-factor login, whether that can be automated, market data subscription costs, spot gold availability. → [[Interactive Brokers]]
- **Running costs:** LLM usage (backlog plus daily), market data, news feed. No server cost: the machines are already owned (D-017).
- **News source** for the context snapshot, if any. → [[Context builder]]
- **Approval app form:** phone notifications, web page, Telegram? Must not need an open internet port (D-018). → [[Approval app]]

## Operations (not yet designed)

- **Monitoring and alerts:** knowing when a stage silently stops (a download fails, the broker session drops, the extractor returns nothing for a week). The runs table (D-027) is the data source; how alerts reach you is open.
- **Kill switch and loss limits:** a daily or weekly loss limit that pauses new trades. It would switch on the [[Kill switch]] with `by: loss_limit`. → [[Risk rules]]
- **Backups:** the SQLite database, the transcripts, the LLM call body files and the voice samples on the Mac mini. Where to, and how often. LLM call files could reach hundreds of MB over the backlog.
- **Mac mini setup:** never sleep, restart after a power failure, start IB Gateway and the scheduler on boot.
- **Records:** trade history for taxes, and the proposal log for review.

## Open risk limits

- Total open risk across all positions.
- Exposure cap per asset.
→ [[Risk rules]]
