# 2000 Toyota Echo: the adapter plugs straight into the OBD2 plug, no wiring

The Echo is an OBD2 car, so it uses the same standard 16-pin plug and the same diagnostic language (SAE J1979) as every US car since 1996. Nothing here comes from a test car yet: the Jeep notes in the rest of `docs/` were measured, these are the standard and the Toyota defaults. Confirm each one on the car the first time.

## The adapter: an ELM327, USB or Bluetooth for the laptop, Wi-Fi for later

Any adapter that speaks the ELM327 command set works with `pc/echo_scan.py`.

| Kind | Port to give the scanner | Notes |
|---|---|---|
| USB | `auto`, or the COM port (`COM5`) | Most dependable for a first try |
| Bluetooth (classic, serial port profile) | `auto`, or the outgoing COM port Windows made when you paired it | Pair it in Windows Bluetooth settings first. The PIN is usually `1234` or `0000` |
| Wi-Fi | `tcp:192.168.0.10:35000` | The laptop joins the adapter's own Wi-Fi network. That address and port are the usual factory default; the adapter's manual has the real one |
| Bluetooth LE only (many phone-only dongles) | not supported | These don't show up as a COM port |

Cheap ELM327 clones vary. Some claim v1.5 or v2.1 and answer only part of the command set. If one misbehaves, the OBDLink SX and EX (both USB) are well-behaved and well-documented choices.

## The plug: under the dash on the driver's side

The plug (Toyota calls it DLC3) is under the dashboard on the driver's side [confirm: exact spot on the car, above the driver's left knee on most Toyotas of this era]. It's a 16-pin trapezoid. The adapter only fits one way round.

| Pin | What it is |
|---|---|
| 4 | Chassis ground |
| 5 | Signal ground |
| 7 | K-line: the data line the Echo uses (ISO 9141-2) |
| 16 | Battery +12 V, always on. This powers the adapter |
| 13 | Toyota TC terminal, for blink codes with a jumper to pin 4. Not used here |

Unlike the Jeep, there is nothing to measure before connecting: the adapter is built for this plug. Do check that pin 16 isn't bent or pushed back, or the adapter won't power up.

## First reading: prove the laptop, then plug in with the key ON

1. On the laptop, with no car: `.venv/bin/python pc/echo_scan.py DEMO --seconds 5`. You should see `Car is talking`, one made-up code (P0420), a monitor list and a few seconds of live values. If this fails, fix it before going to the car.
2. Key OFF. Push the adapter into the plug. Its power light should come on.
3. Key ON (engine off is fine). Connect the laptop to the adapter: USB cable, Bluetooth pairing or the adapter's Wi-Fi.
4. Run `.venv/bin/python pc/echo_scan.py auto --smog`.

The first request can take up to 15 seconds while the adapter tries each OBD2 protocol. When it finds the car it prints the protocol. Expect `ISO 9141-2` [confirm: the protocol the car reports; some Toyotas of this era use ISO 14230 (KWP2000) instead, and the scanner handles either].

## Unplug the adapter when you park

The adapter draws power from pin 16 all the time, key on or off. The Echo's battery is small, so a dongle left plugged in for a week or two can leave it too flat to start. Pull it out when you're done, or pick one with an automatic sleep mode.

## When it doesn't connect

| What you see | Likely cause | Fix |
|---|---|---|
| `no serial ports found` | USB driver missing, or Bluetooth not paired | Install the adapter's driver (CH340, FTDI or CP210x). Pair it in Bluetooth settings |
| `no ELM327 answered` | Wrong port, or another program has it open | Give the port by name (`COM5`). Close any other OBD app |
| `the car did not answer` | Key off, adapter not fully seated, or a blown fuse on pin 16 | Key ON. Reseat the adapter. If its light stays off, check the cigarette-lighter/power-outlet fuse [confirm: which fuse feeds the DLC3 on the Echo] |
| Some values missing from the log | The car doesn't support that parameter | `pc/echo_scan.py auto --supported` lists what it answers |
| Very slow updates (2-5 rows a second) | Normal for ISO 9141-2 | Log fewer values with `--pids 0C,0D,10,14` |

## Open questions

- [confirm: exact location of the plug under the dash]
- [confirm: the protocol the car reports, ISO 9141-2 or ISO 14230]
- [confirm: which fuse feeds pin 16 of the plug]
