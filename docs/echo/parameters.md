# 2000 Toyota Echo: what the scanner reads and how to read it

All of these are standard OBD2 parameters (SAE J1979 mode 01) with the standard scaling, decoded in `PIDS` in `pc/echo_obd.py`. The car decides which ones it answers. Run `pc/echo_scan.py auto --supported` once and keep the list; it's the ground truth for this car.

## Parameters

| PID | Logged as | Scaling | What to expect, warm and idling [confirm on the car] |
|---|---|---|---|
| 03 | Fuel system status | coded | `closed loop` once warm. `open loop (load/decel)` on hard throttle or coasting is normal |
| 04 | Engine load (%) | A×100/255 | Roughly 15-30 % at idle |
| 05 | Coolant temp (°F) | A−40 °C, shown in °F | 185-205 °F once warm |
| 06 | Short-term fuel trim (%) | (A−128)×100/128 | Flicks between about −10 and +10 % |
| 07 | Long-term fuel trim (%) | same | Within ±5 % on a healthy engine |
| 0B | MAP (kPa) | A | Only if the car has a MAP sensor. The Echo meters air with a MAF [confirm] |
| 0C | Engine speed (rpm) | (256A+B)/4 | About 650-750 rpm in park or neutral [confirm: idle spec on the emissions label under the hood] |
| 0D | Vehicle speed (mph) | A km/h, shown in mph | Check against the speedometer once |
| 0E | Timing advance (deg) | A/2−64 | Positive, moves with load |
| 0F | Intake air temp (°F) | A−40 °C, in °F | A little above outside air |
| 10 | MAF (g/s) | (256A+B)/100 | About 2-4 g/s at idle for a 1.5 L engine |
| 11 | Throttle position (%) | A×100/255 | Low teens at closed throttle is normal on many Toyotas; it's the sensor's raw position |
| 14 | Upstream O2 B1S1 (V) | A/200 | Swings between about 0.1 and 0.8 V, several times a second |
| 15 | Downstream O2 B1S2 (V) | A/200 | Steady, around 0.6-0.8 V, if the catalyst is working |
| 21 | Distance with MIL on (mi) | km, shown in mi | 0 |
| 24 | Upstream A/F sensor (lambda) | (256A+B)×2/65536 | Only on cars with a wide-band sensor instead of PID 14 [confirm which one this car has] |
| 2F | Fuel level (%) | A×100/255 | Often not supported on 2000-era cars |
| 30 | Warm-ups since codes cleared | count | Smog: a low number means the codes were cleared recently |
| 31 | Distance since codes cleared (mi) | km, shown in mi | Smog: same |
| 33 | Barometric pressure (kPa) | A | About 100 near sea level |
| 42 | Control module voltage (V) | (256A+B)/1000 | Often not supported; the scanner prints the adapter's own battery reading instead |

## Fuel trim is the single best health number

Add short-term and long-term trim together. The sum says how far the computer is correcting the fuel it thinks it needs.

- **Positive** (adding fuel) means the engine is getting more air than the MAF measured, or less fuel than it should. Usual causes: a vacuum leak, a dirty MAF, a weak fuel pump or clogged injectors.
- **Negative** (taking fuel away) means too much fuel. Usual causes: a leaking injector, high fuel pressure, or an O2 sensor reading falsely lean.
- **Within ±10 % combined** is normal. `tools/echo_summarize.py` prints the sum for each log.

Fuel trim is also the measure to watch after any change meant to add power. An intake or exhaust part that pushes the trims past ±10 % has moved the engine outside what its computer was set up for.

## The O2 sensors say whether the catalyst is passing smog

The upstream sensor (PID 14) should swing fast. One that swings slowly or never goes below 0.2 V is aging, which costs fuel economy before it sets a code.

The downstream sensor (PID 15) sits after the catalyst. It should stay fairly steady. When it starts swinging like the upstream sensor, the catalyst has stopped storing oxygen, and the computer will soon set P0420. A P0420 fails smog.

## Estimated mpg is for comparing drives with each other

`tools/echo_summarize.py` estimates fuel used from MAF and the 14.7:1 air-to-fuel ratio. E10 pump gas burns nearer 14.1:1, and the computer runs rich at full throttle, so the absolute number is off by several percent. Use it to compare two drives on the same route, before and after a change. Use fill-up math for the real mpg.

## Open questions

- [confirm: the "what to expect" column on the car, warm and idling]
- [confirm: the Echo meters air with a MAF, not a MAP sensor]
- [confirm: idle speed from the emissions label under the hood]
- [confirm: whether the upstream sensor is a narrow-band O2 (PID 14) or a wide-band A/F sensor (PID 24)]
