"""SONOFF SNZB-02M (AirGuard TH Pressure) ZHA quirk — official SONOFF package version.

Vendored from the official SONOFF knowledge base package
(https://help.sonoff.tech/docs/SNZB02M →
"SNZB-02M_AirGuard_TH_Pressure_ZHA_Script.zip", ZIP sha256
1c5657ae71b76e9ae05d0774af1fe483712fcb32f0997c7808bc9482302fdbe1,
file "SNZB-02M_AirGuard TH Pressure_ZHA Script/snzb02m(Td&es).py", sha256
b578877ed049e5b73e3c756a751ceed526c82d71e87dfddd312655ab4356dc5c). The ZIP
was extracted to an isolated directory, reviewed file by file (pure protocol
logic; no network/file/executable code) and adapted here; the protocol
semantics below are the knowledge-base version verbatim. Review date:
2026-12-14. Upstream zhaquirks has no module matching this model (verified
against zha-device-handlers @0365b80, 2026-12-08; open PRs #5955/#4263 exist
but are unmerged).

What this quirk adds
--------------------
Temperature/humidity/pressure compensation/calibration offsets on the private
cluster 0xFC11 (attributes 0x2003/0x2004/0x2007 — note this model names them
"compensation", unlike the SNZB-02B's "offset" for the same ids) plus a local
calculated-climate cluster (0xFC12) exposing dew point and saturation vapor
pressure recomputed on every temperature/humidity update.

Structural adaptations to the vendored file (protocol untouched)
---------------------------------------------------------------
- Imports moved from the deprecated ``zigpy.quirks``/``zigpy.quirks.v2``
  shims to their canonical ``zhaquirks.builder``/``zhaquirks.clusters``
  locations (the KB file targeted an older HA; the shims are deprecated and
  the package's test suite treats deprecation warnings as errors).
- The ``.number(...)`` calls used positional ``min_value``/``max_value``/
  ``step``; rewritten keyword-only (values unchanged: ±50, step 0.1 for
  temperature/humidity, step 1 for pressure).
- Registration captured as ``REGISTRY_ENTRY``; ``BUILTIN_ENTRY`` stays None
  (upstream has no entry for this model); ``quirk_is_effective()`` and
  MANUFACTURER/MODEL constants exported.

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
MODEL = "SNZB-02M"

MEASURED_VALUE_ATTR = 0x0000


class CustomSonoffCluster(CustomCluster):
    """Custom Sonoff cluster."""

    cluster_id = 0xFC11

    class AttributeDefs(BaseAttributeDefs):
        """Attribute definitions."""

        temperature_compensation = ZCLAttributeDef(
            id=0x2003,
            type=t.int16s,
            manufacturer_code=None,
        )

        relative_humidity_compensation = ZCLAttributeDef(
            id=0x2004,
            type=t.int16s,
            manufacturer_code=None,
        )

        pressure_compensation = ZCLAttributeDef(
            id=0x2007,
            type=t.int16s,
            manufacturer_code=None,
        )

    @property
    def _is_manuf_specific(self):
        return False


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
    """Local cluster exposing values calculated from temperature and humidity."""

    cluster_id = 0xFC12
    ep_attribute = "sonoff_calculated_climate"

    class AttributeDefs(BaseAttributeDefs):
        """Calculated attribute definitions."""

        dew_point = ZCLAttributeDef(id=0x0000, type=t.int16s)
        saturation_vapor_pressure = ZCLAttributeDef(id=0x0001, type=t.uint16_t)

    @classmethod
    def calculate_dew_point(cls, temperature, humidity):
        """Calculate dew point using Magnus formula.

        Args:
            temperature: Temperature in Celsius
            humidity: Relative humidity in percentage (0-100)

        Returns:
            Dew point in Celsius, or None if invalid input

        """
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
        """Calculate saturation vapor pressure using Magnus formula.

        Args:
            temperature: Temperature in Celsius

        Returns:
            Saturation vapor pressure in hPa, or None if invalid input

        """
        if temperature is None:
            return None

        try:
            return 6.112 * math.exp((17.62 * temperature) / (temperature + 243.12))
        except (ValueError, ZeroDivisionError):
            return None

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
    """Return True if a SNZB-02M resolved now would get this quirk.

    False if this quirk is not registered or another SNZB-02M quirk was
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
        CustomSonoffCluster.AttributeDefs.temperature_compensation.name,
        CustomSonoffCluster.cluster_id,
        min_value=-50.0,
        max_value=50.0,
        step=0.1,
        unit=UnitOfTemperature.CELSIUS,
        multiplier=0.01,
        translation_key="temperature_compensation",
        device_class=NumberDeviceClass.TEMPERATURE,
        fallback_name="Temperature compensation",
    )
    .number(
        CustomSonoffCluster.AttributeDefs.relative_humidity_compensation.name,
        CustomSonoffCluster.cluster_id,
        min_value=-50.0,
        max_value=50.0,
        step=0.1,
        unit=PERCENTAGE,
        multiplier=0.01,
        translation_key="relative_humidity_compensation",
        device_class=NumberDeviceClass.HUMIDITY,
        fallback_name="Relative humidity compensation",
    )
    .number(
        CustomSonoffCluster.AttributeDefs.pressure_compensation.name,
        CustomSonoffCluster.cluster_id,
        min_value=-50.0,
        max_value=50.0,
        step=1,
        unit=UnitOfPressure.HPA,
        multiplier=0.01,
        translation_key="pressure_compensation",
        device_class=NumberDeviceClass.ATMOSPHERIC_PRESSURE,
        fallback_name="Pressure compensation",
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
        attribute_name=(
            SonoffCalculatedClimateCluster.AttributeDefs.saturation_vapor_pressure.name
        ),
        cluster_id=SonoffCalculatedClimateCluster.cluster_id,
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfPressure.HPA,
        multiplier=0.01,
        translation_key="saturation_vapor_pressure",
        fallback_name="VPD",
    )
)

#: Registry entry of this quirk, or None if it failed to register.
REGISTRY_ENTRY = _builder.add_to_registry()
#: Upstream has no entry for this model: nothing to replace, None by design.
BUILTIN_ENTRY: Any = None
#: Whether this quirk is registered and wins resolution.
REGISTERED = REGISTRY_ENTRY is not None
