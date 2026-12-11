"""Registration and protocol tests for the bundled SNZB-02DR2 quirk.

The quirk module is imported for its side effect (conftest does it first):
registration into ZHA's global registry. These tests verify, against the real
zigpy / zha-quirks machinery:

- the quirk registers and wins resolution for ("SONOFF", "SNZB-02DR2") over
  the upstream ``zhaquirks.sonoff.snzb02d`` entry that also maps the model;
- the entity metadata ZHA will build entities from matches the knowledge-base
  package (comfort settings, display unit, offsets, reset button, remote
  readings switch and the two remote sensor slots);
- the vendored protocol semantics work on real zigpy types: remote sensor
  packet encode/parse/apply (including multi-packet reassembly), the
  reporting-enabled gating and the write routing through the physical 0x601E
  Array attribute.
"""

from __future__ import annotations

from unittest import mock

from conftest import build_zigpy_device
import pytest
import sonoff_snzb02dr2
from sonoff_snzb02dr2 import (
    REMOTE_SENSOR_STATE_OFFLINE,
    REMOTE_SENSOR_STATE_ONLINE,
    REMOTE_SENSOR_TYPE_HUMIDITY,
    REMOTE_SENSOR_TYPE_TEMPERATURE,
    CustomSonoffCluster,
)
from zhaquirks import ZHA_DEVICE_REGISTRY
from zhaquirks.builder.metadata import (
    NumberMetadata,
    SwitchMetadata,
    ZCLSensorMetadata,
)
from zigpy.zcl import foundation


def _success_records(*attrids):
    """Build a successful write result; one record per attrid (or a generic one)."""
    attrids = attrids or (None,)
    return [
        [
            foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS, attrid=attrid
            )
            for attrid in attrids
        ]
    ]


# --------------------------------------------------------------------------- #
# Registration into the real registry
# --------------------------------------------------------------------------- #


def test_quirk_registered():
    assert sonoff_snzb02dr2.REGISTRY_ENTRY is not None
    assert sonoff_snzb02dr2.REGISTERED is True


def test_quirk_wins_over_the_builtin_applies_to_mapping():
    # The upstream snzb02d quirk also maps SNZB-02DR2 (via applies_to); ours
    # registers later, so it must be the one the registry resolves to.
    assert sonoff_snzb02dr2.BUILTIN_ENTRY is not None
    assert sonoff_snzb02dr2.BUILTIN_ENTRY is not sonoff_snzb02dr2.REGISTRY_ENTRY
    assert sonoff_snzb02dr2.quirk_is_effective() is True


def test_quirk_resolves_a_snzb02dr2_device(quirked_device):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    assert (
        getattr(quirked_device, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_snzb02dr2.REGISTRY_ENTRY
    )


def test_quirk_replaces_the_sonoff_custom_cluster(quirked_device):
    cluster = quirked_device.endpoints[1].in_clusters[0xFC11]

    assert isinstance(cluster, CustomSonoffCluster)
    assert cluster.AttributeDefs.remote_attributes.id == 0x601E
    assert cluster.AttributeDefs.remote_temperature_data.id == 0xFFF3
    assert cluster.AttributeDefs.remote_humidity_data_2.id == 0xFFF7


def test_builtin_still_covers_snzb02d(app):
    # We only replace the SNZB-02DR2 mapping: the upstream SNZB-02D quirk
    # must keep working untouched for the SNZB-02D.
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app, model="SNZB-02D"))
    entry = getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
    assert entry is sonoff_snzb02dr2.BUILTIN_ENTRY


# --------------------------------------------------------------------------- #
# Entity metadata: what ZHA will expose on the device page
# --------------------------------------------------------------------------- #


def _entity_metadata():
    """Return the entity metadata ZHA builds entities from for the quirk."""
    return (
        sonoff_snzb02dr2.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    )


def _by_translation_key(key):
    matches = [m for m in _entity_metadata() if m.translation_key == key]
    assert len(matches) == 1, f"{key} should appear exactly once"
    return matches[0]


def test_entity_platforms_match_the_knowledge_base_package():
    platforms = {m.translation_key: m.entity_platform.value for m in _entity_metadata()}

    assert platforms["comfort_temperature_min"] == "number"
    assert platforms["comfort_temperature_max"] == "number"
    assert platforms["comfort_humidity_min"] == "number"
    assert platforms["comfort_humidity_max"] == "number"
    assert platforms["display_unit"] == "select"
    assert platforms["temperature_offset"] == "number"
    assert platforms["humidity_offset"] == "number"
    assert platforms["reset_max_min_record"] == "button"
    assert platforms["temp_humi_source_status"] == "switch"
    assert platforms["remote_temperature_data"] == "sensor"
    assert platforms["remote_humidity_data"] == "sensor"
    assert platforms["remote_temperature_data_2"] == "sensor"
    assert platforms["remote_humidity_data_2"] == "sensor"
    assert platforms["configuration_tip"] == "sensor"


