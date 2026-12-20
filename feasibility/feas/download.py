"""yt-dlp wrappers (audio, sections, captions) and the download soak test."""

from __future__ import annotations

import logging
import random
import re
import subprocess
import sys
import time
from pathlib import Path

from .common import (
    Stopwatch,
    append_jsonl,
    machine_info,
    machine_name,
    package_versions,
    pct,
    r,
    read_jsonl,
    utcnow,
    iso,
    which,
    work_dir,
    write_summary,
)

log = logging.getLogger("feas.download")

ERROR_PATTERNS = [
    ("bot_check", r"Sign in to confirm|not a bot|confirm you.re not"),
    ("http_429", r"HTTP Error 429|Too Many Requests"),
    ("http_403", r"HTTP Error 403|Forbidden"),
    ("unavailable", r"Private video|members-only|Join this channel|Video unavailable|has been removed|age-restricted|Sign in to confirm your age"),
    ("format", r"Requested format is not available|No video formats found"),
    ("js_runtime", r"JavaScript runtime|jsc|deno|n challenge|nsig|signature extraction"),
    ("network", r"timed out|Connection reset|Temporary failure|Network is unreachable|getaddrinfo"),
]


def classify_error(stderr: str) -> str:
    for kind, pat in ERROR_PATTERNS:
        if re.search(pat, stderr, re.I):
            return kind
    return "other"


def ytdlp_base(cfg: dict) -> list[str]:
    cmd = [sys.executable, "-m", "yt_dlp", "--no-progress", "--no-playlist", "--newline"]
    dl = cfg.get("download", {})
    if dl.get("cookies_from_browser"):
        cmd += ["--cookies-from-browser", dl["cookies_from_browser"]]
    deno = which("deno")
    if deno:
        cmd += ["--js-runtimes", f"deno:{deno}"]
    return cmd


def run_ytdlp(cmd: list[str], timeout: float) -> tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        return 124, e.stdout or "", (e.stderr or "") + "\nTIMEOUT"


def fetch_audio(cfg: dict, video_id: str, dest_dir: Path, timeout: float = 4 * 3600) -> dict:
    """Download best audio for one video. Returns a measurement dict (never raises for yt-dlp failures)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video_id}"
    cmd = ytdlp_base(cfg) + [
        "-f", "bestaudio",
        "-o", str(dest_dir / f"{video_id}.%(ext)s"),
        "--print", "before_dl:META\t%(duration)s\t%(live_status)s\t%(release_timestamp)s\t%(timestamp)s\t%(format_id)s\t%(abr)s",
        "--print", "after_move:FILE\t%(filepath)s",
        url,
    ]
    sw = Stopwatch()
    rc, out, err = run_ytdlp(cmd, timeout)
    res = {"video_id": video_id, "ok": False, "seconds": r(sw.sec, 1), "finished_at": iso(utcnow())}
    path = None
    for line in out.splitlines():
        if line.startswith("META\t"):
            f = line.split("\t")
            res.update(
                duration_sec=_num(f[1]), live_status=f[2], release_ts=_num(f[3]), upload_ts=_num(f[4]),
                format_id=f[5], abr_kbps=_num(f[6]),
            )
        elif line.startswith("FILE\t"):
            path = Path(line.split("\t", 1)[1].strip())
    if rc == 0 and path and path.exists():
        res.update(ok=True, path=str(path), bytes=path.stat().st_size)
    else:
        res.update(error_kind=classify_error(err), error_tail=_tail(err))
    return res


def fetch_section(cfg: dict, video_id: str, start: float, end: float, dest: Path) -> dict:
    """Download only [start, end] seconds of a video's audio (for voice samples)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video_id}"
    stem = dest.with_suffix("")
    cmd = ytdlp_base(cfg) + [
        "-f", "bestaudio",
        "--download-sections", f"*{start:.0f}-{end:.0f}",
        "--force-keyframes-at-cuts",
        "-o", str(stem) + ".%(ext)s",
        "--print", "after_move:FILE\t%(filepath)s",
        url,
    ]
    rc, out, err = run_ytdlp(cmd, 1800)
    for line in out.splitlines():
        if line.startswith("FILE\t"):
            p = Path(line.split("\t", 1)[1].strip())
            if p.exists():
                return {"ok": True, "path": str(p)}
    return {"ok": False, "error_kind": classify_error(err), "error_tail": _tail(err)}


