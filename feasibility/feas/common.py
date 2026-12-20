"""Shared helpers: config, secrets, machine info, results files, memory sampling, logging."""

from __future__ import annotations

import datetime as dt
import gzip
import json
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from importlib import metadata
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_DIR / "results"
DEFAULT_CONFIG = PROJECT_DIR / "feasibility.toml"
SECRETS_FILE = Path("~/.config/yts/secrets.env").expanduser()

log = logging.getLogger("feas")


# ---------------------------------------------------------------- config

def load_config(path: str | os.PathLike | None) -> dict:
    p = Path(path).expanduser() if path else DEFAULT_CONFIG
    with open(p, "rb") as f:
        cfg = tomllib.load(f)
    cfg["_path"] = str(p)
    return cfg


def work_dir(cfg: dict, *parts: str) -> Path:
    base = Path(cfg.get("paths", {}).get("work_dir", "~/yts-feas")).expanduser()
    p = base.joinpath(*parts)
    p.mkdir(parents=True, exist_ok=True)
    return p


def youtubers(cfg: dict) -> list[dict]:
    return cfg.get("youtubers", [])


# ---------------------------------------------------------------- secrets

def load_secrets() -> dict[str, str]:
    """Read KEY=VALUE lines from ~/.config/yts/secrets.env. Values are never printed or logged."""
    out: dict[str, str] = {}
    if not SECRETS_FILE.exists():
        return out
    for line in SECRETS_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip().startswith("export "):
            k = k.strip()[len("export "):]
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def secret(name: str) -> str:
    v = load_secrets().get(name) or os.environ.get(name)
    if not v:
        raise SystemExit(
            f"Missing {name}. Add a line `{name}=...` to {SECRETS_FILE} (see README, step A5)."
        )
    return v


def mask_account(acct: str) -> str:
    """U1234567 -> U*****67. Keeps the letter prefix (U = live, DU = paper) and the last 2 digits."""
    m = re.match(r"^([A-Za-z]*)(\d*)$", acct or "")
    if not m:
        return "***"
    pre, digits = m.groups()
    return pre + "*" * max(len(digits) - 2, 0) + digits[-2:]


# ---------------------------------------------------------------- machine

_MACHINE_OVERRIDE: str | None = None


def set_machine_override(name: str | None) -> None:
    global _MACHINE_OVERRIDE
    _MACHINE_OVERRIDE = name


def machine_info() -> dict:
    info = {
        "os": platform.platform(),
        "python": platform.python_version(),
        "model_name": None,
        "chip": None,
        "memory": None,
    }
    if sys.platform == "darwin":
        try:
            out = subprocess.run(
                ["system_profiler", "SPHardwareDataType"], capture_output=True, text=True, timeout=30
            ).stdout
            for key, field in (("Model Name", "model_name"), ("Chip", "chip"), ("Memory", "memory")):
                m = re.search(rf"{key}:\s*(.+)", out)
                if m:
                    info[field] = m.group(1).strip()
        except Exception as e:  # noqa: BLE001
            info["system_profiler_error"] = str(e)
    info["machine"] = machine_name(info)
    return info


def machine_name(info: dict | None = None) -> str:
    if _MACHINE_OVERRIDE:
        return _MACHINE_OVERRIDE
    info = info or {}
    model = (info.get("model_name") or "").lower()
    if not model and sys.platform == "darwin":
        model = (machine_info_light() or "").lower()
    if "mini" in model:
        return "mini"
    if "macbook" in model:
        return "macbook"
    return re.sub(r"[^a-z0-9]+", "-", platform.node().lower()) or "unknown"


def machine_info_light() -> str | None:
    try:
        out = subprocess.run(
            ["system_profiler", "SPHardwareDataType"], capture_output=True, text=True, timeout=30
        ).stdout
        m = re.search(r"Model Name:\s*(.+)", out)
        return m.group(1).strip() if m else None
    except Exception:  # noqa: BLE001
        return None


def package_versions(names: list[str]) -> dict[str, str | None]:
    out = {}
    for n in names:
        try:
            out[n] = metadata.version(n)
        except metadata.PackageNotFoundError:
            out[n] = None
    return out


def git_commit() -> str | None:
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=PROJECT_DIR, capture_output=True, text=True, timeout=10
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", "feas"], cwd=PROJECT_DIR, capture_output=True, text=True, timeout=10
        ).stdout.strip()
        return sha + ("-dirty" if dirty else "") if sha else None
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- time and numbers

def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(t: dt.datetime | None) -> str | None:
    if t is None:
        return None
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def hms(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def parse_hms(s: str | int | float) -> float:
    """'1:02:03', '02:03', '123' or 123 -> seconds."""
    if isinstance(s, (int, float)):
        return float(s)
    parts = [float(p) for p in str(s).strip().split(":")]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    v = sorted(values)
    k = (len(v) - 1) * q / 100
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def r(x, n=2):
    return None if x is None else round(float(x), n)


# ---------------------------------------------------------------- results

def write_summary(check: str, summary_lines: list[str], data: dict, machine: str | None = None) -> Path:
    """Write ONE results file: results/<check>__<machine>.json, readable lines first."""
    machine = machine or machine_name()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = {
        "summary_lines": summary_lines,
        "check": check,
        "machine": machine,
        "written_at": iso(utcnow()),
        "code_version": git_commit(),
        **data,
    }
    p = RESULTS_DIR / f"{check}__{machine}.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(out, indent=1, default=str))
    tmp.rename(p)
    print("\n" + "\n".join(summary_lines))
    print(f"\nSummary written to {p}")
    return p


def read_json(p: Path, default=None):
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(p: Path, obj) -> None:
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, default=str))
    tmp.rename(p)


