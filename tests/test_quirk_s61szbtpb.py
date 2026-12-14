"""S61SZBTPB quirk: registration, protection writes, the 0x0C command.

The protocol semantics are the knowledge-base version (see the quirk
module's docstring for the provenance). The assertions lock:

- registration/resolution with the private cluster in place;
- the protection writes: a protected threshold write force-enables its
  hidden enable attribute first, and bind() force-writes the
  enable_config;
- the clear-energy button (command 0x0C with the deviceType/deviceLength/
  EventType kwargs);
- the threshold-protection binary sensor (fault code 0x0602004);
- the threshold ranges (current 0.1-15 A, voltage 85-277 V,
  power 10-3600 W, multiplier 0.001).
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_s61szbtpb
from sonoff_s61szbtpb import SonoffCustomCluster


def _resolved(app):
    return resolve_zigpy_device(app, model="S61SZBTPB")


def _cluster(app):
    return _resolved(app).endpoints[1].in_clusters[0xFC11]


def test_quirk_registered_and_wins():
    assert sonoff_s61szbtpb.REGISTRY_ENTRY is not None
    assert sonoff_s61szbtpb.BUILTIN_ENTRY is None
    assert sonoff_s61szbtpb.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = _resolved(app)

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_s61szbtpb.REGISTRY_ENTRY
    )
    assert isinstance(_cluster(app), SonoffCustomCluster)


def test_entity_platforms_match_the_knowledge_base_package():
    entities = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_s61szbtpb.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert entities["clear_energy_consumption"] == "button"
    assert entities["threshold_protection"] == "binary_sensor"
    assert entities["network_led"] == "switch"
    assert entities["ac_current_max_overload"] == "number"
    assert entities["ac_voltage_max_overload_enable"] == "switch"
    assert entities["ac_voltage_max_overload"] == "number"
    assert entities["ac_power_max_overload"] == "number"


def test_threshold_ranges():
    by_key = {
        m.translation_key: m
        for m in sonoff_s61szbtpb.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    current = by_key["ac_current_max_overload"]
    assert (current.min, current.max, current.multiplier) == (0.1, 15, 0.001)

    voltage = by_key["ac_voltage_max_overload"]
    assert (voltage.min, voltage.max, voltage.multiplier) == (85, 277, 0.001)

    power = by_key["ac_power_max_overload"]
    assert (power.min, power.max, power.multiplier) == (10, 3600, 0.001)


def test_clear_energy_button_sends_command_0x0c():
    command = SonoffCustomCluster.ServerCommandDefs.clear_energy_consumption
    assert command.id == 0x0C
    assert [field.name for field in command.schema.fields] == [
        "deviceType", "deviceLength", "EventType",
    ]

    by_key = {
        m.translation_key: m
        for m in sonoff_s61szbtpb.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }
    button = by_key["clear_energy_consumption"]
    assert button.command_name == "clear_energy_consumption"
    assert dict(button.kwargs) == {
        "deviceType": 0x02,
        "deviceLength": 0x01,
        "EventType": 0x00,
    }


@pytest.mark.asyncio
async def test_current_threshold_write_force_enables_first(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes({"ac_current_max_overload": 16000})

    # Two physical writes: the current enable bit, then the threshold
    # payload untouched (still keyed as the caller wrote it).
    assert physical_write.await_count == 2
    enable_write, threshold_write = [
        call.args[0] for call in physical_write.await_args_list
    ]
    assert enable_write == {
        cluster.AttributeDefs.ac_current_max_overload_enable.id: 0x01
    }
    assert threshold_write == {"ac_current_max_overload": 16000}


@pytest.mark.asyncio
async def test_power_threshold_write_force_enables_first(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes({"ac_power_max_overload": 2500000})

    enable_write = physical_write.await_args_list[0].args[0]
    assert enable_write == {
        cluster.AttributeDefs.ac_power_max_overload_enable.id: 0x01
    }


@pytest.mark.asyncio
async def test_voltage_threshold_write_only_enables_through_its_switch(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        # The voltage threshold is NOT force-enabled: its enable switch
        # is a user-exposed entity (unlike the current/power ones).
        await cluster.write_attributes({"ac_voltage_max_overload": 230000})

    physical_write.assert_awaited_once()
    assert physical_write.await_args.args[0] == {"ac_voltage_max_overload": 230000}


@pytest.mark.asyncio
async def test_bind_force_writes_the_hidden_enables(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.bind", new=mock.AsyncMock()
    ), mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.bind()

    physical_write.assert_awaited_once_with(cluster.enable_config)


def test_threshold_protection_binary_sensor():
    by_key = {
        m.translation_key: m
        for m in sonoff_s61szbtpb.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    sensor = by_key["threshold_protection"]
    assert sensor.cluster_id == 0xFC11
    assert sensor.attribute_name == "fault_code"

    # The converter maps the firmware's protection fault code only.
    converter = sensor.attribute_converter
    assert converter(0x6020004) is True
    assert converter(0) is False
    assert converter(0x07020004) is False


def test_state_reader_sees_the_model():
    import importlib.util
    import pathlib
    import sys

    spec = importlib.util.spec_from_file_location(
        "_sonoff_zha_logic_s61",
        pathlib.Path(__file__).parents[1]
        / "custom_components/sonoff_zha/quirk_check_logic.py",
    )
    logic = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = logic
    spec.loader.exec_module(logic)

    states = logic.module_quirk_states(sonoff_s61szbtpb)
    assert len(states) == 1
    assert states[0].model_info == ("SONOFF", "S61SZBTPB")
    assert states[0].effective is True
    assert states[0].builtin_entry is None
