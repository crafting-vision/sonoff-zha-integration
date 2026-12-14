"""SONOFF SNZB-02B (AirGuard TH Lite) ZHA quirk — official SONOFF package version.

Vendored from the official SONOFF knowledge base package
(https://help.sonoff.tech/docs/SNZB02B → "SNZB-02B_ZHA_Script.zip",
ZIP sha256 99bca64531f21b6e62a3044c1bf04cfe65e50232b718883661cce7b4e3fd630b,
file "SNZB-02B_ZHA Script/snzb02b.py", sha256
22bf6a5ef5babf383184ab3abd7d4b4d42ade961349b327ef204a9eeeb5db594). The ZIP was
extracted to an isolated directory, reviewed file by file (pure protocol
logic; no network/file/executable code) and adapted here; the protocol
semantics below are the knowledge-base version verbatim. Review date:
2026-12-14. Upstream zhaquirks has no module matching this model (verified
against zha-device-handlers @0365b80, 2026-12-08; open PRs #5783/#5968/#5340
exist but are unmerged).

What this quirk adds
--------------------
The SNZB-02B is a battery temperature/humidity sensor with an LCD. Basic
ZHA support (temperature, humidity, battery) comes from the standard
clusters out of the box; this quirk adds:

- temperature/humidity calibration offsets (cluster 0xFC11, attributes
  0x2003/0x2004);
- a local calculated-climate cluster (0xFC12) exposing dew point and VPD,
  recomputed from the measured temperature/humidity caches whenever either
  standard cluster updates.

Structural adaptations to the vendored file (protocol untouched)
---------------------------------------------------------------
- The KB file's module docstring titled itself "SNZB-02D、SNZB02DR2" (a
  copy-paste from the snzb02d.py template); corrected to name the actual
  model, with provenance added.
- The trailing ``(...).add_to_registry()`` expression is captured as
  ``REGISTRY_ENTRY`` so the integration's cold-boot check can compare
  registry entries by identity; ``BUILTIN_ENTRY`` stays None (upstream has
  no entry for this model), ``quirk_is_effective()`` lets the integration
  verify a fresh resolution lands on this quirk.
- MANUFACTURER/MODEL constants exported for the integration's tests.

The module is deliberately self-contained (no imports from outside
``quirks.*``) so it keeps working even if ZHA loads it through
``zha.custom_quirks_path`` instead of through this integration.
"""

import math
from types import SimpleNamespace
from typing import Any

from zhaquirks import ZHA_DEVICE_REGISTRY, LocalDataCluster
from zhaquirks.builder import (
    PERCENTAGE,
    NumberDeviceClass,
    QuirkBuilder,
    SensorDeviceClass,
    SensorStateClass,
    UnitOfPressure,
    UnitOfTemperature,
)
from zhaquirks.clusters import CustomCluster
import zigpy.types as t
from zigpy.zcl.clusters.measurement import RelativeHumidity, TemperatureMeasurement
from zigpy.zcl.foundation import BaseAttributeDefs, ZCLAttributeDef

MANUFACTURER = "SONOFF"
MODEL = "SNZB-02B"

MEASURED_VALUE_ATTR = 0x0000


class CustomSonoffCluster(CustomCluster):
    """Sonoff custom cluster."""

    cluster_id = 0xFC11

    class AttributeDefs(BaseAttributeDefs):
        """Attribute definitions."""

        temperature_offset = ZCLAttributeDef(
            id=0x2003,
            type=t.int16s,
            manufacturer_code=None,
        )

        humidity_offset = ZCLAttributeDef(
            id=0x2004,
            type=t.int16s,
            manufacturer_code=None,
        )


class SonoffTemperatureCluster(CustomCluster, TemperatureMeasurement):
    """Temperature cluster that refreshes calculated climate values."""

    def _update_attribute(self, attrid, value):
        """Update temperature and refresh derived values."""
        super()._update_attribute(attrid, value)
        if (
            attrid == self.AttributeDefs.measured_value.id
            and hasattr(self.endpoint, SonoffCalculatedClimateCluster.ep_attribute)
        ):
            self.endpoint.sonoff_calculated_climate.update_calculated_values()


class SonoffRelativeHumidityCluster(CustomCluster, RelativeHumidity):
    """Relative humidity cluster that refreshes calculated climate values."""

    def _update_attribute(self, attrid, value):
        """Update relative humidity and refresh derived values."""
        super()._update_attribute(attrid, value)
        if (
            attrid == self.AttributeDefs.measured_value.id
            and hasattr(self.endpoint, SonoffCalculatedClimateCluster.ep_attribute)
        ):
            self.endpoint.sonoff_calculated_climate.update_calculated_values()