def append_jsonl(p: Path, obj) -> None:
    with open(p, "a") as f:
        f.write(json.dumps(obj, default=str) + "\n")


def read_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass  # a line cut short by an interruption
    return out


def gz_size(data: bytes) -> int:
    return len(gzip.compress(data, compresslevel=6))


# ---------------------------------------------------------------- logging

def setup_logging(cfg: dict, command: str) -> Path:
    logdir = work_dir(cfg, "logs")
    p = logdir / f"{command}-{utcnow().strftime('%Y%m%dT%H%M%SZ')}.log"
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = logging.FileHandler(p)
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))
    root.handlers = [fh, ch]
    for noisy in ("urllib3", "httpx", "huggingface_hub", "filelock", "ib_async", "matplotlib", "numba"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    log.info("log file: %s", p)
    return p


# ---------------------------------------------------------------- memory

def pressure_level() -> int | None:
    """macOS memory pressure: 1 normal, 2 warning, 4 critical."""
    if sys.platform != "darwin":
        return None
    try:
        out = subprocess.run(
            ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True, timeout=5
        ).stdout.strip()
        return int(out)
    except Exception:  # noqa: BLE001
        return None


def memory_snapshot() -> dict:
    import psutil

    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    return {
        "total_gb": r(vm.total / 1e9),
        "available_gb": r(vm.available / 1e9),
        "swap_used_gb": r(sw.used / 1e9),
        "pressure_level": pressure_level(),
    }


def gateway_processes() -> list[dict]:
    """IB Gateway / TWS java processes, by command line."""
    import psutil

    out = []
    for p in psutil.process_iter(["name", "cmdline", "memory_info"]):
        try:
            cmd = " ".join(p.info.get("cmdline") or []).lower()
            if any(k in cmd for k in ("ibgateway", "ib gateway", "jts", "ibcalpha", "tws")) and (
                "java" in (p.info.get("name") or "").lower() or "java" in cmd or "gateway" in cmd
            ):
                out.append({"name": p.info.get("name"), "rss_gb": r(p.info["memory_info"].rss / 1e9)})
        except Exception:  # noqa: BLE001
            continue
    return out


class MemorySampler(threading.Thread):
    """Samples this process tree's RSS and system memory every second, tracking peaks per stage."""

    def __init__(self, interval: float = 1.0):
        super().__init__(daemon=True)
        import psutil

        self.proc = psutil.Process()
        self.interval = interval
        self.stage = "idle"
        self.peaks: dict[str, dict] = {}
        self._stop_evt = threading.Event()
        self._lock = threading.Lock()
        self._n = 0

    def set_stage(self, name: str) -> None:
        with self._lock:
            self.stage = name

    def run(self) -> None:
        import psutil

        while not self._stop_evt.is_set():
            try:
                rss = self.proc.memory_info().rss
                for c in self.proc.children(recursive=True):
                    try:
                        rss += c.memory_info().rss
                    except psutil.Error:
                        pass
                vm = psutil.virtual_memory()
                sw = psutil.swap_memory()
                lvl = pressure_level() if self._n % 5 == 0 else None
                self._n += 1
                with self._lock:
                    pk = self.peaks.setdefault(
                        self.stage,
                        {"rss_peak_gb": 0.0, "available_min_gb": 1e9, "swap_used_peak_gb": 0.0, "pressure_max": None},
                    )
                    pk["rss_peak_gb"] = max(pk["rss_peak_gb"], rss / 1e9)
                    pk["available_min_gb"] = min(pk["available_min_gb"], vm.available / 1e9)
                    pk["swap_used_peak_gb"] = max(pk["swap_used_peak_gb"], sw.used / 1e9)
                    if lvl is not None:
                        pk["pressure_max"] = max(pk["pressure_max"] or 0, lvl)
            except Exception:  # noqa: BLE001
                pass
            self._stop_evt.wait(self.interval)

    def stop(self) -> None:
        self._stop_evt.set()

    def report(self) -> dict:
        with self._lock:
            return {k: {kk: (r(vv) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in self.peaks.items()}


def thermal_state() -> str | None:
    if sys.platform != "darwin":
        return None
    try:
        out = subprocess.run(["pmset", "-g", "therm"], capture_output=True, text=True, timeout=10).stdout
        lines = [l.strip() for l in out.splitlines() if l.strip() and not l.startswith("Note")]
        return " | ".join(lines)[:300]
    except Exception:  # noqa: BLE001
        return None


def which(cmd: str) -> str | None:
    # look next to the running Python first (the venv's bin holds the pip-installed deno)
    cand = Path(sys.executable).parent / cmd
    if cand.exists():
        return str(cand)
    return shutil.which(cmd)


class Stopwatch:
    def __init__(self):
        self.t0 = time.monotonic()

    @property
    def sec(self) -> float:
        return time.monotonic() - self.t0
