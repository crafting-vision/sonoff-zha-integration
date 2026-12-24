# SONOFF ZHA Support

> **⚠️ Verification release — no device verified on real hardware yet**
>
> **中文**：这是一个公开的验证版本（2026-12-17 起公开）。**包里 21 个设备型号到 2026-12-23 为止，还没有一台完成真机验收测试**——我们做过的检查都是软件层面的（自动化测试、真实 Home Assistant 的启动检查）。欢迎安装试用；遇到问题请到 [Issues](https://github.com/crafting-vision/sonoff-zha-integration/issues) 反馈。
>
> **English**: This is a public verification release (public since 2026-12-17). **As of 2026-12-23, none of the 21 device models in this package has completed real-device acceptance testing** — the checks we have made are all software-level (automated tests, a real-Home-Assistant boot check). You are welcome to install and try it; please report any problems in [Issues](https://github.com/crafting-vision/sonoff-zha-integration/issues).

> **许可证**：现阶段不授予任何开源许可证，保留所有权利。仓库公开只是为了方便测试者安装和反馈，不代表允许复用、转发或修改这些代码。
>
> **License**: no open-source license is granted at this stage — all rights are reserved. The repository is public so that testers can install it and report problems; that is not permission to reuse, redistribute, or modify the code.

SONOFF's official Home Assistant ZHA support package: **one install = full SONOFF Zigbee device support** — ZHA quirks for every SONOFF Zigbee device plus the companion blueprints, before and beyond what ships in Home Assistant core.

> **交接文档（中文）** — 接手验证的同事从 [`docs/handoff/README.md`](docs/handoff/README.md) 开始：环境搭建、样机清单、验证要盯的问题和当前进度。
> Handoff / onboarding guide (Chinese) for teammates joining the verification effort: start at [`docs/handoff/README.md`](docs/handoff/README.md).

- Integration domain: `sonoff_zha` (unoccupied in the HA ecosystem: not a core integration, no custom component uses it)
- Distribution: Home Assistant Marketplace (built into Home Assistant since 2026.11, where it replaced HACS; it reads the same repository format and `hacs.json`) — not in the default catalog yet, add this repository by link
- Status: **public verification release** (public since 2026-12-17) — batch 1 (sensors, 7 devices), batch 2 (switches/sockets, 5 devices) and batch 3 (valves/thermostat/sockets, 8 models) merged on top of the SNZB-02DR2 skeleton; all 17 knowledge-base device pages merged; no device verified on real hardware yet
- Quirks are also submitted upstream to [zigpy/zha-device-handlers]; this package auto-slims as upstream merges them (a bundled quirk whose device has been fully taken over upstream is removed from the package at the next release — see [Slimming as upstream merges](#replacing-a-bundled-quirk-with-the-upstream-one-slimming))

Maintained by the SONOFF CUBE team. Public verification release since 2026-12-17 — currently hosted under a personal GitHub account; the project's final home will be announced separately.

[zigpy/zha-device-handlers]: https://github.com/zigpy/zha-device-handlers

## Included devices

| Device | Model | Blueprint(s) | Real-device verification | Usage doc |
| --- | --- | --- | --- | --- |
| AirGuard TH | SNZB-02DR2 | `Remote-SNZB-02DR2.yaml` | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-02dr2.md) |
| AirGuard TH Lite | SNZB-02B | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-02b.md) |
| AirGuard TH Pressure | SNZB-02M | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-02m.md) |
| E-ink temp/humidity sensor | SNZB-02UL | `remote_sources_snzb02ul.yaml`, `weather_response_snzb02ul.yaml` | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-02ul.md) |
| Motion sensor | SNZB-03PR2 | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-03pr2.md) |
| SenseGuard DW Gen2 | SNZB-04PR2 | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-04pr2.md) |
| mmWave presence sensor | SNZB-06P24 | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-06p24.md) |
| SenseGuard indoor siren | SNZB-09P | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/snzb-09p.md) |
| Smart relay (metered) | MINI-ZB1GSP | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/mini-zb1-family.md) |
| Smart relay | MINI-ZB1GS | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/mini-zb1-family.md) |
| Smart relay (dry contact) | MINI-ZB1GP | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/mini-zb1-family.md) |
| Dimmer switch | MINI-ZBDIM | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/mini-zbdim.md) |
| Smart socket | BASIC-ZB1GSP | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/basic-zb1gsp.md) |
| Water valve (dual channel, Hydro DUO) | SWV-ZF2U | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/hydro-duo.md) |
| Water valve (dual channel, Hydro DUO) | SWV-ZF2E | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/hydro-duo.md) |
| Water valve (dual channel, Hydro DUO) | SWV-ZF2 / SWV-ZN2E / SWV-ZN2U | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/hydro-duo.md) |
| Water valve (Hydro ONE, flow meter) | SWV-ZFU | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/hydro-one.md) |
| Water valve (Hydro ONE, flow meter) | SWV-ZFE | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/hydro-one.md) |
| Water valve (Hydro ONE Lite) | SWV-ZNU | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/hydro-one-lite.md) |
| Water valve (Hydro ONE Lite) | SWV-ZNE | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/hydro-one-lite.md) |
| Thermostat Core | TP-WGZBA | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/tp-wgzba.md) |
| Smart socket | S61SZBTPB | — | **未验证 / not verified** | [usage](custom_components/sonoff_zha/docs/devices/s61szbtpb.md) |

