# More power and better mileage from the Echo, without failing smog or losing reliability

The goals pull against each other. On a stock 1.5 L engine (1NZ-FE, about 108 hp [confirm: owner's manual]), most real gains in efficiency come from restoring what 26 years of wear have taken away. Bolt-on power parts add little on an engine this small, and the ones that change emissions need a CARB EO number to stay smog-legal. So the plan runs in this order: measure, restore, then change one thing at a time and measure again.

## 1. Measure a baseline before changing anything

Log two or three drives on the same route, in the same conditions:

```sh
.venv/bin/python pc/echo_scan.py auto            # Ctrl+C when you park
.venv/bin/python tools/echo_summarize.py pc/logs/echo_XXXX.csv
```

Write down from each summary: combined fuel trim, the O2 sensor swing, closed-loop percentage and estimated mpg. Also do fill-up mpg over a full tank. Every later change gets judged against these numbers. A change that doesn't move them hasn't done anything you can measure.

## 2. Restore first: these cost little and carry no smog risk

Each item comes with the reading that shows whether it's needed.

| Item | Shows up in the logs as | Notes |
|---|---|---|
| Spark plugs | Misfire codes (P0300-P0304), rough idle rpm | Use the plug type and gap on the emissions label or owner's manual [confirm: Toyota's plug part number] |
| Air filter | Lower MAF at full throttle than on earlier logs | Cheap; check every oil change |
| MAF sensor cleaning | Positive fuel trim at idle that shrinks with rpm | Use MAF cleaner spray only. Never touch the wire |
| Throttle body cleaning | Idle rpm hunting or low | Carbon builds up behind the plate |
| Vacuum leaks, PCV valve, intake hoses | Positive trim at idle, near zero at cruise | Cracked rubber is common at this age |
| Upstream O2 sensor | Slow or narrow swing on PID 14; positive or negative trim drift | An original sensor this old is likely slow, which wastes fuel well before it sets a code |
| Thermostat | Coolant below about 180 °F on the highway | A stuck-open thermostat keeps the engine rich |
| Tire pressure, alignment, dragging brakes | Higher MAF at steady cruise for the same speed | Use the pressure on the door sticker |
| Oil | none | Use the grade in the owner's manual [confirm: grade]. Thinner than spec doesn't help this engine |

## 3. Power parts: only with a CARB EO number, one at a time

In California, any part that changes the intake, fuel, ignition, or the exhaust before the catalytic converter must have a CARB Executive Order number for this car and engine. Without one it fails the visual check, even if the engine runs fine. Search the CARB aftermarket parts database for the 2000 Echo 1NZ-FE before buying [confirm: which intake or header kits, if any, carry an EO for this car].

| Change | Smog-legal? | What to expect |
|---|---|---|
| Cat-back exhaust (everything after the catalytic converter) | Yes, without an EO, if it stays under the noise limit (95 dB in California [confirm]) | Small gains at best on a 1.5 L engine; mostly sound |
| Intake (cold-air or short-ram) | Only with an EO for this car | A few hp at high rpm at best. Watch fuel trim afterwards: it must stay within ±10 % |
| Header or exhaust manifold | Only with an EO, and the catalytic converter must stay | Usually the costliest and least reliable change |
| Replacement catalytic converter | Only a CARB-approved one for this car | Fixes P0420; a worn catalyst also restricts flow |
| Lighter wheels, low-rolling-resistance tires, removing weight | Yes | Helps mileage and acceleration at once. This is the change that serves both goals |

After each change, log the same route again and compare with the baseline. Keep the change only if fuel trims stay within ±10 %, no new codes show up, and the numbers improved.

## 4. Never do these: each one fails smog or costs reliability

- Remove or hollow out the catalytic converter, or fit a "test pipe".
- Fit O2 sensor spacers or simulators to hide a worn catalyst.
- Disconnect EVAP parts, or the PCV system.
- Reflash or "chip" the engine computer. There is no CARB-approved calibration for this car [confirm], and a station that checks the computer's software would flag it.
- Raise the rev limit, or run a cheaper fuel than the owner's manual asks for. The knock sensor pulls timing on poor fuel, which costs power and mileage.

## 5. Driving is the biggest lever on mileage

The logs show it directly. Time spent at idle and hard throttle in open loop (`Fuel system status` not `closed loop`) both lower mpg. Smooth acceleration, coasting to stops, and keeping highway speed around 55-65 mph usually move mpg more than any part on this list. The planned Grafana dashboard (see the GitHub issue on wireless logging) would make this visible on every drive.

## Open questions

- [confirm: rated power for the 2000 Echo 1NZ-FE, from the owner's manual]
- [confirm: Toyota's spark plug part number and gap]
- [confirm: oil grade from the owner's manual]
- [confirm: which intakes or headers carry a CARB EO for this car, if any]
- [confirm: California's exhaust noise limit for this car]
- [confirm: no CARB-approved computer reflash exists for this car]
