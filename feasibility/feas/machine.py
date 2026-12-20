"""Machine capacity (free disk, memory with IB Gateway) and the setup checker (`feas doctor`)."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .common import (
    SECRETS_FILE,
    gateway_processes,
    load_secrets,
    machine_info,
    memory_snapshot,
    package_versions,
    pressure_level,
    r,
    which,
    work_dir,
    write_summary,
)

log = logging.getLogger("feas.machine")


def machine(cfg: dict, args) -> None:
    import psutil

    mi = machine_info()
    home = Path.home()
    du = shutil.disk_usage(home)
    wd = work_dir(cfg)
    used_by_work = sum(f.stat().st_size for f in wd.rglob("*") if f.is_file())
    # 60 s of memory samples, to see the steady state rather than one moment
    avail, swap, lvl = [], [], []
    for i in range(12):
        vm, sw = psutil.virtual_memory(), psutil.swap_memory()
        avail.append(vm.available / 1e9)
        swap.append(sw.used / 1e9)
        lvl.append(pressure_level() or 0)
        time.sleep(5)
    procs = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            procs.append((p.info["name"], p.info["memory_info"].rss / 1e9))
        except Exception:  # noqa: BLE001
            pass
    top = {}
    for n, g in procs:
        top[n] = top.get(n, 0) + g
    top = sorted(top.items(), key=lambda kv: -kv[1])[:8]
    gw = gateway_processes()
    data = {
        "machine_info": mi,
        "disk": {"total_gb": r(du.total / 1e9, 0), "free_gb": r(du.free / 1e9, 1), "work_dir_gb": r(used_by_work / 1e9, 2)},
        "memory": {**memory_snapshot(), "available_min_gb_60s": r(min(avail)), "available_mean_gb_60s": r(sum(avail) / len(avail)),
                   "swap_used_max_gb_60s": r(max(swap)), "pressure_max_60s": max(lvl)},
        "top_processes_gb": [[n, r(g)] for n, g in top],
        "ib_gateway": gw,
        "uptime_days": r((time.time() - psutil.boot_time()) / 86400, 1),
    }
    lines = [
        f"{mi['machine']} ({mi.get('chip')}, {mi.get('memory')}): {data['disk']['free_gb']} GB free of {data['disk']['total_gb']} GB.",
        f"Memory over 60 s: {data['memory']['available_mean_gb_60s']} GB available on average (min {data['memory']['available_min_gb_60s']}), "
        f"swap {data['memory']['swap_used_max_gb_60s']} GB, pressure level max {data['memory']['pressure_max_60s']}.",
        f"IB Gateway running: {bool(gw)} {[g['rss_gb'] for g in gw]} GB. Top processes: {', '.join(f'{n} {g:.1f}' for n, g in top[:5])} GB.",
    ]
    write_summary("machine", lines, data)


def doctor(cfg: dict, args) -> None:
    """Check this machine is ready. Prints OK / FIX lines; writes nothing."""
    ok = True

    def say(good: bool, msg: str, fix: str = ""):
        nonlocal ok
        ok &= good
        print(("  OK   " if good else "  FIX  ") + msg + ("" if good else f"\n         -> {fix}"))

    mi = machine_info()
    print(f"\nMachine: {mi['machine']} ({mi.get('model_name')}, {mi.get('chip')}, {mi.get('memory')})")
    say(sys.platform == "darwin", "running on macOS", "these scripts are written for the Macs")
    say(shutil.which("ffmpeg") is not None, "ffmpeg installed", "brew install ffmpeg")
    say(which("deno") is not None, "deno (JavaScript runtime for yt-dlp) available", "uv sync (it comes with yt-dlp[deno]), or brew install deno")
    v = package_versions(["yt-dlp", "mlx-whisper", "pyannote.audio", "torch", "ib_async"])
    say(all(v.values()), f"Python packages: {v}", "cd feasibility && uv sync")

    s = load_secrets()
    say(SECRETS_FILE.exists(), f"secrets file {SECRETS_FILE}", "create it (README A5)")
    if SECRETS_FILE.exists():
        mode = SECRETS_FILE.stat().st_mode & 0o777
        say(mode & 0o077 == 0, "secrets file readable only by you", f"chmod 600 {SECRETS_FILE}")
    want = ["YOUTUBE_API_KEY", "HF_TOKEN"] if args.role in ("all", "macbook") else ["HF_TOKEN"]
    for k in want:
        say(bool(s.get(k)), f"{k} present (value not shown)", f"add {k}=... to {SECRETS_FILE}")

    if s.get("YOUTUBE_API_KEY") and args.role in ("all", "macbook"):
        import requests

        try:
            resp = requests.get("https://www.googleapis.com/youtube/v3/channels",
                                params={"part": "id", "forHandle": cfg["channels"][0]["handle"], "key": s["YOUTUBE_API_KEY"]}, timeout=20)
            items = resp.json().get("items") if resp.status_code == 200 else None
            say(bool(items), f"YouTube API key works and finds {cfg['channels'][0]['handle']}",
                f"HTTP {resp.status_code}: {resp.text[:150]} (check the key, the API is enabled, and the handle)")
            for ch in cfg["channels"][1:]:
                resp = requests.get("https://www.googleapis.com/youtube/v3/channels",
                                    params={"part": "id", "forHandle": ch["handle"], "key": s["YOUTUBE_API_KEY"]}, timeout=20)
                say(bool(resp.status_code == 200 and resp.json().get("items")), f"channel {ch['handle']} found", "fix the handle in feasibility.toml")
        except Exception as e:  # noqa: BLE001
            say(False, "YouTube API reachable", str(e)[:150])

    if s.get("HF_TOKEN"):
        try:
            from huggingface_hub import hf_hub_download

            model = cfg.get("bench", {}).get("diarization_model", "pyannote/speaker-diarization-community-1")
            hf_hub_download(model, "config.yaml", token=s["HF_TOKEN"])
            say(True, f"Hugging Face token can read {model}")
        except Exception as e:  # noqa: BLE001
            say(False, "Hugging Face model access", f"accept the terms on https://huggingface.co/{cfg.get('bench', {}).get('diarization_model', 'pyannote/speaker-diarization-community-1')} ({str(e)[:120]})")

    bc = cfg.get("bench", {})
    vids = [x for x in bc.get("videos", []) if x.get("video_id")]
    say(len(vids) >= 2, f"{len(vids)} bench videos set", "fill [[bench.videos]] in feasibility.toml (README B)")
    for y in cfg.get("youtubers", []):
        n = sum(1 for x in y.get("voice_samples", []) if x.get("video_id"))
        say(n >= 1, f"{y['youtuber_id']}: {n} voice sample(s)", "fill voice_samples in feasibility.toml (README B)")

    if args.role in ("all", "mini"):
        gw = gateway_processes()
        say(bool(gw), "IB Gateway is running", "start IB Gateway and log in to the paper account (README A7)")
        if gw:
            try:
                from .ibcheck import connect

                ib = connect(cfg, client_id=79)
                say(True, f"API connection to IB Gateway on port {cfg.get('ib', {}).get('port', 4002)}")
                ib.disconnect()
            except Exception as e:  # noqa: BLE001
                say(False, "API connection to IB Gateway", f"enable the API in Gateway settings, port {cfg.get('ib', {}).get('port', 4002)} ({str(e)[:100]})")
    try:
        out = subprocess.run(["pmset", "-g"], capture_output=True, text=True, timeout=10).stdout
        sleep_line = next((l for l in out.splitlines() if l.strip().startswith("sleep")), "")
        print(f"  info power setting: {sleep_line.strip() or 'unknown'} (the mini should never sleep)")
    except Exception:  # noqa: BLE001
        pass
    print("\nAll good." if ok else "\nFix the lines marked FIX, then run doctor again.")
