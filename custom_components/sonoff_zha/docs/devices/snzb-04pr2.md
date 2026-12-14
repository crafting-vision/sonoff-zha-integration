# SNZB-04PR2 — SenseGuard DW Gen2 (door/window + contact sensor)

Bundled quirk: `sonoff_snzb04pr2` · model: **SNZB-04PR2** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| `Tamper` (binary sensor) | On when the case is opened / the device is physically disturbed |

The quirk also suppresses the duplicate entities the device's output cluster
would otherwise produce (the plain on/off state entities), keeping the device
page to the meaningful ones. ZHA's standard entities — the door/window contact
state, battery — appear as usual.

## How to use

- **Contact state**: use the standard opening entity in automations as usual.
- **Tamper**: triggers when the cover is opened — useful as a security alert.

## Prerequisites

- Battery device: wake it before changing settings.
- Pairing (from the official guide): remove the battery insulation tab — the
  device enters pairing mode; make sure it is in pairing mode when adding.

Derived note: the knowledge-base guide for this device covers installation
only; the usage steps above describe the entities the quirk registers.
Real-device verification: **未验证 / not verified**.
