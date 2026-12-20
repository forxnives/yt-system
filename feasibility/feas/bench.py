"""Transcription + speaker separation + speaker identification benchmark (checks C and D).

Runs stage by stage over all sample videos (download -> 16 kHz wav -> speech to text -> diarization ->
voice samples -> turn embeddings -> analysis), caching each stage's output per video, so an interrupted
run resumes where it stopped. Speech-to-text and diarization models are never loaded at the same time.
"""

from __future__ import annotations

import bisect
import csv
import difflib
import gc
import hashlib
import json
import logging
import random
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

from .common import (
    MemorySampler,
    RESULTS_DIR,
    Stopwatch,
    gateway_processes,
    gz_size,
    hms,
    iso,
    machine_info,
    machine_name,
    memory_snapshot,
    package_versions,
    parse_hms,
    pct,
    r,
    read_json,
    secret,
    thermal_state,
    utcnow,
    work_dir,
    write_json,
    write_summary,
)
from .download import fetch_audio, fetch_section

log = logging.getLogger("feas.bench")
SR = 16000
THRESHOLDS = [round(0.2 + 0.05 * i, 2) for i in range(13)]  # 0.20 .. 0.80


# ---------------------------------------------------------------- small helpers

def to_wav16k(src: Path, dst: Path) -> None:
    tmp = dst.with_suffix(".tmp.wav")
    subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
         "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(tmp)],
        check=True,
    )
    tmp.rename(dst)


