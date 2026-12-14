"""SONOFF MINI-ZBDIM (Zigbee dimmer switch) ZHA quirk — official package version.

Vendored from the official SONOFF knowledge base page
(https://help.sonoff.tech/docs/wl1jzfUJ → "mini-zbdim.py", direct script
attachment, sha256 766aa854512305e7d86605fc68ca6c75543635608ecb930d9b08e238d
f3ee5c4). The script was reviewed as untrusted data in an isolated
directory (pure protocol logic; no network/file/executable code). Review
date: 2026-12-14. Upstream zhaquirks has no module matching MINI-ZBDIM
(verified against zha-device-handlers @0365b80, 2026-12-08; open PRs
#5759/#4492 exist but are unmerged).

What this quirk adds
--------------------
The MINI-ZBDIM is a dimmable relay ( Zigbee dimmer switch). On top of
ZHA's standard OnOff/Level support this quirk exposes on the private
cluster 0xFC11:

- electrical sensors (current / voltage / power, 0x7004-0x7006, divisor
  1000) — the standard ElectricalMeasurement cluster (0x0B04) is removed,
  the firmware reports through 0xFC11;
- delayed power-on state and time (0x0014/0x0015);
- the calibration workflow: "start calibrate" / "stop calibrate" buttons
  writing latin-1 marker strings to the VIRTUAL attributes 0xFFD1/0xFFD2
  (remapped onto the real ``set_calibration_action`` attribute 0x001D on
  write), a calibration status enum sensor (0x001E) and a progress sensor
  (0x0020);
- external trigger mode (0x0016: edge/pulse/double/triple pulse);
- dimming configuration: minimum and maximum brightness thresholds
  (0x4001/0x4002, % with a 2.55 multiplier), transition time (0x001F,
  0..5 s with a 0.1 multiplier), dimming light rate (0x4003, X1-X5 enum)
  and the calibration level (0x4006);
- a LevelControl override clamping the reported current level to at least
  2 (the firmware reports 0-2 for an off-but-calibrated lamp).

Structural adaptations to the vendored file (protocol untouched)
---------------------------------------------------------------
- Imports moved from the deprecated ``zigpy.quirks``/``zigpy.quirks.v2``
  shims to their canonical ``zhaquirks.builder``/``zhaquirks.clusters``
  locations; the vendored file imported QuirkBuilder twice (a leftover),
  merged into one import.
- The vendored file's commented-out dead code (an unused
  ``SetCalibrationAction`` enum draft and the matching disabled ``.enum``
  builder call, both inert in the original) is not carried over; the
  working ``set_calibration_action`` protocol (the latin-1 marker strings
  written by the two buttons through the 0xFFD1/0xFFD2 virtual attributes)
  is kept verbatim.
- Registration captured as ``REGISTRY_ENTRY``; ``BUILTIN_ENTRY`` stays None
  (upstream has no entry for this model); ``quirk_is_effective()`` and
  MANUFACTURER/MODEL constants exported.

The module is deliberately self-contained (no imports from outside
``quirks.*``) so it keeps working even if ZHA loads it through
``zha.custom_quirks_path`` instead of through this integration.
"""

from types import SimpleNamespace
from typing import Any

from zhaquirks import ZHA_DEVICE_REGISTRY
from zhaquirks.builder import (
    PERCENTAGE,
    EntityPlatform,
    EntityType,
    NumberDeviceClass,
    QuirkBuilder,
    SensorDeviceClass,
    SensorStateClass,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
    UnitOfTime,
)
from zhaquirks.clusters import CustomCluster
from zigpy import types
import zigpy.types as t
from zigpy.zcl.clusters.general import LevelControl
from zigpy.zcl.foundation import (
    BaseAttributeDefs,
    ZCLAttributeAccess,
    ZCLAttributeDef,
)

MANUFACTURER = "SONOFF"
MODEL = "MINI-ZBDIM"

ACTION_ID_MAPPING = [0xFFD1, 0xFFD2, 0xFFD3]


