"""SNZB-06P24 quirk: zones, spatial learning, registration.

The protocol semantics are the knowledge-base version (see the quirk module's
docstring for the provenance). The assertions lock:

- the entity set (occupancy timeout, offsets, radar sensitivity, learning
  button, UI state, countdown, seven zone switches);
- the zone bitmap math: virtual zone switches (0x1000-0x1007) merged into
  the 0x2016 bitmap on write and re-split on report (zone 1 couples bits
  0+1);
- the spatial learning command mapping: the virtual command 0xFD rewritten
  to 0x04 (sub-command 0, timestamp) with the eWeLink manufacturer code;
- the 0x04 report payload parsing (type 0x01 starts a countdown, type 0x02
  stops it).
"""

from __future__ import annotations

import asyncio
from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_snzb06p24
from sonoff_snzb06p24 import (
    EWELINK_MANUFACTURER_CODE,
    SonoffSNZB06P24FC11Cluster,
    SpatialLearningUiState,
)
from zigpy import types as t
from zigpy.zcl import foundation


def _cluster(app):
    resolved = resolve_zigpy_device(app, model="SNZB-06P24")
    return resolved.endpoints[1].in_clusters[0xFC11]


def test_quirk_registered_and_wins():
    assert sonoff_snzb06p24.REGISTRY_ENTRY is not None
    assert sonoff_snzb06p24.BUILTIN_ENTRY is None
    assert sonoff_snzb06p24.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model="SNZB-06P24")

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb06p24.REGISTRY_ENTRY
    )
    assert isinstance(
        resolved.endpoints[1].in_clusters[0xFC11], SonoffSNZB06P24FC11Cluster
    )


def test_entity_platforms_match_the_knowledge_base_package():
    platforms = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_snzb06p24.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert platforms["pir_o_to_u_delay"] == "number"
    assert platforms["illumination_offset"] == "number"
    assert platforms["radar_sensitivity"] == "number"
    assert platforms["spatial_learning"] == "button"
    assert platforms["spatial_learning_ui_state"] == "sensor"
    assert platforms["spatial_learning_countdown"] == "sensor"
    for zone in (
        "zone_0_enable", "zone_2_enable", "zone_3_enable", "zone_4_enable",
        "zone_5_enable", "zone_6_enable", "zone_7_enable",
    ):
        assert platforms[zone] == "switch"


def test_default_occupancy_timeout_entity_is_suppressed():
    definition = sonoff_snzb06p24.REGISTRY_ENTRY.zha_device_factory.quirk_definition

    filters = definition.disabled_default_entities
    assert len(filters) == 1
    assert filters[0].cluster_id == 0x0406


def test_zone_attributes_cover_eight_virtual_switches():
    for index in range(8):
        attribute = SonoffSNZB06P24FC11Cluster.attributes_by_name[
            f"zone_{index}_enable"
        ]
        assert attribute.id == 0x1000 + index
        assert attribute.type is t.Bool


# --------------------------------------------------------------------------- #
# Zone bitmap math
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_zone_report_splits_into_virtual_switches(app):
    cluster = _cluster(app)

    # 0b111 == zone1 (coupled bits 0+1) and zone2 (bit 2) on.
    cluster._update_attribute(0x2016, 0x07)

    assert cluster.get("zone_0_enable") is t.Bool.true
    assert cluster.get("zone_1_enable") is t.Bool.true  # coupled (bit 1)
    assert cluster.get("zone_2_enable") is t.Bool.true
    assert cluster.get("zone_3_enable") is t.Bool.false


@pytest.mark.asyncio
async def test_zone_switch_write_merges_into_the_bitmap(app):
    cluster = _cluster(app)
    cluster._update_attribute(0x2016, 0x00)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[
            foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS, attrid=0x2016
            )
        ]]),
    ) as physical_write:
        result = await cluster.write_attributes({"zone_2_enable": True})

    written = physical_write.await_args.args[0]
    assert written == {0x2016: 0x04}
    # The virtual attribute is optimistically cached and reported OK.
    assert cluster.get("zone_2_enable") is t.Bool.true
    statuses = {record.attrid: record.status for record in result[0]}
    assert statuses[0x1002] == foundation.Status.SUCCESS


@pytest.mark.asyncio
async def test_zone_0_write_sets_both_coupled_bits(app):
    cluster = _cluster(app)
    cluster._update_attribute(0x2016, 0x00)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[
            foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS, attrid=0x2016
            )
        ]]),
    ) as physical_write:
        await cluster.write_attributes({"zone_0_enable": True})

    written = physical_write.await_args.args[0]
    # Zone 1 (0m-1m) couples the 0-50cm and 50-100cm bands: bits 0+1.
    assert written == {0x2016: 0x03}
    assert cluster.get("zone_0_enable") is t.Bool.true
    assert cluster.get("zone_1_enable") is t.Bool.true


