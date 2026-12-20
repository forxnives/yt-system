"""Interactive Brokers checks: data probe (history, spot gold, market data) and a week-long session watch.

Connects to IB Gateway on this machine with a read-only API connection. Never places orders.
Account IDs are masked in everything written.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
import time
from zoneinfo import ZoneInfo

from .common import (
    append_jsonl,
    iso,
    machine_info,
    mask_account,
    package_versions,
    parse_iso,
    r,
    read_jsonl,
    utcnow,
    work_dir,
    write_summary,
)

log = logging.getLogger("feas.ib")
NY = ZoneInfo("America/New_York")
# connectivity-related IB message codes worth logging during the watch
WATCH_CODES = {1100, 1101, 1102, 1300, 2103, 2104, 2105, 2106, 2107, 2108, 2110, 2157, 2158, 502, 504, 507}
NO_DATA_CODES = {354, 10089, 10090, 10091, 10167, 10168, 10186, 10197, 162, 200, 321}


def connect(cfg: dict, client_id: int | None = None):
    from ib_async import IB

    c = cfg.get("ib", {})
    ib = IB()
    ib.connect(c.get("host", "127.0.0.1"), c.get("port", 4002), clientId=client_id or c.get("client_id", 71),
               timeout=c.get("timeout_sec", 20), readonly=True)
    return ib


def _f(x):
    try:
        x = float(x)
        return None if math.isnan(x) or x <= -1e300 or x == -1 else x
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- probe

def ib_probe(cfg: dict, args) -> None:
    import exchange_calendars as xcals
    from ib_async import Contract, Option, Stock

    errors: list[dict] = []
    ib = connect(cfg)

    def on_error(req_id, code, msg, contract=None, *a):
        errors.append({"t": time.monotonic(), "req_id": req_id, "code": code, "msg": str(msg)[:200],
                       "symbol": getattr(contract, "symbol", None)})

    ib.errorEvent += on_error
    accts = ib.managedAccounts()
    out = {
        "machine_info": machine_info(),
        "versions": package_versions(["ib_async", "exchange-calendars"]),
        "server_version": ib.client.serverVersion(),
        "accounts_masked": [mask_account(a) for a in accts],
        "paper": all(a.upper().startswith("D") for a in accts) if accts else None,
        "port": cfg.get("ib", {}).get("port", 4002),
        "run_at": iso(utcnow()),
        "run_at_ny": utcnow().astimezone(NY).strftime("%Y-%m-%d %H:%M %a"),
    }
    xnys = xcals.get_calendar("XNYS")
    today = utcnow().astimezone(NY).date()
    two_years_ago = today - dt.timedelta(days=round(365.25 * 2))

    # ---- history per asset
    hist = {}
    for a in cfg.get("ib", {}).get("assets", []):
        aid = a["asset_id"]
        log.info("history %s", aid)
        row: dict = {"sec_type": a["sec_type"], "what": a.get("what", "TRADES")}
        c = Contract(secType=a["sec_type"], symbol=a["symbol"], exchange=a.get("exchange", "SMART"),
                     currency=a.get("currency", "USD"), primaryExchange=a.get("primary_exchange", ""))
        n0 = len(errors)
        try:
            q = ib.qualifyContracts(c)
            if not q or q[0] is None or not getattr(q[0], "conId", 0):
                row["qualified"] = False
                row["errors"] = errors[n0:]
                hist[aid] = row
                continue
            c = q[0]
            row["qualified"] = True
            cds = ib.reqContractDetails(c)
            if cds:
                cd = cds[0]
                row.update(long_name=cd.longName, time_zone=cd.timeZoneId, min_tick=cd.minTick,
                           trading_hours_sample=(cd.tradingHours or "").split(";")[:2],
                           liquid_hours_sample=(cd.liquidHours or "").split(";")[:2])
            head = ib.reqHeadTimeStamp(c, row["what"], useRTH=True, formatDate=2)
            row["earliest_available"] = str(head) if head else None
            bars = ib.reqHistoricalData(c, "", "2 Y", "1 day", row["what"], useRTH=True, formatDate=1, timeout=120)
            dates = [b.date if isinstance(b.date, dt.date) and not isinstance(b.date, dt.datetime) else b.date.date() for b in bars]
            row["bars"] = len(bars)
            if bars:
                row["first_bar_on"], row["last_bar_on"] = str(dates[0]), str(dates[-1])
                row["covers_2y"] = dates[0] <= two_years_ago + dt.timedelta(days=7)
                sess = [d.date() for d in xnys.sessions_in_range(str(dates[0]), str(dates[-1]))]
                ds, ss = set(dates), set(sess)
                row["nyse_sessions_in_range"] = len(sess)
                row["missing_nyse_sessions"] = len(ss - ds)
                row["missing_examples"] = [str(d) for d in sorted(ss - ds)[:5]]
                row["bars_on_non_nyse_days"] = len(ds - ss)
                row["extra_examples"] = [str(d) for d in sorted(ds - ss)[:5]]
                closes = [b.close for b in bars]
                row["big_jumps"] = [
                    {"on": str(dates[i]), "pct": r(100 * (closes[i] / closes[i - 1] - 1), 1)}
                    for i in range(1, len(closes)) if closes[i - 1] and abs(closes[i] / closes[i - 1] - 1) > 0.25
                ][:5]
                row["raw_bar_date_example"] = str(bars[-1].date)
                if a["sec_type"] == "STK" and row["what"] == "TRADES":
                    time.sleep(2)
                    adj = ib.reqHistoricalData(c, "", "2 Y", "1 day", "ADJUSTED_LAST", useRTH=True, formatDate=1, timeout=120)
                    if adj:
                        am = {(b.date if not isinstance(b.date, dt.datetime) else b.date.date()): b.close for b in adj}
                        d0 = dates[0]
                        if d0 in am and closes[0]:
                            # >0 means older adjusted prices are lower than raw ones: dividends are adjusted in ADJUSTED_LAST
                            row["adjusted_vs_trades_first_bar_pct"] = r(100 * (am[d0] / closes[0] - 1), 2)
                        aj = [b.close for b in adj]
                        row["adjusted_big_jumps"] = sum(1 for i in range(1, len(aj)) if aj[i - 1] and abs(aj[i] / aj[i - 1] - 1) > 0.25)
        except Exception as e:  # noqa: BLE001
            row["exception"] = str(e)[:300]
        row["errors"] = [{k: x[k] for k in ("code", "msg")} for x in errors[n0:]]
        hist[aid] = row
        time.sleep(cfg.get("ib", {}).get("pacing_sec", 3))
    out["history"] = hist

    # ---- implied volatility history (for IV rank in the Context snapshot)
    try:
        s = ib.qualifyContracts(Stock("SPY", "SMART", "USD"))[0]
        n0 = len(errors)
        iv = ib.reqHistoricalData(s, "", "1 Y", "1 day", "OPTION_IMPLIED_VOLATILITY", useRTH=True, timeout=120)
        out["iv_history_SPY"] = {"bars": len(iv), "errors": [{k: x[k] for k in ("code", "msg")} for x in errors[n0:]]}
    except Exception as e:  # noqa: BLE001
        out["iv_history_SPY"] = {"exception": str(e)[:300]}

    # ---- market data: live (1), else frozen (2), else delayed (3)
    md = {}
    probes = cfg.get("ib", {}).get("market_data_probe", ["SPY", "GLD"])

    def snap(contract, generic=""):
        n0 = len(errors)
        res = {}
        for mtype in (1, 2, 3):
            ib.reqMarketDataType(mtype)
            t = ib.reqMktData(contract, generic, False, False)
            ib.sleep(cfg.get("ib", {}).get("quote_wait_sec", 8))
            got = {
                "market_data_type": getattr(t, "marketDataType", None),
                "bid": _f(t.bid), "ask": _f(t.ask), "last": _f(t.last), "close": _f(t.close),
                "iv": _f(getattr(t, "impliedVolatility", None)),
                "model_greeks": bool(getattr(t, "modelGreeks", None) and _f(getattr(t.modelGreeks, "delta", None)) is not None),
            }
            ib.cancelMktData(contract)
            errs = [{k: x[k] for k in ("code", "msg")} for x in errors[n0:]]
            n0 = len(errors)
            res[f"type_{mtype}"] = {**got, "errors": errs}
            has_quote = got["bid"] is not None or got["ask"] is not None or got["last"] is not None
            if has_quote and not any(e["code"] in NO_DATA_CODES for e in errs):
                break
            ib.sleep(1)
        return res

    for sym in probes:
        log.info("market data %s", sym)
        try:
            stk = ib.qualifyContracts(Stock(sym, "SMART", "USD"))[0]
            row = {"stock": snap(stk, "106")}
            chains = ib.reqSecDefOptParams(stk.symbol, "", stk.secType, stk.conId)
            ch = next((c for c in chains if c.exchange == "SMART"), chains[0] if chains else None)
            if ch:
                target = today + dt.timedelta(days=40)
                exps = sorted(ch.expirations, key=lambda e: abs((dt.datetime.strptime(e, "%Y%m%d").date() - target).days))
                ref = next((v for v in (row["stock"].get(k, {}).get(f) for k in row["stock"] for f in ("last", "close", "bid")) if v), None)
                strikes = sorted(ch.strikes, key=lambda k: abs(k - (ref or 0)))
                if exps and strikes and ref:
                    opt = Option(sym, exps[0], strikes[0], "P", "SMART", currency="USD", tradingClass=ch.tradingClass)
                    q = ib.qualifyContracts(opt)
                    if q and q[0] is not None:
                        row["option"] = {"expiry": exps[0], "strike": strikes[0], **snap(q[0])}
                row["option_chain_expiries"] = len(ch.expirations)
            md[sym] = row
        except Exception as e:  # noqa: BLE001
            md[sym] = {"exception": str(e)[:300]}
    # spot gold quote
    for a in cfg.get("ib", {}).get("assets", []):
        if a["sec_type"] == "CMDTY":
            try:
                c = ib.qualifyContracts(Contract(secType="CMDTY", symbol=a["symbol"], exchange=a.get("exchange", "SMART"), currency="USD"))
                if c and c[0] is not None:
                    md[a["asset_id"]] = {"spot": snap(c[0])}
            except Exception as e:  # noqa: BLE001
                md[a["asset_id"]] = {"exception": str(e)[:300]}
    out["market_data"] = md
    ib.disconnect()

    # ---- readable lines
    lines = [f"IB probe on {out['machine_info']['machine']} at {out['run_at_ny']} ET, accounts {out['accounts_masked']} (paper={out['paper']})."]
    cov = [k for k, v in hist.items() if v.get("covers_2y")]
    not_cov = {k: v.get("first_bar_on") or ("not qualified" if v.get("qualified") is False else v.get("exception") or "no bars") for k, v in hist.items() if not v.get("covers_2y")}
    lines.append(f"2-year daily history: OK for {len(cov)}/{len(hist)} ({', '.join(cov)}); not: {not_cov or 'none'}.")
    gaps = {k: v["missing_nyse_sessions"] for k, v in hist.items() if v.get("missing_nyse_sessions")}
    lines.append(f"Missing NYSE sessions: {gaps or 'none'}. Big one-day jumps (>25%): {({k: v['big_jumps'] for k, v in hist.items() if v.get('big_jumps')}) or 'none'}.")
    adj = {k: v.get("adjusted_vs_trades_first_bar_pct") for k, v in hist.items() if v.get("adjusted_vs_trades_first_bar_pct") is not None}
    lines.append(f"ADJUSTED_LAST vs TRADES at first bar (%): {adj}.")
    for k, v in md.items():
        parts = []
        for kind in ("stock", "option", "spot"):
            if kind in v:
                last_type = list(k2 for k2 in v[kind] if k2.startswith("type_"))
                lt = last_type[-1] if last_type else None
                got = v[kind].get(lt, {}) if lt else {}
                codes = sorted({e["code"] for t in last_type for e in v[kind][t].get("errors", [])})
                parts.append(f"{kind}: ended at {lt} (mdt={got.get('market_data_type')}), quote={'yes' if got.get('bid') or got.get('last') else 'no'}, "
                             f"greeks={got.get('model_greeks')}, codes={codes}")
        lines.append(f"Market data {k}: " + ("; ".join(parts) if parts else v.get("exception", "?")))
    lines.append(f"SPY implied-vol history: {out['iv_history_SPY'].get('bars', out['iv_history_SPY'])} bars.")
    write_summary("ib_probe", lines, out)


# ---------------------------------------------------------------- week-long session watch

def ib_watch(cfg: dict, args) -> None:
    if args.summary:
        return ib_watch_summary(cfg)
    from ib_async import IB

    c = cfg.get("ib", {})
    p = work_dir(cfg, "ib_watch") / "events.jsonl"
    ping_every = c.get("watch_ping_sec", 300)
    append_jsonl(p, {"at": iso(utcnow()), "event": "watch_start"})
    ib = IB()
    state = {"connected": False, "fails": 0}

    def on_error(req_id, code, msg, contract=None, *a):
        if code in WATCH_CODES:
            append_jsonl(p, {"at": iso(utcnow()), "event": "ib_message", "code": code, "msg": str(msg)[:160]})

    def on_disc():
        append_jsonl(p, {"at": iso(utcnow()), "event": "disconnected"})

    ib.errorEvent += on_error
    ib.disconnectedEvent += on_disc
    last_ping = 0.0
    log.info("watching IB Gateway; events go to %s. Leave this running for 7 days.", p)
    while True:
        try:
            if not ib.isConnected():
                try:
                    ib.connect(c.get("host", "127.0.0.1"), c.get("port", 4002), clientId=c.get("watch_client_id", 72),
                               timeout=20, readonly=True)
                    append_jsonl(p, {"at": iso(utcnow()), "event": "connected", "after_failures": state["fails"]})
                    state.update(connected=True, fails=0)
                except Exception as e:  # noqa: BLE001
                    if state["fails"] == 0 or state["fails"] % 30 == 0:
                        append_jsonl(p, {"at": iso(utcnow()), "event": "connect_failed", "n": state["fails"] + 1, "msg": str(e)[:160]})
                    state.update(connected=False, fails=state["fails"] + 1)
                    time.sleep(60)
                    continue
            if time.monotonic() - last_ping >= ping_every:
                try:
                    ib.reqCurrentTime()
                    append_jsonl(p, {"at": iso(utcnow()), "event": "ping_ok"})
                except Exception as e:  # noqa: BLE001
                    append_jsonl(p, {"at": iso(utcnow()), "event": "ping_failed", "msg": str(e)[:160]})
                last_ping = time.monotonic()
            ib.sleep(15)
        except KeyboardInterrupt:
            append_jsonl(p, {"at": iso(utcnow()), "event": "watch_stop"})
            break
        except Exception as e:  # noqa: BLE001
            append_jsonl(p, {"at": iso(utcnow()), "event": "watch_error", "msg": str(e)[:160]})
            time.sleep(30)


def ib_note(cfg: dict, args) -> None:
    """Record something only you can see, e.g. 'approved 2FA on phone' or 'Gateway showed login screen'."""
    p = work_dir(cfg, "ib_watch") / "events.jsonl"
    append_jsonl(p, {"at": iso(utcnow()), "event": "note", "text": " ".join(args.text)[:300]})
    print("noted.")


def ib_watch_summary(cfg: dict) -> None:
    ev = read_jsonl(work_dir(cfg, "ib_watch") / "events.jsonl")
    if not ev:
        raise SystemExit("No watch events yet.")
    t0, t1 = parse_iso(ev[0]["at"]), parse_iso(ev[-1]["at"])
    outages, down_since, gaps = [], None, []
    prev = None
    for e in ev:
        t = parse_iso(e["at"])
        if prev and down_since is None and (t - prev).total_seconds() > 20 * 60 and e["event"] != "watch_start":
            gaps.append({"from_ny": prev.astimezone(NY).strftime("%a %m-%d %H:%M"), "minutes": r((t - prev).total_seconds() / 60, 0)})
        if e["event"] == "watch_start" and prev and down_since is None:
            gaps.append({"from_ny": prev.astimezone(NY).strftime("%a %m-%d %H:%M"), "minutes": r((t - prev).total_seconds() / 60, 0), "watcher_restarted": True})
        prev = t
        if e["event"] in ("disconnected", "connect_failed", "ping_failed") and down_since is None:
            down_since = (t, e["event"])
        elif e["event"] in ("connected", "ping_ok") and down_since is not None:
            outages.append({"from_ny": down_since[0].astimezone(NY).strftime("%a %m-%d %H:%M"), "to_ny": t.astimezone(NY).strftime("%a %m-%d %H:%M"),
                            "minutes": r((t - down_since[0]).total_seconds() / 60, 0), "first_event": down_since[1]})
            down_since = None
    if down_since is not None:
        outages.append({"from_ny": down_since[0].astimezone(NY).strftime("%a %m-%d %H:%M"), "to_ny": "still down at last event",
                        "minutes": r((t1 - down_since[0]).total_seconds() / 60, 0), "first_event": down_since[1]})
    msgs = {}
    for e in ev:
        if e["event"] == "ib_message":
            msgs[e["code"]] = msgs.get(e["code"], 0) + 1
    hours = (t1 - t0).total_seconds() / 3600
    down_min = sum(o["minutes"] or 0 for o in outages)
    long_outages = [o for o in outages if (o["minutes"] or 0) >= 30]
    notes = [{"at_ny": parse_iso(e["at"]).astimezone(NY).strftime("%a %m-%d %H:%M"), "text": e["text"]} for e in ev if e["event"] == "note"]
    lines = [
        f"IB session watch: {r(hours / 24, 1)} days, API connected {r(100 - 100 * down_min / 60 / max(hours, 1e-9), 1)}% of the time.",
        f"{len(outages)} outages, {len(long_outages)} of 30 min or more: " + "; ".join(f"{o['from_ny']} ET for {o['minutes']} min" for o in long_outages[:10]),
        f"Connectivity messages: {msgs}. Watcher gaps (machine asleep or watcher stopped): {len(gaps)}.",
        f"Your notes: {len(notes)}.",
    ]
    write_summary("ib_watch", lines, {
        "from": iso(t0), "to": iso(t1), "outages": outages, "ib_messages": msgs, "watcher_gaps": gaps, "notes": notes,
    })