Home Assistant's built-in ZHA has no device-specific support (a quirk) for
these models yet, with one exception: the SNZB-02DR2's LCD comfort settings
are already built in. This package adds what is missing. Once a device's
support is merged into the quirk library that Home Assistant ships and
reaches a Home Assistant release, a later version of this package hands that
device back to Home Assistant (see
[Replacing a bundled quirk with the upstream one](#replacing-a-bundled-quirk-with-the-upstream-one-slimming)).

Each row links to a **usage guide** (`docs/devices/` in the integration): what
installing the package adds on the device page, how to use it, prerequisites
(firmware, switches to enable first) and how to fill the bundled blueprints —
the "how to use after installing" parts of the official knowledge-base guides,
with the manual installation steps removed. The companion
[`docs/acceptance/`](docs/acceptance/) directory (top level of this repository,
**not** shipped with the integration) holds the Chinese real-device acceptance
checklists for the verification effort (what to expect on each device page, how
to operate each item).

All quirks and blueprints are vendored from the official SONOFF knowledge-base packages (per-module provenance with the source file name and sha256 in each module's docstring), reviewed as untrusted data before inclusion; the protocol semantics are the knowledge-base versions.

**Known difference with the Zigbee2MQTT definition — kept as the knowledge-base original for now** (which side is right is decided after real devices have been tested): the Hydro water-valve quirks write the amount-unit byte of the single-irrigation aggregate (0x501D, byte 7) and of the irrigation-plan payload (command 0x06, byte 19) exactly as the knowledge-base scripts do — the 0x5021 water-flow-unit code (0 = liter, 1 = US gallon, 2 = imperial gallon) straight into the payload byte. Zigbee2MQTT packs those bytes with the irrigation mapping (0 = US gallon, 1 = liter, 2 = imperial gallon; `zigbee-herdsman-converters/src/devices/sonoff.ts` lines 290–320, 4745–4786, 6211–6216), so the two disagree for liter and US gallon (the original's "liter" default sends the byte Z2M reads as "US gallon"). See the Hydro valve modules' docstrings and the "known differences with Z2M" sections of `docs/acceptance/hydro-duo.md` / `hydro-one.md` / `hydro-one-lite.md` (what the difference is, how real-device testing tells which side is right, and where conclusions are recorded).

### What each quirk adds

- **SNZB-02B**: temperature/humidity calibration offsets (0xFC11/0x2003, 0x2004) and a calculated-climate cluster (0xFC12: dew point, saturation vapor pressure, VPD) refreshed on every temperature/humidity report.
- **SNZB-02M**: temperature/humidity/pressure compensation offsets (0xFC11/0x2003, 0x2004, 0x2007) and a calculated cluster (dew point, saturation vapor pressure).
- **SNZB-02UL**: comfort settings, display unit and offsets (0xFC11), a remote-sensor source switch with remote temperature/humidity/pressure readings (virtual 0xFFF0–0xFFF3 routed through the physical 0x601E array), a calculated cluster (dew point, VPD) and the bidirectional weather command 0x14 — the device asks, the bundled blueprints answer from a weather entity.
- **SNZB-03PR2**: detection interval (occupancy cluster 0x0406/0x0010, 5–60 s) and illuminance offset (0xFC11/0x2018).
- **SNZB-04PR2**: tamper binary sensor (0xFC11/0x2000, plain uint8 reports), suppressing the default entities from the device's OnOff output cluster.
- **SNZB-06P24**: occupancy timeout (0x0406/0x0010), illumination offset and radar sensitivity (0xFC11/0x2018, 0x2021), eight detection-zone switches mapped onto the 0xFC11/0x2016 bitmap (zone 1 couples the two closest bands), a spatial-learning button (command 0x04/0xFD, eWeLink code 0x1286) with countdown and UI state driven by the device's reports.
- **SNZB-09P**: alarm sound/light switches, sound type and volume selects and alarm duration (0xFC11/0x2022–0x2026), a "Siren on" switch mapped to the alarm command 0x0F (start/stop sub-commands) and kept in sync by the device's state reports, external power and tamper binary sensors, and a battery mask (unknown while on external power) — the default IAS Zone/IAS WD entities are suppressed.
- **MINI-ZB1 family (MINI-ZB1GSP / MINI-ZB1GS / MINI-ZB1GP)**: relay settings (network LED, turbo mode, delayed power-on, external trigger mode with detach relay), external-trigger action events (single/double/long-press, switch on/off) as device automation triggers, electrical fault reports as ZHA events, and — on the metered 1GSP/1GP — current/voltage/power/frequency, daily/monthly/total forward/reverse energy, run-time counters and the electrical-protection thresholds (overcurrent/overload/over-/under-voltage with enables and auto-recover) edited through the local fast-scene cluster (0xFBFD), which merges individual entity writes into one aggregate write (0xFC11/0x7016) and mirrors the device's reports back; the 1GP additionally removes the standard OnOff cluster and suppresses its default entities (the relay is driven through the external switch only). One module registers all three models (a multi-model quirk module: `REGISTRY_ENTRIES`/`quirk_is_effective(model)` instead of the single-model protocol). The knowledge base has published three generations of this script over time; this package ships the newest one (2026-10-28) — it adds the fault events, fixes the energy sensors' state classes and decodes the firmware's two's-complement power reports (the module docstring records which file that is, with its checksums, and the full source-selection rationale).
- **MINI-ZBDIM**: electrical sensors (current/voltage/power through 0xFC11 — the standard ElectricalMeasurement cluster is removed, the firmware reports through the private cluster), delayed power-on state/time, the calibration workflow (start/stop buttons writing latin-1 marker strings through virtual 0xFFD1/0xFFD2 attributes remapped onto the real `set_calibration_action` 0x001D, a calibration status select and a progress sensor), external trigger mode, and the dimming configuration (min/max brightness thresholds with a 2.55 multiplier, transition time, dimming light rate, calibration level) — plus a LevelControl override clamping reported levels of 2 or below to 2 (the firmware reports 0–2 for an off-but-calibrated lamp).
- **BASIC-ZB1GSP**: the socket reports its measurements as grouped firmware reports, so the quirk aligns the standard ElectricalMeasurement reporting configuration (one 5–900 s window shared by voltage/current/power with thresholds 5 V / 0.03 A / 2 W; explicit disable requests pass through). On 0xFC11: the electrical-protection thresholds (AC current 0.1–32 A, AC voltage 85–277 V with its enable switch, AC power 10–7680 W — the current/power thresholds' hidden enable attributes 0x700C/0x7010 are force-written to 1 before any protected write and at bind time), a "clear energy consumption" button (command 0x0C), a threshold-protection binary sensor (fault code 0x06020004), the network LED switch, and the daily/monthly/total forward/reverse energy sensors. The vendored script's reporting overrides were written against an older zigpy signature and are re-expressed against the current `ReportingConfig` API with the policy unchanged (see the module docstring).
- **Hydro DUO (SWV-ZF2E / SWV-ZF2U / SWV-ZF2 / SWV-ZN2E / SWV-ZN2U)**: dual-channel irrigation control — the manual (single) irrigation editor (mode/duration/amount/failsafe merged into the aggregate attribute 0x501D as a 12-byte big-endian payload), independent channel-1 and channel-2 auto irrigation plan editors (6 plan slots each, repeat modes odd/even/interval/custom-weekday, weekday switches, apply/remove through private commands 0x06/0x07 as 28-byte payloads), the manual rain delay (command 0x08 with a big-endian Zigbee-epoch end timestamp; 0 clears), a global water-unit select (writes 0x5021), a global monthly seasonal adjustment (merged into the 12-byte 0x501E array), the valve-state sensors (leak / water shortage, both channels) and the per-channel hour duration/volume sensors. The knowledge base ships three overlapping Hydro scripts; the dual-channel one (2026-06-29) is vendored. Of its model claims only SWV-ZNE/SWV-ZNU are NOT followed — they are single-channel ONE-Lite products per Zigbee2MQTT (`sonoff.ts` lines 10448–10451) and are covered by the Hydro ONE module's duration-only entry; SWV-ZF2 stays registered because it is THE dual-channel modelID Zigbee2MQTT matches (`sonoff.ts` lines 10294–10295).
- **Hydro ONE / ONE Lite (SWV-ZFU / SWV-ZFE / SWV-ZNU / SWV-ZNE)**: single-channel irrigation from the same-generation knowledge-base script, as two registry entries: the full flow-meter treatment for the ONE (volume sensor, amount/unit/failsafe entities, 3-mode schedule editor) and a deliberate duration-only treatment for the ONE Lite (no flow meter — no volume sensor, no amount entities, a duration/duration-with-interval-only schedule editor that rewrites any volume selection to duration). Both share the manual irrigation editor, the rain delay, the valve-state sensors and the usage-duration sensor. The knowledge base's "Hydro Series" script (2026-04-16, the oldest of the three) registers sensor-only subsets of these treatments and is not vendored.
- **TP-WGZBA (Thermostat Core)**: a standard-Thermostat override that surfaces the device's Off/Schedule/Manual modes as Off/Heat (so HA keeps its setpoint UI) with the real mode mirrored to private-cluster entities, local-temperature calibration, and the standard weekly schedule commands driven through per-group switching; on 0xFC11: the temporary-mode UI (Boost/Timer with duration and target temperature, applied through private command 0x11 — Exit as a single 0x00 byte), the remote temperature source (select/switch/input packed into the 0x601E array), heating thresholds (packed struct 0x601F), radar presence configuration (sensitivity, do-not-disturb period), display brightness and night mode, relay contact types, overheat protection, NTC diagnostics with the firmware's sentinel codes decoded, the HVAC open-window notification, a 12-slot weekly schedule editor with 30-minute-snapped time selects and NULL-tail validation, and a factory reset button. A pure quirk — no integration-registered service is required.
- **S61SZBTPB**: overload-protection thresholds on 0xFC11 — AC current 0.1–15 A and AC power 10–3600 W (their hidden enable attributes 0x700C/0x7010 force-written to 1 before any protected write and at bind time), AC voltage 85–277 V with a user-exposed enable switch, a "clear energy consumption" button (command 0x0C), a threshold-protection binary sensor (fault code 0x0602004) and the network LED switch.

## What this demo package contains

### SNZB-02DR2 (AirGuard TH) quirk

The SNZB-02DR2 quirk is vendored from the download package of the official knowledge-base page for the SNZB-02DR2 ([help.sonoff.tech/docs/SNZB02DR2]), reviewed and adapted; the protocol semantics are the knowledge-base version.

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

### Companion blueprints

All bundled blueprints come from the same knowledge-base packages as their quirks and install automatically (see below):

- `Remote-SNZB-02DR2.yaml` — "Sync Remote Sensor to SNZB-02DR2": forwards any external temperature/humidity sensor to a chosen remote slot of the device. Supports both ZHA (writing the quirk's virtual attributes through `zha.set_zigbee_cluster_attribute`) and Zigbee2MQTT.
- `remote_sources_snzb02ul.yaml` — "Sync Remote Sources to SNZB-02UL": forwards external temperature, humidity and pressure sources to the SNZB-02UL's remote readings.
- `weather_response_snzb02ul.yaml` — "Weather Response → SNZB-02UL": answers the SNZB-02UL's `get_current_weather` request (the quirk turns the device's command 0x14 into a `zha_event`) from a selected weather entity, or drives the Z2M weather select.

#### How blueprints are installed (and why your edits survive)

The integration copies its bundled blueprints to `<config>/blueprints/automation/sonoff_zha/` at setup, so they appear in **Settings → Automations & scenes → Blueprints** with no import step. The rules:

- **File missing** → installed.
- **File identical to the bundled version** → nothing to do.
- **File differs from the bundled version** → presumed user-modified (blueprints are yours to customize once imported) → **never overwritten**, on every HA restart.

To take an updated bundled version after editing a blueprint: delete your copy in `<config>/blueprints/automation/sonoff_zha/`, then reload the SONOFF ZHA Support integration (or restart HA).

### Native feature: external temperature sync (no blueprint)

Some SONOFF devices can show a temperature measured by *another* device. The blueprints above do that; the integration also ships it as a native feature, so there is nothing to install or configure: each supported device gets an **`External temperature source`** Select (外部温度来源) on its device page while its own external-temperature switch is on. Pick any `sensor.*` with the temperature device class (°C/°F/K, converted automatically — a device's own sensors are not offered), and the feature pushes that reading to the device on Home Assistant start, on every source update and every 15 minutes. The choice is stored in the integration's config entry, survives restarts, and the Select disappears again when the device's switch is turned off.

| Model | Switch that gates it | How the temperature is written |
| --- | --- | --- |
| TRVZB / TRV-ZBT (radiator valves, Home Assistant's own quirk) | `External temperature sensor` | the quirk's external-temperature Number Entity, through `number.set_value` (the entity's own range and step apply) |
| SNZB-02UL (E-ink sensor) | `Remote sensor source` | cluster `0xFC11`, attribute `0xFFF1`, endpoint 1, signed centidegrees — through `zha.set_zigbee_cluster_attribute`, the same attribute the bundled blueprint writes (clamped to −20…60 °C, 0.1 °C precision); **temperature only**, humidity and pressure stay with the blueprint |

Which models are served is a data table, `features/remote_temperature/profiles.py`, and it is deliberately fail-closed: a model with no profile gets no Select and is never written to — the feature guesses nothing about devices it does not know. TP-WGZBA and SNZB-02DR2 have no profile yet (their remote-temperature settings are packed multi-field attributes that one target description cannot express; the module docstring records the details), so their blueprints keep covering them.

### What's in the package? (the `list_bundled_devices` action)

With the integration enabled, Developer Tools → Actions (`设置 → 工具 → 动作`) offers **SONOFF ZHA Support: List bundled devices / 列出本包支持的设备**. It is a response action: one click returns every model this package currently supports, one row per model with the model ID, manufacturer, product name, bundled blueprints, real-device verification label, a link to the per-device usage guide and the live registration state (`registered: true` = this model's quirk is in effect right now). The top-level `real_device_verification` line counts how many of the listed models have been verified on real hardware so far. `count` is 24: the 21 device models of the table above plus three more model IDs the dual-channel water valve answers to (SWV-ZF2, SWV-ZN2E and SWV-ZN2U, in the table row that names three models). It is the one-click answer to "what does installing this package get me?" and doubles as the acceptance/demo view.

### Cold-start safety net

ZHA initializes before this integration (it declares `zha` as a dependency), so on a cold HA start an already-paired device comes up **without this package's quirk**. Two shapes exist: bundled models upstream does not cover (most of them) come up bare — every quirk entity missing — and the SNZB-02DR2 comes up on the upstream quirk, without the remote-sensor entities. After HA finishes starting, the integration walks the ZHA gateway's devices: any device whose (manufacturer, model) this package registers **and** that is not yet on this package's quirk (bare, or on the replaced upstream entry) triggers a ZHA reload — **once per HA session** — which re-resolves the devices with the bundled quirks applied. The check is deliberately fail-closed (identity-based, per-model effectiveness, one reload max, no reload when it cannot help — e.g. a `custom_quirks_path` quirk that would win again) and is unit-tested without HA (`custom_components/sonoff_zha/quirk_check_logic.py`).

## Installation

Requires Home Assistant 2026.11 or newer. Since 2026.11 the store is the **Marketplace**, built into Home Assistant under Settings → Marketplace. It replaced HACS: existing HACS installations migrate automatically on the first start after the update, and the HACS installer stops at 2026.11 — there is nothing to install separately.

The package is not in the default catalog yet, so add this repository as a custom repository by link:

1. Settings → Marketplace → **Add from link** (upper right) → enter `https://github.com/crafting-vision/sonoff-zha-integration` → **Add**.
2. The first time, Home Assistant asks you to connect GitHub. You sign in with GitHub's device code and never type your GitHub password into Home Assistant. The connection can only read public information, cannot read private repositories, and can be revoked at any time in your GitHub settings (Applications → Authorized OAuth Apps).
3. Open the **SONOFF ZHA Support** repository page → **Install**.
4. When Home Assistant can load the integration immediately, its setup page opens right after the installation (per Home Assistant's publishing guide, an integration with a config flow — as this one — loads right away on a first install). When a restart is needed first, a repair under Settings → System > Repairs tells you so and can restart Home Assistant for you.
5. Settings → Devices & Services → Add Integration → **SONOFF ZHA Support** → one click, done. No options.

- **Updating:** every installed repository has an update entity, and a new version shows up under Settings → Updates. **Restart Home Assistant after an update** for it to take effect — a repair reminds you and can do the restart.
- **Mainland China:** downloads come from GitHub by default. If GitHub is unreachable, you can switch to the relay run by the Home Assistant China community: Settings → Marketplace → ⋮ (upper right) → **Download source**. Home Assistant's own warning applies: with a relay, everything you download passes through whoever runs the relay.
- **Versions:** this repository publishes its releases on GitHub. The Marketplace installs and updates the latest Release (0.3.1 as of 2026-12-23); changes that arrive on the default branch reach users only with the next Release.

Searching "SONOFF ZHA Support" directly in the store does not find the package yet — that requires being listed in the default catalog and is planned for later. Until then, the custom-repository route above is the way in. That route has not yet been walked through end to end for this repository on a real installation (see the handoff status, `docs/handoff/status.md`); what has been verified is the integration itself running on real Home Assistant 2026.11.3 and 2026.12.3 with the files copied in by hand.

From then on every SONOFF device the package covers works fully: pairing a covered device in ZHA applies its quirk automatically; the bundled blueprints are already in place.

## Development

```sh
python3.13 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q            # quirk registration, cold-start logic, blueprint logic
ruff check .          # lint
```

The tests run against the real `zigpy` / `zha` / `zha-quirks` machinery (the same versions HA ships), registering every bundled quirk into the real quirk registry and resolving synthetic devices onto it — no Home Assistant and no radio required. The suite runs on three stacks: the pinned dev stack, and the `zha`/`zha-quirks` versions that Home Assistant 2026.11.3 and 2026.12.3 each ship (362 tests on each). Besides the tests, the integration was booted on real Home Assistant 2026.11.3 and 2026.12.3 (see `docs/handoff/status.md`).

CI (`.github/workflows/`): **hassfest** validates the custom component metadata; **HACS validation** (the `hacs/action` check — the validation tool kept its HACS name and is what the Marketplace's catalog requires) validates the repository structure for the store. Both are the mechanical conditions for the official store catalogs.

### Replacing a bundled quirk with the upstream one (slimming)

When upstream fully takes over a device, the bundled quirk is removed so the upstream one (which ships with HA) takes over:

1. Remove the quirk module from `custom_components/sonoff_zha/quirks/`.
2. Drop its name from `BUNDLED_QUIRK_MODULES` in `quirks/__init__.py` (and its import list entry, if the docstring enumerates it).
3. Remove the model's row from the table above and its test file.
4. If a bundled blueprint only served that device, remove it too.

Nothing else changes: the cold-start check reads the bundled-module table dynamically, so a removed model simply stops being checked. Upstream wins from that HA release on; users lose nothing. (For the SNZB-02DR2 the split is finer — upstream already maps the model with the comfort settings — so the quirk is removed only when upstream carries the remote-sensor entities as well.)

## Repository layout

```
custom_components/sonoff_zha/     the integration (what the Marketplace installs into <config>/custom_components/)
  quirks/sonoff_snzb02dr2.py      SNZB-02DR2 quirk (vendored, reviewed)
  quirks/sonoff_snzb02b.py        ... one module per included device
  quirks/sonoff_snzb09p.py        (each with the source file + sha256 in its docstring)
  blueprints/                     vendored automation blueprints
  brand/                          brand icon (placeholder — temporary, not official artwork, may be replaced):
                                  icon.png 256×256 and its icon@2x.png 512×512 high-resolution version
  manifest.json                   integration metadata, including the Marketplace categories (sensors, plugs_switches, garden_plants)
                                  and connectivity (zigbee)
  docs/devices/                   per-device usage guides (linked from the table above; shipped with the integration)
  select.py                       the native feature's `External temperature source` Select entity
  features/remote_temperature/    the native external-temperature feature (profiles, discovery, sync)
  quirk_check_logic.py            cold-start reload decision (pure, tested)
  blueprint_logic.py              blueprint copy decision (pure, tested)
docs/acceptance/                  per-device real-device acceptance checklists (Chinese, for the verification effort — top level, not shipped with the integration)
docs/handoff/                     handoff / onboarding guide for the verification effort (Chinese)
tests/                            pytest suites for all of the above
.github/workflows/                hassfest + HACS validation CI
hacs.json                         repository metadata read by the Marketplace: display name and the minimum Home Assistant
                                  version (2026.11.0; the Marketplace enforces it, since the repository publishes Releases)
```

[help.sonoff.tech/docs/SNZB02DR2]: https://help.sonoff.tech/docs/SNZB02DR2
