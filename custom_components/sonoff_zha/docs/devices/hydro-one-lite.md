# Hydro ONE Lite — irrigation water valve (duration-only)

Bundled quirk: `sonoff_hydro_one` (duration-only entry) · models: **SWV-ZNU,
SWV-ZNE** · real-device verification: **未验证 / not verified**

The Hydro ONE Lite is the single-channel valve **without a flow meter**, so
this quirk entry is deliberately duration-only: no volume-based manual
watering, no capacity entities, no volume sensor, and a schedule editor
restricted to duration modes. (If you select a volume mode the quirk rewrites
it to a duration mode — the device cannot measure volume.) The valve itself
is the standard on/off switch entity.

## What you get after installing the package

### Global

| Entity | What it does |
| --- | --- |
| `1.1 Child lock` (switch) | Locks the device's physical buttons |
| `5.1–5.12 Schedule Seasonal Adjustment January…December` (number ×12) | Per-month watering multiplier, 1–20 (= 0.1×–2.0×) |

### Manual (single-shot) irrigation

| Entity | What it does |
| --- | --- |
| `2.1 Manual irrigation duration` (number, 1–719 min) | One-shot watering run time |

### Schedule editor (6 plan slots)

| Entity | What it does |
| --- | --- |
| `4.1 Schedule irrigation plan index` (number, 0–5) | Which plan slot you are editing |
| `4.2–4.4 Effective Year/Month/Day` + `4.5 Schedule Start Hour` / `4.6 Schedule Start Minute` (number ×5) | When the plan starts |
| `4.7 Schedule Irrigation Mode` (select) | `Duration` or `Duration_With_Interval` (no volume modes) |
| `4.8 Scheduled Irrigation Total Duration` (number, min) | Total run time |
| `4.9 Scheduled Irrigation Duration` (number, 1–60 min) | Watering time per cycle |
| `4.10 Scheduled Irrigation Interval Duration` (number, 1–60 min) | Pause between cycles (`Duration_With_Interval`) |
| `4.11 Schedule Repeat Mode` (select) | `Odd_Day`, `Even_Day`, `Interval` or `Custom` |
| `4.12 Scheduled Irrigation Repeat Value` (number, 0–30) | N for `Interval` |
| `4.13–4.19 Schedule Monday…Sunday` (switch ×7) | Weekday on/off, for `Custom` |
| `4.20 Schedule Set` / `4.21 Schedule Remove` (button ×2) | **Apply** / **remove** the edited plan slot |

### Rain delay & status

| Entity | What it does |
| --- | --- |
| `3.1 Rain delay hours` (0–168) + `3.2 Rain delay timezone offset` + `3.3 Rain delay set` / `3.4 Rain delay clear` | Pause all schedules for N hours |
| `Water leak` / `Water depletion` (binary sensor ×2) | Leak / no-water detection |
| `Water usage duration` (sensor, min) | Watering time (last hour) |

## How to use

1. **Pair** (from the official guide): insert 4 AA batteries — the device
   enters pairing mode for 3 minutes; if pairing times out, press and hold the
   reset button for 5 seconds.
2. **Manual watering**: set the duration for a one-shot run.
3. **Schedules**: select the plan index (0–5), fill in start time, duration
   (per-cycle and total, optionally with interval), repeat mode, then press
   **Schedule Set** (Schedule Remove clears the slot).
4. **Rain delay**: set hours and press `3.3 Rain delay set`; `3.4 Rain delay
   clear` ends it early.

## Prerequisites

- 4 × AA batteries installed; the device wakes on schedule and on button
  presses — keep it close to the coordinator or a router.
- Water source connected. No flow meter on this model — volume features are
  intentionally absent.

Real-device verification: **未验证 / not verified**.
