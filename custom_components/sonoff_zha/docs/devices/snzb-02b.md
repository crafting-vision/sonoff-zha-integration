# SNZB-02B — AirGuard TH Lite (temperature & humidity sensor)

Bundled quirk: `sonoff_snzb02b` · model: **SNZB-02B** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Temperature offset` (number) | Calibration offset for the reported temperature (−50 – 50 °C, 0.1 steps) |
| `Humidity offset` (number) | Calibration offset for the reported humidity (−50 – 50 %, 0.1 steps) |
| `Dew Point` (sensor) | Dew point calculated from the reported temperature/humidity |
| `VPD` (sensor) | Vapor-pressure deficit, in hPa — a plant/crop stress indicator |

The calculated sensors refresh on every temperature/humidity report from the
device; no configuration is needed. (ZHA's standard entities — temperature,
humidity, battery — appear as usual.)

## How to use

- **Calibrate**: if the device reads slightly high/low compared to a
  reference, write the difference to `Temperature offset` / `Humidity offset`.
  The reported reading shifts by that offset. The device sleeps between
  reports — wake it (press the button) before writing.
- **Dew point / VPD**: read-only, no setup; use them in dashboards or
  automations like any sensor.

## Prerequisites

- Battery device: it sleeps between reports; wake it before changing settings.
- Pairing (from the official guide): pull out the battery insulation sheet to
  power on — the device enters pairing mode for 3 minutes; if pairing times
  out, press and hold the reset button for 5 seconds to re-enter pairing mode.

Derived note: the knowledge-base guide for this device covers installation
only; the usage steps above describe the entities the quirk registers.
Real-device verification: **未验证 / not verified**.
