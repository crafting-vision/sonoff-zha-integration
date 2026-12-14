# SNZB-06P24 — mmWave presence sensor (24 GHz radar)

Bundled quirk: `sonoff_snzb06p24` · model: **SNZB-06P24** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Occupancy timeout` (number) | How long presence stays "on" after the last detection, 15–43199 s (replaces ZHA's default entity for the same setting) |
| `Illumination offset` (number) | Calibration offset for the reported light level, −1000 – 1000 |
| `Radar sensitivity` (number) | Radar gain, −6 – 6 |
| `Start spatial learning` (button) | Runs the device's spatial-learning workflow (learns the static environment to ignore it) |
| `Spatial learning state` (sensor) | `IDLE` → `START` → `COUNTDOWN` → `TIMEOUT` (states reported by the device; a 60 s watchdog reports `TIMEOUT` if the device stops reporting) |
| `Spatial learning countdown` (sensor) | Seconds remaining in the learning countdown |
| `Zone 1 (0m-1m)` … `Zone 7 (3.5m-4m)` (switch ×7) | Detection-zone enables — one switch per distance band |

(ZHA's standard entities — occupancy, illuminance, battery — appear as usual;
the default occupancy-timeout number is suppressed in favor of ours.)

## How to use

- **Zones**: enable/disable distance bands to shape the detection area. Zone 1
  couples the two closest bands (turning it on enables both).
- **Sensitivity**: raise for larger rooms / soft targets, lower to stop false
  triggers (fans, curtains). Adjust, then observe the occupancy entity.
- **Spatial learning** — teach the device its static environment (e.g. a fan
  or plant that triggers it): press `Start spatial learning`, then leave the
  room still for the countdown; the state and countdown sensors follow the
  device's progress. Re-run after moving furniture.
- **Occupancy timeout**: extend for "still there" behaviors (radar detects
  presence, not just motion — a person sitting still stays detected).

## Prerequisites

- Mains/USB powered (radar), so settings can be written any time.
- Pairing (from the official guide): remove the battery/power insulation tab —
  the device enters pairing mode; make sure it is in pairing mode when adding.

Derived note: the knowledge-base guide for this device covers installation
only; the usage steps above describe the entities the quirk registers.
Real-device verification: **未验证 / not verified**.
