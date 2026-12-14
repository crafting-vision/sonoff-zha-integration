"""SONOFF S61SZBTPB (smart socket) ZHA quirk — official package version.

Vendored from the official SONOFF knowledge base page
(https://help.sonoff.tech/docs/S61SZBTPB → "S61SZBTPB_ZHA_Script.zip",
ZIP sha256 ff2fe37b0c29845285bfdc3cbc5bc7d7993043836e6d299a095e5ce29906faec,
file "S61SZBTPB_ZHA_Script/S61SZBTPB.py", sha256
369e38d31dc7405da24dfcfcf3ca2387b23fbd43d53810136d37a9dd967435a4). The ZIP
was extracted to an isolated directory, reviewed file by file (the ZIP holds
only this quirk script and an installation-guide xlsx; pure protocol logic,
no network/file/executable code) and adapted here; the protocol semantics
below are the knowledge-base version verbatim. Review date: 2026-12-14.
Upstream zhaquirks has no module matching S61SZBTPB (verified against
zha-device-handlers @0365b80, 2026-12-08; open PR #5298 exists but is
unmerged).

What this quirk adds
--------------------
Overload-protection configuration on the private cluster 0xFC11, in the
same shape as the BASIC-ZB1GSP socket quirk:

- the AC current max overload threshold (0x700D, 0.1-15 A) and the AC
  power max overload threshold (0x7011, 10-3600 W), both x0.001 — their
  hidden enable attributes (0x700C/0x7010) are force-written to 1 before
  any protected threshold write, and the same enable_config is
  force-written at bind time;
- the AC voltage max overload threshold (0x700F, 85-277 V) with its own
  user-exposed enable switch (0x700E);
- a "clear energy consumption" button (cluster command 0x0C with the
  deviceType/deviceLength/EventType kwargs);
- a threshold-protection binary sensor (fault code 0x0010 ==
  0x0602004);
- the network LED switch (0x0001).

Structural adaptations to the vendored file (protocol untouched)
---------------------------------------------------------------
- Imports moved from the deprecated ``zigpy.quirks``/``zigpy.quirks.v2``
  shims to their canonical ``zhaquirks.builder`` location.
- The vendored ``.number()`` calls pass ``cluster_type=ClusterType.Server``
  positionally-compatible and ``mode="box"`` — both valid on the current
  builder; kept as written.
- Registration captured as ``REGISTRY_ENTRY``; ``BUILTIN_ENTRY`` stays None
  (upstream has no entry for this model); ``quirk_is_effective()`` and
  MANUFACTURER/MODEL constants exported.

The module is deliberately self-contained (no imports from outside
``quirks.*``) so it keeps working even if ZHA loads it through
``zha.custom_quirks_path`` instead of through this integration.
"""

from types import SimpleNamespace
from typing import Any, Final

from zhaquirks import ZHA_DEVICE_REGISTRY
from zhaquirks.builder import (
    BinarySensorDeviceClass,
    NumberDeviceClass,
    QuirkBuilder,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
)
from zhaquirks.clusters import CustomCluster
import zigpy.types as t
from zigpy.zcl import ClusterType, foundation
from zigpy.zcl.foundation import BaseAttributeDefs, ZCLAttributeDef, ZCLCommandDef

MANUFACTURER = "SONOFF"
MODEL = "S61SZBTPB"


class SonoffCustomCluster(CustomCluster):
    """Custom Sonoff cluster."""

    cluster_id = 0xFC11
    enable_config = {0x700C: 0x01, 0x7010: 0x01}

    class AttributeDefs(BaseAttributeDefs):
        """Attribute definitions."""

        network_led = ZCLAttributeDef(
            id=0x0001,
            type=t.Bool,
            manufacturer_code=None,
        )

        fault_code = ZCLAttributeDef(
            id=0x0010,
            type=t.uint32_t,
            manufacturer_code=None,
        )

        ac_current_max_overload_enable = ZCLAttributeDef(
            id=0x700C,
            type=t.uint8_t,
            manufacturer_code=None,
        )

        ac_current_max_overload = ZCLAttributeDef(
            id=0x700D,
            type=t.uint32_t,
            manufacturer_code=None,
        )

        ac_voltage_max_overload_enable = ZCLAttributeDef(
            id=0x700E,
            type=t.uint8_t,
            manufacturer_code=None,
        )

        ac_voltage_max_overload = ZCLAttributeDef(
            id=0x700F,
            type=t.uint32_t,
            manufacturer_code=None,
        )

        ac_power_max_overload_enable = ZCLAttributeDef(
            id=0x7010,
            type=t.uint8_t,
            manufacturer_code=None,
        )

        ac_power_max_overload = ZCLAttributeDef(
            id=0x7011,
            type=t.uint32_t,
            manufacturer_code=None,
        )

    async def bind(self):
        """Bind cluster and force-enable non-user exposed protections."""
        result = await super().bind()
        await self.write_attributes(self.enable_config)
        return result

    @staticmethod
    def _has_attribute(
        attributes: dict[str | int | foundation.ZCLAttributeDef, Any],
        attr_def: foundation.ZCLAttributeDef,
    ) -> bool:
        """Return True when an attribute write payload contains attr_def."""
        return (
            attr_def in attributes
            or attr_def.id in attributes
            or attr_def.name in attributes
        )

    async def write_attributes(
        self,
        attributes: dict[str | int | foundation.ZCLAttributeDef, Any],
        **kwargs,
    ) -> list[list[foundation.WriteAttributesStatusRecord]]:
        """Force-enable overload protection before writing protected thresholds."""
        result = []

        enable_writes: dict[int, int] = {}
        if self._has_attribute(attributes, self.AttributeDefs.ac_current_max_overload):
            enable_writes[self.AttributeDefs.ac_current_max_overload_enable.id] = 0x01
        if self._has_attribute(attributes, self.AttributeDefs.ac_power_max_overload):
            enable_writes[self.AttributeDefs.ac_power_max_overload_enable.id] = 0x01

        if enable_writes:
            result += await super().write_attributes(enable_writes, **kwargs)

        result += await super().write_attributes(attributes, **kwargs)
        return result

    class ServerCommandDefs(CustomCluster.ServerCommandDefs):
        """Sonoff manufacturer specific server commands."""

        clear_energy_consumption: Final = ZCLCommandDef(
            id=0x0C,
            schema={
                "deviceType": t.uint8_t,
                "deviceLength": t.uint8_t,
                "EventType": t.uint8_t,
            },
            is_manufacturer_specific=True,
        )


