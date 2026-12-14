# S61SZBTPB — smart socket (16 A, metered)

Bundled quirk: `sonoff_s61szbtpb` · model: **S61SZBTPB** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Clear energy consumption` (button) | Resets the device's energy counters |
| `Threshold protection` (binary sensor) | On while a protection threshold has tripped |
| `Network LED` (switch) | The status LED on the device |
| `AC current max overload` (number, 0.1–15 A) | Trip when current exceeds this |
| `AC voltage max overload` + `AC voltage max overload enable` (number + switch) | Trip when voltage exceeds the ceiling (85–277 V range) |
| `AC power max overload` (number, 10–3600 W) | Trip when power exceeds this |

The current and power thresholds have hidden enable flags on the device —
the quirk force-enables them whenever you write a threshold, so a set
threshold is always active. The socket's standard on/off switch and the
standard energy sensors work as usual.

## How to use

- **Metering**: the standard energy counters feed the Energy dashboard;
  `Clear energy consumption` resets the device-side counters.
- **Protection**: set the current/voltage/power limits for the appliance
  (a 16 A socket, but protect a lighter load with a lower value); when a
  limit trips, the socket cuts out and `Threshold protection` turns on.

## Prerequisites

- Mains socket; pairing: see the device manual (the knowledge-base guide for
  this model covers installation steps only).

Derived note: the usage steps above describe the entities the quirk registers.
Real-device verification: **未验证 / not verified**.
