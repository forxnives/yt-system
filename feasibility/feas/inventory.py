"""Content volume, channel filters, stream timing and captions (check A + captions part of check B)."""

from __future__ import annotations

import datetime as dt
import logging
import random
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests

from .common import (
    append_jsonl,
    iso,
    machine_info,
    parse_iso,
    pct,
    r,
    read_json,
    read_jsonl,
    secret,
    utcnow,
    work_dir,
    write_json,
    write_summary,
)
from .download import fetch_captions, vtt_text

log = logging.getLogger("feas.inventory")
API = "https://www.googleapis.com/youtube/v3/"
SHORT_MAX_SEC = 180
SEPARATORS = re.compile(r"\s+[|•–—-]\s+|\s*\|\s*|:\s+")


# ---------------------------------------------------------------- YouTube Data API

class YT:
    def __init__(self, key: str):
        self.key = key
        self.units = 0
        self.s = requests.Session()

    def get(self, endpoint: str, **params) -> dict:
        params["key"] = self.key
        for attempt in range(5):
            resp = self.s.get(API + endpoint, params=params, timeout=30)
            self.units += 1
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (403, 400) and "quota" not in resp.text.lower():
                raise SystemExit(f"YouTube API error {resp.status_code} on {endpoint}: {resp.text[:300]}")
            log.warning("YouTube API %s on %s, retrying", resp.status_code, endpoint)
            time.sleep(2 ** attempt)
        raise SystemExit(f"YouTube API kept failing on {endpoint}: {resp.status_code} {resp.text[:300]}")


def resolve_channel(yt: YT, ch: dict) -> dict:
    if ch.get("channel_id"):
        d = yt.get("channels", part="snippet,contentDetails", id=ch["channel_id"])
    else:
        d = yt.get("channels", part="snippet,contentDetails", forHandle=ch["handle"])
    items = d.get("items") or []
    if not items:
        raise SystemExit(
            f"Channel {ch.get('handle') or ch.get('channel_id')} not found. Open the channel on YouTube and copy the "
            "@handle from its URL into feasibility.toml."
        )
    it = items[0]
    return {
        "channel_id": it["id"],
        "title": it["snippet"]["title"],
        "uploads": it["contentDetails"]["relatedPlaylists"]["uploads"],
    }


def iso_duration(s: str | None) -> int:
    if not s:
        return 0
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s)
    if not m:
        return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def list_channel(yt: YT, ch: dict, since: dt.datetime, out_p: Path) -> None:
    """Write one line per video published since `since`, with the fields a Video record needs."""
    info = resolve_channel(yt, ch)
    ids: list[str] = []
    token = None
    pages = 0
    while True:
        params = dict(part="contentDetails", playlistId=info["uploads"], maxResults=50)
        if token:
            params["pageToken"] = token
        d = yt.get("playlistItems", **params)
        pages += 1
        page_dates = []
        for it in d.get("items", []):
            pub = parse_iso(it["contentDetails"].get("videoPublishedAt"))
            if pub is None:
                continue
            page_dates.append(pub)
            if pub >= since:
                ids.append(it["contentDetails"]["videoId"])
        token = d.get("nextPageToken")
        if not token or (page_dates and max(page_dates) < since) or pages > 1000:
            break
    log.info("%s: %d videos since %s (%d pages)", ch["key"], len(ids), since.date(), pages)

    tmp = out_p.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    for i in range(0, len(ids), 50):
        d = yt.get("videos", part="snippet,contentDetails,liveStreamingDetails", id=",".join(ids[i:i + 50]))
        for it in d.get("items", []):
            sn, cd, ls = it["snippet"], it["contentDetails"], it.get("liveStreamingDetails") or {}
            append_jsonl(tmp, {
                "video_id": it["id"],
                "channel_key": ch["key"],
                "channel_id": info["channel_id"],
                "title": sn.get("title", ""),
                "description": sn.get("description", ""),
                "published_at": sn.get("publishedAt"),
                "broadcast": sn.get("liveBroadcastContent"),  # none / upcoming / live
                "finished": sn.get("liveBroadcastContent") == "none",
                "duration_sec": iso_duration(cd.get("duration")),
                "actual_start_at": ls.get("actualStartTime"),
                "actual_end_at": ls.get("actualEndTime"),
                "scheduled_start_at": ls.get("scheduledStartTime"),
            })
    tmp.rename(out_p)
    write_json(out_p.with_suffix(".meta.json"), {**info, "listed_at": iso(utcnow()), "since": iso(since)})


