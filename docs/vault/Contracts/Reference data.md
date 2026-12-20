---
tags: [contract]
updated: 2026-12-20
status: final
---

# Reference data

**Status:** final shape. The contents (which channels, assets and aliases) change as you go. The `filters` field is **provisional**.

## Purpose

The hand-edited lists almost every module reads: the channels to watch, the YouTubers being tracked (with their voice samples and whether you follow them), and the assets an opinion can name. They're config, not derived records, so they sit in the repo beside `config/settings.toml`. Every change shows up in git history (D-026, D-041).

## Arrows

Not a diagram arrow. A shared input, read by the [[Watcher]], [[Transcriber]], [[Opinion extractor]], [[Scorer]], [[Portfolio manager]] and [[Trade engine]].

## Who writes, who reads

- **Writes:** you, by editing `config/youtubers.toml` and `config/assets.toml`.
- **Reads:** the modules above, through the shared config loader. Every [[Run record]] stores a hash of the config it ran with, so a change in these lists is traceable.

## YouTubers and channels: `config/youtubers.toml`

### Channel

| Field | Type | Values or rules |
|---|---|---|
| `channel_id` | text | YouTube channel ID, as given |
| `handle` | text | e.g. `@TraderNick`, for humans only |
| `youtuber_ids` | list of text | tracked YouTubers who may appear on this channel |
| `filters` | list of rules or empty | **Provisional.** Which videos are worth transcribing, e.g. title patterns for the tastylive shows Chris Vecchio hosts. Set by step 3's content-volume check. If titles and descriptions can't identify his shows, this stays empty and every video is transcribed (or a cheaper caption check is added in step 4) |
| `backtest_from_on` | session date | how far back the backtest replays this channel |

### YouTuber

| Field | Type | Values or rules |
|---|---|---|
| `youtuber_id` | text | slug, e.g. `trader_nick`, `chris_vecchio`. Never reused |
| `display_name` | text | e.g. `Trader Nick` |
| `voice_samples` | list of text | file names in the data folder's `voice_samples/` (kept permanently, D-029) |
| `followed` | bool | whether the [[Portfolio manager]] acts on this YouTuber's opinions. Default `false` |
| `followed_since_on` | session date or null | when you set `followed` |
| `selection_track_record_id` | text or null | the `trk_` record your choice rests on ([[Track record]]) |
| `note` | text | your reason, in a line |

### Example

```toml
[[channels]]
channel_id = "UC4tQe8Yb1nKzR2vJ7wLmP3A"
handle = "@TraderNick"
youtuber_ids = ["trader_nick"]
filters = []
backtest_from_on = "2024-12-02"

[[channels]]
channel_id = "UCq9Vm4bL7xNfT2cYw8KdH1E"
handle = "@tastylive"
youtuber_ids = ["chris_vecchio"]
filters = [{ field = "title", contains_any = ["Chris Vecchio", "Vecchio"] }]   # provisional, illustrative
backtest_from_on = "2024-12-02"

[[youtubers]]
youtuber_id = "trader_nick"
display_name = "Trader Nick"
voice_samples = ["trader_nick_01.wav", "trader_nick_02.wav"]
followed = true
followed_since_on = "2026-12-01"
selection_track_record_id = "trk_01M8N70700K2W8XQ0D7HNB3TCR"
note = "Beats baseline in-sample and in the hold-out; 61 graded opinions."
```

## Assets: `config/assets.toml`

| Field | Type | Values or rules |
|---|---|---|
| `asset_id` | text | the symbol as used in opinions and grades, e.g. `GLD`, `SPY`, `UUP`, `XAUUSD` |
| `name` | text | e.g. `SPDR Gold Shares` |
| `kind` | text | `stock`, `etf`, `metal_spot`, `index_proxy` |
| `aliases` | list of text | words and themes that map to this asset, e.g. `["gold", "the yellow metal"]` for GLD, `["the dollar", "DXY"]` for UUP. The extractor picks an `asset_id` from this list; anything that matches nothing is rejected as `unmatched_asset` (see [[Extraction record]]) |
| `price_symbol` | text | the symbol at the price-history source. **Provisional** until the source is chosen (see [[Daily price bar]]) |
| `options` | bool | options are listed and liquid enough to trade |
| `tradable` | bool | the [[Trade engine]] may trade it. `false` keeps an asset gradable without trading it (e.g. `XAUUSD` until spot gold is confirmed at IB) |

```toml
[[assets]]
asset_id = "GLD"
name = "SPDR Gold Shares"
kind = "etf"
aliases = ["gold", "the yellow metal", "bullion"]
price_symbol = "GLD"
options = true
tradable = true
```

**One asset per theme.** A theme maps to exactly one tradable stand-in, so an opinion always has a single asset to grade (D-003). If the YouTuber names a different instrument for the same theme (DXY vs. UUP), the opinion uses the stand-in and keeps the spoken words in `asset_phrase` ([[Opinion record]]).

Related: [[Contracts index]], [[Contract conventions]]
