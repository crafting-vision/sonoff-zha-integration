# Hydro ONE — irrigation water valve with flow meter

Bundled quirk: `sonoff_hydro_one` (full entry) · models: **SWV-ZFU,
SWV-ZFE** · real-device verification: **未验证 / not verified**

Single-channel irrigation with flow metering: manual (single-shot) irrigation
by duration **or** volume, a 6-slot schedule, rain delay, leak/water-shortage
alerts and usage statistics. The valve itself is the standard on/off switch
entity; everything below is what the quirk adds.

## What you get after installing the package

### Global

| Entity | What it does |
| --- | --- |
| `1.1 Child lock` (switch) | Locks the device's physical buttons |
| `2.1 Capacity Units` (select) | `Liter` / `US_Gallon` / `Imperial_Gallon` — the unit all capacity values are interpreted in |
| `6.1–6.12 schedule seasonal adjustment january…december` (number ×12) | Per-month watering multiplier, 1–20 (= 0.1×–2.0×) |

### Manual (single-shot) irrigation

| Entity | What it does |
| --- | --- |
| `3.1 Manual Irrigation Mode` (select) | `Duration` or `Volume` |
| `3.2 Manual irrigation duration` (number, 1–719 min) | Run time, when mode = Duration |
| `3.3 Manual irrigation capacity` (number, 1–10000) | Volume to dispense, when mode = Volume |
| `3.4 Manual irrigation capacity-failsafe time` (number, 1–719 min) | Hard stop when watering by volume |

### Schedule editor (6 plan slots)

| Entity | What it does |
| --- | --- |
| `5.1 Schedule irrigation plan index` (number, 0–5) | Which plan slot you are editing |
| `5.2–5.6 Effective Year/Month/Day/Hour/Minute` (number ×5) | When the plan starts |
| `5.7 Scheduled Irrigation Mode` (select) | `Duration`, `Volume` or `Duration_With_Interval` |
| `5.8 Scheduled Irrigation Total Duration` (number, min) | Total run time |
| `5.9 Scheduled Irrigation Duration` (number, 1–60 min) | Watering time per cycle |
| `5.10 Scheduled Irrigation Interval Duration` (number, 1–60 min) | Pause between cycles (`Duration_With_Interval`) |
| `5.11 Scheduled Irrigation Capacity` (number) | Volume per cycle (`Volume`) |
| `5.12 Scheduled irrigation capacity-failsafe time` (number, min) | Hard stop per watering cycle |
| `5.13 Scheduled Irrigation Repeat Mode` (select) | `Odd_Day`, `Even_Day`, `Interval` or `Custom` |
| `5.14 Scheduled Irrigation Repeat Value` (number, 0–30) | N for `Interval` |
| `5.15–5.21 Schedule-Monday…Sunday` (switch ×7) | Weekday on/off, for `Custom` |
| `5.22 Schedule Set` / `5.23 Schedule Remove` (button ×2) | **Apply** / **remove** the edited plan slot |

### Rain delay & status

| Entity | What it does |
| --- | --- |
| `4.1 Rain delay hours` (number, 0–168) + `4.2 Rain delay timezone offset` + `4.3 Rain delay set` / `4.4 Rain delay clear` (buttons) | Pause all schedules for N hours |
| `Water leak` / `Water depletion` (binary sensor ×2) | Leak / no-water detection |
| `Water usage duration` (sensor, min) | Watering time (last hour) |
| `Water usage volume` (sensor) | Volume dispensed (last hour), via the flow meter |

## How to use

1. **Pair** (from the official guide): insert 4 AA batteries — the device
   enters pairing mode for 3 minutes; if pairing times out, press and hold the
   reset button for 5 seconds.
2. **Units first**: set `2.1 Capacity Units`; every capacity number is interpreted
   in it.
3. **Manual watering**: pick the mode (Duration or Volume), set duration /
   capacity (+ failsafe), and the configuration is sent to the device.
4. **Schedules**: select the plan index (0–5), fill in start, mode, timing,
   repeat mode, then press **Schedule Set** to apply (Schedule Remove clears
   a slot).
5. **Rain delay**: set hours and press `4.3 Rain delay set`; `4.4 Rain delay
   clear` ends it early.

## Prerequisites

- 4 × AA batteries installed; the device wakes on schedule and on button
  presses — keep it close to the coordinator or a router.
- Water source connected; volume-based watering and the `Water usage volume`
  sensor use the device's built-in flow meter (Hydro ONE models only — the
  ONE-Lite models have no flow meter and are covered by a dedicated,
  duration-only quirk).

Real-device verification: **未验证 / not verified**.