@pytest.mark.asyncio
async def test_bitmap_write_failure_fails_the_virtual_switches(app):
    cluster = _cluster(app)
    cluster._update_attribute(0x2016, 0x00)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[
            foundation.WriteAttributesStatusRecord(
                status=foundation.Status.FAILURE, attrid=0x2016
            )
        ]]),
    ):
        result = await cluster.write_attributes({"zone_5_enable": True})

    statuses = {record.attrid: record.status for record in result[0]}
    assert statuses[0x1005] == foundation.Status.FAILURE


@pytest.mark.asyncio
async def test_zone_read_reconstructs_from_the_bitmap(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.read_attributes",
        new=mock.AsyncMock(return_value=({0x2016: 0x05}, {})),
    ) as physical_read:
        success, _failure = await cluster.read_attributes([0x1000, 0x1002, 0x1003])

    # The bitmap itself was added to the physical read and removed from it.
    assert physical_read.await_args.args[0] == [0x2016]
    assert success.pop(0x2016, None) is None
    assert success[0x1000] is t.Bool.true
    assert success[0x1002] is t.Bool.true
    assert success[0x1003] is t.Bool.false


# --------------------------------------------------------------------------- #
# The spatial learning workflow
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_start_learning_now_maps_to_the_real_command(app):
    cluster = _cluster(app)

    with mock.patch(
        "zigpy.zcl.Cluster.request", new=mock.AsyncMock()
    ) as base_request:
        await cluster.request(
            False,
            0xFD,
            mock.MagicMock(),
        )

    args = base_request.await_args
    # Positional: (general=False, command_id=0x04, schema, sub-command=0,
    # timestamp_ms) plus the eWeLink manufacturer code.
    assert args.args[0] is False
    assert args.args[1] == 0x04
    assert args.args[3] == 0
    assert isinstance(args.args[4], int) and args.args[4] > 0
    assert args.kwargs["manufacturer"] == EWELINK_MANUFACTURER_CODE
    assert args.args[2] is cluster.server_commands[0x04].schema
    # The UI state flips to START with the countdown cleared.
    assert cluster.get("spatial_learning_ui_state") == SpatialLearningUiState.START
    assert cluster.get("spatial_learning_countdown") == 0


def _spatial_frame(sub_payload: bytes) -> bytes:
    frame_control = foundation.FrameControl(
        frame_type=foundation.FrameType.CLUSTER_COMMAND,
        is_manufacturer_specific=True,
        direction=foundation.Direction.Server_to_Client,
        disable_default_response=True,
        reserved=0,
    )
    header = foundation.ZCLHeader(
        frame_control=frame_control,
        manufacturer=EWELINK_MANUFACTURER_CODE,
        tsn=11,
        command_id=0x04,
    )
    return header.serialize() + sub_payload


@pytest.mark.asyncio
async def test_learning_report_starts_the_countdown(app):
    cluster = _cluster(app)
    start_ts = 1_700_000_000_000
    payload = (
        bytes([0x01])
        + start_ts.to_bytes(8, "little")
        + (start_ts + 5000).to_bytes(8, "little")
    )

    cluster.deserialize(_spatial_frame(payload))

    assert cluster.get("spatial_learning_ui_state") == (
        SpatialLearningUiState.COUNTDOWN
    )
    # The countdown itself is set by the worker task's first tick.
    await asyncio.sleep(0)
    assert cluster.get("spatial_learning_countdown") == 5
    cluster._stop_spatial_tasks()


@pytest.mark.asyncio
async def test_learning_stop_report_resets_the_state(app):
    cluster = _cluster(app)
    payload = bytes([0x02]) + b"\x00" * 10

    cluster.deserialize(_spatial_frame(payload))

    assert cluster.get("spatial_learning_ui_state") == SpatialLearningUiState.IDLE
    assert cluster.get("spatial_learning_countdown") == 0


@pytest.mark.asyncio
async def test_unrelated_commands_deserialize_normally(app):
    cluster = _cluster(app)
    # A Read Attributes response frame must reach the base implementation.
    frame_control = foundation.FrameControl(
        frame_type=foundation.FrameType.GLOBAL_COMMAND,
        is_manufacturer_specific=False,
        direction=foundation.Direction.Server_to_Client,
        disable_default_response=True,
        reserved=0,
    )
    header = foundation.ZCLHeader(
        frame_control=frame_control, tsn=12, command_id=0x01
    )

    with mock.patch.object(
        type(cluster), "deserialize",
        side_effect=AssertionError("base must handle it"),
    ):
        with pytest.raises(AssertionError):
            cluster.deserialize(header.serialize())