def test_remote_sensor_entities_are_scaled_measurements():
    temperature = _by_translation_key("remote_temperature_data")
    assert isinstance(temperature, ZCLSensorMetadata)
    assert temperature.attribute_name == "remote_temperature_data"
    assert temperature.multiplier == 0.01
    assert temperature.suggested_display_precision == 1

    humidity_slot_2 = _by_translation_key("remote_humidity_data_2")
    assert isinstance(humidity_slot_2, ZCLSensorMetadata)
    assert humidity_slot_2.attribute_name == "remote_humidity_data_2"
    assert humidity_slot_2.multiplier == 0.01


def test_enable_remote_readings_switch_writes_on_off():
    switch = _by_translation_key("temp_humi_source_status")
    assert isinstance(switch, SwitchMetadata)
    assert switch.attribute_name == "temp_humi_source_status"
    assert switch.off_value == 0
    assert switch.on_value == 1


def test_comfort_ranges_follow_the_knowledge_base_version():
    # The upstream SNZB-02D quirk uses 5..95 for the comfort humidity; the
    # 02DR2 knowledge-base quirk ships 0..100. Protocol semantics follow the
    # knowledge base (documented deviation, see the module docstring).
    comfort_min = _by_translation_key("comfort_humidity_min")
    assert isinstance(comfort_min, NumberMetadata)
    assert (comfort_min.min, comfort_min.max) == (0, 100)

    comfort_max = _by_translation_key("comfort_humidity_max")
    assert isinstance(comfort_max, NumberMetadata)
    assert (comfort_max.min, comfort_max.max) == (0, 100)


# --------------------------------------------------------------------------- #
# Remote sensor packet protocol (knowledge-base semantics)
# --------------------------------------------------------------------------- #


def test_encoded_packet_bytes_match_the_wire_format():
    # 23.50 °C (raw 2350 = 0x092E), slot 0: header 01 01 00, TLV 03 <len>,
    # SensorCount 01, item [type 00, id 00, state 01, len 02, value 2E 09].
    array = sonoff_snzb02dr2.CustomSonoffCluster._encode_remote_sensor_packet(
        REMOTE_SENSOR_TYPE_TEMPERATURE, 0x00, 2350
    )
    payload = bytes(array.value)

    assert payload == bytes.fromhex("010100030701000001022e09")


def test_encoded_humidity_packet_bytes_match_the_wire_format():
    # 47.5 % (raw 4750), slot 1: value little-endian unsigned 8E 12.
    array = sonoff_snzb02dr2.CustomSonoffCluster._encode_remote_sensor_packet(
        REMOTE_SENSOR_TYPE_HUMIDITY, 0x01, 4750
    )
    payload = bytes(array.value)

    assert payload == bytes.fromhex("010100030701010101028e12")


def _tlv(sensor_type, sensor_id, state, value_bytes):
    sensor_value = bytes((1, sensor_type, sensor_id, state, len(value_bytes)))
    sensor_value += value_bytes
    return bytes((0x03, len(sensor_value))) + sensor_value


def _packet(packet_index, packet_count, tlv):
    return bytes((1, packet_count, packet_index)) + tlv


def _feed(cluster, payload):
    cluster._update_attribute(
        cluster.AttributeDefs.remote_attributes.id,
        sonoff_snzb02dr2.CustomSonoffCluster._make_remote_attribute_array(payload),
    )


def test_single_packet_updates_the_slot_reading(sonoff_cluster):
    sonoff_cluster._update_attribute(
        sonoff_cluster.AttributeDefs.temp_humi_source_status.id, 1
    )
    _feed(sonoff_cluster, _packet(0, 1, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, 0x00, REMOTE_SENSOR_STATE_ONLINE,
        (2350).to_bytes(2, "little", signed=True),
    )))

    assert sonoff_cluster.get("remote_temperature_data") == 2350


def test_multipacket_reports_are_reassembled(sonoff_cluster):
    sonoff_cluster._update_attribute(
        sonoff_cluster.AttributeDefs.temp_humi_source_status.id, 1
    )
    _feed(sonoff_cluster, _packet(0, 2, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, 0x00, REMOTE_SENSOR_STATE_ONLINE,
        (2350).to_bytes(2, "little", signed=True),
    )))
    # Slot 1 not updated yet: only half the transfer arrived.
    assert sonoff_cluster.get("remote_temperature_data_2") is None

    _feed(sonoff_cluster, _packet(1, 2, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, 0x01, REMOTE_SENSOR_STATE_ONLINE,
        (1980).to_bytes(2, "little", signed=True),
    )))

    assert sonoff_cluster.get("remote_temperature_data") == 2350
    assert sonoff_cluster.get("remote_temperature_data_2") == 1980