def fetch_captions(cfg: dict, video_id: str, dest_dir: Path) -> dict:
    """Which caption tracks exist, and download English ones (manual or auto) as VTT."""
    import json

    dest_dir.mkdir(parents=True, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video_id}"
    cmd = ytdlp_base(cfg) + [
        "--skip-download",
        "--write-subs", "--write-auto-subs",
        "--sub-langs", "en,en-US,en-GB,en-orig",
        "--sub-format", "vtt",
        "--write-info-json", "--no-write-comments",
        "-o", str(dest_dir / f"{video_id}.%(ext)s"),
        url,
    ]
    sw = Stopwatch()
    rc, out, err = run_ytdlp(cmd, 600)
    res = {"video_id": video_id, "seconds": r(sw.sec, 1)}
    info_p = dest_dir / f"{video_id}.info.json"
    if info_p.exists():
        try:
            info = json.loads(info_p.read_text())
            subs = info.get("subtitles") or {}
            autos = info.get("automatic_captions") or {}
            res["manual_en"] = any(k.startswith("en") for k in subs)
            res["auto_en"] = any(k.startswith("en") for k in autos)
            res["duration_sec"] = info.get("duration")
        finally:
            info_p.unlink(missing_ok=True)  # big; only the flags are kept
        vtts = sorted(dest_dir.glob(f"{video_id}*.vtt"))
        res["vtt_files"] = [str(v) for v in vtts]
        res["ok"] = True
    else:
        res.update(ok=False, error_kind=classify_error(err), error_tail=_tail(err))
    return res


def vtt_text(path: Path) -> str:
    """Plain text from a VTT file, dropping timing lines, tags and the repeated lines auto-captions produce."""
    lines, last = [], None
    for line in Path(path).read_text(errors="ignore").splitlines():
        line = line.strip()
        if not line or "-->" in line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if line and line != last:
            lines.append(line)
            last = line
    return " ".join(lines)


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _tail(err: str, n: int = 3) -> str:
    lines = [l for l in err.splitlines() if l.strip() and ("ERROR" in l or "WARNING" in l)] or err.splitlines()
    return " / ".join(lines[-n:])[:400]


# ---------------------------------------------------------------- soak

def soak(cfg: dict, args) -> None:
    """Download many backlog videos at realistic pacing; measure speed and failures; delete audio afterwards."""
    sc = cfg.get("soak", {})
    max_videos = args.max_videos or sc.get("max_videos", 40)
    max_hours = args.max_hours or sc.get("max_wall_hours", 8)
    smin, smax = sc.get("sleep_min_sec", 5), sc.get("sleep_max_sec", 20)
    min_dur = sc.get("min_duration_sec", 600)

    inv_dir = work_dir(cfg, "inventory")
    pool = []
    for p in inv_dir.glob("*.videos.jsonl"):
        for v in read_jsonl(p):
            if v.get("finished") and (v.get("duration_sec") or 0) >= min_dur:
                pool.append(v)
    if not pool:
        raise SystemExit("No inventory found on this machine. Run `uv run feas inventory` first (README, sitting 1).")

    soak_dir = work_dir(cfg, "soak")
    logp = soak_dir / "log.jsonl"
    done = {d["video_id"] for d in read_jsonl(logp)}
    bench_ids = {v["video_id"] for v in cfg.get("bench", {}).get("videos", [])}
    rng = random.Random(42)
    rng.shuffle(pool)
    todo = [v for v in pool if v["video_id"] not in done and v["video_id"] not in bench_ids]

    sw = Stopwatch()
    n_new = 0
    log.info("soak: %d already done, up to %d videos or %.1f h", len(done), max_videos, max_hours)
    for v in todo:
        if len(done) + n_new >= max_videos or sw.sec > max_hours * 3600:
            break
        log.info("soak %d/%d: %s (%.0f min)", len(done) + n_new + 1, max_videos, v["video_id"], v["duration_sec"] / 60)
        res = fetch_audio(cfg, v["video_id"], soak_dir / "audio", timeout=3 * 3600)
        res["channel_key"] = v.get("channel_key")
        res["api_duration_sec"] = v.get("duration_sec")
        if res.get("ok"):
            Path(res["path"]).unlink(missing_ok=True)  # measurement only
            res.pop("path", None)
        else:
            log.warning("  failed: %s %s", res.get("error_kind"), res.get("error_tail"))
        append_jsonl(logp, res)
        n_new += 1
        time.sleep(rng.uniform(smin, smax))
    summarize_soak(cfg)