# ---------------------------------------------------------------- analysis

def show_names(videos: list[dict]) -> dict[str, str]:
    """Guess each video's show from its title: the title part that recurs most across the channel."""
    parts_of = {}
    freq = Counter()
    for v in videos:
        parts = {p.strip().strip("|").strip() for p in SEPARATORS.split(v["title"]) if len(p.strip()) >= 4}
        parts = {p for p in parts if not re.fullmatch(r"[\d/.,\s]+", p)}
        keys = {p.lower() for p in parts}
        parts_of[v["video_id"]] = parts
        freq.update(keys)
    out = {}
    for v in videos:
        best, bestn = None, 0
        for p in parts_of[v["video_id"]]:
            n = freq[p.lower()]
            if n > bestn:
                best, bestn = p, n
        out[v["video_id"]] = best if bestn >= 5 else "(other)"
    return out


def weekly_hours(videos: list[dict], since: dt.datetime, until: dt.datetime) -> dict:
    weeks = defaultdict(float)
    for v in videos:
        t = parse_iso(v["published_at"])
        weeks[(t - since).days // 7] += v["duration_sec"] / 3600
    n_weeks = max(1, (until - since).days // 7)
    series = [weeks.get(i, 0.0) for i in range(n_weeks)]
    return {
        "mean": r(sum(series) / n_weeks, 1),
        "median": r(pct(series, 50), 1),
        "p90": r(pct(series, 90), 1),
        "last_13_weeks_mean": r(sum(series[-13:]) / min(13, n_weeks), 1),
    }


def analyse_channel(cfg: dict, ch: dict, videos: list[dict], since, until) -> dict:
    vids = [v for v in videos if v["finished"] and v["duration_sec"] > 0]
    longs = [v for v in vids if v["duration_sec"] > SHORT_MAX_SEC]
    shorts = [v for v in vids if v["duration_sec"] <= SHORT_MAX_SEC]
    lives = [v for v in longs if v.get("actual_start_at")]
    hours = lambda vs: sum(v["duration_sec"] for v in vs) / 3600  # noqa: E731

    shows = show_names(longs)
    res = {
        "channel_key": ch["key"],
        "handle": ch.get("handle"),
        "videos_total": len(vids),
        "shorts": len(shorts),
        "long_videos": len(longs),
        "live_streams": len(lives),
        "hours_total_excl_shorts": r(hours(longs), 0),
        "hours_live": r(hours(lives), 0),
        "hours_per_week_excl_shorts": weekly_hours(longs, since, until),
        "duration_min_median": r(pct([v["duration_sec"] / 60 for v in longs], 50), 0),
        "unfinished_skipped": len([v for v in videos if not v["finished"]]),
    }

    # who is named where, per tracked YouTuber on this channel
    by_show = defaultdict(list)
    for v in longs:
        by_show[shows[v["video_id"]]].append(v)
    yt_cfg = {y["youtuber_id"]: y for y in cfg.get("youtubers", [])}
    filters = {}
    for yid in ch.get("youtuber_ids", []):
        rx = re.compile(yt_cfg[yid]["name_regex"], re.I)
        t = {v["video_id"]: bool(rx.search(v["title"])) for v in longs}
        d = {v["video_id"]: bool(rx.search(v["description"] or "")) for v in longs}
        show_share = {s: sum(t[v["video_id"]] or d[v["video_id"]] for v in vs) / len(vs) for s, vs in by_show.items()}
        his_shows = {s for s, sh in show_share.items() if sh >= 0.5 and len(by_show[s]) >= 3 and s != "(other)"}
        cand = {
            "F1_title": lambda v: t[v["video_id"]],
            "F2_description": lambda v: d[v["video_id"]],
            "F3_title_or_description": lambda v: t[v["video_id"]] or d[v["video_id"]],
            "F4_his_shows": lambda v: shows[v["video_id"]] in his_shows,
            "F5_F3_or_F4": lambda v: t[v["video_id"]] or d[v["video_id"]] or shows[v["video_id"]] in his_shows,
        }
        filters[yid] = {
            "name_regex": yt_cfg[yid]["name_regex"],
            "his_shows": sorted(his_shows),
            "candidates": {
                name: {
                    "videos": sum(1 for v in longs if f(v)),
                    "hours": r(hours([v for v in longs if f(v)]), 0),
                    "hours_per_week": r(hours([v for v in longs if f(v)]) / max(1, (until - since).days / 7), 1),
                }
                for name, f in cand.items()
            },
            "_flags": {"title": t, "desc": d},
        }
    res["filters"] = filters

    top = sorted(by_show.items(), key=lambda kv: -hours(kv[1]))[:30]
    res["top_shows"] = []
    for s, vs in top:
        row = {"show": s, "videos": len(vs), "hours": r(hours(vs), 0), "live_share": r(sum(1 for v in vs if v.get("actual_start_at")) / len(vs))}
        for yid, f in filters.items():
            row[f"{yid}_named_share"] = r(sum(f["_flags"]["title"][v["video_id"]] or f["_flags"]["desc"][v["video_id"]] for v in vs) / len(vs))
        row["example_title"] = vs[0]["title"][:90]
        res["top_shows"].append(row)

    # stream timing: does the recording's length match end - start?
    deltas, start_vs_sched = [], []
    for v in lives:
        a, b = parse_iso(v.get("actual_start_at")), parse_iso(v.get("actual_end_at"))
        if a and b:
            deltas.append(v["duration_sec"] - (b - a).total_seconds())
        s = parse_iso(v.get("scheduled_start_at"))
        if a and s:
            start_vs_sched.append((a - s).total_seconds())
    res["stream_timing"] = {
        "streams_with_start_and_end": len(deltas),
        "recording_minus_live_span_sec": {
            "p10": r(pct(deltas, 10), 0), "median": r(pct(deltas, 50), 0), "p90": r(pct(deltas, 90), 0),
            "min": r(min(deltas), 0) if deltas else None, "max": r(max(deltas), 0) if deltas else None,
        },
        "share_within_60s": r(sum(1 for x in deltas if abs(x) <= 60) / len(deltas)) if deltas else None,
        "share_shorter_by_over_5min": r(sum(1 for x in deltas if x < -300) / len(deltas)) if deltas else None,
        "actual_minus_scheduled_start_sec_median": r(pct(start_vs_sched, 50), 0),
    }
    return res


# ---------------------------------------------------------------- captions sample

def captions_phase(cfg: dict, channels: list[dict], videos_by_ch: dict[str, list[dict]], analyses: dict) -> dict:
    icfg = cfg.get("inventory", {})
    n_avail = icfg.get("caption_availability_videos", 60)
    n_name = icfg.get("caption_name_check_videos", 40)
    sleep = icfg.get("caption_sleep_sec", 4)
    cap_dir = work_dir(cfg, "captions")
    state_p = cap_dir / "results.jsonl"
    done = {x["video_id"]: x for x in read_jsonl(state_p)}
    rng = random.Random(7)

    # the sample is fixed once chosen, so a re-run resumes the same videos
    plan_p = cap_dir / "plan.json"
    plan = read_json(plan_p)
    if not plan:
        plan = []
        for ch in channels:
            if not ch.get("check_filter"):
                continue
            longs = [v for v in videos_by_ch[ch["key"]] if v["finished"] and v["duration_sec"] > SHORT_MAX_SEC]
            for yid, f in analyses[ch["key"]]["filters"].items():
                flags = f["_flags"]
                matched = [v for v in longs if flags["title"][v["video_id"]] or flags["desc"][v["video_id"]]]
                matched_ids = {v["video_id"] for v in matched}
                unmatched = [v for v in longs if v["video_id"] not in matched_ids]
                k = n_name // 2
                for v in rng.sample(matched, min(k, len(matched))):
                    plan.append({"video_id": v["video_id"], "channel_key": ch["key"], "youtuber_id": yid, "stratum": "filter_match"})
                for v in rng.sample(unmatched, min(n_name - k, len(unmatched))):
                    plan.append({"video_id": v["video_id"], "channel_key": ch["key"], "youtuber_id": yid, "stratum": "filter_no_match"})
        chosen = {p["video_id"] for p in plan}
        allv = [v for ch in channels for v in videos_by_ch[ch["key"]] if v["finished"] and v["duration_sec"] > SHORT_MAX_SEC and v["video_id"] not in chosen]
        for v in rng.sample(allv, min(n_avail, len(allv))):
            plan.append({"video_id": v["video_id"], "channel_key": v["channel_key"], "youtuber_id": None, "stratum": "availability"})
        write_json(plan_p, plan)

    yt_cfg = {y["youtuber_id"]: y for y in cfg.get("youtubers", [])}
    for i, p in enumerate(plan):
        if p["video_id"] in done:
            continue
        log.info("captions %d/%d: %s", i + 1, len(plan), p["video_id"])
        res = fetch_captions(cfg, p["video_id"], cap_dir / "vtt")
        res.update({k: p[k] for k in ("channel_key", "youtuber_id", "stratum")})
        hits = {}
        for vf in res.pop("vtt_files", []) or []:
            text = vtt_text(Path(vf))
            for y in yt_cfg.values():
                hits[y["youtuber_id"]] = max(hits.get(y["youtuber_id"], 0), len(re.findall(y["name_regex"], text, re.I)))
            hits["_words"] = max(hits.get("_words", 0), len(text.split()))
            Path(vf).unlink(missing_ok=True)  # only counts are kept
        res["name_hits"] = hits
        append_jsonl(state_p, res)
        done[p["video_id"]] = res
        time.sleep(sleep)

    rows = [done[p["video_id"]] for p in plan if p["video_id"] in done]
    ok = [x for x in rows if x.get("ok")]
    out = {
        "videos_checked": len(rows),
        "fetch_failures": {k: sum(1 for x in rows if not x.get("ok") and x.get("error_kind") == k) for k in {x.get("error_kind") for x in rows if not x.get("ok")}},
        "share_with_any_english": r(sum(1 for x in ok if x.get("manual_en") or x.get("auto_en")) / len(ok)) if ok else None,
        "share_with_manual_english": r(sum(1 for x in ok if x.get("manual_en")) / len(ok)) if ok else None,
        "by_channel": {},
        "name_check": {},
    }
    for ch in channels:
        cr = [x for x in ok if x["channel_key"] == ch["key"]]
        out["by_channel"][ch["key"]] = {
            "checked": len(cr),
            "any_english": r(sum(1 for x in cr if x.get("manual_en") or x.get("auto_en")) / len(cr)) if cr else None,
        }
    # does the filter agree with his name being spoken? (spoken name is a proxy for him appearing)
    for yid in {p["youtuber_id"] for p in plan if p["youtuber_id"]}:
        nc = {}
        for stratum in ("filter_match", "filter_no_match"):
            xs = [x for x in ok if x.get("youtuber_id") == yid and x["stratum"] == stratum and x.get("name_hits", {}).get("_words")]
            nc[stratum] = {
                "with_captions": len(xs),
                "name_spoken_2plus": sum(1 for x in xs if x["name_hits"].get(yid, 0) >= 2),
                "name_spoken_0": sum(1 for x in xs if x["name_hits"].get(yid, 0) == 0),
                "hits_median": r(pct([x["name_hits"].get(yid, 0) for x in xs], 50), 1),
            }
        out["name_check"][yid] = nc
    return out


# ---------------------------------------------------------------- command

def inventory(cfg: dict, args) -> None:
    years = cfg.get("inventory", {}).get("years", 2)
    until = utcnow()
    since = until - dt.timedelta(days=round(365.25 * years))
    inv_dir = work_dir(cfg, "inventory")
    yt = YT(secret("YOUTUBE_API_KEY"))

    channels = cfg["channels"]
    videos_by_ch = {}
    for ch in channels:
        p = inv_dir / f"{ch['key']}.videos.jsonl"
        if args.refresh or not p.exists():
            list_channel(yt, ch, since, p)
        else:
            log.info("%s: using cached listing (pass --refresh to list again)", ch["key"])
        videos_by_ch[ch["key"]] = read_jsonl(p)

    analyses = {ch["key"]: analyse_channel(cfg, ch, videos_by_ch[ch["key"]], since, until) for ch in channels}

    # a local CSV of every video with its show guess, for you to browse (not uploaded)
    import csv

    with open(inv_dir / "all_videos.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["channel", "published_at", "minutes", "was_live", "show_guess", "title"])
        for ch in channels:
            longs = [v for v in videos_by_ch[ch["key"]] if v["finished"] and v["duration_sec"] > SHORT_MAX_SEC]
            shows = show_names(longs)
            for v in longs:
                w.writerow([ch["key"], v["published_at"], round(v["duration_sec"] / 60), bool(v.get("actual_start_at")), shows[v["video_id"]], v["title"]])

    captions = None
    if not args.skip_captions:
        captions = captions_phase(cfg, channels, videos_by_ch, analyses)

    for a in analyses.values():
        for f in a["filters"].values():
            f.pop("_flags", None)

    lines = [f"Inventory over {years} years ({since.date()} to {until.date()}), YouTube API units used: {yt.units}."]
    total_all = 0.0
    for ch in channels:
        a = analyses[ch["key"]]
        total_all += a["hours_total_excl_shorts"] or 0
        lines.append(
            f"{ch['key']}: {a['long_videos']} videos ({a['live_streams']} streams, {a['shorts']} shorts skipped), "
            f"{a['hours_total_excl_shorts']} h; {a['hours_per_week_excl_shorts']['mean']} h/week "
            f"(last 13 weeks {a['hours_per_week_excl_shorts']['last_13_weeks_mean']})."
        )
        for yid, f in a["filters"].items():
            c = f["candidates"]
            lines.append(
                f"  {yid}: named in title {c['F1_title']['videos']} ({c['F1_title']['hours']} h), title or description "
                f"{c['F3_title_or_description']['videos']} ({c['F3_title_or_description']['hours']} h), his shows+names "
                f"{c['F5_F3_or_F4']['hours']} h. Shows mostly naming him: {', '.join(f['his_shows'][:5]) or 'none'}."
            )
        st = a["stream_timing"]
        if st["streams_with_start_and_end"]:
            lines.append(
                f"  stream timing: recording minus live span, median {st['recording_minus_live_span_sec']['median']} s, "
                f"{int((st['share_within_60s'] or 0) * 100)}% within 60 s."
            )
    lines.append(f"Backlog without any filter: {round(total_all)} h.")
    if captions:
        lines.append(
            f"Captions: {captions['videos_checked']} checked, English available on "
            f"{int((captions['share_with_any_english'] or 0) * 100)}%; fetch failures {captions['fetch_failures'] or 'none'}."
        )
        for yid, nc in captions["name_check"].items():
            m, n = nc["filter_match"], nc["filter_no_match"]
            lines.append(
                f"  {yid} name spoken 2+ times: {m['name_spoken_2plus']}/{m['with_captions']} filter matches, "
                f"{n['name_spoken_2plus']}/{n['with_captions']} non-matches."
            )

    write_summary("inventory", lines, {
        "machine_info": machine_info(),
        "window": {"since": iso(since), "until": iso(until), "years": years},
        "youtube_api_units": yt.units,
        "channels": analyses,
        "captions": captions,
    })
