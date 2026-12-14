"""SONOFF BASIC-ZB1GSP (smart socket) ZHA quirk — official package version.

Vendored from the official SONOFF knowledge base package
(https://help.sonoff.tech/docs/BASIC-ZB1GSP → "basic-zb1gsp_(3).zip",
ZIP sha256 9bef66dfda2e5eef59adddece557ef85fae918a4b7eedb1795c568122457c281,
file "basic-zb1gsp (3).py", sha256
e98bb77198ecf533dc68d187bd1adf241ad3fe704de7307f2550ae59b78cad8e). The
ZIP was extracted to an isolated directory, reviewed file by file (pure
protocol logic; no network/file/executable code) and adapted here; the
protocol semantics below are the knowledge-base version verbatim. Review
date: 2026-12-14. Upstream zhaquirks has no module matching BASIC-ZB1GSP
(verified against zha-device-handlers @0365b80, 2026-12-08; open PR #5033
exists but is unmerged).

What this quirk adds
--------------------
The knowledge-base script's own title says "Smart Socket with power
measurement fix": the socket reports its measurements as grouped firmware
reports, so the quirk aligns the standard ElectricalMeasurement reporting
configuration (5-900 s intervals shared by the three active attributes,
thresholds 5 V / 0.03 A / 2 W) so the group is not torn apart by
per-attribute requests. On the private cluster 0xFC11 it adds:

- the electrical-protection thresholds: AC current max overload (0.700D,
  0.1-32 A), AC voltage max overload (0x700F, 85-277 V) with its enable
  switch (0x700E), AC power max overload (0x7011, 10-7680 W) — the
  current/power thresholds are force-enabled (0x700C/0x7010) before any
  protected write, and both enables are force-written at bind time;
- a "clear energy consumption" button (cluster command 0x0C);
- a threshold-protection binary sensor (fault code 0x0010 ==
  0x06020004);
- the network LED switch (0x0001);
- the daily/monthly/total reverse/forward energy sensors through 0xFC11
  (0x7009/0x700A/0x7018/0x7019/0x701F, divisor 1000).

Structural adaptations to the vendored file (protocol untouched)
---------------------------------------------------------------
- Imports moved from the deprecated ``zigpy.quirks``/``zigpy.quirks.v2``
  shims to their canonical ``zhaquirks.builder``/``zhaquirks.clusters``
  locations (the device-class imports came from three different shim
  submodules in the vendored file; all live in ``zhaquirks.builder``).
- The reporting-alignment overrides were written against an older zigpy
  signature (``configure_reporting(..., **kwargs)`` and
  ``configure_reporting_multiple(attributes, **kwargs)`` with tuple
  values). They are re-expressed against the current signature
  (``ReportingConfig`` values, ``ZCLAttributeDef`` keys, no ``**kwargs``);
  the POLICY is unchanged — grouped attributes forced to the same
  5..900 s window with thresholds 5 V / 0.03 A / 2 W, explicit
  disable/reset requests passing through untouched, and everything keyed
  on the same attribute ids.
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
    SensorDeviceClass,
    SensorStateClass,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from zhaquirks.clusters import CustomCluster
import zigpy.types as t
from zigpy.zcl import ClusterType, ReportingConfig, foundation
from zigpy.zcl.clusters.homeautomation import ElectricalMeasurement
from zigpy.zcl.foundation import BaseAttributeDefs, ZCLAttributeDef, ZCLCommandDef

MANUFACTURER = "SONOFF"
MODEL = "BASIC-ZB1GSP"


class SonoffElectricalMeasurementCluster(CustomCluster, ElectricalMeasurement):
    """Align standard electrical reporting with grouped firmware reports."""

    REPORT_MIN_INTERVAL = 5
    REPORT_MAX_INTERVAL = 900
    REPORTABLE_CHANGES = {
        ElectricalMeasurement.AttributeDefs.rms_voltage.id: 500,  # 5 V (divisor 100)
        ElectricalMeasurement.AttributeDefs.rms_current.id: 3,  # 0.03 A (divisor 100)
        ElectricalMeasurement.AttributeDefs.active_power.id: 2,  # 2 W (divisor 1)
    }
    GROUP_ATTRIBUTES = frozenset(REPORTABLE_CHANGES)

    async def configure_reporting(self, attribute, min_interval, max_interval,
                                  reportable_change):
        """Apply the same policy to single-attribute configuration requests.

        Routed through ``configure_reporting_multiple`` so the three grouped
        electrical attributes always travel together with aligned intervals
        — exactly the knowledge-base policy; the override's shape only
        follows the current zigpy signature (no ``**kwargs`` passthrough).
        """
        return await self.configure_reporting_multiple(
            {
                self.find_attribute(attribute): ReportingConfig(
                    min_interval=min_interval,
                    max_interval=max_interval,
                    reportable_change=reportable_change,
                )
            }
        )

    async def configure_reporting_multiple(self, config):
        """Set electrical thresholds and align the three active reporting intervals."""
        from zigpy.zcl import ReportingConfig as _CurrentReportingConfig  # noqa: F401

        configured = {}
        for attr_def, reporting_config in config.items():
            attribute_id = attr_def.id
            min_interval = reporting_config.min_interval
            max_interval = reporting_config.max_interval
            reportable_change = reporting_config.reportable_change

            # Preserve explicit disable/reset requests instead of re-enabling reports.
            if (
                attribute_id in self.GROUP_ATTRIBUTES
                and max_interval != 0xFFFF
                and not (min_interval == 0xFFFF and max_interval == 0)
            ):
                min_interval = self.REPORT_MIN_INTERVAL
                max_interval = self.REPORT_MAX_INTERVAL
                reportable_change = self.REPORTABLE_CHANGES[attribute_id]

            configured[attr_def] = ReportingConfig(
                min_interval=min_interval,
                max_interval=max_interval,
                reportable_change=reportable_change,
            )
        return await super().configure_reporting_multiple(configured)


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

        daily_forward_energy = ZCLAttributeDef(
            id=0x7009,
            type=t.uint32_t,
            manufacturer_code=None,
        )

        monthly_forward_energy = ZCLAttributeDef(
            id=0x700A,
            type=t.uint32_t,
            manufacturer_code=None,
        )

        daily_reverse_energy = ZCLAttributeDef(
            id=0x7018,
            type=t.uint32_t,
            manufacturer_code=None,
        )

        monthly_reverse_energy = ZCLAttributeDef(
            id=0x7019,
            type=t.uint32_t,
            manufacturer_code=None,
        )

        total_reverse_energy = ZCLAttributeDef(
            id=0x701F,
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
    """Return True if a BASIC-ZB1GSP resolved now would get this quirk.

    False if this quirk is not registered or another BASIC-ZB1GSP quirk was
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
    .replaces(SonoffElectricalMeasurementCluster, endpoint_id=1)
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
        max_value=32,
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
        max_value=7680,
        step=1.0,
        unit=UnitOfPower.WATT,
        mode="box",
        multiplier=0.001,
        device_class=NumberDeviceClass.POWER,
        translation_key="ac_power_max_overload",
        fallback_name="AC power max overload",
    )
    .sensor(
        SonoffCustomCluster.AttributeDefs.daily_forward_energy.name,
        SonoffCustomCluster.cluster_id,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        unit=UnitOfEnergy.KILO_WATT_HOUR,
        divisor=1000,
        translation_key="daily_forward_energy",
        fallback_name="Daily forward energy",
    )
    .sensor(
        SonoffCustomCluster.AttributeDefs.monthly_forward_energy.name,
        SonoffCustomCluster.cluster_id,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        unit=UnitOfEnergy.KILO_WATT_HOUR,
        divisor=1000,
        translation_key="monthly_forward_energy",
        fallback_name="Monthly forward energy",
    )
    .sensor(
        SonoffCustomCluster.AttributeDefs.daily_reverse_energy.name,
        SonoffCustomCluster.cluster_id,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        unit=UnitOfEnergy.KILO_WATT_HOUR,
        divisor=1000,
        translation_key="daily_reverse_energy",
        fallback_name="Daily reverse energy",
    )
    .sensor(
        SonoffCustomCluster.AttributeDefs.monthly_reverse_energy.name,
        SonoffCustomCluster.cluster_id,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        unit=UnitOfEnergy.KILO_WATT_HOUR,
        divisor=1000,
        translation_key="monthly_reverse_energy",
        fallback_name="Monthly reverse energy",
    )
    .sensor(
        SonoffCustomCluster.AttributeDefs.total_reverse_energy.name,
        SonoffCustomCluster.cluster_id,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        unit=UnitOfEnergy.KILO_WATT_HOUR,
        divisor=1000,
        translation_key="total_reverse_energy",
        fallback_name="Total reverse energy",
    )
)

#: Registry entry of this quirk, or None if it failed to register.
REGISTRY_ENTRY = _builder.add_to_registry()
#: Upstream has no entry for this model: nothing to replace, None by design.
BUILTIN_ENTRY: Any = None
#: Whether this quirk is registered and wins resolution.
REGISTERED = REGISTRY_ENTRY is not None
