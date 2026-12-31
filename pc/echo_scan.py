"""Echo Scan: fault codes, smog readiness and live data from a 2000 Toyota Echo through an ELM327.

    python3 pc/echo_scan.py DEMO               simulated Echo: smog check, then live data
    python3 pc/echo_scan.py auto               find the adapter; smog check, then log live data
    python3 pc/echo_scan.py auto --smog        smog readiness only: light, codes, monitors, verdict
    python3 pc/echo_scan.py auto --codes       stored and pending codes, plus the freeze frame
    python3 pc/echo_scan.py auto --seconds 60  log one minute of live data, then stop
    python3 pc/echo_scan.py tcp:192.168.0.10:35000   a Wi-Fi adapter
    python3 pc/echo_scan.py auto --clear       erase codes (asks first; see the warning below)

Erasing codes also wipes every readiness monitor. The car then fails a plug-in smog test until a
full set of drives has rerun them, which can take a week of normal driving.
"""

import argparse
import csv
import datetime
import os
import sys
import time

from echo_obd import FAST, PIDS_BY_ID, SLOW, ObdError, describe_dtc, open_link, smog_verdict

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
SLOW_PER_ROW = 2


def print_codes(link, freeze=False):
    stored, pending = link.stored_codes(), link.pending_codes()
    print("Stored codes (these turn the light on and fail smog):")
    for c in stored:
        print(f"  {c}  {describe_dtc(c)}")
    if not stored:
        print("  none")
    print("Pending codes (seen once, not yet confirmed):")
    for c in pending:
        print(f"  {c}  {describe_dtc(c)}")
    if not pending:
        print("  none")
    if freeze and stored:
        ff = link.freeze_frame()
        if ff:
            print(f"Freeze frame (conditions when {', '.join(ff.pop('trigger', []) or ['the code'])} was set):")
            for k, v in ff.items():
                print(f"  {k}: {v}")
    return stored, pending


def smog_check(link, allowed):
    status = link.status()
    stored, _ = print_codes(link)
    print(f"Check-engine light: {'ON' if status['mil'] else 'off'}  (computer reports {status['code_count']} stored)")
    print("Readiness monitors:")
    for name, done in status["monitors"]:
        print(f"  {'ready    ' if done else 'NOT READY'}  {name}")
    for pid in (0x30, 0x31):
        if pid in link.supported:
            v = link.read_pid(pid)
            if v is not None:
                print(f"{PIDS_BY_ID[pid].label}: {v}")
    ok, reasons, incomplete = smog_verdict(status, stored, allowed)
    print()
    if ok:
        note = f" ({len(incomplete)} not ready, within the {allowed} allowed)" if incomplete else ""
        print(f"Smog (plug-in test): LIKELY PASS{note}. The visual and gas-cap checks are separate.")
    else:
        print("Smog (plug-in test): WOULD FAIL")
        for r in reasons:
            print(f"  - {r}")
    return ok


def log_live(link, seconds, pids=None):
    fast = [p for p in (pids or FAST) if p in link.supported]
    slow = [] if pids else [p for p in SLOW if p in link.supported]
    cols = fast + slow
    if not cols:
        raise ObdError("the car reports none of the live parameters this tool knows")
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, f"echo_{datetime.datetime.now():%Y%m%d_%H%M%S}.csv")
    print(f"Logging to {path}  (Ctrl+C to stop)")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["time", "elapsed_s"] + [PIDS_BY_ID[p].label for p in cols])
        t0, turn, last = time.monotonic(), 0, {}
        try:
            while seconds is None or time.monotonic() - t0 < seconds:
                row_pids = fast + [slow[(turn + i) % len(slow)] for i in range(min(SLOW_PER_ROW, len(slow)))]
                turn += SLOW_PER_ROW
                for p in row_pids:
                    v = link.read_pid(p)
                    if v is not None:
                        last[p] = v
                w.writerow([datetime.datetime.now().isoformat(timespec="milliseconds"),
                            f"{time.monotonic() - t0:.2f}"] + [last.get(p, "") for p in cols])
                fh.flush()
                line = "  ".join(f"{PIDS_BY_ID[p].key}={last.get(p, '-')}" for p in fast)
                print("\r" + line.ljust(100), end="", flush=True)
        except KeyboardInterrupt:
            pass
    print(f"\nSaved {path}")
    return path


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("port", help="auto, a serial port (COM5, /dev/ttyUSB0), tcp:HOST:PORT, or DEMO")
    ap.add_argument("--smog", action="store_true", help="smog readiness check only")
    ap.add_argument("--codes", action="store_true", help="stored and pending codes and freeze frame only")
    ap.add_argument("--seconds", type=float, help="stop logging after this many seconds")
    ap.add_argument("--pids", help="log only these mode 01 PIDs, hex, comma-separated (e.g. 0C,14)")
    ap.add_argument("--supported", action="store_true", help="list every mode 01 PID the car says it supports")
    ap.add_argument("--allowed-incomplete", type=int, default=1,
                    help="monitors allowed NOT READY at the smog test (default 1: California, 2000+ "
                         "gasoline [confirm for your state])")
    ap.add_argument("--clear", action="store_true", help="erase codes AND readiness monitors (asks first)")
    ap.add_argument("--yes", action="store_true", help="with --clear: don't ask")
    args = ap.parse_args()

    try:
        link = open_link(args.port)
    except ObdError as e:
        sys.exit(f"ERROR: {e}")
    try:
        if args.supported:
            for p in sorted(link.supported):
                print(f"  {p:02X}  {PIDS_BY_ID[p].label if p in PIDS_BY_ID else '(not decoded by this tool)'}")
        elif args.clear:
            print("Erasing codes also resets every readiness monitor and the learned fuel trim.\n"
                  "The car will FAIL a plug-in smog test until the monitors rerun (days of driving).")
            if not args.yes and input("Type ERASE to continue: ").strip() != "ERASE":
                sys.exit("Not erased.")
            print("Erased." if link.clear_codes() else "The car did not confirm the erase.")
        elif args.codes:
            print_codes(link, freeze=True)
        elif args.smog:
            sys.exit(0 if smog_check(link, args.allowed_incomplete) else 1)
        else:
            smog_check(link, args.allowed_incomplete)
            print()
            pids = [int(p, 16) for p in args.pids.split(",")] if args.pids else None
            unknown = [f"{p:02X}" for p in pids or [] if p not in PIDS_BY_ID]
            if unknown:
                sys.exit(f"Unknown PIDs: {', '.join(unknown)}")
            log_live(link, args.seconds, pids)
    except ObdError as e:
        sys.exit(f"ERROR: {e}")
    finally:
        link.close()


if __name__ == "__main__":
    main()
