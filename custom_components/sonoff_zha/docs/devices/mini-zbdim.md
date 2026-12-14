# MINI-ZBDIM — dimmer switch

Bundled quirk: `sonoff_mini_zbdim` · model: **MINI-ZBDIM** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Current` / `Voltage` / `Power` (sensor ×3) | Live electrical measurements of the dimmed load (reported through the private cluster) |
| `Delayed power on state` (switch) + `Delayed power on time` (number, 0.5–3599.5 s) | Wait after power returns before restoring the light |
| **`Start calibrate` / `Stop calibrate`** (button ×2) | Run / abort the lamp's dimming calibration |
| `Calibration status` (sensor) | `UnCalibrate` → `Calibrating` → `Calibrated` / `CalibrationFailed` |
| `Calibration progress` (sensor) | Percentage progress while calibrating |
| `External trigger mode` (select) | How the external switch terminal behaves: `Edge`, `Pulse`, `Double_pulse`, `Triple_pulse` |
| `Min brightness threshold` (number, 1–99 %) | Dimming floor |
| `Max brightness threshold` (number, 2–100 %) | Dimming ceiling |
| `Transition time` (number, 0–5 s) | Fade time for brightness changes |
| `Dimming light rate` (select) | `X1`–`X5` — how fast the light follows the dimming curve |
| `Level For Calibration` (number, 1–100 %) | The brightness level the calibration run uses |

## How to use

- **Dimming**: use the light entity's brightness as usual; the thresholds
  clamp the range actually sent to the lamp (protects flickering at the bottom
  of the range).
- **Calibration** — fix a light that snaps, flickers or jumps when dimmed:
  1. Press `Start calibrate` (the lamp goes to the calibration level;
     `Calibration status` shows `Calibrating`).
  2. Wait for the run to finish — `Calibration progress` counts up and the
     status becomes `Calibrated` (or `CalibrationFailed` — retry).
  3. `Stop calibrate` aborts a bad run.
- **External switch**: pick the trigger mode matching your wall switch
  (single/double/triple pulse if it is a momentary push button).
- **A note on "off"**: a calibrated lamp that is off reports brightness 0–2;
  the quirk clamps those reports to 2 so a calibrated-but-off light does not
  show as a barely-lit 1 %.

## Prerequisites

- Mains-wired dimmer (installation by a qualified person); pairing: see the
  device manual (the knowledge-base package for this model ships the quirk
  only, no guide).

Derived note: no knowledge-base guide exists for this model; everything above
describes the entities the quirk registers. Real-device verification:
**未验证 / not verified**.
