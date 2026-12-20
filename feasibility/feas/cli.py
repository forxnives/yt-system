"""Entry point: `uv run feas <command>`. See README.md for when to run each one, and on which Mac."""

from __future__ import annotations

import argparse
import logging

from .common import load_config, machine_name, set_machine_override, setup_logging


def main() -> None:
    ap = argparse.ArgumentParser(prog="feas", description="Step 3 feasibility measurements (throwaway).")
    ap.add_argument("--config", help="config file (default: feasibility/feasibility.toml)")
    ap.add_argument("--machine", choices=["macbook", "mini"], help="override machine detection")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("doctor", help="check this Mac is ready")
    p.add_argument("--role", choices=["all", "macbook", "mini"], default=None)

    p = sub.add_parser("inventory", help="content volume, filters, stream timing, captions (MacBook)")
    p.add_argument("--refresh", action="store_true", help="list the channels again instead of using the cached listing")
    p.add_argument("--skip-captions", action="store_true")

    p = sub.add_parser("bench", help="transcription + speakers benchmark (both Macs, overnight)")
    p.add_argument("--only", nargs="*", help="only these video IDs")
    p.add_argument("--device", choices=["mps", "cpu"], help="force the diarization device")
    p.add_argument("--no-parakeet", dest="parakeet", action="store_false", default=None)
    p.add_argument("--spotcheck", action="store_true", default=None, help="write the spot-check file (default on the MacBook)")

    p = sub.add_parser("soak", help="download many backlog videos to test reliability (MacBook, after bench)")
    p.add_argument("--max-videos", type=int)
    p.add_argument("--max-hours", type=float)
    p.add_argument("--summary-only", action="store_true")

    sub.add_parser("machine", help="free disk and memory, with IB Gateway (both Macs)")
    p = sub.add_parser("ib-probe", help="IB history, spot gold, market data (mini, during market hours)")
    p.add_argument("--port", type=int, help="IB Gateway API port (live 4001, paper 4002)")
    p = sub.add_parser("ib-watch", help="log IB Gateway connection for a week (mini)")
    p.add_argument("--port", type=int, help="IB Gateway API port (live 4001, paper 4002)")
    p.add_argument("--summary", action="store_true", help="write the summary from what's been logged so far")
    p = sub.add_parser("ib-note", help="record a note in the IB watch log, e.g. 'approved 2FA on phone'")
    p.add_argument("text", nargs="+")

    args = ap.parse_args()
    set_machine_override(args.machine)
    cfg = load_config(args.config)
    setup_logging(cfg, args.cmd)
    m = machine_name()
    if getattr(args, "port", None):
        cfg.setdefault("ib", {})["port"] = args.port

    if args.cmd == "doctor":
        from .machine import doctor

        args.role = args.role or (m if m in ("macbook", "mini") else "all")
        doctor(cfg, args)
    elif args.cmd == "inventory":
        from .inventory import inventory

        inventory(cfg, args)
    elif args.cmd == "bench":
        from .bench import bench

        if args.parakeet is None:
            args.parakeet = m == "macbook"
        if args.spotcheck is None:
            args.spotcheck = m == "macbook"
        bench(cfg, args)
    elif args.cmd == "soak":
        from .download import soak, summarize_soak

        summarize_soak(cfg) if args.summary_only else soak(cfg, args)
    elif args.cmd == "machine":
        from .machine import machine

        machine(cfg, args)
    elif args.cmd == "ib-probe":
        from .ibcheck import ib_probe

        ib_probe(cfg, args)
    elif args.cmd == "ib-watch":
        from .ibcheck import ib_watch

        ib_watch(cfg, args)
    elif args.cmd == "ib-note":
        from .ibcheck import ib_note

        ib_note(cfg, args)
    logging.shutdown()


if __name__ == "__main__":
    main()
