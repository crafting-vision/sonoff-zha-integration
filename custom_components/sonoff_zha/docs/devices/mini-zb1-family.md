# MINI-ZB1 family — smart relays (MINI-ZB1GSP / MINI-ZB1GS / MINI-ZB1GP)

Bundled quirk: `sonoff_mini_zb1` (one module, three models) ·
real-device verification: **未验证 / not verified**

The three models share one quirk; what you get depends on the model:

- **MINI-ZB1GSP** (metered relay, external switch terminal): relay settings,
  external-switch features, full metering and electrical protection.
- **MINI-ZB1GS** (relay, external switch terminal): relay settings and
  external-switch features. No metering.
- **MINI-ZB1GP** (dry-contact relay): metering and electrical protection.
  It has no external-trigger entities — its relay is driven through the
  external switch only, and the standard on/off entities are removed
  accordingly.

## What you get after installing the package

### Relay settings (all models)

| Entity | What it does |
| --- | --- |
| `Network LED` (switch) | The status LED on the device |
| `Turbo mode` (switch) | **Zigbee radio transmit-power boost** for better range (off = 9 dBm, on = 20 dBm; not a relay setting) |
| `Delayed power on state` (switch) + `Delayed power on time` (number, 0.5–3599.5 s) | After power returns, wait this long before restoring the relay state (appliance protection) |

### External switch (MINI-ZB1GSP / MINI-ZB1GS)

| Entity | What it does |
| --- | --- |
| `External trigger mode` (select) | How the external switch terminal behaves: `Edge_trigger`, `Pulse_trigger`, `Normally_off_follow_trigger`, `Normally_on_follow_trigger` |
| `Detach relay` (switch) | Detach mode: the external switch only reports presses, the relay is driven from Home Assistant |
| *Device triggers* | The external switch's actions appear as **automation triggers** (Settings → Automations → device): `Single Click`, `Double Click`, `Long Press`, `on`, `off` |

### Metering + protection (MINI-ZB1GSP / MINI-ZB1GP)

| Entity | What it does |
| --- | --- |
| `Current` / `Voltage` / `Power` / `Voltage frequency` (sensor ×4) | Live electrical measurements |
| `Daily forward energy`, `Monthly forward energy`, `Daily reverse energy`, `Monthly reverse energy`, `Total forward energy`, `Total reverse energy` (sensor ×6, kWh) | Energy counters (forward = consumption, reverse = export, e.g. solar) |
| `Total run time`, `Daily run time` (sensor ×2) | How long the relay has been on |
| `Overcurrent monitoring threshold` (number, 100–16000 mA) | Trip when current exceeds this |
| `Overload monitoring` (number, 2000–3840000 mW) | Trip when power exceeds this |
| `Overvoltage monitoring threshold` + `Overvoltage monitoring enabled` (number + switch) | Trip when voltage is too high (85000–277000 mV) |
| `Undervoltage monitoring threshold` + `Undervoltage monitoring enabled` (number + switch) | Trip when voltage is too low |
| `Protection external switch restore` / `Protection auto recover` (switch ×2, **1GSP only**) | After a protection trip: allow the external switch to restore the relay / restore automatically when the fault clears |

Electrical faults surface as **ZHA events** (usable in automations via the
device's triggers): `Electrical_Status Overheat`, `Electrical_Status Overload`,
`Electrical_Status Overload And Overheat`, and back to
`Electrical_Status Normal`.

## How to use

- **Basic switching**: the relay's on/off entity works like any switch
  (MINI-ZB1GP: the relay follows the external switch instead).
- **Use a wall switch**: wire the external switch to the terminal, pick an
  `External trigger mode`. In *Detached* (`Detach relay` on) the wall switch
  becomes a pure trigger — build scenes/automations on the `Single Click` /
  `Double Click` / `Long Press` / `on` / `off` triggers and drive the relay
  from HA.
- **Metering**: the energy sensors feed the Energy dashboard (per-day/month
  and total, consumption and export).
- **Protection**: set the thresholds to match the appliance; when a threshold
  trips, the relay opens and a `Electrical_Status …` event fires. Configure
  how it restores (external switch / auto recover — 1GSP only).

## Prerequisites

- Mains-wired device (installation by a qualified person); pairing: see the
  device manual (the knowledge-base package for this family ships the quirk
  only, no guide).

Derived note: no knowledge-base guide exists for this family; everything above
describes the entities the quirk registers. Real-device verification:
**未验证 / not verified**.
