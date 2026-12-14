# BASIC-ZB1GSP — smart socket (metered)

Bundled quirk: `sonoff_basic_zb1gsp` · model: **BASIC-ZB1GSP** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Clear energy consumption` (button) | Resets the device's energy counters |
| `Threshold protection` (binary sensor) | On while a protection threshold has tripped |
| `Network LED` (switch) | The status LED on the device |
| `AC current max overload` (number, 0.1–32 A) | Trip when current exceeds this |
| `AC voltage max overload` + `AC voltage max overload enable` (number + switch) | Trip when voltage leaves 85–277 V (the number sets the ceiling) |
| `AC power max overload` (number, 10–7680 W) | Trip when power exceeds this |
| `Daily forward energy`, `Monthly forward energy`, `Daily reverse energy`, `Monthly reverse energy`, `Total reverse energy` (sensor ×5, kWh) | Energy counters |

(The socket's standard on/off switch works as usual.)

The current and power thresholds have hidden enable flags on the device —
the quirk force-enables them whenever you write a threshold, so a set
threshold is always active.

## How to use

- **Metering**: the energy counters feed the Energy dashboard
  (per-day/per-month and reverse = export). `Clear energy consumption` resets
  the device-side counters.
- **Protection**: set current/voltage/power limits to protect the appliance;
  when a limit trips, the socket cuts out and `Threshold protection` turns on.
  Turn the socket back on after the fault clears.
- **Reporting**: the quirk aligns the socket's electrical reporting (one
  5–900 s window shared by voltage/current/power), so live values update
  regularly.

## Prerequisites

- Mains-wired socket; pairing: see the device manual (the knowledge-base
  package for this model ships the quirk only, no guide).

Derived note: no knowledge-base guide exists for this model; everything above
describes the entities the quirk registers. Real-device verification:
**未验证 / not verified**.
