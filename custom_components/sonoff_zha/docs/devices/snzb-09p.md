# SNZB-09P — SenseGuard indoor siren

Bundled quirk: `sonoff_snzb09p` · model: **SNZB-09P** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Alarm Sound Enable` (switch) | Whether the alarm uses sound |
| `Alarm Light Enable` (switch) | Whether the alarm uses the light |
| `Alarm Sound Type` (select) | 10 tones: `Classic_Siren`, `Steady_Siren`, `Rising_Siren`, `Warning_Siren`, `Rapid_Siren`, `Emergency_Siren`, `Chirp_Tone`, `Hi_Lo_Tone`, `Intermittent_Tone`, `Pulse_Tone` |
| `Alarm Volume Level` (select) | `LOW` / `MEDIUM` / `HIGH` / `MAX` |
| `Alarm Duration` (number) | How long a triggered alarm sounds, 1–900 s |
| **`Siren on`** (switch) | Start/stop the siren directly — an alarm automation in one switch |
| `External Power` (binary sensor) | On when the siren is on USB/external power |
| `Tamper` (binary sensor) | On when the case is opened |

The quirk suppresses the default IAS Zone/IAS Warning-device entities (their
"occupancy"-style states are meaningless for a siren) in favor of the explicit
controls above. The `Siren on` switch is kept in sync by the device's own state
reports, so an alarm that ends on the device also ends in Home Assistant.

## How to use

- **Trigger the siren from HA**: turn on `Siren on` (in an automation or
  manually). It sounds with the configured type, volume and duration; turn it
  off (or let the duration elapse) to stop.
- **Configure the alarm**: pick a tone and volume, set the duration, and
  enable sound and/or light. Settings apply to the next alarm.
- **Power source**: on external power, `External Power` is on and the battery
  level reports unknown (the firmware masks it); on battery, the battery level
  is reported as usual.

## Prerequisites

- Battery device (optional external power): wake it before changing settings.
- Pairing (from the official guide): remove the battery insulation tab — the
  device enters pairing mode; make sure it is in pairing mode when adding.

Derived note: the knowledge-base guide for this device covers installation
only; the usage steps above describe the entities the quirk registers.
Real-device verification: **未验证 / not verified**.
