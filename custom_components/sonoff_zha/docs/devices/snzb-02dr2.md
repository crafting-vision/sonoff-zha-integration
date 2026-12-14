# SNZB-02DR2 — AirGuard TH (LCD temperature & humidity sensor)

Bundled quirk: `sonoff_snzb02dr2` · model: **SNZB-02DR2** ·
real-device verification: **未验证 / not verified**

The SNZB-02DR2's LCD comfort settings are already covered by the quirk library
ZHA ships. This package keeps those and adds the display's remote-sensor
feature: readings from another sensor shown next to the local ones on the LCD.

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Comfort temperature min` / `Comfort temperature max` (number ×2) | The LCD's comfort band for temperature (−10–60 °C) |
| `Comfort humidity min` / `Comfort humidity max` (number ×2) | The LCD's comfort band for humidity (0–100 %) |
| `Display unit` (select) | Celsius / Fahrenheit |
| `Temperature offset` / `Humidity offset` (number ×2) | Calibration offsets applied to the local readings (±50) |
| `Reset min/max records` (button) | Clears the device's daily max/min records |
| **`Enable remote sensor readings`** (switch) | Master switch for the remote-sensor feature |
| `Remote temperature (slot 1)` / `Remote humidity (slot 1)` (sensor ×2) | The remote readings shown in display slot 1 |
| `Remote temperature (slot 2)` / `Remote humidity (slot 2)` (sensor ×2) | The remote readings shown in display slot 2 |
| `Configuration reminder` (sensor) | Shows: "Briefly press the device button to wake it before configuring." |

(ZHA's standard entities — local temperature, humidity, battery — appear as usual.)

## Prerequisites

- **Firmware 1.0.5 or later** (shown as `Firmware: 0x00001005` on the device
  page) is required for the remote-sensor readings. Update the device if the
  remote controls are missing or do not take effect.
- The SNZB-02DR2 is a battery device and **sleeps**: briefly press the button
  on the back of the device to wake it before writing any setting, and wake it
  again if a setting does not take effect.

## Using the remote sensor readings

The LCD has two remote slots. Each slot shows a temperature and humidity pair
forwarded from any other sensor in Home Assistant. This is driven by the
bundled blueprint **"Sync Remote Sensor to SNZB-02DR2"** (installed
automatically; Settings → Automations & scenes → Blueprints):

1. Settings → Automations & scenes → **Automations** → **Create automation**
   → choose **Sync Remote Sensor to SNZB-02DR2**.
2. Fill in the blueprint:
   - **SNZB-02DR2 device** — the display to receive the readings;
   - **External temperature sensor** (required) — any temperature sensor from
     another device, any brand; values in °C/°F/K are converted automatically;
   - **External humidity sensor** (optional) — may be left empty;
   - **Remote slot** — Slot 1 or Slot 2.
3. Save the automation, open its menu (⋮) and **Run actions** once to push
   the current reading immediately.
4. On the SNZB-02DR2 device page, turn on **Enable remote sensor readings**,
   and wake the device (press the back button). If the setting does not take
   effect, wake the device again and retry.

Readings appear on the device page and on the LCD when the source sensor sends
its next update — they are **not pushed instantly**; wait for the source
sensor's next report (or trigger a report manually if it supports that). The
configuration-reminder sensor tells you to wake the device when it drops
writes.

Real-device verification: **未验证 / not verified** — every item above follows
the official knowledge-base guide; confirm on hardware during acceptance.
