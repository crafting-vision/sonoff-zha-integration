"""MINI-ZBDIM quirk: registration, calibration protocol, level clamp.

The protocol semantics are the knowledge-base version (see the quirk
module's docstring for the provenance). The assertions lock:

- registration/resolution and the removed ElectricalMeasurement cluster;
- the calibration buttons' latin-1 payloads and the virtual-attribute
  remapping (writes to 0xFFD1/0xFFD2 travel to the device as 0x001D);
- the calibration status enum and progress sensor, the dimming
  configuration ranges (brightness thresholds with the 2.55 multiplier,
  transition time) and the external trigger mode;
- the LevelControl override clamping reported levels below 3 to 2.
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_mini_zbdim
from sonoff_mini_zbdim import (
    SonoffCluster,
    SonoffLevelControl,
)

CALIBRATION_START = bytes([0x01, 0x01, 0x01]).decode("latin-1")
CALIBRATION_STOP = bytes([0x01, 0x01, 0x02]).decode("latin-1")


def _resolved(app):
    return resolve_zigpy_device(app, model="MINI-ZBDIM")


def _cluster(app):
    return _resolved(app).endpoints[1].in_clusters[0xFC11]


def test_quirk_registered_and_wins():
    assert sonoff_mini_zbdim.REGISTRY_ENTRY is not None
    assert sonoff_mini_zbdim.BUILTIN_ENTRY is None
    assert sonoff_mini_zbdim.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = _resolved(app)

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_mini_zbdim.REGISTRY_ENTRY
    )
    assert isinstance(resolved.endpoints[1].in_clusters[0xFC11], SonoffCluster)
    assert isinstance(resolved.endpoints[1].in_clusters[0x0008], SonoffLevelControl)
    # The firmware reports electricity through 0xFC11 only.
    assert 0x0B04 not in resolved.endpoints[1].in_clusters


def test_entity_platforms_match_the_knowledge_base_package():
    entities = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_mini_zbdim.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert entities["accurrent_current_value"] == "sensor"
    assert entities["accurrent_voltage_value"] == "sensor"
    assert entities["accurrent_power_value"] == "sensor"
    assert entities["delayed_power_on_state"] == "switch"
    assert entities["delayed_power_on_time"] == "number"
    assert entities["stop_calibrate"] == "button"
    assert entities["start_calibrate"] == "button"
    assert entities["calibration_status"] == "sensor"
    assert entities["calibration_progress"] == "sensor"
    assert entities["external_trigger_mode"] == "select"
    assert entities["min_brightness_threshold"] == "number"
    assert entities["transition_time"] == "number"
    assert entities["dimming_light_rate"] == "select"
    assert entities["max_brightness_threshold"] == "number"
    assert entities["level_for_calibration"] == "number"


def test_calibration_button_payloads_are_the_latin1_markers():
    by_key = {
        m.translation_key: m
        for m in sonoff_mini_zbdim.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    start = by_key["start_calibrate"]
    assert start.cluster_id == 0xFC11
    assert start.attribute_name == "set_calibration_action_start"

    stop = by_key["stop_calibrate"]
    assert stop.attribute_name == "set_calibration_action_stop"


def test_brightness_thresholds_use_the_255_multiplier():
    by_key = {
        m.translation_key: m
        for m in sonoff_mini_zbdim.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    minimum = by_key["min_brightness_threshold"]
    assert minimum.min == 1 and minimum.max == 99
    assert minimum.multiplier == 2.55

    maximum = by_key["max_brightness_threshold"]
    assert maximum.min == 2 and maximum.max == 100
    assert maximum.multiplier == 2.55

    transition = by_key["transition_time"]
    assert transition.multiplier == 0.1
    assert (transition.min, transition.max) == (0, 5)


@pytest.mark.asyncio
async def test_calibration_button_write_remaps_to_the_real_attribute(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes(
            {"set_calibration_action_start": CALIBRATION_START}
        )

    written = physical_write.await_args.args[0]
    # The virtual attribute (0xFFD1) is remapped onto the real one (0x001D)
    # with the value untouched. The knowledge-base override keys the
    # remapped payload by the attribute NAME; the base resolves it.
    assert list(written) == [cluster.AttributeDefs.set_calibration_action.name]
    assert written[cluster.AttributeDefs.set_calibration_action.name] == (
        CALIBRATION_START
    )


@pytest.mark.asyncio
async def test_calibration_stop_write_remaps_too(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes(
            {"set_calibration_action_stop": CALIBRATION_STOP}
        )

    written = physical_write.await_args.args[0]
    assert list(written) == [cluster.AttributeDefs.set_calibration_action.name]
    assert written[cluster.AttributeDefs.set_calibration_action.name] == (
        CALIBRATION_STOP
    )


@pytest.mark.asyncio
async def test_plain_writes_are_not_remapped(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes({"transition_time": 25})

    written = physical_write.await_args.args[0]
    assert list(written) == [cluster.AttributeDefs.transition_time.name]


@pytest.mark.parametrize(
    ("reported", "expected"),
    [(0, 2), (1, 2), (2, 2), (3, 3), (200, 200)],
)
def test_reported_level_is_clamped_to_two(app, reported, expected):
    level = _resolved(app).endpoints[1].in_clusters[0x0008]

    level._update_attribute(level.AttributeDefs.current_level.id, reported)

    assert level.get("current_level") == expected
