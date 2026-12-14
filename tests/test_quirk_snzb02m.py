"""SNZB-02M quirk: registration, entities and the calculated climate values.

The protocol semantics are the knowledge-base version (see the quirk module's
docstring for the provenance); the assertions here lock the compensation
entity set (including the pressure one at 0x2007), the calculated dew point
and saturation vapor pressure, and the knowledge-base presentation quirk of
the saturation-vapor-pressure sensor's fallback name.
"""

from __future__ import annotations

from conftest import resolve_zigpy_device
import pytest
import sonoff_snzb02m
from sonoff_snzb02m import SonoffCalculatedClimateCluster
from zhaquirks.builder.metadata import NumberMetadata


def test_quirk_registered_and_wins():
    assert sonoff_snzb02m.REGISTRY_ENTRY is not None
    assert sonoff_snzb02m.BUILTIN_ENTRY is None
    assert sonoff_snzb02m.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model="SNZB-02M")

    assert getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb02m.REGISTRY_ENTRY
    assert 0xFC11 in resolved.endpoints[1].in_clusters
    assert 0xFC12 in resolved.endpoints[1].in_clusters


def test_entity_platforms_match_the_knowledge_base_package():
    platforms = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_snzb02m.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert platforms["temperature_compensation"] == "number"
    assert platforms["relative_humidity_compensation"] == "number"
    assert platforms["pressure_compensation"] == "number"
    assert platforms["dew_point"] == "sensor"
    assert platforms["saturation_vapor_pressure"] == "sensor"


def test_compensation_attribute_map_and_ranges():
    by_key = {
        m.translation_key: m
        for m in sonoff_snzb02m.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    temperature = by_key["temperature_compensation"]
    assert isinstance(temperature, NumberMetadata)
    assert temperature.cluster_id == 0xFC11
    assert temperature.min == -50.0 and temperature.max == 50.0
    assert temperature.step == 0.1 and temperature.multiplier == 0.01

    humidity = by_key["relative_humidity_compensation"]
    assert isinstance(humidity, NumberMetadata)
    assert humidity.min == -50.0 and humidity.max == 50.0

    # Pressure compensation lives at 0x2007 (not the 02B's offset ids).
    pressure = by_key["pressure_compensation"]
    assert isinstance(pressure, NumberMetadata)
    assert pressure.cluster_id == 0xFC11
    assert pressure.step == 1


def test_knowledge_base_fallback_name_of_the_svp_sensor_is_kept_verbatim():
    # The knowledge-base script names the saturation-vapor-pressure sensor's
    # fallback "VPD" (a copy-paste from the 02B/02UL template that exposes a
    # VPD instead). Kept verbatim: renaming would change the entity name
    # users of the knowledge-base package see. Flagged in the report.
    by_key = {
        m.translation_key: m
        for m in (
            sonoff_snzb02m.REGISTRY_ENTRY.zha_device_factory
            .quirk_definition.entity_metadata
        )
    }

    assert by_key["saturation_vapor_pressure"].fallback_name == "VPD"
    assert by_key["dew_point"].fallback_name == "Dew Point"


def test_dew_point_formula_value():
    dew_point = SonoffCalculatedClimateCluster.calculate_dew_point(20.0, 50.0)

    assert dew_point == pytest.approx(9.27, abs=0.15)


def test_saturation_vapor_pressure_zero_celsius():
    svp = SonoffCalculatedClimateCluster.calculate_saturation_vapor_pressure(0.0)

    assert svp == pytest.approx(6.112, abs=1e-6)


def test_update_calculated_values_publishes_scaled_attributes(app):
    resolved = resolve_zigpy_device(app, model="SNZB-02M")
    endpoint = resolved.endpoints[1]

    endpoint.temperature._update_attribute(0x0000, 2200)
    endpoint.humidity._update_attribute(0x0000, 6100)

    climate = endpoint.sonoff_calculated_climate
    assert climate.get("dew_point") == round(
        SonoffCalculatedClimateCluster.calculate_dew_point(22.0, 61.0) * 100
    )
    assert climate.get("saturation_vapor_pressure") == round(
        SonoffCalculatedClimateCluster.calculate_saturation_vapor_pressure(22.0) * 100
    )
    # The 02M knowledge-base cluster has NO vpd attribute.
    assert not hasattr(climate.AttributeDefs, "vpd")


def test_02b_and_02m_clusters_do_not_collide(app):
    # Two models, two dedicated entries: each resolves to its own quirk.
    from conftest import build_zigpy_device
    import sonoff_snzb02b
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR
    from zhaquirks import ZHA_DEVICE_REGISTRY

    resolved_02b = ZHA_DEVICE_REGISTRY.resolve(
        build_zigpy_device(app, model="SNZB-02B")
    )
    resolved_02m = ZHA_DEVICE_REGISTRY.resolve(
        build_zigpy_device(app, model="SNZB-02M")
    )

    assert getattr(
        resolved_02b, QUIRK_REGISTRY_ENTRY_ATTR
    ) is sonoff_snzb02b.REGISTRY_ENTRY
    assert getattr(
        resolved_02m, QUIRK_REGISTRY_ENTRY_ATTR
    ) is sonoff_snzb02m.REGISTRY_ENTRY
