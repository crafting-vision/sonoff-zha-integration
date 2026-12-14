# SNZB-03PR2 — Motion sensor (PIR)

Bundled quirk: `sonoff_snzb03pr2` · model: **SNZB-03PR2** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Detection interval` (number) | How long the sensor waits before it can report motion again, 5–60 s |
| `Illuminance offset` (number) | Calibration offset for the reported light level, −1000 – 1000 lx |

(ZHA's standard entities — occupancy, illuminance, battery — appear as usual.)

## How to use

- **Detection interval**: motion sensors re-arm after each detection; lower
  values report motion more often (more battery use), higher values make the
  sensor less chatty. Wake the device before writing.
- **Illuminance offset**: shift the reported light level to match a reference.

## Prerequisites

- Battery device: wake it before changing settings.
- Pairing (from the official guide): remove the battery insulation tab — the
  device enters pairing mode; make sure it is in pairing mode when adding.

Derived note: the knowledge-base guide for this device covers installation
only; the usage steps above describe the entities the quirk registers.
Real-device verification: **未验证 / not verified**.
