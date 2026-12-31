---
name: echo
description: Connect an ELM327 OBD2 adapter to a 2000 Toyota Echo, check that it would pass smog, read codes and live data, log a drive, and judge whether a maintenance or performance change helped. Use for anything on the Echo; the hookup, scan and first-contact skills are for the Jeep.
---

# Read the Echo

The scanner is `pc/echo_scan.py`. Run it from the repo root with the venv's Python. `auto` finds a USB or Bluetooth adapter; a Wi-Fi adapter is `tcp:HOST:PORT`. Key ON for everything. Read [docs/echo/hookup.md](../../../docs/echo/hookup.md) the first time.

Nothing in `docs/echo/` was measured on a car yet. Each `[confirm: ...]` note there is something to check on theirs. When they tell you a real value, update the doc.

## First time: one step at a time

1. Laptop only: `.venv/bin/python pc/echo_scan.py DEMO --seconds 5`. Expect `Car is talking`, P0420 (made up) and live values.
2. Key off, adapter into the plug under the driver's side of the dash, power light on.
3. Key ON. `.venv/bin/python pc/echo_scan.py auto --smog`. Wait up to 15 s while it finds the protocol.
4. `... auto --supported` and save what it prints into `docs/echo/parameters.md`.

If step 3 fails, use the table at the end of `docs/echo/hookup.md`.

## Common asks

| They ask | Run | Then |
|---|---|---|
| "Will it pass smog?" | `... auto --smog` | Read the verdict and each reason. Remind them the visual and gas-cap checks are separate. See [docs/echo/smog.md](../../../docs/echo/smog.md) |
| "Any codes?" / "Why is the light on?" | `... auto --codes` | Give each code, its text, and the freeze frame. Say the text is generic and point to the factory manual for Toyota-specific causes |
| "How's it running?" | `... auto --seconds 60` (warm, idling), then `tools/echo_summarize.py` | Report combined trim, O2 swing, closed loop, idle rpm |
| "Log my drive" | `... auto` and Ctrl+C at the end | Then `tools/echo_summarize.py pc/logs/echo_XXXX.csv` |
| "Did this change help?" | Same route as the baseline log, then summarize both | Compare trims, O2, estimated mpg. See [docs/echo/power-and-efficiency.md](../../../docs/echo/power-and-efficiency.md) |
| "How do I get more power / mpg?" | none | Walk through power-and-efficiency.md in order: baseline, restore, then EO-legal changes one at a time |

## Reading the numbers honestly

- Fuel trim: add short and long term. Within ±10 % is normal. See [docs/echo/parameters.md](../../../docs/echo/parameters.md).
- Estimated mpg uses 14.7:1 and reads a few percent off. Use it only to compare drives with each other.
- ISO 9141-2 is slow, so a log has a few rows a second. A short spike can fall between rows.
- Don't guess at a diagnosis. Say what the data shows and what it can't.

## Things that change the car: ask first

- **Erase codes** (`--clear`): also resets every readiness monitor and the learned fuel trim. The car fails a plug-in smog test until the monitors rerun, which takes days of driving. Never do this within a week of a smog test. Ask, and say this, every time.
- **Any part that changes emissions:** before they buy it, say whether it needs a CARB EO number (power-and-efficiency.md section 3). Never help remove a catalytic converter, hide a code, fit an O2 spacer or simulator, or disable EVAP.