def summarize_soak(cfg: dict) -> None:
    rows = read_jsonl(work_dir(cfg, "soak") / "log.jsonl")
    ok = [x for x in rows if x.get("ok")]
    fail = [x for x in rows if not x.get("ok")]
    kinds: dict[str, int] = {}
    for x in fail:
        kinds[x.get("error_kind", "other")] = kinds.get(x.get("error_kind", "other"), 0) + 1
    mbps = [x["bytes"] / 1e6 / x["seconds"] for x in ok if x.get("seconds")]
    sec_per_audio_h = [x["seconds"] / (x["duration_sec"] / 3600) for x in ok if x.get("duration_sec")]
    mb_per_audio_h = [x["bytes"] / 1e6 / (x["duration_sec"] / 3600) for x in ok if x.get("duration_sec")]
    audio_h = sum((x.get("duration_sec") or 0) for x in ok) / 3600
    # longest run of consecutive failures, and where failures start
    run = best = 0
    first_fail = None
    for i, x in enumerate(rows):
        if x.get("ok"):
            run = 0
        else:
            run += 1
            best = max(best, run)
            first_fail = first_fail if first_fail is not None else i
    data = {
        "machine_info": machine_info(),
        "versions": package_versions(["yt-dlp", "yt-dlp-ejs", "deno"]),
        "cookies_used": bool(cfg.get("download", {}).get("cookies_from_browser")),
        "attempted": len(rows),
        "ok": len(ok),
        "failed": len(fail),
        "failure_kinds": kinds,
        "first_failure_index": first_fail,
        "longest_failure_streak": best,
        "audio_hours_downloaded": r(audio_h, 1),
        "mb_per_sec": {"median": r(pct(mbps, 50)), "p10": r(pct(mbps, 10)), "p90": r(pct(mbps, 90))},
        "download_sec_per_audio_hour": {"median": r(pct(sec_per_audio_h, 50), 0), "p90": r(pct(sec_per_audio_h, 90), 0)},
        "audio_mb_per_hour": {"median": r(pct(mb_per_audio_h, 50), 0)},
        "formats": sorted({str(x.get("format_id")) for x in ok}),
        "failure_examples": [{k: x.get(k) for k in ("video_id", "error_kind", "error_tail")} for x in fail[:5]],
        "first_at": rows[0].get("finished_at") if rows else None,
        "last_at": rows[-1].get("finished_at") if rows else None,
    }
    lines = [
        f"Download soak on {machine_name()}: {len(ok)}/{len(rows)} videos OK, {data['audio_hours_downloaded']} audio hours.",
        f"Speed: median {data['mb_per_sec']['median']} MB/s; {data['download_sec_per_audio_hour']['median']} s of download per audio hour "
        f"(p90 {data['download_sec_per_audio_hour']['p90']}); about {data['audio_mb_per_hour']['median']} MB of audio per hour.",
        f"Failures: {kinds or 'none'}; longest streak {best}.",
    ]
    write_summary("soak", lines, data)
