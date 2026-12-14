"""SNZB-02B quirk: registration, entities and the calculated climate values.

The protocol semantics are the knowledge-base version (see the quirk module's
docstring for the provenance); the assertions here lock them: the Magnus
formula values pushed into the local 0xFC12 cluster and the calibration
offset entities on 0xFC11.
"""

from __future__ import annotations

from conftest import resolve_zigpy_device
import pytest
import sonoff_snzb02b
from sonoff_snzb02b import SonoffCalculatedClimateCluster
from zhaquirks.builder.metadata import ZCLSensorMetadata


def test_quirk_registered_and_wins():
    # No upstream entry maps this model: ours is the only one.
    assert sonoff_snzb02b.REGISTRY_ENTRY is not None
    assert sonoff_snzb02b.BUILTIN_ENTRY is None
    assert sonoff_snzb02b.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model="SNZB-02B")

    assert getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb02b.REGISTRY_ENTRY
    # The replaced private cluster and the local calculated cluster exist.
    assert 0xFC11 in resolved.endpoints[1].in_clusters
    assert 0xFC12 in resolved.endpoints[1].in_clusters


def test_entity_platforms_match_the_knowledge_base_package():
    platforms = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_snzb02b.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert platforms["temperature_offset"] == "number"
    assert platforms["humidity_offset"] == "number"
    assert platforms["dew_point"] == "sensor"
    assert platforms["vapor_pressure_deficit"] == "sensor"


def test_dew_point_and_vpd_entity_metadata():
    factory = sonoff_snzb02b.REGISTRY_ENTRY.zha_device_factory
    by_key = {
        m.translation_key: m for m in factory.quirk_definition.entity_metadata
    }

    dew_point = by_key["dew_point"]
    assert isinstance(dew_point, ZCLSensorMetadata)
    assert dew_point.cluster_id == 0xFC12
    assert dew_point.multiplier == 0.01

    vpd = by_key["vapor_pressure_deficit"]
    assert isinstance(vpd, ZCLSensorMetadata)
    assert vpd.cluster_id == 0xFC12
    assert vpd.multiplier == 0.01


# --------------------------------------------------------------------------- #
# Magnus formula values (knowledge-base semantics)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("temperature_c", "humidity_pct", "expected_dew_point_c"),
    [
        (20.0, 50.0, 9.27),  # classic reference point
        (25.0, 60.0, 16.7),
        (0.0, 100.0, 0.0),  # saturated air: dew point equals temperature
    ],
)
def test_dew_point_formula_values(temperature_c, humidity_pct, expected_dew_point_c):
    dew_point = SonoffCalculatedClimateCluster.calculate_dew_point(
        temperature_c, humidity_pct
    )

    assert dew_point == pytest.approx(expected_dew_point_c, abs=0.15)


def test_dew_point_rejects_degenerate_humidity():
    calculate = SonoffCalculatedClimateCluster.calculate_dew_point
    for humidity in (0, -5, 101):
        assert calculate(20.0, humidity) is None


def test_saturation_vapor_pressure_zero_celsius():
    # The Magnus formula pins e_sat(0 °C) at 6.112 hPa.
    svp = SonoffCalculatedClimateCluster.calculate_saturation_vapor_pressure(0.0)

    assert svp == pytest.approx(6.112, abs=1e-6)


def test_vpd_formula_value():
    # Saturated air has VPD 0; half humidity at 20 °C ~ 11.7 hPa.
    assert SonoffCalculatedClimateCluster.calculate_vpd(20.0, 100.0) == pytest.approx(
        0.0, abs=1e-6
    )
    vpd = SonoffCalculatedClimateCluster.calculate_vpd(20.0, 50.0)
    assert vpd == pytest.approx(11.75, abs=0.3)


def test_vpd_rejects_degenerate_humidity():
    # The 02B knowledge-base version gates humidity <= 0 in calculate_vpd
    # too — unlike the 02UL's, which allows zero (kept verbatim per file).
    assert SonoffCalculatedClimateCluster.calculate_vpd(20.0, 0.0) is None
    assert SonoffCalculatedClimateCluster.calculate_vpd(20.0, 101.0) is None


def test_update_calculated_values_pushes_scaled_attributes(app):
    resolved = resolve_zigpy_device(app, model="SNZB-02B")
    endpoint = resolved.endpoints[1]

    # 25.00 °C and 47.00 % from the standard clusters.
    endpoint.temperature._update_attribute(0x0000, 2500)
    endpoint.humidity._update_attribute(0x0000, 4700)

    climate = endpoint.sonoff_calculated_climate
    dew_point = climate.get("dew_point")
    svp = climate.get("saturation_vapor_pressure")
    vpd = climate.get("vpd")

    # Values are stored * 100; recompute from the same formula.
    expected_dew_point = SonoffCalculatedClimateCluster.calculate_dew_point(
        25.0, 47.0
    )
    assert dew_point == round(expected_dew_point * 100)
    assert svp == round(
        SonoffCalculatedClimateCluster.calculate_saturation_vapor_pressure(25.0) * 100
    )
    assert vpd == round(SonoffCalculatedClimateCluster.calculate_vpd(25.0, 47.0) * 100)


def test_standard_clusters_drive_the_update(app):
    resolved = resolve_zigpy_device(app, model="SNZB-02B")
    endpoint = resolved.endpoints[1]
    climate = endpoint.sonoff_calculated_climate

    # No measurements yet: nothing published.
    assert climate.get("dew_point") is None

    # A temperature report alone is not enough (dew point needs humidity).
    endpoint.temperature._update_attribute(0x0000, 2500)
    assert climate.get("dew_point") is None

    # The humidity report completes the pair; the dew point appears.
    endpoint.humidity._update_attribute(0x0000, 5000)
    assert climate.get("dew_point") == round(
        SonoffCalculatedClimateCluster.calculate_dew_point(25.0, 50.0) * 100
    )


def test_invalid_sentinels_are_ignored(app):
    resolved = resolve_zigpy_device(app, model="SNZB-02B")
    endpoint = resolved.endpoints[1]

    # 0x8000/0xFFFF are the "unknown" sentinels on the standard clusters.
    endpoint.temperature._update_attribute(0x0000, 0x8000)
    endpoint.humidity._update_attribute(0x0000, 0xFFFF)

    assert endpoint.sonoff_calculated_climate.get("dew_point") is None