def test_offline_sensor_state_clears_no_value(sonoff_cluster):
    sonoff_cluster._update_attribute(
        sonoff_cluster.AttributeDefs.temp_humi_source_status.id, 1
    )
    _feed(sonoff_cluster, _packet(0, 1, _tlv(
        REMOTE_SENSOR_TYPE_HUMIDITY, 0x01, REMOTE_SENSOR_STATE_OFFLINE, b"",
    )))

    # An offline sensor reports no value: the slot reading stays unset.
    assert sonoff_cluster.get("remote_humidity_data_2") is None
    states = sonoff_cluster._remote_sensor_states
    assert states[(REMOTE_SENSOR_TYPE_HUMIDITY, 0x01)] == REMOTE_SENSOR_STATE_OFFLINE


def test_malformed_packets_are_ignored(sonoff_cluster):
    sonoff_cluster._update_attribute(
        sonoff_cluster.AttributeDefs.temp_humi_source_status.id, 1
    )
    # Truncated header, TLV overrun and an unknown sensor count mismatch.
    for payload in (b"\x01", b"\x01\x01\x00\x03\x20", b"\x02\x01\x00\x03\x00"):
        _feed(sonoff_cluster, payload)

    assert sonoff_cluster.get("remote_temperature_data") is None


def test_remote_readings_hidden_while_reporting_disabled(sonoff_cluster):
    sonoff_cluster._update_attribute(
        sonoff_cluster.AttributeDefs.temp_humi_source_status.id, 1
    )
    _feed(sonoff_cluster, _packet(0, 1, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, 0x00, REMOTE_SENSOR_STATE_ONLINE,
        (2350).to_bytes(2, "little", signed=True),
    )))

    assert sonoff_cluster.get("remote_temperature_data") == 2350

    # Reporting disabled (0x600E = 0): readings are hidden again.
    sonoff_cluster._update_attribute(
        sonoff_cluster.AttributeDefs.temp_humi_source_status.id, 0
    )
    assert sonoff_cluster.get("remote_temperature_data") is None
    # ...and re-enabled restores the last cached value.
    sonoff_cluster._update_attribute(
        sonoff_cluster.AttributeDefs.temp_humi_source_status.id, 1
    )
    assert sonoff_cluster.get("remote_temperature_data") == 2350


def test_configuration_tip_is_always_readable(sonoff_cluster):
    tip = sonoff_cluster.AttributeDefs.configuration_tip

    assert sonoff_cluster.get(tip.id) == 1


# --------------------------------------------------------------------------- #
# Write routing through the physical 0x601E Array attribute
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_slot_selection_write_updates_local_cache_only(sonoff_cluster):
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        result = await sonoff_cluster.write_attributes(
            {"remote_temperature_sensor_id": 1}
        )

    assert result[0][0].status == foundation.Status.SUCCESS
    # A slot-selection write is virtual: nothing goes to the device.
    physical_write.assert_not_awaited()
    assert sonoff_cluster.get("remote_temperature_sensor_id") == 1


@pytest.mark.asyncio
async def test_reading_write_routes_through_the_physical_array(sonoff_cluster):
    # Preselect slot 1 (temperature binding), then write a reading: the
    # physical write must carry one remote_attributes Array packet.
    await sonoff_cluster.write_attributes({"remote_temperature_sensor_id": 0})
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        result = await sonoff_cluster.write_attributes(
            {"remote_temperature_data": 2350}
        )

    assert result[0][0].status == foundation.Status.SUCCESS
    physical_write.assert_awaited_once()
    written = physical_write.await_args.args[0]
    assert list(written) == [sonoff_cluster.AttributeDefs.remote_attributes]
    packet = bytes(next(iter(written.values())).value)
    assert packet == bytes.fromhex("010100030701000001022e09")


@pytest.mark.asyncio
async def test_unsupported_slot_id_is_rejected_without_a_write(sonoff_cluster):
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        result = await sonoff_cluster.write_attributes(
            {"remote_temperature_sensor_id": 5, "remote_temperature_data": 1000}
        )

    physical_write.assert_not_awaited()
    statuses = {record.attrid: record.status for record in result[0]}
    assert statuses == {
        sonoff_cluster.AttributeDefs.remote_temperature_sensor_id.id:
            foundation.Status.INVALID_VALUE,
        sonoff_cluster.AttributeDefs.remote_temperature_data.id:
            foundation.Status.INVALID_VALUE,
    }


@pytest.mark.asyncio
async def test_comfort_write_passes_through_unrouted(sonoff_cluster):
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        await sonoff_cluster.write_attributes(
            {"comfort_temperature_min": 2000}
        )

    physical_write.assert_awaited_once()
    written = physical_write.await_args.args[0]
    assert list(written) == [
        sonoff_cluster.AttributeDefs.comfort_temperature_min.id
    ]


@pytest.mark.asyncio
async def test_enable_reporting_write_refreshes_the_gating_state(sonoff_cluster):
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records(
            sonoff_cluster.AttributeDefs.temp_humi_source_status.id
        )),
    ):
        await sonoff_cluster.write_attributes(
            {"temp_humi_source_status": 1}
        )

    assert sonoff_cluster.get("remote_temperature_data") is None
    # After enabling, the cached (empty) readings become visible state.
    assert sonoff_cluster._remote_source_enabled() is True
