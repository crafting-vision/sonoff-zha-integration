# SONOFF ZHA Support

SONOFF's official Home Assistant ZHA support package: **one install = full SONOFF Zigbee device support** — ZHA quirks for every SONOFF Zigbee device plus the companion blueprints, before and beyond what ships in Home Assistant core.

- Integration domain: `sonoff_zha` (unoccupied in the HA ecosystem: not a core integration, no custom component uses it)
- Distribution: Home Assistant Marketplace (built into HA 2026.11+, HACS custom-repository flow compatible)
- Status: **internal demo phase** — package skeleton + SNZB-02DR2 first; full device package follows
- Quirks are also submitted upstream to [zigpy/zha-device-handlers]; this package auto-slims as upstream merges them (a bundled quirk whose device has been fully taken over upstream is removed from the package at the next release)

Maintained by the SONOFF CUBE team. Not published yet — all external releases pending approval.

[zigpy/zha-device-handlers]: https://github.com/zigpy/zha-device-handlers

## What this demo package contains

### SNZB-02DR2 (AirGuard TH) quirk

`custom_components/sonoff_zha/quirks/sonoff_snzb02dr2.py`, vendored from the official knowledge-base package ([help.sonoff.tech/docs/SNZB02DR2] → "SNZB-02DR2_HA_ConfigFiles.zip"), reviewed and adapted; the protocol semantics are the knowledge-base version.

The upstream quirk library ZHA ships (`zhaquirks`) already maps the SNZB-02DR2 through `zhaquirks.sonoff.snzb02d` (`applies_to`, merged upstream 2026-02-25) — but only the LCD comfort settings. This quirk registers a dedicated `("SONOFF", "SNZB-02DR2")` entry that keeps every entity of the upstream one **and adds**:

| Feature | Entity | Cluster 0xFC11 attribute |
| --- | --- | --- |
| Comfort settings (min/max temperature & humidity) | number ×4 | 0x0003–0x0006 |
| Display unit (°C/°F) | select | 0x0007 |
| Temperature/humidity offsets (calibration) | number ×2 | 0x2003/0x2004 |
| Reset daily max/min records | button (writes 1) | 0x2013 |
| **Enable remote sensor readings** | switch | 0x600E |
| **Remote temperature slot 1 / 2** | sensor ×2 | 0xFFF3 / 0xFFF6 |
| **Remote humidity slot 1 / 2** | sensor ×2 | 0xFFF4 / 0xFFF7 |
| Configuration reminder | sensor | 0xFFF0 |

The remote slots are the display's "external Temp. & Humi." feature: a temperature/humidity reading from another sensor is written to a slot (via the physical `0x601E` array attribute, wrapped by the virtual `0xFFF1–0xFFF7` facades) and shown on the SNZB-02DR2's LCD next to the local readings.

### Companion blueprint

`custom_components/sonoff_zha/blueprints/Remote-SNZB-02DR2.yaml` — "Sync Remote Sensor to SNZB-02DR2" (also from the knowledge-base package): an automation that forwards any external temperature/humidity sensor to a chosen slot of the device. It supports both ZHA (writing the quirk's virtual attributes through `zha.set_zigbee_cluster_attribute`) and Zigbee2MQTT.

#### How blueprints are installed (and why your edits survive)

The integration copies its bundled blueprints to `<config>/blueprints/automation/sonoff_zha/` at setup, so they appear in **Settings → Automations & scenes → Blueprints** with no import step. The rules:

- **File missing** → installed.
- **File identical to the bundled version** → nothing to do.
- **File differs from the bundled version** → presumed user-modified (blueprints are yours to customize once imported) → **never overwritten**, on every HA restart.

To take an updated bundled version after editing a blueprint: delete your copy in `<config>/blueprints/automation/sonoff_zha/`, then reload the SONOFF ZHA Support integration (or restart HA).

### Cold-start safety net

ZHA initializes before this integration (it declares `zha` as a dependency), so on a cold HA start an already-paired SNZB-02DR2 is initially resolved against the upstream built-in quirk without the remote-sensor entities. After HA finishes starting, the integration checks every SNZB-02DR2 and, if one is still on the upstream quirk, reloads the ZHA integration **once per HA session** so the device re-resolves with the full quirk. The check is deliberately fail-closed (identity-based, one reload max, no reload when it cannot help) and is unit-tested without HA (`custom_components/sonoff_zha/quirk_check_logic.py`).

## Installation (when published)

1. HA 2026.11+: Settings → Add-ons & Marketplace → search "SONOFF ZHA Support" → install, or
   HACS → ⋮ → Custom repositories → add this repository, category *Integration*.
2. Restart Home Assistant.
3. Settings → Devices & Services → Add Integration → **SONOFF ZHA Support** → one click, done. No options.

From then on every SONOFF device the package covers works fully: pairing a covered device in ZHA applies its quirk automatically; the bundled blueprints are already in place.

## Development

```sh
python3.13 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q            # quirk registration, cold-start logic, blueprint logic
ruff check .          # lint
```

The tests run against the real `zigpy` / `zha` / `zha-quirks` machinery (the same versions HA ships), registering the quirk into the real quirk registry and resolving a synthetic SNZB-02DR2 onto it — no Home Assistant and no radio required.

CI (`.github/workflows/`): **hassfest** validates the custom component metadata; **HACS validation** validates the repository structure for the store. Both are the mechanical conditions for the official store catalogs.

### Replacing a bundled quirk with the upstream one

When upstream fully takes over a device (e.g. the SNZB-02DR2 remote-sensor support lands in `zhaquirks`), remove the quirk module from `quirks/`, drop it from `quirks/__init__.py`, update `const.py`'s model table and this README. Upstream wins from that HA release on; users lose nothing.

## Repository layout

```
custom_components/sonoff_zha/     the integration (HA/HACS install unit)
  quirks/sonoff_snzb02dr2.py      SNZB-02DR2 quirk (vendored, reviewed)
  blueprints/Remote-SNZB-02DR2.yaml   automation blueprint (vendored)
  quirk_check_logic.py            cold-start reload decision (pure, tested)
  blueprint_logic.py              blueprint copy decision (pure, tested)
tests/                            pytest suites for all of the above
.github/workflows/                hassfest + HACS validation CI
hacs.json                         store metadata (min HA 2026.11.0)
```

[help.sonoff.tech/docs/SNZB02DR2]: https://help.sonoff.tech/docs/SNZB02DR2