class SonoffCluster(CustomCluster):
    """Custom Sonoff cluster."""

    cluster_id = 0xFC11
    ep_attribute = "sonoff_cluster"

    class AttributeDefs(BaseAttributeDefs):
        """Attribute definitions."""

        delayed_power_on_state = ZCLAttributeDef(
            id=0x0014,
            type=t.Bool,
            manufacturer_code=None,
        )
        delayed_power_on_time = ZCLAttributeDef(
            id=0x0015,
            type=t.uint16_t,
            manufacturer_code=None,
        )
        external_trigger_mode = ZCLAttributeDef(
            id=0x0016,
            type=t.uint8_t,
            manufacturer_code=None,
        )
        set_calibration_action = ZCLAttributeDef(
            id=0x001D,
            type=t.CharacterString,
            manufacturer_code=None,
        )
        set_calibration_action_start = ZCLAttributeDef(
            id=0xFFD1,
            type=t.CharacterString,
            manufacturer_code=None,
        )
        set_calibration_action_stop = ZCLAttributeDef(
            id=0xFFD2,
            type=t.CharacterString,
            manufacturer_code=None,
        )
        calibration_status = ZCLAttributeDef(
            id=0x001E,
            type=t.uint8_t,
            access=(ZCLAttributeAccess.Read | ZCLAttributeAccess.Report),
            manufacturer_code=None,
        )
        calibration_progress = ZCLAttributeDef(
            id=0x0020,
            type=t.uint8_t,
            access=(ZCLAttributeAccess.Read | ZCLAttributeAccess.Report),
            manufacturer_code=None,
        )
        transition_time = ZCLAttributeDef(
            id=0x001F,
            type=t.uint32_t,
            manufacturer_code=None,
        )
        min_brightness_threshold = ZCLAttributeDef(
            id=0x4001,
            type=t.uint8_t,
            manufacturer_code=None,
        )
        dimming_light_rate = ZCLAttributeDef(
            id=0x4003,
            type=t.uint8_t,
            manufacturer_code=None,
        )
        accurrent_current_value = ZCLAttributeDef(
            id=0x7004,
            type=t.uint32_t,
            manufacturer_code=None,
        )
        accurrent_voltage_value = ZCLAttributeDef(
            id=0x7005,
            type=t.uint32_t,
            manufacturer_code=None,
        )
        accurrent_power_value = ZCLAttributeDef(
            id=0x7006,
            type=t.uint32_t,
            manufacturer_code=None,
        )
        max_brightness_threshold = ZCLAttributeDef(
            id=0x4002,
            type=t.uint8_t,
            manufacturer_code=None,
        )
        level_for_calibration = ZCLAttributeDef(
            id=0x4006,
            type=t.uint8_t,
            manufacturer_code=None,
        )

    async def write_attributes(
        self,
        attributes: dict[str | int | ZCLAttributeDef, Any],
        manufacturer: int | None = None,
        **kwargs,
    ):
        """Map virtual calibration action attributes to the real device attribute."""
        remapped_attributes = {}
        for attr, value in attributes.items():
            if self.find_attribute(attr).id in ACTION_ID_MAPPING:
                remapped_attributes[self.AttributeDefs.set_calibration_action.name] = value
            else:
                remapped_attributes[attr] = value

        return await super().write_attributes(
            remapped_attributes, manufacturer=manufacturer, **kwargs
        )

    async def apply_custom_configuration(self, *args, **kwargs):
        """Read entity-backed attributes during pairing."""
        await self.read_attributes(
            [
                self.AttributeDefs.delayed_power_on_state.id,
                self.AttributeDefs.delayed_power_on_time.id,
                self.AttributeDefs.external_trigger_mode.id,
                self.AttributeDefs.calibration_status.id,
                self.AttributeDefs.calibration_progress.id,
                self.AttributeDefs.transition_time.id,
                self.AttributeDefs.min_brightness_threshold.id,
                self.AttributeDefs.dimming_light_rate.id,
                self.AttributeDefs.max_brightness_threshold.id,
                self.AttributeDefs.level_for_calibration.id,
            ]
        )


class SonoffLevelControl(CustomCluster, LevelControl):
    """Override level control cluster."""

    def _update_attribute(self, attrid: int | t.uint16_t, value: Any) -> None:
        """Convert the current level attribute."""
        if attrid == self.AttributeDefs.current_level.id and value <= 2:
            value = 2
        super()._update_attribute(attrid, value)


class ExternalTriggerMode(types.enum8):
    """External trigger mode attribute values."""

    Edge = 0x00
    Pulse = 0x01
    Double_pulse = 0x03
    Triple_pulse = 0x04


class DimmingLightRate(types.enum8):
    """Dimming light rate attribute values."""

    X1 = 1
    X2 = 2
    X3 = 3
    X4 = 4
    X5 = 5


class CalibrationStatus(types.enum8):
    """Calibration status attribute values."""

    UnCalibrate = 0x00
    Calibrating = 0x01
    CalibrationFailed = 0x02
    Calibrated = 0x03


def quirk_is_effective() -> bool:
    """Return True if a MINI-ZBDIM resolved now would get this quirk.

    False if this quirk is not registered or another MINI-ZBDIM quirk was
    registered after it (e.g. one from ``custom_quirks_path``).
    """
    if REGISTRY_ENTRY is None:
        return False
    probe = SimpleNamespace(manufacturer=MANUFACTURER, model=MODEL)
    try:
        return ZHA_DEVICE_REGISTRY.match_entry(probe) is REGISTRY_ENTRY
    except Exception:  # a failing self-check means "not ours"
        return False


