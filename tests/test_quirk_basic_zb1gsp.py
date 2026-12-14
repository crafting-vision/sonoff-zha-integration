"""BASIC-ZB1GSP quirk: registration, aligned reporting, protection writes.

The protocol semantics are the knowledge-base version (see the quirk
module's docstring for the provenance). The assertions lock:

- registration/resolution with the ElectricalMeasurement override in place;
- the reporting alignment: the three grouped electrical attributes are
  forced to the 5..900 s window with thresholds 5 V / 0.03 A / 2 W while
  explicit disable/reset requests and non-grouped attributes pass through
  untouched;
- the protection writes: writing a protected threshold force-enables its
  non-exposed enable attribute first, and bind() force-writes both
  enables;
- the clear-energy button (command 0x0C with the deviceType/deviceLength/
  EventType kwargs) and the threshold-protection binary sensor (fault
  code 0x06020004).
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_basic_zb1gsp
from sonoff_basic_zb1gsp import (
    SonoffCustomCluster,
    SonoffElectricalMeasurementCluster,
)
from zigpy.zcl import ReportingConfig
from zigpy.zcl.clusters.homeautomation import ElectricalMeasurement

_VOLTAGE = ElectricalMeasurement.AttributeDefs.rms_voltage
_CURRENT = ElectricalMeasurement.AttributeDefs.rms_current
_POWER = ElectricalMeasurement.AttributeDefs.active_power
_FREQUENCY = ElectricalMeasurement.AttributeDefs.ac_frequency


def _resolved(app):
    return resolve_zigpy_device(app, model="BASIC-ZB1GSP")


def _custom_cluster(app):
    return _resolved(app).endpoints[1].in_clusters[0xFC11]


def _electrical_cluster(app):
    return _resolved(app).endpoints[1].in_clusters[0x0B04]


def test_quirk_registered_and_wins():
    assert sonoff_basic_zb1gsp.REGISTRY_ENTRY is not None
    assert sonoff_basic_zb1gsp.BUILTIN_ENTRY is None
    assert sonoff_basic_zb1gsp.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = _resolved(app)

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_basic_zb1gsp.REGISTRY_ENTRY
    )
    assert isinstance(
        resolved.endpoints[1].in_clusters[0xFC11], SonoffCustomCluster
    )
    # The ElectricalMeasurement cluster stays, but as the aligned override.
    assert isinstance(
        resolved.endpoints[1].in_clusters[0x0B04],
        SonoffElectricalMeasurementCluster,
    )


def test_entity_platforms_match_the_knowledge_base_package():
    entities = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_basic_zb1gsp.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert entities["clear_energy_consumption"] == "button"
    assert entities["threshold_protection"] == "binary_sensor"
    assert entities["network_led"] == "switch"
    assert entities["ac_current_max_overload"] == "number"
    assert entities["ac_voltage_max_overload_enable"] == "switch"
    assert entities["ac_voltage_max_overload"] == "number"
    assert entities["ac_power_max_overload"] == "number"
    assert entities["daily_forward_energy"] == "sensor"
    assert entities["monthly_forward_energy"] == "sensor"
    assert entities["daily_reverse_energy"] == "sensor"
    assert entities["monthly_reverse_energy"] == "sensor"
    assert entities["total_reverse_energy"] == "sensor"


def test_protection_threshold_ranges():
    by_key = {
        m.translation_key: m
        for m in sonoff_basic_zb1gsp.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    current = by_key["ac_current_max_overload"]
    assert (current.min, current.max, current.multiplier) == (0.1, 32, 0.001)

    voltage = by_key["ac_voltage_max_overload"]
    assert (voltage.min, voltage.max, voltage.multiplier) == (85, 277, 0.001)

    power = by_key["ac_power_max_overload"]
    assert (power.min, power.max, power.multiplier) == (10, 7680, 0.001)


def test_clear_energy_button_sends_command_0x0c():
    command = SonoffCustomCluster.ServerCommandDefs.clear_energy_consumption
    assert command.id == 0x0C
    assert [field.name for field in command.schema.fields] == [
        "deviceType", "deviceLength", "EventType",
    ]


def _configured_by_id(configure_mock):
    """Collect the serialized reporting records the base was called with."""
    records = []
    for call in configure_mock.await_args_list:
        first_arg = call.args[0]
        # The base receives a list of AttributeReportingConfig records.
        records.extend(first_arg)
    return {record.attrid: record for record in records}


@pytest.mark.asyncio
async def test_reporting_requests_are_aligned_to_the_group(app):
    electrical = _electrical_cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster._configure_reporting",
        new=mock.AsyncMock(return_value=([mock.MagicMock()], mock.MagicMock())),
    ) as base_call:
        # A single-attribute request: routed through the grouped policy.
        await electrical.configure_reporting(_VOLTAGE.id, 60, 3600, 1)

    configured = _configured_by_id(base_call)
    assert set(configured) == {_VOLTAGE.id}
    assert (configured[_VOLTAGE.id].min_interval,
            configured[_VOLTAGE.id].max_interval,
            configured[_VOLTAGE.id].reportable_change) == (5, 900, 500)

    with mock.patch(
        "zigpy.zcl.Cluster._configure_reporting",
        new=mock.AsyncMock(return_value=([mock.MagicMock()], mock.MagicMock())),
    ) as base_call:
        await electrical.configure_reporting_multiple(
            {
                _VOLTAGE: ReportingConfig(60, 3600, 1),
                _CURRENT: ReportingConfig(1, 2, 3),
                _POWER: ReportingConfig(4, 5, 6),
                _FREQUENCY: ReportingConfig(7, 8, 9),
            }
        )

    configured = _configured_by_id(base_call)
    # The three grouped attributes share the aligned window and thresholds.
    assert (configured[_VOLTAGE.id].min_interval,
            configured[_VOLTAGE.id].max_interval,
            configured[_VOLTAGE.id].reportable_change) == (5, 900, 500)
    assert (configured[_CURRENT.id].min_interval,
            configured[_CURRENT.id].max_interval,
            configured[_CURRENT.id].reportable_change) == (5, 900, 3)
    assert (configured[_POWER.id].min_interval,
            configured[_POWER.id].max_interval,
            configured[_POWER.id].reportable_change) == (5, 900, 2)
    # Non-grouped attributes keep their requested configuration.
    assert (configured[_FREQUENCY.id].min_interval,
            configured[_FREQUENCY.id].max_interval,
            configured[_FREQUENCY.id].reportable_change) == (7, 8, 9)


@pytest.mark.asyncio
async def test_explicit_reporting_disable_passes_through(app):
    electrical = _electrical_cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster._configure_reporting",
        new=mock.AsyncMock(return_value=([mock.MagicMock()], mock.MagicMock())),
    ) as base_call:
        await electrical.configure_reporting_multiple(
            {_VOLTAGE: ReportingConfig(0xFFFF, 0, 0)}
        )

    configured = _configured_by_id(base_call)
    # A disable/reset request is never re-enabled by the alignment policy.
    assert (configured[_VOLTAGE.id].min_interval,
            configured[_VOLTAGE.id].max_interval) == (0xFFFF, 0)


@pytest.mark.asyncio
async def test_protected_threshold_write_force_enables_first(app):
    cluster = _custom_cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes(
            {cluster.AttributeDefs.ac_current_max_overload.name: 16000}
        )

    # Two physical writes: the enable bit, then the original payload
    # untouched (still keyed by the attribute NAME, as the caller wrote it).
    assert physical_write.await_count == 2
    enable_write, threshold_write = [
        call.args[0] for call in physical_write.await_args_list
    ]
    assert enable_write == {
        cluster.AttributeDefs.ac_current_max_overload_enable.id: 0x01
    }
    assert threshold_write == {"ac_current_max_overload": 16000}


@pytest.mark.asyncio
async def test_power_threshold_write_enables_first(app):
    cluster = _custom_cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes({"ac_power_max_overload": 3680000})

    enable_write = physical_write.await_args_list[0].args[0]
    assert enable_write == {
        cluster.AttributeDefs.ac_power_max_overload_enable.id: 0x01
    }


@pytest.mark.asyncio
async def test_unprotected_writes_go_through_untouched(app):
    cluster = _custom_cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.write_attributes({"network_led": 1})

    assert physical_write.await_count == 1
    assert physical_write.await_args.args[0] == {"network_led": 1}


@pytest.mark.asyncio
async def test_bind_force_writes_the_hidden_enables(app):
    cluster = _custom_cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.bind", new=mock.AsyncMock()
    ), mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await cluster.bind()

    physical_write.assert_awaited_once_with(cluster.enable_config)


def test_threshold_protection_binary_sensor(app):
    by_key = {
        m.translation_key: m
        for m in sonoff_basic_zb1gsp.REGISTRY_ENTRY.zha_device_factory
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
