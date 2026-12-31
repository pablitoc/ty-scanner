"""Summarize an echo_scan CSV: a timeline, fuel trims, O2 behavior and an estimated fuel economy.

    python3 tools/echo_summarize.py pc/logs/echo_XXXX.csv [step_seconds]

The mpg figure comes from airflow (MAF) and speed, assuming the engine burns at 14.7:1 air to fuel.
Pump gas with 10 % ethanol burns nearer 14.1:1, so treat it as a number for comparing your own
drives with each other, not as the true mpg. Fill-up math is the true mpg.
"""

import csv
import sys

GRAMS_PER_GALLON = 2800  # gasoline, about 0.74 kg/L
AFR = 14.7

path = sys.argv[1]
step = float(sys.argv[2]) if len(sys.argv) > 2 else 30
rows = list(csv.DictReader(open(path, encoding="utf-8")))
if not rows:
    sys.exit(f"{path}: no rows")

COLS = {"rpm": "Engine speed (rpm)", "mph": "Vehicle speed (mph)", "maf": "MAF (g/s)", "tps": "Throttle position (%)",
        "load": "Engine load (%)", "ect": "Coolant temp (°F)", "iat": "Intake air temp (°F)",
        "stft": "Short-term fuel trim (%)", "ltft": "Long-term fuel trim (%)", "o2": "Upstream O2 B1S1 (V)",
        "o2d": "Downstream O2 B1S2 (V)", "timing": "Timing advance (deg)", "loop": "Fuel system status"}


def num(r, k):
    v = r.get(COLS[k], "")
    try:
        return float(v)
    except ValueError:
        return None


def series(k):
    return [v for v in (num(r, k) for r in rows) if v is not None]


t = [float(r["elapsed_s"]) for r in rows]
print(f"{path}: {len(rows)} rows over {t[-1]:.0f} s ({len(rows) / max(t[-1], 1):.1f} rows/s)\n")
print(f"{'t':>6} {'rpm':>5} {'mph':>5} {'tps':>5} {'load':>5} {'maf':>6} {'ect':>4} {'stft':>5} {'ltft':>5} {'o2':>5} {'adv':>5}  loop")
next_t = 0.0
for r, ti in zip(rows, t):
    if ti >= next_t or r is rows[-1]:
        next_t = ti + step
        print(f"{ti:6.0f} " + " ".join(f"{r.get(COLS[k], ''):>{w}}" for k, w in
              [("rpm", 5), ("mph", 5), ("tps", 5), ("load", 5), ("maf", 6), ("ect", 4), ("stft", 5),
               ("ltft", 5), ("o2", 5), ("timing", 5)]) + f"  {r.get(COLS['loop'], '')}")

print()
for k, name in [("stft", "Short-term trim"), ("ltft", "Long-term trim")]:
    s = series(k)
    if s:
        print(f"{name}: mean {sum(s) / len(s):+.1f} %, range {min(s):+.1f} to {max(s):+.1f} %")
s, l = series("stft"), series("ltft")
if s and l:
    total = sum(s) / len(s) + sum(l) / len(l)
    verdict = "normal" if abs(total) < 10 else ("running lean: look for air leaks, a dirty MAF, weak fuel pump" if total > 0
                                                 else "running rich: look for a leaking injector, bad O2 sensor, high fuel pressure")
    print(f"Combined trim {total:+.1f} %: {verdict}")

o2 = series("o2")
if len(o2) > 5:
    crossings = sum(1 for a, b in zip(o2, o2[1:]) if (a - 0.45) * (b - 0.45) < 0)
    print(f"Upstream O2: {min(o2):.2f}-{max(o2):.2f} V, {crossings} crossings of 0.45 V in {len(o2)} samples. "
          "A healthy warm sensor swings past about 0.1 and 0.8 V; a narrow or slow swing means an aging sensor.")
od = series("o2d")
if len(od) > 5:
    print(f"Downstream O2: {min(od):.2f}-{max(od):.2f} V. A steady reading means the catalyst is storing oxygen; "
          "one that swings like the upstream sensor points to a worn catalyst (P0420 territory).")

loops = [r.get(COLS["loop"], "") for r in rows if r.get(COLS["loop"])]
if loops:
    closed = sum(1 for x in loops if x.startswith("closed"))
    print(f"Closed loop {100 * closed / len(loops):.0f} % of the readings")

pairs = [(num(r, "maf"), num(r, "mph"), ti) for r, ti in zip(rows, t)]
pairs = [(m, v, ti) for m, v, ti in pairs if m is not None and v is not None]
if len(pairs) > 1:
    fuel_g = miles = 0.0
    for (m0, v0, t0), (m1, v1, t1) in zip(pairs, pairs[1:]):
        dt = t1 - t0
        fuel_g += (m0 + m1) / 2 / AFR * dt
        miles += (v0 + v1) / 2 * dt / 3600
    gal = fuel_g / GRAMS_PER_GALLON
    idle = sum(1 for m, v, _ in pairs if v < 1) / len(pairs)
    print(f"Estimated fuel: {gal:.3f} gal over {miles:.2f} mi"
          + (f" = about {miles / gal:.0f} mpg" if gal > 0 and miles > 0.5 else "")
          + f"; stopped {100 * idle:.0f} % of the time")