_builder = (
    QuirkBuilder(MANUFACTURER, MODEL)
    .replaces(SonoffCluster)
    .replaces(SonoffLevelControl)
    .removes(cluster_id=0x0B04)
    .sensor(
        attribute_name=SonoffCluster.AttributeDefs.accurrent_current_value.name,
        cluster_id=SonoffCluster.cluster_id,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfElectricCurrent.AMPERE,
        translation_key="accurrent_current_value",
        fallback_name="Current",
        divisor=1000,
        suggested_display_precision=2,
    )
    .sensor(
        attribute_name=SonoffCluster.AttributeDefs.accurrent_voltage_value.name,
        cluster_id=SonoffCluster.cluster_id,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfElectricPotential.VOLT,
        divisor=1000,
        translation_key="accurrent_voltage_value",
        fallback_name="Voltage",
        suggested_display_precision=2,
    )
    .sensor(
        attribute_name=SonoffCluster.AttributeDefs.accurrent_power_value.name,
        cluster_id=SonoffCluster.cluster_id,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfPower.WATT,
        divisor=1000,
        translation_key="accurrent_power_value",
        fallback_name="Power",
        suggested_display_precision=2,
    )
    .switch(
        SonoffCluster.AttributeDefs.delayed_power_on_state.name,
        SonoffCluster.cluster_id,
        off_value=0,
        on_value=1,
        translation_key="delayed_power_on_state",
        fallback_name="Delayed power on state",
    )
    .number(
        SonoffCluster.AttributeDefs.delayed_power_on_time.name,
        SonoffCluster.cluster_id,
        min_value=0.5,
        max_value=3599.5,
        step=0.5,
        device_class=NumberDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        multiplier=0.5,
        translation_key="delayed_power_on_time",
        fallback_name="Delayed power on time",
    )
    .write_attr_button(
        SonoffCluster.AttributeDefs.set_calibration_action_stop.name,
        bytes([0x01, 0x01, 0x02]).decode("latin-1"),
        SonoffCluster.cluster_id,
        translation_key="stop_calibrate",
        fallback_name="Stop calibrate",
    )
    .write_attr_button(
        SonoffCluster.AttributeDefs.set_calibration_action_start.name,
        bytes([0x01, 0x01, 0x01]).decode("latin-1"),
        SonoffCluster.cluster_id,
        translation_key="start_calibrate",
        fallback_name="Start calibrate",
    )
    .enum(
        SonoffCluster.AttributeDefs.calibration_status.name,
        CalibrationStatus,
        SonoffCluster.cluster_id,
        entity_type=EntityType.DIAGNOSTIC,
        entity_platform=EntityPlatform.SENSOR,
        translation_key="calibration_status",
        fallback_name="Calibration status",
    )
    .sensor(
        attribute_name=SonoffCluster.AttributeDefs.calibration_progress.name,
        cluster_id=SonoffCluster.cluster_id,
        state_class=SensorStateClass.MEASUREMENT,
        unit=PERCENTAGE,
        translation_key="calibration_progress",
        fallback_name="Calibration progress",
    )
    .enum(
        SonoffCluster.AttributeDefs.external_trigger_mode.name,
        ExternalTriggerMode,
        SonoffCluster.cluster_id,
        translation_key="external_trigger_mode",
        fallback_name="External trigger mode",
    )
    .number(
        SonoffCluster.AttributeDefs.min_brightness_threshold.name,
        SonoffCluster.cluster_id,
        min_value=1,
        max_value=99,
        step=1,
        unit=PERCENTAGE,
        multiplier=2.55,
        translation_key="min_brightness_threshold",
        fallback_name="Min brightness threshold",
    )
    .number(
        SonoffCluster.AttributeDefs.transition_time.name,
        SonoffCluster.cluster_id,
        min_value=0,
        max_value=5,
        step=0.1,
        unit="s",
        multiplier=0.1,
        translation_key="transition_time",
        fallback_name="Transition time",
    )
    .enum(
        SonoffCluster.AttributeDefs.dimming_light_rate.name,
        DimmingLightRate,
        SonoffCluster.cluster_id,
        translation_key="dimming_light_rate",
        fallback_name="Dimming light rate",
    )
    .number(
        SonoffCluster.AttributeDefs.max_brightness_threshold.name,
        SonoffCluster.cluster_id,
        min_value=2,
        max_value=100,
        step=1,
        unit=PERCENTAGE,
        multiplier=2.55,
        translation_key="max_brightness_threshold",
        fallback_name="Max brightness threshold",
    )
    .number(
        SonoffCluster.AttributeDefs.level_for_calibration.name,
        SonoffCluster.cluster_id,
        min_value=1,
        max_value=100,
        step=1,
        unit=PERCENTAGE,
        multiplier=2.55,
        translation_key="level_for_calibration",
        fallback_name="Level For Calibration",
    )
)

#: Registry entry of this quirk, or None if it failed to register.
REGISTRY_ENTRY = _builder.add_to_registry()
#: Upstream has no entry for this model: nothing to replace, None by design.
BUILTIN_ENTRY: Any = None
#: Whether this quirk is registered and wins resolution.
REGISTERED = REGISTRY_ENTRY is not None