def load_wav(p: Path) -> np.ndarray:
    with wave.open(str(p), "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == 1 and w.getsampwidth() == 2
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return (x.astype(np.float32) / 32768.0)


def wav_seconds(p: Path) -> float:
    with wave.open(str(p), "rb") as w:
        return w.getnframes() / w.getframerate()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def l2n(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    n[n == 0] = 1
    return x / n


def mlx_peak_gb() -> float | None:
    try:
        import mlx.core as mx

        f = getattr(mx, "get_peak_memory", None) or mx.metal.get_peak_memory
        return r(f() / 1e9)
    except Exception:  # noqa: BLE001
        return None


def mlx_reset_peak() -> None:
    try:
        import mlx.core as mx

        (getattr(mx, "reset_peak_memory", None) or mx.metal.reset_peak_memory)()
    except Exception:  # noqa: BLE001
        pass


def mlx_free() -> None:
    try:
        from mlx_whisper.transcribe import ModelHolder

        ModelHolder.model = None
        ModelHolder.model_path = None
    except Exception:  # noqa: BLE001
        pass
    gc.collect()
    try:
        import mlx.core as mx

        (getattr(mx, "clear_cache", None) or mx.metal.clear_cache)()
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- the run

class Bench:
    def __init__(self, cfg: dict, args):
        self.cfg = cfg
        self.args = args
        self.bc = cfg.get("bench", {})
        self.machine = machine_name()
        self.root = work_dir(cfg, "bench")
        self.steps_p = self.root / "steps.json"
        self.steps: dict = read_json(self.steps_p, {}) or {}
        self.videos = [v for v in self.bc.get("videos", []) if v.get("video_id")]
        if args.only:
            self.videos = [v for v in self.videos if v["video_id"] in args.only]
        if not self.videos:
            raise SystemExit("No [[bench.videos]] with a video_id in feasibility.toml (README, step B).")
        self.sampler = MemorySampler()
        self.pipe = None
        self.device_used = None
        self.youtubers = {y["youtuber_id"]: y for y in cfg.get("youtubers", [])}

    # -- bookkeeping
    def vdir(self, vid: str) -> Path:
        p = self.root / vid
        p.mkdir(parents=True, exist_ok=True)
        return p

    def record(self, key: str, step: str, **kw) -> None:
        self.steps.setdefault(key, {})[step] = {**kw, "at": iso(utcnow())}
        write_json(self.steps_p, self.steps)

    def stage(self, name: str) -> None:
        self.sampler.set_stage(name)

    def peaks(self, name: str) -> dict:
        return self.sampler.report().get(name, {})

    # -- stages
    def s_download(self) -> None:
        for v in self.videos:
            vid, vd = v["video_id"], self.vdir(v["video_id"])
            if (vd / "audio16k.wav").exists() or self.audio_file(vid):
                continue
            log.info("download %s", vid)
            self.stage(f"download:{vid}")
            res = fetch_audio(self.cfg, vid, vd)
            if not res.get("ok"):
                log.error("download failed for %s: %s %s", vid, res.get("error_kind"), res.get("error_tail"))
            res.pop("path", None)
            self.record(vid, "download", **res)

    def audio_file(self, vid: str) -> Path | None:
        c = [p for p in self.vdir(vid).glob(f"{vid}.*") if not p.name.endswith((".part", ".ytdl", ".tmp.wav"))]
        return c[0] if c else None

    def s_wav(self) -> None:
        for v in self.videos:
            vid, vd = v["video_id"], self.vdir(v["video_id"])
            wav = vd / "audio16k.wav"
            if wav.exists():
                continue
            src = self.audio_file(vid)
            if not src:
                continue
            log.info("convert %s to 16 kHz wav", vid)
            sw = Stopwatch()
            try:
                to_wav16k(src, wav)
            except Exception as e:  # noqa: BLE001
                log.error("could not convert %s: %s", vid, e)
                self.record(vid, "wav_error", error=str(e)[:300])
                continue
            self.record(vid, "wav", sec=r(sw.sec, 1), audio_sec=r(wav_seconds(wav), 1), audio_sha256=sha256_file(src),
                        audio_bytes=src.stat().st_size)

    def ready(self) -> list[dict]:
        return [v for v in self.videos if (self.vdir(v["video_id"]) / "audio16k.wav").exists()]

    def s_preflight(self) -> None:
        """Run both models on 60 s of the first video, so a setup problem shows in minutes, not at 3 a.m."""
        ready = self.ready()
        if not ready or self.steps.get("_models", {}).get("preflight", {}).get("ok"):
            return
        import torch
        import mlx_whisper

        x = load_wav(self.vdir(ready[0]["video_id"]) / "audio16k.wav")
        mid = len(x) // 2
        clip = np.ascontiguousarray(x[mid:mid + 60 * SR])
        del x
        log.info("preflight: speech to text on a 60 s clip (downloads the model the first time)")
        out = mlx_whisper.transcribe(clip, path_or_hf_repo=self.bc.get("asr_model", "mlx-community/whisper-large-v3-turbo"), language="en")
        words = len(out.get("text", "").split())
        mlx_free()
        log.info("preflight: diarization on the same clip (downloads the model the first time)")
        pipe = self.load_pipeline()
        try:
            res = pipe({"waveform": torch.from_numpy(clip)[None], "sample_rate": SR})
        except Exception as e:  # noqa: BLE001
            if self.device_used == "cpu":
                raise
            log.warning("diarization failed on %s (%s); using CPU", self.device_used, str(e)[:200])
            pipe.to(torch.device("cpu"))
            self.device_used = "cpu"
            self.args.device = "cpu"
            self.record("_models", "diar_device_fallback", from_error=str(e)[:300])
            res = pipe({"waveform": torch.from_numpy(clip)[None], "sample_rate": SR})
        spk = len(getattr(res, "speaker_diarization", res).labels())
        self.pipe = None  # not kept loaded while speech to text runs
        gc.collect()
        self.record("_models", "preflight", ok=True, words=words, speakers=spk, device=self.device_used)
        log.info("preflight OK: %d words, %d speakers in 60 s. The long run starts now; you can leave it.", words, spk)

    def s_asr(self) -> None:
        todo = [v for v in self.ready() if not (self.vdir(v["video_id"]) / "asr.json").exists()]
        if not todo:
            return
        import mlx_whisper

        model = self.bc.get("asr_model", "mlx-community/whisper-large-v3-turbo")
        self.stage("asr_load")
        sw = Stopwatch()
        mlx_whisper.transcribe(np.zeros(SR * 2, dtype=np.float32), path_or_hf_repo=model, language="en")
        self.record("_models", "asr_load", sec=r(sw.sec, 1), model=model)
        for v in todo:
            vid, vd = v["video_id"], self.vdir(v["video_id"])
            log.info("speech to text %s", vid)
            x = load_wav(vd / "audio16k.wav")
            self.stage(f"asr:{vid}")
            mlx_reset_peak()
            sw = Stopwatch()
            try:
                out = mlx_whisper.transcribe(
                    x, path_or_hf_repo=model, language="en", word_timestamps=True,
                    condition_on_previous_text=False, verbose=None,
                )
            except Exception as e:  # noqa: BLE001
                log.exception("speech to text failed for %s", vid)
                self.record(vid, "asr_error", error=str(e)[:300], mem=self.peaks(f"asr:{vid}"))
                continue
            sec = sw.sec
            segs = [
                {"start": s["start"], "end": s["end"], "text": s["text"],
                 "words": [[w["start"], w["end"], w["word"]] for w in s.get("words", [])]}
                for s in out["segments"]
            ]
            write_json(vd / "asr.json", {"model": model, "segments": segs})
            audio_sec = len(x) / SR
            self.record(vid, "asr", sec=r(sec, 1), audio_sec=r(audio_sec, 1), x_realtime=r(audio_sec / sec, 1),
                        mlx_peak_gb=mlx_peak_gb(), mem=self.peaks(f"asr:{vid}"),
                        settings={"word_timestamps": True, "condition_on_previous_text": False, "language": "en"})
            log.info("  %.0f s for %.0f min of audio (x%.1f)", sec, audio_sec / 60, audio_sec / sec)
            del x, out
        mlx_free()

    def s_parakeet(self) -> None:
        if not self.args.parakeet:
            return
        ready = self.ready()
        if not ready:
            return
        v = ready[0]
        vid, vd = v["video_id"], self.vdir(v["video_id"])
        if "parakeet" in self.steps.get(vid, {}):
            return
        try:
            from parakeet_mlx import from_pretrained

            model_id = self.bc.get("parakeet_model", "mlx-community/parakeet-tdt-0.6b-v3")
            self.stage("parakeet")
            sw = Stopwatch()
            m = from_pretrained(model_id)
            load = sw.sec
            mlx_reset_peak()
            sw = Stopwatch()
            res = m.transcribe(str(vd / "audio16k.wav"), chunk_duration=120, overlap_duration=15)
            sec = sw.sec
            audio_sec = wav_seconds(vd / "audio16k.wav")
            pk_words = norm_words(res.text)
            wh = read_json(vd / "asr.json", {})
            wh_words = norm_words(" ".join(s["text"] for s in wh.get("segments", [])))
            sim = difflib.SequenceMatcher(None, wh_words[:3000], pk_words[:3000], autojunk=False).ratio() if wh_words else None
            self.record(vid, "parakeet", model=model_id, load_sec=r(load, 1), sec=r(sec, 1), x_realtime=r(audio_sec / sec, 1),
                        words=len(pk_words), whisper_words=len(wh_words), similarity_first_3000_words=r(sim),
                        mlx_peak_gb=mlx_peak_gb(), mem=self.peaks("parakeet"))
            del m, res
        except Exception as e:  # noqa: BLE001
            log.exception("parakeet failed")
            self.record(vid, "parakeet", error=str(e)[:300])
        mlx_free()

    def load_pipeline(self):
        if self.pipe is not None:
            return self.pipe
        import torch
        from pyannote.audio import Pipeline

        model = self.bc.get("diarization_model", "pyannote/speaker-diarization-community-1")
        self.stage("diar_load")
        sw = Stopwatch()
        pipe = Pipeline.from_pretrained(model, token=secret("HF_TOKEN"))
        if pipe is None:
            raise SystemExit(f"Could not load {model}. Accept its terms on huggingface.co while signed in (README A6).")
        dev = self.args.device or ("mps" if torch.backends.mps.is_available() else "cpu")
        pipe.to(torch.device(dev))
        self.device_used = dev
        self.record("_models", "diar_load", sec=r(sw.sec, 1), model=model, device=dev)
        self.pipe = pipe
        return pipe

    def s_diarize(self) -> None:
        todo = [v for v in self.ready() if not (self.vdir(v["video_id"]) / "diar.json").exists()]
        if not todo:
            return
        import torch

        for v in todo:
            vid, vd = v["video_id"], self.vdir(v["video_id"])
            log.info("diarize %s", vid)
            x = torch.from_numpy(load_wav(vd / "audio16k.wav"))[None]
            self.stage(f"diar:{vid}")
            progress = {"last": None}

            def hook(step, artefact=None, file=None, total=None, completed=None, **kw):  # noqa: ARG001
                if step != progress["last"] or (total and completed in (total, total // 2)):
                    log.info("  diarization: %s %s", step, f"{completed}/{total}" if total else "")
                    progress["last"] = step

            sw = Stopwatch()
            pipe = self.load_pipeline()
            try:
                out = pipe({"waveform": x, "sample_rate": SR}, hook=hook)
            except Exception as e:  # noqa: BLE001
                if self.device_used == "cpu":
                    log.exception("diarization failed for %s", vid)
                    self.record(vid, "diarize_error", error=str(e)[:300], mem=self.peaks(f"diar:{vid}"))
                    continue
                log.warning("diarization failed on %s (%s); retrying on CPU", self.device_used, str(e)[:200])
                pipe.to(torch.device("cpu"))
                self.device_used = "cpu"
                self.record("_models", "diar_device_fallback", from_error=str(e)[:300])
                sw = Stopwatch()
                try:
                    out = pipe({"waveform": x, "sample_rate": SR}, hook=hook)
                except Exception as e2:  # noqa: BLE001
                    log.exception("diarization failed for %s", vid)
                    self.record(vid, "diarize_error", error=str(e2)[:300], mem=self.peaks(f"diar:{vid}"))
                    continue
            sec = sw.sec
            ann = getattr(out, "speaker_diarization", out)
            exc = getattr(out, "exclusive_speaker_diarization", None) or ann
            emb = getattr(out, "speaker_embeddings", None)
            labels = list(ann.labels())
            d = {
                "labels": labels,
                "turns": [[round(s.start, 3), round(s.end, 3), lab] for s, _, lab in ann.itertracks(yield_label=True)],
                "exclusive": [[round(s.start, 3), round(s.end, 3), lab] for s, _, lab in exc.itertracks(yield_label=True)],
                "centroids": None if emb is None else [[round(float(z), 6) for z in row] for row in np.asarray(emb)],
            }
            write_json(vd / "diar.json", d)
            audio_sec = x.shape[1] / SR
            mps_gb = None
            try:
                if self.device_used == "mps":
                    mps_gb = r(torch.mps.driver_allocated_memory() / 1e9)
            except Exception:  # noqa: BLE001
                pass
            self.record(vid, "diarize", sec=r(sec, 1), audio_sec=r(audio_sec, 1), x_realtime=r(audio_sec / sec, 1),
                        device=self.device_used, speakers=len(labels), mps_allocated_gb=mps_gb,
                        mem=self.peaks(f"diar:{vid}"))
            log.info("  %.0f s, %d speakers (x%.1f)", sec, len(labels), audio_sec / sec)
            del x, out

    def embed(self, waves: list[np.ndarray]) -> np.ndarray:
        import torch

        pipe = self.load_pipeline()
        emb = pipe._embedding  # the same model the diarization clusters with
        outs = []
        with torch.inference_mode():
            for w in waves:
                t = torch.from_numpy(np.ascontiguousarray(w, dtype=np.float32))[None, None]
                outs.append(np.asarray(emb(t))[0])
        return np.vstack(outs) if outs else np.zeros((0, 1))

    def s_voice_samples(self) -> dict:
        vs_dir = work_dir(self.cfg, "voice_samples")
        p = vs_dir / "embeddings.json"
        have = read_json(p, {}) or {}
        changed = False
        for yid, y in self.youtubers.items():
            for i, s in enumerate(y.get("voice_samples", [])):
                if not s.get("video_id"):
                    continue
                key = f"{yid}_{i}"
                sig = f"{s['video_id']}:{s['start']}:{s['end']}"
                if have.get(key, {}).get("sig") == sig:
                    continue
                start, end = parse_hms(s["start"]), parse_hms(s["end"])
                log.info("voice sample %s from %s %s-%s", key, s["video_id"], s["start"], s["end"])
                for old in vs_dir.glob(f"{key}.*"):
                    old.unlink()
                res = fetch_section(self.cfg, s["video_id"], start, end, vs_dir / f"{key}.audio")
                if not res.get("ok"):
                    log.error("voice sample %s failed: %s", key, res.get("error_tail"))
                    continue
                wav = vs_dir / f"{key}.wav"
                wav.unlink(missing_ok=True)
                to_wav16k(Path(res["path"]), wav)
                x = load_wav(wav)
                win, hop = 10 * SR, 5 * SR
                chunks = [x[i:i + win] for i in range(0, max(1, len(x) - win + 1), hop)] or [x]
                self.stage("voice_samples")
                e = self.embed(chunks)
                have[key] = {"sig": sig, "youtuber_id": yid, "seconds": r(len(x) / SR, 1),
                             "embedding": l2n(l2n(e).mean(0)).round(6).tolist()}
                changed = True
        if changed:
            write_json(p, have)
        return have

    def s_turn_embeddings(self) -> None:
        maxn = self.bc.get("max_turn_embeddings", 1500)
        min_len = self.bc.get("min_turn_sec", 1.5)
        for v in self.ready():
            vid, vd = v["video_id"], self.vdir(v["video_id"])
            if (vd / "turns.npz").exists() or not (vd / "diar.json").exists():
                continue
            d = read_json(vd / "diar.json")
            turns = [t for t in d["exclusive"] if t[1] - t[0] >= min_len]
            rng = random.Random(1)
            if len(turns) > maxn:
                turns = sorted(rng.sample(turns, maxn))
            x = load_wav(vd / "audio16k.wav")
            waves = []
            for s, e, _ in turns:
                mid = (s + e) / 2
                half = min((e - s) / 2, 5.0)
                waves.append(x[int((mid - half) * SR):int((mid + half) * SR)])
            log.info("turn embeddings %s: %d turns", vid, len(waves))
            self.stage(f"turnemb:{vid}")
            sw = Stopwatch()
            try:
                e = self.embed(waves)
            except Exception as ex:  # noqa: BLE001
                log.exception("turn embeddings failed for %s", vid)
                self.record(vid, "turn_embeddings_error", error=str(ex)[:300])
                continue
            np.savez_compressed(vd / "turns.npz", start=np.array([t[0] for t in turns]), end=np.array([t[1] for t in turns]),
                                label=np.array([t[2] for t in turns]), emb=l2n(e).astype(np.float32))
            self.record(vid, "turn_embeddings", sec=r(sw.sec, 1), turns=len(turns), mem=self.peaks(f"turnemb:{vid}"))
            del x

    # -- analysis
    def analyse(self, v: dict, refs: dict[str, np.ndarray], thr: float) -> dict | None:
        vid, vd = v["video_id"], self.vdir(v["video_id"])
        d = read_json(vd / "diar.json")
        asr = read_json(vd / "asr.json")
        if not d or not asr or not (vd / "turns.npz").exists() or not refs:
            return None
        z = np.load(vd / "turns.npz")
        t_start, t_end, t_lab, t_emb = z["start"], z["end"], z["label"].astype(str), z["emb"]
        yids = list(refs)
        R = np.vstack([refs[y] for y in yids])  # (Y, D), unit vectors
        t_score = t_emb @ R.T if len(t_emb) else np.zeros((0, len(yids)))  # (T, Y)

        labels = d["labels"]
        speech = {lab: 0.0 for lab in labels}
        for s, e, lab in d["exclusive"]:
            speech[lab] = speech.get(lab, 0.0) + (e - s)
        total_turns = sum(e - s for s, e, _ in d["turns"])
        total_excl = sum(speech.values())

        cents = d.get("centroids")
        clusters = {}
        for k, lab in enumerate(labels):
            row = {"speech_min": r(speech.get(lab, 0) / 60, 1)}
            if cents is not None and k < len(cents) and np.isfinite(cents[k]).all():
                c = l2n(np.array(cents[k]))
                row["centroid_score"] = {y: r(float(c @ refs[y]), 3) for y in yids}
            m = t_lab == lab
            if m.any():
                tm = l2n(t_emb[m].mean(0))
                row["turnmean_score"] = {y: r(float(tm @ refs[y]), 3) for y in yids}
                row["embedded_turns"] = int(m.sum())
            sc = row.get("centroid_score") or row.get("turnmean_score") or {}
            row["best"] = max(sc, key=sc.get) if sc else None
            row["best_score"] = sc.get(row["best"]) if sc else None
            clusters[lab] = row

        def assign(threshold):
            return {lab: (c["best"] if c["best_score"] is not None and c["best_score"] >= threshold else None) for lab, c in clusters.items()}

        amap = assign(thr)

        per_y = {}
        for y in yids:
            ranked = sorted(((c.get("centroid_score") or c.get("turnmean_score") or {}).get(y, -1), lab) for lab, c in clusters.items())[::-1]
            mine = [lab for lab, a in amap.items() if a == y]
            per_y[y] = {
                "best_label": ranked[0][1] if ranked else None,
                "best_score": r(ranked[0][0], 3) if ranked else None,
                "second_score": r(ranked[1][0], 3) if len(ranked) > 1 else None,
                "margin": r(ranked[0][0] - ranked[1][0], 3) if len(ranked) > 1 else None,
                "labels_matched": mine,
                "speech_min_matched": r(sum(speech.get(lab, 0) for lab in mine) / 60, 1),
            }
            yi = yids.index(y)
            in_mine = np.isin(t_lab, mine)
            dur = t_end - t_start
            if in_mine.any():
                s_in = t_score[in_mine, yi]
                per_y[y]["turn_score_in_matched"] = {"p10": r(np.percentile(s_in, 10), 3), "median": r(np.median(s_in), 3)}
                per_y[y]["matched_seconds_with_turn_below_thr_pct"] = r(100 * dur[in_mine][s_in < thr].sum() / dur[in_mine].sum(), 1)
            if (~in_mine).any():
                s_out = t_score[~in_mine, yi]
                per_y[y]["turn_score_elsewhere"] = {"median": r(np.median(s_out), 3), "p90": r(np.percentile(s_out, 90), 3),
                                                     "max": r(s_out.max(), 3)}
                per_y[y]["elsewhere_seconds_with_turn_above_thr_pct"] = r(100 * dur[~in_mine][s_out >= thr].sum() / max(dur[~in_mine].sum(), 1e-9), 1)

        # turn-level decision vs cluster-level decision
        dur = t_end - t_start
        if len(t_score):
            best_i = t_score.argmax(1)
            turn_dec = np.array([yids[i] if t_score[k, i] >= thr else "" for k, i in enumerate(best_i)])
        else:
            turn_dec = np.array([])
        clus_dec = np.array([amap.get(lab) or "" for lab in t_lab])
        agree = float(dur[turn_dec == clus_dec].sum() / dur.sum()) if len(dur) else None

        sweep = {}
        for th in THRESHOLDS:
            am = assign(th)
            sweep[str(th)] = {y: {"labels": sum(1 for a in am.values() if a == y),
                                  "speech_min": r(sum(speech.get(lab, 0) for lab, a in am.items() if a == y) / 60, 1)} for y in yids}

        # transcript in the contract's shape: words -> exclusive speaker turns -> segments
        ex = sorted(d["exclusive"])
        ex_starts = [t[0] for t in ex]

        def speaker_at(tm):
            i = bisect.bisect_right(ex_starts, tm) - 1
            if i >= 0 and ex[i][0] <= tm <= ex[i][1]:
                return ex[i][2]
            best, dist = None, 1.0
            for j in (i, i + 1):
                if 0 <= j < len(ex):
                    dd = min(abs(tm - ex[j][0]), abs(tm - ex[j][1]))
                    if dd <= dist:
                        best, dist = ex[j][2], dd
            return best

        words = [w for s in asr["segments"] for w in s["words"]]
        segs, cur, unassigned = [], None, 0
        for ws, we, wt in words:
            spk = speaker_at((ws + we) / 2)
            if spk is None:
                unassigned += 1
                spk = "UNKNOWN"
            if cur and cur["speaker"] == spk and ws - cur["end_sec"] <= 3.0:
                cur["end_sec"] = we
                cur["text"] += wt
            else:
                cur = {"i": len(segs), "start_sec": ws, "end_sec": we, "speaker": spk, "text": wt}
                segs.append(cur)
        for s in segs:
            s["start_sec"], s["end_sec"], s["text"] = round(s["start_sec"], 2), round(s["end_sec"], 2), s["text"].strip()
        wavd = self.steps.get(vid, {}).get("wav", {})
        transcript = {
            "schema_version": 1, "status": "ok", "video_id": vid, "channel_id": None,
            "run": {"run_id": None, "machine": self.machine, "models": {
                "asr": asr.get("model"), "diarization": self.bc.get("diarization_model", "pyannote/speaker-diarization-community-1"),
                "speaker_embedding": "pipeline embedding model"}},
            "audio": {"duration_sec": wavd.get("audio_sec"), "sha256": wavd.get("audio_sha256")},
            "language": "en",
            "speakers": [{"label": lab, "youtuber_id": amap.get(lab), "match_score": clusters[lab]["best_score"],
                          "speech_sec": round(speech.get(lab, 0), 1)} for lab in labels],
            "segments": segs, "error": None,
        }
        raw = json.dumps(transcript).encode()
        (vd / "transcript.json").write_bytes(raw)

        if self.args.spotcheck:
            self.spotcheck(vid, v, segs, clusters, amap, t_start, t_end, t_lab, t_score, yids, thr)

        audio_h = (wavd.get("audio_sec") or 1) / 3600
        return {
            "label": v.get("label"),
            "audio_hours": r(audio_h, 2),
            "speakers_found": len(labels),
            "overlap_pct_of_speech": r(100 * (total_turns - total_excl) / max(total_excl, 1e-9), 1),
            "clusters": clusters,
            "per_youtuber": per_y,
            "turn_vs_cluster_agreement_pct": r(100 * agree, 1) if agree is not None else None,
            "threshold_sweep": sweep,
            "transcript": {"segments": len(segs), "words": len(words), "unassigned_words_pct": r(100 * unassigned / max(len(words), 1), 2),
                           "bytes_per_audio_hour": int(len(raw) / audio_h), "gz_bytes_per_audio_hour": int(gz_size(raw) / audio_h)},
        }

    def spotcheck(self, vid, v, segs, clusters, amap, t_start, t_end, t_lab, t_score, yids, thr) -> None:
        rng = random.Random(3)
        name = lambda y: self.youtubers[y]["display_name"] if y else "someone else"  # noqa: E731
        order = np.argsort(t_start) if len(t_start) else np.array([], dtype=int)
        ts_sorted = t_start[order] if len(order) else t_start

        def seg_turn(s):
            """best per-turn decision for the embedded turn overlapping this segment most"""
            if not len(order):
                return None, None
            i = bisect.bisect_right(ts_sorted.tolist(), s["end_sec"])
            best, ov = None, 0.0
            for j in range(max(0, i - 6), i):
                k = order[j]
                o = min(s["end_sec"], t_end[k]) - max(s["start_sec"], t_start[k])
                if o > ov:
                    best, ov = k, o
            if best is None:
                return None, None
            yi = int(t_score[best].argmax())
            return (yids[yi] if t_score[best, yi] >= thr else None), float(t_score[best, yi])

        enriched = []
        for s in segs:
            if s["speaker"] == "UNKNOWN" or len(s["text"].split()) < 3:
                continue
            ty, ts = seg_turn(s)
            enriched.append((s, ty, ts))
        tracked = [e for e in enriched if amap.get(e[0]["speaker"])]
        other = [e for e in enriched if not amap.get(e[0]["speaker"])]
        disagree = [e for e in enriched if e[2] is not None and e[1] != amap.get(e[0]["speaker"])]
        short = [e for e in enriched if e[0]["end_sec"] - e[0]["start_sec"] < 3.0]
        n = self.bc.get("spotcheck_per_video", 30)
        quota = [("tracked", tracked, round(n * 0.34)), ("other", other, round(n * 0.27)),
                 ("disagree", disagree, round(n * 0.2)), ("short", short, n)]
        picked, seen = [], set()
        for stratum, pool, k in quota:
            k = min(k, n - len(picked))
            cand = [e for e in pool if e[0]["i"] not in seen]
            for e in rng.sample(cand, min(k, len(cand))):
                picked.append((stratum, e))
                seen.add(e[0]["i"])
        picked.sort(key=lambda p: p[1][0]["start_sec"])
        p = RESULTS_DIR / f"spotcheck__{self.machine}__{vid}.csv"
        RESULTS_DIR.mkdir(exist_ok=True)
        with open(p, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["n", "time", "link", "system_says_speaker_is", "label", "cluster_score", "segment_score",
                        "kind", "first_words", "correct_y_n", "note"])
            for i, (stratum, (s, ty, ts)) in enumerate(picked, 1):
                lab = s["speaker"]
                w.writerow([i, hms(s["start_sec"]), f"https://youtu.be/{vid}?t={max(0, int(s['start_sec']) - 1)}",
                            name(amap.get(lab)), lab, clusters[lab]["best_score"], r(ts, 3), stratum,
                            " ".join(s["text"].split()[:12]), "", ""])
        log.info("spot-check file: %s", p)

    # -- main
    def run(self) -> None:
        self.sampler.start()
        mi = machine_info()
        base = {"memory": memory_snapshot(), "ib_gateway": gateway_processes(), "thermal": thermal_state()}
        log.info("bench on %s (%s, %s); IB Gateway running: %s", self.machine, mi.get("chip"), mi.get("memory"), bool(base["ib_gateway"]))
        if self.machine == "mini" and not base["ib_gateway"]:
            log.warning("IB Gateway doesn't seem to be running. The mini's memory test is meant to run with it (README C).")

        self.s_download()
        self.s_wav()
        self.s_preflight()
        self.s_asr()
        self.s_parakeet()
        self.s_diarize()
        refs_raw = self.s_voice_samples()
        self.s_turn_embeddings()

        refs = {}
        for y in self.youtubers:
            es = [np.array(v["embedding"]) for v in refs_raw.values() if v["youtuber_id"] == y]
            if es:
                refs[y] = l2n(l2n(np.vstack(es)).mean(0))
        # calibration: same-speaker vs different-speaker similarity between voice samples
        keys = list(refs_raw)
        same, cross = [], []
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                a, b = refs_raw[keys[i]], refs_raw[keys[j]]
                s = float(np.dot(a["embedding"], b["embedding"]))
                (same if a["youtuber_id"] == b["youtuber_id"] else cross).append(s)

        thr = self.bc.get("match_threshold", 0.45)
        per_video = {}
        for v in self.ready():
            try:
                res = self.analyse(v, refs, thr)
                if res:
                    per_video[v["video_id"]] = res
            except Exception as e:  # noqa: BLE001
                log.exception("analysis failed for %s", v["video_id"])
                per_video[v["video_id"]] = {"error": str(e)[:300]}
        self.sampler.stop()
        self.summarise(mi, base, per_video, refs_raw, same, cross, thr)

    def summarise(self, mi, base, per_video, refs_raw, same, cross, thr) -> None:
        st = self.steps
        audio_sec = sum(st.get(v["video_id"], {}).get("wav", {}).get("audio_sec", 0) for v in self.ready())
        audio_h = audio_sec / 3600 if audio_sec else 0

        def total(step):
            xs = [st.get(v["video_id"], {}).get(step, {}).get("sec") for v in self.ready()]
            xs = [x for x in xs if x is not None]
            return sum(xs) if xs else None

        t = {k: total(k) for k in ("download", "wav", "asr", "diarize", "turn_embeddings")}
        per_h = {k: (r(v / 60 / audio_h, 2) if v is not None and audio_h else None) for k, v in t.items()}
        core = sum(v for k, v in t.items() if k in ("asr", "diarize") and v)
        core_per_h = r(core / 60 / audio_h, 2) if audio_h else None

        mem_steps = {}
        for v in self.ready():
            for step in ("asr", "diarize", "turn_embeddings", "parakeet"):
                m = st.get(v["video_id"], {}).get(step, {}).get("mem")
                if m:
                    cur = mem_steps.setdefault(step, {"rss_peak_gb": 0, "available_min_gb": 1e9, "swap_used_peak_gb": 0, "pressure_max": 0})
                    cur["rss_peak_gb"] = max(cur["rss_peak_gb"], m.get("rss_peak_gb") or 0)
                    cur["available_min_gb"] = min(cur["available_min_gb"], m.get("available_min_gb") or 1e9)
                    cur["swap_used_peak_gb"] = max(cur["swap_used_peak_gb"], m.get("swap_used_peak_gb") or 0)
                    cur["pressure_max"] = max(cur["pressure_max"], m.get("pressure_max") or 0)
        asr_x = [st.get(v["video_id"], {}).get("asr", {}).get("x_realtime") for v in self.ready()]
        downloads = [st.get(v["video_id"], {}).get("download", {}) for v in self.videos]

        data = {
            "machine_info": mi,
            "versions": package_versions(["mlx-whisper", "mlx", "parakeet-mlx", "pyannote.audio", "torch", "torchaudio", "yt-dlp", "numpy"]),
            "models": st.get("_models", {}),
            "diarization_device": (st.get("_models", {}).get("diar_load") or {}).get("device"),
            "baseline_before_run": base,
            "thermal_after_run": thermal_state(),
            "audio_hours": r(audio_h, 2),
            "videos": len(self.ready()),
            "minutes_per_audio_hour": {**per_h, "asr_plus_diarize": core_per_h},
            "x_realtime_asr_plus_diarize": r(60 / core_per_h, 1) if core_per_h else None,
            "asr_x_realtime_in_run_order": asr_x,
            "memory_peaks_by_step": {k: {kk: r(vv) for kk, vv in v.items()} for k, v in mem_steps.items()},
            "mlx_peak_gb_asr": max([st.get(v["video_id"], {}).get("asr", {}).get("mlx_peak_gb") or 0 for v in self.ready()] or [0]),
            "downloads": [{k: d.get(k) for k in ("video_id", "ok", "seconds", "bytes", "error_kind", "duration_sec", "live_status")} for d in downloads],
            "parakeet": next((st[v["video_id"]]["parakeet"] for v in self.ready() if "parakeet" in st.get(v["video_id"], {})), None),
            "voice_samples": {k: {"youtuber_id": v["youtuber_id"], "seconds": v["seconds"]} for k, v in refs_raw.items()},
            "voice_sample_similarity": {"same_speaker": [r(x, 3) for x in same], "different_speaker": [r(x, 3) for x in cross]},
            "match_threshold_used": thr,
            "per_video": per_video,
            "first_speech_sec": {},
        }
        for v in self.ready():
            asr = read_json(self.vdir(v["video_id"]) / "asr.json") or {}
            segs = asr.get("segments") or []
            data["first_speech_sec"][v["video_id"]] = r(segs[0]["start"], 1) if segs else None

        m = mem_steps
        lines = [
            f"Bench on {self.machine} ({mi.get('chip')}, {mi.get('memory')}): {r(audio_h, 1)} audio hours in {len(self.ready())} videos; "
            f"diarization on {data['diarization_device']}.",
            f"Minutes per audio hour: speech to text {per_h['asr']}, diarization {per_h['diarize']}, turn embeddings {per_h['turn_embeddings']} "
            f"-> {core_per_h} for text + speakers (x{data['x_realtime_asr_plus_diarize']} realtime). Download {per_h['download']}.",
            f"Speech-to-text speed by video in run order (x realtime): {asr_x}.",
            "Memory peaks: " + "; ".join(
                f"{k} {v['rss_peak_gb']:.1f} GB process, {v['available_min_gb']:.1f} GB min free, swap {v['swap_used_peak_gb']:.1f} GB, pressure {v['pressure_max']}"
                for k, v in m.items()),
            f"IB Gateway running at start: {bool(base['ib_gateway'])} {[g['rss_gb'] for g in base['ib_gateway']]} GB.",
            f"Voice samples: same speaker {data['voice_sample_similarity']['same_speaker']}, different {data['voice_sample_similarity']['different_speaker']}.",
        ]
        for vid, pv in per_video.items():
            if "error" in pv:
                lines.append(f"{vid}: analysis error {pv['error']}")
                continue
            ys = "; ".join(
                f"{y} -> {p['labels_matched'] or 'none'} best {p['best_score']} next {p['second_score']}"
                for y, p in pv["per_youtuber"].items())
            lines.append(f"{vid} ({pv['label']}, {pv['audio_hours']} h, {pv['speakers_found']} speakers, overlap {pv['overlap_pct_of_speech']}%): "
                         f"{ys}; turn/cluster agreement {pv['turn_vs_cluster_agreement_pct']}%.")
        if data["parakeet"] and "x_realtime" in data["parakeet"]:
            lines.append(f"Parakeet (second speech-to-text candidate): x{data['parakeet']['x_realtime']} realtime, "
                         f"similarity to Whisper {data['parakeet']['similarity_first_3000_words']}.")
        errs = {vid: {k: v.get("error") for k, v in steps.items() if k.endswith("_error")}
                for vid, steps in st.items() if any(k.endswith("_error") for k in steps)}
        dl_fail = {d.get("video_id"): d.get("error_kind") for d in downloads if d and not d.get("ok")}
        data["errors"] = {"steps": errs, "downloads": dl_fail}
        if errs or dl_fail:
            lines.append(f"ERRORS: steps {errs or 'none'}; downloads {dl_fail or 'none'}.")
        write_summary("bench", lines, data)


def norm_words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]+", " ", text.lower()).split()


def bench(cfg: dict, args) -> None:
    Bench(cfg, args).run()
