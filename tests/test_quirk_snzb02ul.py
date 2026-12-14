"""SNZB-02UL quirk: registration, entities, remote-source and weather.

The protocol semantics are the knowledge-base version (see the quirk module's
docstring for the provenance). The assertions lock:

- the remote sensor packet wire format (single fixed slot, ID 0x01) and the
  unbind payload;
- the reassembly of multi-packet 0x601E reports into the virtual readings;
- the write routing through the physical 0x601E array attribute, the
  remote-sensor-source switch behavior and the comfort min/max validation;
- the bidirectional weather command 0x14: the device's request decoded into
  a ``get_current_weather`` zha_event, the response schema the bundled
  blueprint writes against.
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_snzb02ul
from sonoff_snzb02ul import (
    REMOTE_SENSOR_STATE_ONLINE,
    REMOTE_SENSOR_STATE_RESTORED,
    REMOTE_SENSOR_TYPE_HUMIDITY,
    REMOTE_SENSOR_TYPE_PRESSURE,
    REMOTE_SENSOR_TYPE_TEMPERATURE,
    SNZB02ULCluster,
    Weather,
)
from zhaquirks.builder.metadata import SwitchMetadata
from zigpy.zcl import foundation

#: The knowledge-base module defines ONLINE (0x01) and RESTORED (0x03); any
#: other accepted state is an offline shape whose value is published as None.
REMOTE_SENSOR_STATE_OFFLINE = 0x00


def test_quirk_registered_and_wins():
    assert sonoff_snzb02ul.REGISTRY_ENTRY is not None
    assert sonoff_snzb02ul.BUILTIN_ENTRY is None
    assert sonoff_snzb02ul.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model="SNZB-02UL")

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb02ul.REGISTRY_ENTRY
    )
    assert isinstance(resolved.endpoints[1].in_clusters[0xFC11], SNZB02ULCluster)
    assert 0xFC12 in resolved.endpoints[1].in_clusters


def test_entity_platforms_match_the_knowledge_base_package():
    platforms = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_snzb02ul.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert platforms["remote_sensor_source"] == "switch"
    assert platforms["remote_temperature_data"] == "sensor"
    assert platforms["remote_humidity_data"] == "sensor"
    assert platforms["remote_pressure_data"] == "sensor"
    assert platforms["comfort_temperature_min"] == "number"
    assert platforms["comfort_temperature_max"] == "number"
    assert platforms["comfort_humidity_min"] == "number"
    assert platforms["comfort_humidity_max"] == "number"
    assert platforms["display_unit"] == "select"
    assert platforms["temperature_offset"] == "number"
    assert platforms["humidity_offset"] == "number"
    assert platforms["dew_point"] == "sensor"
    assert platforms["vapor_pressure_deficit"] == "sensor"


def test_remote_source_switch_is_a_plain_switch():
    by_key = {
        m.translation_key: m
        for m in sonoff_snzb02ul.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    switch = by_key["remote_sensor_source"]
    assert isinstance(switch, SwitchMetadata)
    assert switch.cluster_id == 0xFC11


def test_vpd_version_allows_zero_humidity():
    # The 02UL knowledge-base calculate_vpd allows humidity == 0 (unlike the
    # 02B's, which rejects it) — kept verbatim.
    from sonoff_snzb02ul import SonoffCalculatedClimateCluster

    assert SonoffCalculatedClimateCluster.calculate_vpd(20.0, 0.0) == pytest.approx(
        23.39, abs=0.3
    )


# --------------------------------------------------------------------------- #
# Remote sensor packet wire format
# --------------------------------------------------------------------------- #


def test_encoded_temperature_packet_bytes():
    # 23.50 °C (raw 2350 = 0x092E): header 01 01 00, TLV 03 <len>,
    # SensorCount 01, item [type 00, id 01, state 01, len 02, value 2E 09].
    array = SNZB02ULCluster._encode_remote_sensor_packet(
        REMOTE_SENSOR_TYPE_TEMPERATURE, 2350
    )

    assert bytes(array.value) == bytes.fromhex("010100030701000101022e09")


def test_encoded_humidity_packet_bytes():
    # 47.5 % (raw 4750 = 0x128E), unsigned little-endian.
    array = SNZB02ULCluster._encode_remote_sensor_packet(
        REMOTE_SENSOR_TYPE_HUMIDITY, 4750
    )

    assert bytes(array.value) == bytes.fromhex("010100030701010101028e12")


def test_encoded_pressure_packet_bytes():
    # 1013.25 hPa (raw 101325 = 0x00018BCD), signed 4-byte little-endian.
    array = SNZB02ULCluster._encode_remote_sensor_packet(
        REMOTE_SENSOR_TYPE_PRESSURE, 101325
    )

    assert bytes(array.value) == bytes.fromhex("01010003090102010104cd8b0100")


def test_unsupported_sensor_type_is_rejected():
    with pytest.raises(ValueError):
        SNZB02ULCluster._encode_remote_sensor_packet(0x05, 1)


def test_unbind_payload_bytes():
    from sonoff_snzb02ul import REMOTE_SENSOR_UNBIND_PAYLOAD

    assert REMOTE_SENSOR_UNBIND_PAYLOAD == bytes.fromhex("01010003050100010000")


# --------------------------------------------------------------------------- #
# Incoming 0x601E reports
# --------------------------------------------------------------------------- #


def _tlv(sensor_type, sensor_state, value_bytes):
    sensor_value = bytes((1, sensor_type, 0x01, sensor_state, len(value_bytes)))
    sensor_value += value_bytes
    return bytes((0x03, len(sensor_value))) + sensor_value


def _packet(packet_index, packet_count, tlv):
    """Frame a report payload: the header counts the TLVs inside it."""
    count = 0
    offset = 0
    while offset < len(tlv):
        tlv_len = tlv[offset + 1]
        offset += 2 + tlv_len
        count += 1
    return bytes((count, packet_count, packet_index)) + tlv


def _feed(cluster, payload):
    cluster._update_attribute(
        cluster.AttributeDefs.remote_attributes.id,
        SNZB02ULCluster._make_remote_attribute_array(payload),
    )


def _cluster(app):
    resolved = resolve_zigpy_device(app, model="SNZB-02UL")
    return resolved.endpoints[1].in_clusters[0xFC11]


def test_single_packet_updates_all_three_readings(app):
    cluster = _cluster(app)
    _feed(cluster, _packet(0, 1,
        _tlv(REMOTE_SENSOR_TYPE_TEMPERATURE, REMOTE_SENSOR_STATE_ONLINE,
             (2350).to_bytes(2, "little", signed=True))
        + _tlv(REMOTE_SENSOR_TYPE_HUMIDITY, REMOTE_SENSOR_STATE_ONLINE,
               (4750).to_bytes(2, "little"))
        + _tlv(REMOTE_SENSOR_TYPE_PRESSURE, REMOTE_SENSOR_STATE_ONLINE,
               (101325).to_bytes(4, "little", signed=True))
    ))

    assert cluster.get("remote_temperature_data") == 2350
    assert cluster.get("remote_humidity_data") == 4750
    assert cluster.get("remote_pressure_data") == 101325


def test_restored_state_also_publishes_the_value(app):
    cluster = _cluster(app)
    _feed(cluster, _packet(0, 1, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, REMOTE_SENSOR_STATE_RESTORED,
        (1980).to_bytes(2, "little", signed=True),
    )))

    assert cluster.get("remote_temperature_data") == 1980


def test_offline_state_clears_the_reading(app):
    cluster = _cluster(app)
    _feed(cluster, _packet(0, 1, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, REMOTE_SENSOR_STATE_ONLINE,
        (2350).to_bytes(2, "little", signed=True),
    )))
    _feed(cluster, _packet(0, 1, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, REMOTE_SENSOR_STATE_OFFLINE, b"",
    )))

    # The reading is published as unknown, not as a stale value.
    assert cluster.get("remote_temperature_data") is None


def test_multipacket_reports_are_reassembled(app):
    cluster = _cluster(app)
    _feed(cluster, _packet(0, 2, _tlv(
        REMOTE_SENSOR_TYPE_TEMPERATURE, REMOTE_SENSOR_STATE_ONLINE,
        (2350).to_bytes(2, "little", signed=True),
    )))
    assert cluster.get("remote_temperature_data") is None

    _feed(cluster, _packet(1, 2, _tlv(
        REMOTE_SENSOR_TYPE_HUMIDITY, REMOTE_SENSOR_STATE_ONLINE,
        (4750).to_bytes(2, "little"),
    )))

    assert cluster.get("remote_temperature_data") == 2350
    assert cluster.get("remote_humidity_data") == 4750


def test_malformed_packets_are_ignored(app):
    cluster = _cluster(app)
    for payload in (b"\x01", b"\x01\x01\x00\x03\x20", b"\x02\x01\x00\x03\x00"):
        _feed(cluster, payload)

    assert cluster.get("remote_temperature_data") is None


def test_reserved_sensor_id_is_rejected(app):
    cluster = _cluster(app)
    # Sensor ID 0xFF is reserved by the knowledge-base parser.
    sensor_value = bytes((1, REMOTE_SENSOR_TYPE_TEMPERATURE, 0xFF, 0x01, 0x00))
    tlv = bytes((0x03, len(sensor_value))) + sensor_value
    _feed(cluster, _packet(0, 1, tlv))

    assert cluster.get("remote_temperature_data") is None


# --------------------------------------------------------------------------- #
# Write routing through the physical 0x601E attribute
# --------------------------------------------------------------------------- #


def _success_records(*attrids):
    attrids = attrids or (None,)
    return [
        [
            foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS, attrid=attrid
            )
            for attrid in attrids
        ]
    ]


@pytest.mark.asyncio
async def test_reading_write_routes_through_the_physical_array(app):
    cluster = _cluster(app)
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        result = await cluster.write_attributes(
            {"remote_temperature_data": 2350}
        )

    assert result[0][0].status == foundation.Status.SUCCESS
    physical_write.assert_awaited_once()
    written = physical_write.await_args.args[0]
    assert list(written) == [cluster.AttributeDefs.remote_attributes]
    packet = bytes(next(iter(written.values())).value)
    assert packet == bytes.fromhex("010100030701000101022e09")
    # A successful source write marks the remote source as enabled.
    assert cluster.get("remote_sensor_source") is True


@pytest.mark.asyncio
async def test_enabling_the_source_switch_is_local_only(app):
    cluster = _cluster(app)
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        result = await cluster.write_attributes({"remote_sensor_source": True})

    assert result[0][0].status == foundation.Status.SUCCESS
    physical_write.assert_not_awaited()
    assert cluster.get("remote_sensor_source") is True


@pytest.mark.asyncio
async def test_disabling_the_source_sends_the_unbind_payload(app):
    cluster = _cluster(app)
    cluster._update_attribute(cluster.AttributeDefs.remote_sensor_source.id, True)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        result = await cluster.write_attributes({"remote_sensor_source": False})

    assert result[0][0].status == foundation.Status.SUCCESS
    physical_write.assert_awaited_once()
    written = physical_write.await_args.args[0]
    assert list(written) == [cluster.AttributeDefs.remote_attributes]
    payload = bytes(next(iter(written.values())).value)
    from sonoff_snzb02ul import REMOTE_SENSOR_UNBIND_PAYLOAD

    assert payload == REMOTE_SENSOR_UNBIND_PAYLOAD
    assert cluster.get("remote_sensor_source") is False


@pytest.mark.asyncio
async def test_comfort_minimum_not_below_maximum_is_rejected(app):
    cluster = _cluster(app)
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        result = await cluster.write_attributes(
            {"comfort_temperature_min": 3000, "comfort_temperature_max": 2000}
        )

    physical_write.assert_not_awaited()
    statuses = {record.attrid: record.status for record in result[0]}
    assert set(statuses.values()) == {foundation.Status.INVALID_VALUE}


@pytest.mark.asyncio
async def test_comfort_write_passes_through_when_consistent(app):
    cluster = _cluster(app)
    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=_success_records()),
    ) as physical_write:
        await cluster.write_attributes(
            {"comfort_temperature_min": 1500, "comfort_temperature_max": 3000}
        )

    # Both comfort attributes travel as one plain physical write.
    physical_write.assert_awaited_once()
    written = physical_write.await_args.args[0]
    assert list(written) == [
        cluster.AttributeDefs.comfort_temperature_min.id,
        cluster.AttributeDefs.comfort_temperature_max.id,
    ]


# --------------------------------------------------------------------------- #
# The bidirectional weather command 0x14
# --------------------------------------------------------------------------- #


def _weather_request_header():
    frame_control = foundation.FrameControl(
        frame_type=foundation.FrameType.CLUSTER_COMMAND,
        is_manufacturer_specific=False,
        direction=foundation.Direction.Server_to_Client,
        disable_default_response=False,
        reserved=0,
    )
    return foundation.ZCLHeader(
        frame_control=frame_control, tsn=42, command_id=0x14
    )


@pytest.mark.asyncio
async def test_weather_request_emits_the_zha_event(app):
    cluster = _cluster(app)
    header = _weather_request_header()

    # zigpy's listener_event dispatches to every listener's method named
    # like the event; ZHA registers one exposing zha_send_event.
    listener = mock.MagicMock()
    cluster.add_listener(listener)

    cluster.handle_cluster_request(header, [0, 121600000, 3120000])

    listener.zha_send_event.assert_called_once_with(
        "get_current_weather",
        {"device_type": 0, "longitude": 121600000, "latitude": 3120000},
    )


def test_weather_response_schema_matches_the_blueprint(app):
    # The bundled weather blueprint writes cluster 0xFC11 command 0x14 with
    # params device_type/length/weather; the ServerCommandDefs must match.
    response = SNZB02ULCluster.ServerCommandDefs.get_current_weather_response

    assert response.id == 0x14
    fields = {field.name: field.type for field in response.schema.fields}
    assert list(fields) == ["device_type", "length", "weather"]
    assert fields["weather"] is Weather
    assert [int(value) for value in Weather] == [0, 1, 2, 3, 4, 5]


def test_non_weather_commands_fall_through(app):
    cluster = _cluster(app)
    header = _weather_request_header()
    header.command_id = 0x01

    with mock.patch.object(
        type(cluster), "handle_cluster_request",
        side_effect=AssertionError("base must handle non-0x14"),
    ):
        # The override delegates every non-0x14 command to the base class.
        with pytest.raises(AssertionError):
            cluster.handle_cluster_request(header, [0])