class SonoffCalculatedClimateCluster(LocalDataCluster):
    """Local cluster exposing values calculated from measured temperature and humidity."""

    cluster_id = 0xFC12
    ep_attribute = "sonoff_calculated_climate"

    class AttributeDefs(BaseAttributeDefs):
        """Calculated attribute definitions."""

        dew_point = ZCLAttributeDef(id=0x0000, type=t.int16s)
        saturation_vapor_pressure = ZCLAttributeDef(id=0x0001, type=t.uint16_t)
        vpd = ZCLAttributeDef(id=0x0002, type=t.uint16_t)

    @classmethod
    def calculate_dew_point(cls, temperature, humidity):
        """Calculate dew point using the Magnus formula."""
        if temperature is None or humidity is None:
            return None
        if humidity <= 0 or humidity > 100:
            return None

        a = 17.62
        b = 243.12

        try:
            ln_rh = math.log(humidity / 100.0)
            alpha = ln_rh + (a * temperature) / (b + temperature)
            return (b * alpha) / (a - alpha)
        except (ValueError, ZeroDivisionError):
            return None

    @classmethod
    def calculate_saturation_vapor_pressure(cls, temperature):
        """Calculate saturation vapor pressure using the Magnus formula."""
        if temperature is None:
            return None

        try:
            return 6.112 * math.exp((17.62 * temperature) / (temperature + 243.12))
        except (ValueError, ZeroDivisionError):
            return None

    @classmethod
    def calculate_vpd(cls, temperature, humidity):
        """Calculate Vapor Pressure Deficit (VPD)."""
        if temperature is None or humidity is None:
            return None
        if humidity <= 0 or humidity > 100:
            return None

        e_sat = cls.calculate_saturation_vapor_pressure(temperature)
        if e_sat is None:
            return None

        e_actual = (humidity / 100.0) * e_sat
        return e_sat - e_actual

    def update_calculated_values(self):
        """Update calculated attributes from the latest measured temperature and humidity."""
        temperature = self._temperature_celsius()
        humidity = self._relative_humidity_percent()

        saturation_vapor_pressure = self.calculate_saturation_vapor_pressure(
            temperature
        )
        if saturation_vapor_pressure is not None:
            self._update_attribute(
                self.AttributeDefs.saturation_vapor_pressure.id,
                round(saturation_vapor_pressure * 100),
            )

        dew_point = self.calculate_dew_point(temperature, humidity)
        if dew_point is not None:
            self._update_attribute(
                self.AttributeDefs.dew_point.id,
                round(dew_point * 100),
            )

        vpd = self.calculate_vpd(temperature, humidity)
        if vpd is not None:
            self._update_attribute(
                self.AttributeDefs.vpd.id,
                round(vpd * 100),
            )

    def _temperature_celsius(self):
        """Return the cached measured temperature in Celsius."""
        if not hasattr(self.endpoint, "temperature"):
            return None
        value = self.endpoint.temperature._attr_cache.get(MEASURED_VALUE_ATTR)
        if value is None or value == 0x8000:
            return None
        return value / 100

    def _relative_humidity_percent(self):
        """Return the cached measured relative humidity as a percentage."""
        if not hasattr(self.endpoint, "humidity"):
            return None
        value = self.endpoint.humidity._attr_cache.get(MEASURED_VALUE_ATTR)
        if value is None or value == 0xFFFF:
            return None
        return value / 100


def quirk_is_effective() -> bool:
    """Return True if a SNZB-02B resolved now would get this quirk.

    False if this quirk is not registered or another SNZB-02B quirk was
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
    .replaces(CustomSonoffCluster)
    .replaces(SonoffTemperatureCluster)
    .replaces(SonoffRelativeHumidityCluster)
    .adds(SonoffCalculatedClimateCluster)
    .number(
        CustomSonoffCluster.AttributeDefs.temperature_offset.name,
        CustomSonoffCluster.cluster_id,
        min_value=-50,
        max_value=50,
        step=0.1,
        device_class=NumberDeviceClass.TEMPERATURE_DELTA,
        unit=UnitOfTemperature.CELSIUS,
        multiplier=0.01,
        translation_key="temperature_offset",
        fallback_name="Temperature offset",
    )
    .number(
        CustomSonoffCluster.AttributeDefs.humidity_offset.name,
        CustomSonoffCluster.cluster_id,
        min_value=-50,
        max_value=50,
        step=0.1,
        device_class=NumberDeviceClass.HUMIDITY,
        unit=PERCENTAGE,
        multiplier=0.01,
        translation_key="humidity_offset",
        fallback_name="Humidity offset",
    )
    .sensor(
        attribute_name=SonoffCalculatedClimateCluster.AttributeDefs.dew_point.name,
        cluster_id=SonoffCalculatedClimateCluster.cluster_id,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfTemperature.CELSIUS,
        multiplier=0.01,
        translation_key="dew_point",
        fallback_name="Dew Point",
    )
    .sensor(
        attribute_name=SonoffCalculatedClimateCluster.AttributeDefs.vpd.name,
        cluster_id=SonoffCalculatedClimateCluster.cluster_id,
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfPressure.HPA,
        multiplier=0.01,
        translation_key="vapor_pressure_deficit",
        fallback_name="VPD",
    )
)

#: Registry entry of this quirk, or None if it failed to register.
REGISTRY_ENTRY = _builder.add_to_registry()
#: Upstream has no entry for this model: nothing to replace, None by design.
BUILTIN_ENTRY: Any = None
#: Whether this quirk is registered and wins resolution.
REGISTERED = REGISTRY_ENTRY is not None
