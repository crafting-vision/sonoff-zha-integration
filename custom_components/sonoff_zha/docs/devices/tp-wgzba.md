# TP-WGZBA — Thermostat Core (smart radiator thermostat)

Bundled quirk: `sonoff_tp_wgzba` · model: **TP-WGZBA** ·
real-device verification: **未验证 / not verified**

A full ZHA thermostat plus the device's private features: temporary (boost)
modes, a remote temperature source, a 3-group weekly schedule editor, radar
presence with do-not-disturb, display configuration and diagnostics.

## What you get after installing the package

### Thermostat core

The standard thermostat entity works as usual (target temperature, heating
state). The device's real modes are **Off / Schedule / Manual**, surfaced as
Off / Heat in Home Assistant so the setpoint UI keeps working; the current
real mode is on `Device work mode state` (includes `Temporary_Manual` during
a boost/timer).

| Entity | What it does |
| --- | --- |
| `Device work mode` (select) | Off / Schedule / Manual — the device's real mode |
| `Device work mode state` (sensor) | The live mode incl. `Temporary_Manual` |
| `Child lock` (switch) | Locks the physical knob/buttons |
| `Bluetooth pairing request` (switch) | Allow Bluetooth accessory pairing |
| `Local temperature calibration` (number, ±10 °C) | Calibrate the built-in sensor |
| `Frost proof temperature` (number, 5–15 °C) | Anti-freeze floor |

### Remote temperature source

| Entity | What it does |
| --- | --- |
| `External temperature sensor` (switch) | Use an external temperature as the control temperature |
| `External temperature` (number, 0–99.9 °C) | The external temperature value (write from an automation — e.g. another room's sensor) |

### Temporary mode (Boost / Timer)

| Entity | What it does |
| --- | --- |
| `Override mode` (select) | `Boost` or `Timer` |
| `Override target temperature` (number, 5–30 °C) | Setpoint for the temporary mode |
| `Override period` (number, 1–1439 min) | Duration for `Timer` |
| `Override apply` / `Override exit` (button ×2) | Start / cancel the temporary mode |
| `Override mode` (sensor) | Live override state: `Boost` / `Timer` / `Idle` |

### Weekly schedule (3 groups × 12 periods per day)

| Entity | What it does |
| --- | --- |
| `Schedule group` (select) | Which of the 3 schedule groups you are editing |
| `Schedule operating day` (select) | Which weekday you are editing |
| `Schedule period 1 time` … `Schedule period 12 time` (select ×12) | Period start times, snapped to 30 minutes (00:00–23:30; `NULL` ends the day) |
| `Schedule period 1 temp` … `Schedule period 12 temp` (number ×12, 5–30 °C) | Setpoint for each period |
| `Schedule apply` / `Schedule fetch` (button ×2) | **Write** the edited group/day to the device / **read back** the device's stored schedule |

### Environment & display

| Entity | What it does |
| --- | --- |
| `Radar enable` (switch) | The presence radar (presence-linked comfort) |
| `Radar sensitivity level` (select) | Low / Medium / High |
| `Radar do not disturb` (switch) + `Radar do not disturb start time` / `end time` (select ×2) | Quiet period for the radar |
| `Window opening detection` (switch) | HVAC open-window notification |
| `Open window state` (sensor) | `open` / `closed` (as detected by the HVAC contact) |
| `Display night mode` (switch) + start / end time (select ×2) | Dim the display during the night |
| `Display active brightness` / `standby brightness` / `night standby brightness` (number ×3, 0–8) | Display brightness levels |
| `Relay heating contact type` / `Relay boiler contact type` (select ×2) | `Normally_Open` / `Normally_Closed` — match your boiler/valve wiring |

### Diagnostics & protection

| Entity | What it does |
| --- | --- |
| `NTC temperature` (sensor) | Raw NTC probe temperature |
| `NTC overheat protection enable` (switch) + `NTC overheat protection temperature` (number, 20–50 °C) | Overheat protection with the firmware's sentinel codes decoded |
| `Heating low threshold` / `Heating high threshold` (number ×2) | Hysteresis band around the target temperature |
| `Factory reset` (button) | Reset the device to factory settings |

## How to use

- **Everyday heating**: use the thermostat entity's setpoint (Manual mode);
  or switch to Schedule mode and let the weekly schedule run.
- **Boost**: pick `Override mode` = `Boost`, set the target, `Override
  apply`. `Override exit` cancels. `Timer` additionally uses `Override
  period`.
- **Schedule**: select the group, then the day, fill up to 12 periods (time +
  temp; leave the rest `NULL`), then **Schedule apply**. Repeat per day.
  `Schedule fetch` reads the device's stored schedule back into the selects.
- **External room sensor**: turn on `External temperature sensor` and write
  the room's temperature to `External temperature` from an automation (e.g.
  when another sensor changes) — the thermostat controls against it.

## Prerequisites

- Pairing (from the official guide): on first power-on the device enters
  pairing mode automatically for 3 minutes; to re-enter later, switch to
  Manual mode, rotate the knob counterclockwise until the display shows
  "OF", then press and hold the center button for 2 seconds until the pairing
  icon flashes.
- Powered by batteries (or USB, per product version); wake it before long
  configuration sessions.

Real-device verification: **未验证 / not verified**.
