"""ZHA quirks bundled with the SONOFF ZHA support package.

Importing this package as a side effect registers each quirk with ZHA's
QuirkBuilder registry (``add_to_registry()``). ZHA then applies them on device
join / interrogation, exactly as if they had been dropped into the directory
configured by ``zha.custom_quirks_path``.

The integration's top-level ``__init__.py`` imports this package at module
load time, which happens AFTER ZHA set up on a cold start (``zha`` is a
manifest dependency) — the gap this leaves is closed by
``_async_ensure_quirk_applied`` there.

Bundled quirks (each registers itself at import; see the module docstrings
for the knowledge-base provenance and the upstream coverage notes):

- `sonoff_snzb02dr2`: SNZB-02DR2 (AirGuard TH) LCD temperature/humidity
  sensor with remote sensor slots. The upstream ``zhaquirks.sonoff.snzb02d``
  also maps this model (comfort settings only); ours registers a dedicated
  entry that wins and adds the remote-sensor entities.
- `sonoff_snzb02b`: SNZB-02B (AirGuard TH Lite) temperature/humidity sensor
  with calibration offsets and a calculated dew point/VPD cluster.
- `sonoff_snzb02m`: SNZB-02M (AirGuard TH Pressure) temperature/humidity/
  pressure sensor with compensation offsets and a calculated dew
  point/saturation-vapor-pressure cluster.
- `sonoff_snzb02ul`: SNZB-02UL E-ink temperature/humidity sensor with remote
  sensor slots (temperature/humidity/pressure) and a bidirectional weather
  request command feeding the bundled blueprints.

- `sonoff_snzb03pr2`: SNZB-03PR2 motion sensor with detection interval
  and illuminance offset.
- `sonoff_snzb04pr2`: SNZB-04PR2 (SenseGuard DW Gen2) contact sensor with
  a tamper binary sensor.
- `sonoff_snzb06p24`: SNZB-06P24 mmWave presence sensor with detection
  zones, radar sensitivity and a spatial learning workflow.
- `sonoff_snzb09p`: SNZB-09P (SenseGuard) indoor siren with alarm
  configuration, alarm control and battery masking on external power.
- `sonoff_mini_zb1`: the MINI-ZB1 family (MINI-ZB1GSP / MINI-ZB1GS /
  MINI-ZB1GP smart relays): relay settings, external-trigger action
  events, electrical fault events, metering (1GSP/1GP) and the
  fast-scene electrical-protection configuration. A MULTI-MODEL module
  (one knowledge-base script registering three devices): it exposes
  REGISTRY_ENTRIES/BUILTIN_ENTRIES/quirk_is_effective(model) instead of
  the single-model REGISTRY_ENTRY protocol.
- `sonoff_mini_zbdim`: MINI-ZBDIM dimmer switch: electrical sensors, the
  calibration workflow (start/stop buttons, status and progress) and the
  dimming configuration.
- `sonoff_basic_zb1gsp`: BASIC-ZB1GSP smart socket: aligned electrical
  reporting, the overload-protection thresholds (force-enabled before
  writes), a clear-energy button, a threshold-protection binary sensor
  and the energy sensors.
- `sonoff_hydro_duo`: the dual-channel water valves SWV-ZF2E / SWV-ZF2U /
  SWV-ZF2 (the Zigbee2MQTT dual-channel modelID) / SWV-ZN2E / SWV-ZN2U
  (the last two are knowledge-base claims): manual + scheduled irrigation
  editors per channel, rain delay, the valve-state sensors and the usage
  sensors. A MULTI-MODEL module
  (REGISTRY_ENTRIES/quirk_is_effective(model)).
- `sonoff_hydro_one`: SWV-ZFU / SWV-ZFE (Hydro ONE) and SWV-ZNU /
  SWV-ZNE (Hydro ONE Lite) water valves: the flow-meter treatment for
  the ONE and a duration-only treatment for the ONE Lite, in two
  registry entries. A MULTI-MODEL module (REGISTRY_ENTRIES/
  quirk_is_effective(model)).
- `sonoff_tp_wgzba`: TP-WGZBA (Thermostat Core) thermostat: system-mode
  remapping, the temporary-mode UI, the weekly schedule editor, radar
  presence configuration, display/relay/overheat/NTC diagnostics and
  the remote temperature source.
- `sonoff_s61szbtpb`: S61SZBTPB smart socket: overload-protection
  thresholds (force-enabled before writes), a clear-energy button, a
  threshold-protection binary sensor and the network LED.

Every model above except the SNZB-02DR2 has NO upstream zhaquirks entry; the
cold-start consequence differs accordingly (see ``quirk_check_logic.py``).

No quirk import can break the integration: an error importing a quirk is
logged with its traceback and leaves the module attribute set to None, so
the rest of the integration (and the other quirks) keeps working.

Each quirk module must be self-contained (it must not import from
``custom_components.sonoff_zha.*`` other than ``quirks.*``) so it keeps working
even if ZHA loads it via ``custom_quirks_path`` instead of via this
integration's import path.
"""

import importlib
import logging

_LOGGER = logging.getLogger(__name__)

#: Bundled quirk module names, in import order. The integration iterates
#: this tuple to read each module's registration state for the cold-boot
#: check; the attribute of the same name on this package holds the imported
#: module (or None when its import failed).
BUNDLED_QUIRK_MODULES = (
    "sonoff_snzb02dr2",
    "sonoff_snzb02b",
    "sonoff_snzb02m",
    "sonoff_snzb02ul",
    "sonoff_snzb03pr2",
    "sonoff_snzb04pr2",
    "sonoff_snzb06p24",
    "sonoff_snzb09p",
    "sonoff_mini_zb1",
    "sonoff_mini_zbdim",
    "sonoff_basic_zb1gsp",
    "sonoff_hydro_duo",
    "sonoff_hydro_one",
    "sonoff_tp_wgzba",
    "sonoff_s61szbtpb",
)

for _module_name in BUNDLED_QUIRK_MODULES:
    try:
        globals()[_module_name] = importlib.import_module(
            f".{_module_name}", __package__
        )
    except Exception:  # e.g. a ZHA API it relies on removed by a later HA release
        # Fail here, loudly, rather than taking the whole integration down
        # with it: the integration still loads and the other quirks still
        # apply. The module attribute stays None and the cold-boot check
        # skips the model (fail-closed).
        globals()[_module_name] = None
        _LOGGER.exception(
            "Could not load the bundled %s quirk; the device keeps whatever "
            "support ZHA provides without it",
            _module_name,
        )
