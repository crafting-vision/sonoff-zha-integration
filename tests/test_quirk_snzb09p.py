"""SNZB-09P quirk: registration, entities, alarm control and battery masking.

The protocol semantics are the knowledge-base version (see the quirk module's
docstring for the provenance). The assertions lock:

- the entity set (alarm sound/light switches, sound type and volume selects,
  duration number, "Siren on" switch, external power and tamper binary
  sensors) and the suppression of the default IAS Zone/IAS WD entities;
- the "Siren on" switch mapping onto the sound-and-light command 0x0F
  (sub-command 0 start / 1 stop, manufacturer code 0x1286);
- the 0x0F state reports keeping the switch in sync (manual/scene = on);
- the PowerConfiguration masking the battery percentage as unknown while
  external power is present.
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_snzb09p
from sonoff_snzb09p import (
    BATTERY_PERCENTAGE_FULL,
    BATTERY_PERCENTAGE_UNKNOWN,
    SONOFF_MANUFACTURER_CODE,
    SonoffSNZB09PFC11Cluster,
    SonoffSNZB09PPowerConfigurationCluster,
)
from zhaquirks.builder.metadata import BinarySensorMetadata, SwitchMetadata
from zigpy import types as t
from zigpy.zcl import foundation
from zigpy.zcl.clusters.security import IasWd, IasZone


def _device(app):
    return resolve_zigpy_device(app, model="SNZB-09P")


def _clusters(app):
    resolved = _device(app)
    return (
        resolved.endpoints[1].in_clusters[0xFC11],
        resolved.endpoints[1].power,
    )


def test_quirk_registered_and_wins():
    assert sonoff_snzb09p.REGISTRY_ENTRY is not None
    assert sonoff_snzb09p.BUILTIN_ENTRY is None
    assert sonoff_snzb09p.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = _device(app)

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb09p.REGISTRY_ENTRY
    )
    assert isinstance(
        resolved.endpoints[1].in_clusters[0xFC11], SonoffSNZB09PFC11Cluster
    )
    assert isinstance(
        resolved.endpoints[1].power, SonoffSNZB09PPowerConfigurationCluster
    )


def test_entity_platforms_match_the_knowledge_base_package():
    platforms = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_snzb09p.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert platforms["alarm_sound_enable"] == "switch"
    assert platforms["alarm_light_enable"] == "switch"
    assert platforms["alarm_sound_type"] == "select"
    assert platforms["alarm_volume_level"] == "select"
    assert platforms["alarm_duration"] == "number"
    assert platforms["alarm_active"] == "switch"
    assert platforms["external_power"] == "binary_sensor"
    assert platforms["tamper"] == "binary_sensor"


def test_default_ias_entities_are_suppressed():
    definition = sonoff_snzb09p.REGISTRY_ENTRY.zha_device_factory.quirk_definition

    filters = definition.disabled_default_entities
    assert {f.cluster_id for f in filters} == {IasZone.cluster_id, IasWd.cluster_id}


def test_alarm_duration_range():
    by_key = {
        m.translation_key: m
        for m in sonoff_snzb09p.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    duration = by_key["alarm_duration"]
    assert duration.min == 1 and duration.max == 900


def test_alarm_switch_is_a_standard_type_switch():
    by_key = {
        m.translation_key: m
        for m in sonoff_snzb09p.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    siren = by_key["alarm_active"]
    assert isinstance(siren, SwitchMetadata)
    assert siren.cluster_id == 0xFC11
    assert siren.attribute_name == "alarm_active"


# --------------------------------------------------------------------------- #
# The "Siren on" switch: writes map to command 0x0F
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_turning_the_siren_on_sends_the_manual_alarm_start(app):
    cluster, _power = _clusters(app)

    with mock.patch.object(
        type(cluster), "command", new=mock.AsyncMock()
    ) as send_command:
        result = await cluster.write_attributes({"alarm_active": True})

    send_command.assert_awaited_once_with(
        0x0F, 0x00, manufacturer=SONOFF_MANUFACTURER_CODE
    )
    statuses = {record.attrid: record.status for record in result[0]}
    assert statuses[cluster.AttributeDefs.alarm_active.id] == (
        foundation.Status.SUCCESS
    )
    assert cluster.get("alarm_active") is t.Bool.true


@pytest.mark.asyncio
async def test_turning_the_siren_off_sends_the_stop_subcommand(app):
    cluster, _power = _clusters(app)

    with mock.patch.object(
        type(cluster), "command", new=mock.AsyncMock()
    ) as send_command:
        await cluster.write_attributes({"alarm_active": False})

    send_command.assert_awaited_once_with(
        0x0F, 0x01, manufacturer=SONOFF_MANUFACTURER_CODE
    )
    assert cluster.get("alarm_active") is t.Bool.false


@pytest.mark.asyncio
async def test_a_failed_command_fails_the_switch_write(app):
    cluster, _power = _clusters(app)

    with mock.patch.object(
        type(cluster), "command", new=mock.AsyncMock(side_effect=RuntimeError)
    ):
        result = await cluster.write_attributes({"alarm_active": True})

    statuses = {record.attrid: record.status for record in result[0]}
    assert statuses[cluster.AttributeDefs.alarm_active.id] == (
        foundation.Status.FAILURE
    )
    # A failed command never flips the switch.
    assert cluster.get("alarm_active") is not t.Bool.true


@pytest.mark.asyncio
async def test_other_attribute_writes_still_go_to_the_device(app):
    cluster, _power = _clusters(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[
            foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS,
                attrid=cluster.AttributeDefs.alarm_duration.id,
            )
        ]]),
    ) as physical_write:
        await cluster.write_attributes({"alarm_duration": 60})

    # Plain attributes pass through untouched (the knowledge-base code
    # keeps the original string key for the base implementation to
    # resolve).
    written = physical_write.await_args.args[0]
    assert written == {"alarm_duration": 60}


def _alarm_state_frame(alarm_type: int) -> bytes:
    frame_control = foundation.FrameControl(
        frame_type=foundation.FrameType.CLUSTER_COMMAND,
        is_manufacturer_specific=True,
        direction=foundation.Direction.Server_to_Client,
        disable_default_response=True,
        reserved=0,
    )
    header = foundation.ZCLHeader(
        frame_control=frame_control,
        manufacturer=SONOFF_MANUFACTURER_CODE,
        tsn=21,
        command_id=0x0F,
    )
    # Sub-command 0x04 (state report) + alarm type.
    return header.serialize() + bytes([0x04, alarm_type])


@pytest.mark.parametrize(
    ("alarm_type", "expected"),
    [(0x01, True), (0x02, True), (0x00, False)],
)
def test_alarm_state_reports_keep_the_switch_in_sync(app, alarm_type, expected):
    cluster, _power = _clusters(app)

    cluster.deserialize(_alarm_state_frame(alarm_type))

    assert cluster.get("alarm_active") is (
        t.Bool.true if expected else t.Bool.false
    )


# --------------------------------------------------------------------------- #
# The battery mask on external power
# --------------------------------------------------------------------------- #


def test_battery_masked_while_external_power_present(app):
    cluster, power = _clusters(app)

    cluster._update_attribute(cluster.AttributeDefs.power_supply_mode.id, 1)
    power._update_attribute(0x0021, 87)

    # Masked as unknown while ON...
    assert power.get("battery_percentage_remaining") == BATTERY_PERCENTAGE_UNKNOWN
    # ...but the raw value is kept and republished once power goes away.
    cluster._update_attribute(cluster.AttributeDefs.power_supply_mode.id, 0)
    assert power.get("battery_percentage_remaining") == 87


def test_full_battery_report_passes_the_mask_on_external_power(app):
    # The firmware sends 200 (full) while externally powered: it passes.
    cluster, power = _clusters(app)

    cluster._update_attribute(cluster.AttributeDefs.power_supply_mode.id, 1)
    power._update_attribute(0x0021, BATTERY_PERCENTAGE_FULL)

    assert power.get("battery_percentage_remaining") == BATTERY_PERCENTAGE_FULL


def test_power_mode_change_republishes_the_cached_battery(app):
    cluster, power = _clusters(app)

    power._update_attribute(0x0021, 55)
    assert power.get("battery_percentage_remaining") == 55

    # Flipping power mode republishes through the mask.
    cluster._update_attribute(cluster.AttributeDefs.power_supply_mode.id, 1)
    assert power.get("battery_percentage_remaining") == BATTERY_PERCENTAGE_UNKNOWN
    cluster._update_attribute(cluster.AttributeDefs.power_supply_mode.id, 0)
    assert power.get("battery_percentage_remaining") == 55


def test_tamper_and_external_power_binary_sensors():
    metadata = (
        sonoff_snzb09p.REGISTRY_ENTRY.zha_device_factory.quirk_definition
        .entity_metadata
    )

    binaries = {
        m.translation_key: m
        for m in metadata
        if isinstance(m, BinarySensorMetadata)
    }
    assert set(binaries) == {"external_power", "tamper"}
    assert binaries["tamper"].attribute_name == "tamper_state"
    assert binaries["external_power"].attribute_name == "power_supply_mode"
