# Hydro DUO — two-channel irrigation water valve

Bundled quirk: `sonoff_hydro_duo` · models: **SWV-ZF2E, SWV-ZF2U, SWV-ZF2,
SWV-ZN2E, SWV-ZN2U** · real-device verification: **未验证 / not verified**

Dual-channel irrigation control: two independent valve channels, each with a
6-slot schedule, plus manual (single-shot) irrigation, rain delay and a global
water-unit setting. The valve channels themselves are the standard on/off
switch entities (channel 1 / channel 2); everything below is what the quirk
adds.

## Model numbers

Five model IDs lead to this one quirk: a unit reporting any of them gets
everything described on this page.

| Model ID | Where it comes from |
| --- | --- |
| `SWV-ZF2E`, `SWV-ZF2U` | The two model IDs on the official knowledge-base page of this valve |
| `SWV-ZF2` | The model ID the Zigbee2MQTT project lists for this valve |
| `SWV-ZN2E`, `SWV-ZN2U` | Further model names the official knowledge-base script lists for this valve; no unit reporting either has been confirmed yet |

## What you get after installing the package

### Global

| Entity | What it does |
| --- | --- |
| `1.1 Child lock` (switch) | Locks the device's physical buttons |
| `2.1 Capacity Units` (select) | `Liter` / `US_Gallon` / `Imperial_Gallon` — the unit all capacity values are interpreted in |
| `7.1`–`7.12 Schedule seasonal adjustment january…december` (number ×12) | Per-month watering multiplier, 1–20 (= 0.1×–2.0×; 13 = 1.3×), applied to scheduled irrigation |

### Manual (single-shot) irrigation

| Entity | What it does |
| --- | --- |
| `3.1 Manual irrigation mode` (select) | `Duration` or `Volume` |
| `3.2 Manual irrigation duration` (number, 1–719 min) | Run time, when mode = Duration |
| `3.3 Manual irrigation capacity` (number, 1–10000) | Volume to dispense, when mode = Volume |
| `3.4 Manual irrigation capacity-failsafe time` (number, 1–719 min) | Hard stop when watering by volume (in case the flow meter under-reports) |

Writing the manual-irrigation settings sends the single-irrigation
configuration to the device. (How the run is started — by this write itself
or by the device's button — and which channel(s) a single irrigation run uses
is not stated in the knowledge-base script; both are on the real-device
acceptance list.)

### Per-channel schedule editor (CH1 `5.x` / CH2 `6.x`, 6 plan slots each)

| Entity | What it does |
| --- | --- |
| `5.1/6.1 Schedule irrigation plan index` (number, 0–5) | Which of the 6 plan slots you are editing |
| `5.2–5.6/6.2–6.6 Effective Year/Month/Day/Hour/Minute` (number ×5) | When the plan starts |
| `5.7/6.7 Schedule Irrigation Mode` (select) | `Duration`, `Volume` or `Duration_With_Interval` |
| `5.8/6.8 Scheduled Irrigation Total Duration` (number, min) | Total run time |
| `5.9/6.9 Scheduled Irrigation Duration` (number, min) | Watering time per cycle |
| `5.10/6.10 Scheduled Irrigation Interval Duration` (number, min) | Pause between cycles (mode `Duration_With_Interval`) |
| `5.11/6.11 Scheduled Irrigation Capacity` (number) | Volume per cycle (mode `Volume`) |
| `5.12/6.12 CH1/CH2 Schedule irrigation capacity-failsafe time` (number, min) | Hard stop per watering cycle |
| `5.13/6.13 Scheduled Irrigation Repeat Mode` (select) | `Odd_Day`, `Even_Day`, `Interval` (every N days) or `Custom` (weekday switches) |
| `5.14/6.14 Scheduled Irrigation Repeat Value` (number, 0–30) | N for `Interval` |
| `5.15–5.21 CH1 Schedule-Monday…Sunday` / `6.15–6.21 CH2 Schedule-Monday…Sunday` (switch ×7) | Weekday on/off, for `Custom` |
| `5.22/6.22 CH1/CH2 Schedule Set` (button) | **Applies** the edited plan slot to the device |
| `5.23/6.23 CH1/CH2 Schedule Remove` (button) | **Removes** the edited plan slot from the device |

### Rain delay & status

| Entity | What it does |
| --- | --- |
| `4.1 Rain delay hours` (number, 0–168) + `4.2 Rain delay timezone offset` (number, −12–14) + `4.3 Rain delay set` / `4.4 Rain delay clear` (button ×2) | Pause all schedules for N hours (0 = clear); set/clear the delay |
| `Water leak` / `Water shortage` (binary sensor ×2) | Leak / no-water detection |
| `CH1 / CH2 Hour irrigation duration` (sensor ×2, min) | Watering time in the last hour, per channel |
| `Hour irrigation volume` (sensor) | Volume dispensed in the last hour |

## How to use

1. **Pair** (from the official guide): insert 4 AA batteries — the device
   enters pairing mode for 3 minutes; if pairing times out, press and hold
   the reset button for 5 seconds.
2. **Units first**: set `2.1 Capacity Units`; every capacity number is interpreted
   in it.
3. **Manual watering**: pick the mode (Duration or Volume), set duration /
   capacity (+ failsafe), and the configuration is sent to the device (see
   the note above on how the run starts).
4. **Schedules**: select the plan index (0–5), fill in start, mode, timing,
   repeat mode, then press **Schedule Set** to apply (Schedule Remove clears a
   slot). Repeat per slot; each channel is edited independently.
5. **Rain delay**: set hours and press `4.3 Rain delay set` — scheduled runs are
   suspended; `4.4 Rain delay clear` ends it early.

**Unit handling note**: the quirk writes the amount-unit byte of the
irrigation payloads exactly as the knowledge-base script does — the
selected 0x5021 unit code (0 = L, 1 = US gal, 2 = imp gal) straight into
the payload byte. This is a **known difference with the Zigbee2MQTT
definition** (Z2M packs the payload byte with 0 = US gal, 1 = L,
2 = imp gal), kept as the knowledge-base original per the owner's
first-version decision and to be resolved after takeover — see the
`sonoff_hydro_duo` module docstring and the "与 Z2M 的已知差异" section of
[`docs/acceptance/hydro-duo.md`](https://github.com/crafting-vision/sonoff-zha-integration/blob/main/docs/acceptance/hydro-duo.md)
in the source repository for how real-device testing will tell
which side is right.

## Prerequisites

- 4 × AA batteries installed (from the official pairing guide) — the device
  wakes on schedule and on button presses; keep it close to the coordinator
  or a router.
- Water source connected; volume-based watering uses the device's flow
  measurement.

Real-device verification: **未验证 / not verified**.