def quirk_is_effective() -> bool:
    """Return True if an S61SZBTPB resolved now would get this quirk.

    False if this quirk is not registered or another S61SZBTPB quirk was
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
    .replaces(SonoffCustomCluster)
    .command_button(
        SonoffCustomCluster.ServerCommandDefs.clear_energy_consumption.name,
        SonoffCustomCluster.cluster_id,
        command_kwargs={
            "deviceType": 0x02,
            "deviceLength": 0x01,
            "EventType": 0x00,
        },
        translation_key="clear_energy_consumption",
        fallback_name="Clear energy consumption",
    )
    .binary_sensor(
        SonoffCustomCluster.AttributeDefs.fault_code.name,
        SonoffCustomCluster.cluster_id,
        device_class=BinarySensorDeviceClass.PROBLEM,
        attribute_converter=lambda x: x == 0x6020004,
        unique_id_suffix="threshold_protection",
        translation_key="threshold_protection",
        fallback_name="Threshold protection",
    )
    .switch(
        SonoffCustomCluster.AttributeDefs.network_led.name,
        SonoffCustomCluster.cluster_id,
        endpoint_id=1,
        translation_key="network_led",
        fallback_name="Network LED",
    )
    .number(
        SonoffCustomCluster.AttributeDefs.ac_current_max_overload.name,
        SonoffCustomCluster.cluster_id,
        cluster_type=ClusterType.Server,
        min_value=0.1,
        max_value=15,
        step=0.1,
        unit=UnitOfElectricCurrent.AMPERE,
        mode="box",
        multiplier=0.001,
        translation_key="ac_current_max_overload",
        fallback_name="AC current max overload",
    )
    .switch(
        SonoffCustomCluster.AttributeDefs.ac_voltage_max_overload_enable.name,
        SonoffCustomCluster.cluster_id,
        endpoint_id=1,
        force_inverted=False,  # Optional: invert on/off
        off_value=0,  # Optional: value written when turning off (default 0)
        on_value=1,  # Optional: value written when turning on (default 1)
        translation_key="ac_voltage_max_overload_enable",
        fallback_name="AC voltage max overload enable",
    )
    .number(
        SonoffCustomCluster.AttributeDefs.ac_voltage_max_overload.name,
        SonoffCustomCluster.cluster_id,
        cluster_type=ClusterType.Server,
        min_value=85,
        max_value=277,
        step=1.0,
        unit=UnitOfElectricPotential.VOLT,
        mode="box",
        multiplier=0.001,
        device_class=NumberDeviceClass.VOLTAGE,
        translation_key="ac_voltage_max_overload",
        fallback_name="AC voltage max overload",
    )
    .number(
        SonoffCustomCluster.AttributeDefs.ac_power_max_overload.name,
        SonoffCustomCluster.cluster_id,
        cluster_type=ClusterType.Server,
        min_value=10,
        max_value=3600,
        step=1.0,
        unit=UnitOfPower.WATT,
        mode="box",
        multiplier=0.001,
        device_class=NumberDeviceClass.POWER,
        translation_key="ac_power_max_overload",
        fallback_name="AC power max overload",
    )
)

#: Registry entry of this quirk, or None if it failed to register.
REGISTRY_ENTRY = _builder.add_to_registry()
#: Upstream has no entry for this model: nothing to replace, None by design.
BUILTIN_ENTRY: Any = None
#: Whether this quirk is registered and wins resolution.
REGISTERED = REGISTRY_ENTRY is not None
