# SNZB-02M — AirGuard TH Pressure (temperature, humidity & pressure sensor)

Bundled quirk: `sonoff_snzb02m` · model: **SNZB-02M** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Temperature compensation` (number) | Calibration offset for the reported temperature (−50 – 50 °C) |
| `Relative humidity compensation` (number) | Calibration offset for the reported humidity (−50 – 50 %) |
| `Pressure compensation` (number) | Calibration offset for the reported pressure (−50 – 50 hPa) |
| `Dew Point` (sensor) | Dew point calculated from the reported temperature/humidity |
| `VPD` (sensor) | Vapor-pressure deficit, in hPa |

The calculated sensors refresh on every temperature/humidity report from the
device. (ZHA's standard entities — temperature, humidity, pressure, battery —
appear as usual.)

## How to use

- **Calibrate**: write the difference to a reference instrument into the three
  compensation numbers; the reported readings shift accordingly. The device
  sleeps between reports — wake it before writing.
- **Dew point / VPD**: read-only, calculated, no setup.

## Prerequisites

- Battery device: wake it before changing settings.
- Pairing (from the official guide): pull out the battery insulation sheet to
  power on — the device enters pairing mode for 3 minutes; if pairing times
  out, press and hold the reset button for 5 seconds.

Derived note: the knowledge-base guide for this device covers installation
only; the usage steps above describe the entities the quirk registers.
Real-device verification: **未验证 / not verified**.
