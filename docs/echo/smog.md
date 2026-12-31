# Passing smog: the car must be ready, quiet and stock-looking

Run `pc/echo_scan.py auto --smog` a few days before every test. It prints the check-engine light, stored and pending codes, each readiness monitor, and a verdict on the plug-in part of the test. It exits 1 if the car would fail, so it can run from a script.

```
Check-engine light: off  (computer reports 0 stored)
Readiness monitors:
  ready      Misfire
  ready      Fuel system
  ready      Comprehensive components
  ready      Catalyst
  NOT READY  EVAP system
  ready      O2 sensor
  ready      O2 sensor heater

Smog (plug-in test): LIKELY PASS (1 not ready, within the 1 allowed)
```

## Never erase codes before a smog test

Erasing codes (`--clear`, a parts-store scanner, or unplugging the battery) also sets every readiness monitor back to NOT READY. The station reads that as "codes were just cleared" and fails the car. The monitors only come back after the car has been driven through the conditions each one needs, which usually takes several days of mixed driving.

If a code needs erasing after a repair, do it at least a week before the test, then check `--smog` until the monitors are back.

## The plug-in test fails the car for any of three things

These are the rules for a 2000 model-year gasoline car in California, where the smog check is every two years [confirm: the state the car is registered in. Other states' rules differ; pass `--allowed-incomplete` to match].

1. **The check-engine light is commanded on.** Any stored code that lights it is a fail.
2. **Too many monitors are NOT READY.** For 2000 and newer gasoline cars, California allows one incomplete monitor [confirm against the current BAR Smog Check manual]. EVAP is the one that is most often still incomplete. Pending codes alone don't fail the test, but they predict the next stored code.
3. **The light itself doesn't work.** The station checks that the bulb comes on with the key ON, engine off. The scanner can't see this, so look at the dash.

Since 2013, California tests 2000 and newer cars through the plug instead of on a dyno with a tailpipe probe [confirm]. So the computer's view of the engine is what passes or fails.

## The visual check fails any emissions part that isn't original or approved

The technician looks under the hood. In California every part that touches intake air, fuel, ignition, the exhaust before the catalytic converter, or the EVAP system must be either original equipment or carry a CARB Executive Order (EO) number for this car. Parts with an EO number have a sticker or tag that the technician can check. The rules for choosing parts are in [power-and-efficiency.md](power-and-efficiency.md).

The station also tests the gas cap. A cracked cap seal also leaks fuel vapor and can set an EVAP code.

## Getting monitors to ready: drive normally, with these conditions met

Every monitor runs on its own when its conditions come up during ordinary driving. To speed it up:

- Start from cold (parked overnight) with the fuel tank between 1/4 and 3/4 full. The EVAP monitor won't run outside that range on most cars [confirm: Toyota's EVAP enable conditions in the factory repair manual].
- Idle 2-3 minutes after the cold start, then drive with a mix of steady highway cruising (45-60 mph for 10 minutes or more) and city driving, including coasting down from speed without braking.
- Check `--smog` after each day. `Warm-ups since codes cleared` and `Distance since codes cleared` show how far along it is.

Toyota publishes the exact drive pattern for each monitor in the factory repair manual [confirm: the 2000 Echo repair manual's "readiness monitor drive pattern" pages].

## Open questions

- [confirm: the state the car is registered in, to set `--allowed-incomplete`]
- [confirm: California's current incomplete-monitor allowance for 2000 model-year gasoline cars]
- [confirm: California has tested 2000+ cars by OBD only since 2013]
- [confirm: Toyota's EVAP monitor enable conditions]
- [confirm: the Echo repair manual's monitor drive patterns]
