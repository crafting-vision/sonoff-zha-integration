"""TP-WGZBA quirk: registration, mode remap, temporary mode, encoders.

The protocol semantics are the knowledge-base version (see the quirk
module's docstring for the provenance). The assertions lock:

- registration/resolution with both cluster overrides in place;
- the system-mode remap: the device's Schedule/Manual modes surface as
  Heat in the standard thermostat cluster (and Heat writes go back as
  Manual), with the real mode mirrored on the private cluster;
- the temporary-mode command 0x11: Exit as a single 0x00 byte,
  Boost/Timer as mode + little-endian uint32 duration seconds +
  little-endian int16 target x0.01, driven through the UI entities;
- the packed vendor payloads: the threshold struct (little-endian int16
  pair), the time-period struct (uint16 pair), the relay-output bitmap
  and the remote-attribute-linkage array (select + external temperature);
- the NTC sentinel codes decoding to None/idle and valid codes to
  normal, the open-window TLV decode, and the reporting remap
  (device_work_mode -> 0x0018, NTC -> 0x6031, open-window -> 0x6030);
- the weekly-schedule UI: time snapping to 30-minute steps, NULL-tail
  validation and the plan build.
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_tp_wgzba
from sonoff_tp_wgzba import (
    SonoffTPWGZBAPrivateCluster,
    SonoffTPWGZBAThermostatCluster,
    TemporaryModeUiAction,
    TPWGZBASystemMode,
)
from zigpy.zcl import ReportingConfig
from zigpy.zcl.clusters.hvac import Thermostat

_PRIVATE = SonoffTPWGZBAPrivateCluster
_THERMO = SonoffTPWGZBAThermostatCluster
_encode_time_period = _PRIVATE._encode_time_period
_encode_threshold_pair = _PRIVATE._encode_threshold_pair
_decode_time_period = _PRIVATE._decode_time_period
_decode_threshold_pair = _PRIVATE._decode_threshold_pair
_decode_hvac_message_open_window_state = (
    _PRIVATE._decode_hvac_message_open_window_state
)
_decode_ntc_current_temperature = _PRIVATE._decode_ntc_current_temperature
_encode_remote_attribute_linkage = _PRIVATE._encode_remote_attribute_linkage


def _resolved(app):
    return resolve_zigpy_device(app, model="TP-WGZBA")


def _private(app):
    return _resolved(app).endpoints[1].sonoff_private


def _thermostat(app):
    return _resolved(app).endpoints[1].thermostat


# --------------------------------------------------------------------------- #
# Registration and cluster overrides
# --------------------------------------------------------------------------- #


def test_quirk_registered_and_wins():
    assert sonoff_tp_wgzba.REGISTRY_ENTRY is not None
    assert sonoff_tp_wgzba.BUILTIN_ENTRY is None
    assert sonoff_tp_wgzba.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = _resolved(app)

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_tp_wgzba.REGISTRY_ENTRY
    )
    assert isinstance(_private(app), SonoffTPWGZBAPrivateCluster)
    assert isinstance(_thermostat(app), SonoffTPWGZBAThermostatCluster)


def test_entity_platforms_match_the_knowledge_base_package():
    entities = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_tp_wgzba.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    assert entities["device_work_mode"] == "select"
    assert entities["device_work_mode_state"] == "sensor"
    assert entities["child_lock"] == "switch"
    assert entities["bluetooth_pairing_request"] == "switch"
    assert entities["window_opening_detection"] == "switch"
    assert entities["local_temperature_calibration"] == "number"
    assert entities["frost_proof_temperature"] == "number"
    assert entities["external_temperature_sensor"] == "switch"
    assert entities["external_temperature_input"] == "number"
    assert entities["schedule_apply"] == "button"
    assert entities["schedule_fetch"] == "button"
    assert entities["schedule_group"] == "select"
    assert entities["schedule_operating_day"] == "select"
    assert entities["schedule_period_1_time"] == "select"
    assert entities["schedule_period_1_temp"] == "number"
    assert entities["heating_low_threshold"] == "number"
    assert entities["heating_high_threshold"] == "number"
    assert entities["radar_enable"] == "switch"
    assert entities["radar_sensitivity_level"] == "select"
    assert entities["relay_heating_contact_type"] == "select"
    assert entities["factory_reset"] == "button"
    assert entities["override_apply"] == "button"
    assert entities["override_exit"] == "button"
    assert entities["override_mode"] == "select"
    assert entities["override_mode_state"] == "sensor"
    assert entities["open_window_state"] == "sensor"
    assert entities["ntc_temperature"] == "sensor"


def test_default_entities_suppressed():
    filters = (
        sonoff_tp_wgzba.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.disabled_default_entities
    )
    assert {
        (f.cluster_id, f.unique_id_suffix)
        for f in filters
        if f.cluster_id == Thermostat.cluster_id
    } == {
        (Thermostat.cluster_id, "local_temperature_calibration"),
        (Thermostat.cluster_id, "min_heat_setpoint_limit"),
        (Thermostat.cluster_id, "max_heat_setpoint_limit"),
    }


# --------------------------------------------------------------------------- #
# System-mode remap
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("device_mode", "ha_mode"),
    [
        (TPWGZBASystemMode.Off, Thermostat.SystemMode.Off),
        (TPWGZBASystemMode.Schedule, Thermostat.SystemMode.Heat),
        (TPWGZBASystemMode.Manual, Thermostat.SystemMode.Heat),
    ],
)
def test_device_modes_surface_as_standard_modes(device_mode, ha_mode):
    assert _THERMO._system_mode_to_ha(device_mode) == ha_mode


@pytest.mark.parametrize(
    ("ha_mode", "device_mode"),
    [
        (Thermostat.SystemMode.Off, TPWGZBASystemMode.Off),
        (Thermostat.SystemMode.Heat, TPWGZBASystemMode.Manual),
    ],
)
def test_heat_writes_go_back_as_manual(ha_mode, device_mode):
    assert _THERMO._system_mode_to_device(ha_mode) == device_mode


def test_system_mode_report_mirrors_to_the_private_cluster(app):
    resolved = _resolved(app)
    thermostat = resolved.endpoints[1].thermostat
    private = resolved.endpoints[1].sonoff_private

    thermostat._update_attribute(Thermostat.AttributeDefs.system_mode.id, 0x04)

    # HA cache holds the remapped standard value...
    assert thermostat.get("system_mode") == Thermostat.SystemMode.Heat
    # ...and the private cluster mirrors the real device mode.
    assert private.get("tp_wgzba_ui_system_mode") == TPWGZBASystemMode.Manual
    assert private.get("device_work_mode") is not None


@pytest.mark.asyncio
async def test_thermostat_write_normalizes_modes(app):
    thermostat = _thermostat(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        # ZCL Heat is 0x04 — the value HA writes for "heat".
        await thermostat.write_attributes(
            {"system_mode": int(Thermostat.SystemMode.Heat)}
        )

    # HA Heat travels to the device as the TP-WGZBA's Manual (0x04) —
    # keyed by the same attribute name the caller wrote.
    written = physical_write.await_args.args[0]
    assert written["system_mode"] == 0x04


@pytest.mark.asyncio
async def test_thermostat_write_passes_off_through(app):
    thermostat = _thermostat(app)

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await thermostat.write_attributes(
            {"system_mode": int(Thermostat.SystemMode.Off)}
        )

    written = physical_write.await_args.args[0]
    # Off stays Off on the device side.
    assert written["system_mode"] == 0x00


# --------------------------------------------------------------------------- #
# The temporary-mode command 0x11
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_temporary_mode_exit_is_a_single_zero_byte(app):
    private = _private(app)

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await private.exit_temporary_mode()

    command.assert_awaited_once()
    assert command.await_args.args == (0x11, b"\x00")


@pytest.mark.asyncio
async def test_boost_command_payload_is_mode_duration_target(app):
    private = _private(app)

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await private.set_boost(3600, 30.0)

    command.assert_awaited_once()
    payload = command.await_args.args[1]
    assert payload[0] == 0x01  # Boost
    assert payload[1:5] == (3600).to_bytes(4, "little")
    assert payload[5:7] == (3000).to_bytes(2, "little", signed=True)


@pytest.mark.asyncio
async def test_timer_command_payload_is_mode_duration_target(app):
    private = _private(app)

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await private.set_timer(1800, 20.5)

    payload = command.await_args.args[1]
    assert payload[0] == 0x02  # Timer
    assert payload[1:5] == (1800).to_bytes(4, "little")
    assert payload[5:7] == (2050).to_bytes(2, "little", signed=True)


@pytest.mark.asyncio
async def test_ui_apply_sends_the_staged_boost(app):
    private = _private(app)

    await private.write_attributes(
        {
            "temporary_mode_ui_action": TemporaryModeUiAction.Boost,
            "temporary_mode_ui_duration_minutes": 60,
        }
    )

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await private.command(0x80)  # temporary_mode_ui_apply

    command.assert_awaited_once()
    assert command.await_args.args[0] == 0x11
    payload = command.await_args.args[1]
    assert payload[0] == 0x01
    # 60 minutes staged -> 3600 seconds little-endian.
    assert payload[1:5] == (3600).to_bytes(4, "little")
    # Boost target is the fixed 30.00 C.
    assert payload[5:7] == (3000).to_bytes(2, "little", signed=True)


# --------------------------------------------------------------------------- #
# Packed vendor payloads
# --------------------------------------------------------------------------- #


def test_threshold_pair_round_trip():
    raw = _encode_threshold_pair(-150, 220)
    # ZCL struct header (2 items) + int16 little-endian pair.
    assert raw == bytes([0x02, 0x00, 0x29, 0x6A, 0xFF, 0x29, 0xDC, 0x00])
    assert _decode_threshold_pair(raw) == (-150, 220)


def test_time_period_round_trip():
    raw = _encode_time_period(1320, 60)
    assert raw == bytes([0x02, 0x00, 0x21, 0x28, 0x05, 0x21, 0x3C, 0x00])
    assert _decode_time_period(raw) == (1320, 60)


def test_malformed_structs_fall_back_to_defaults():
    assert _decode_threshold_pair(b"\x01") == (-200, 200)
    assert _decode_time_period(b"\x00") == (0, 0)


def test_relay_output_bitmap_encoding():
    assert SonoffTPWGZBAPrivateCluster._encode_relay_output_type(0, 1) == 0x02
    assert SonoffTPWGZBAPrivateCluster._decode_relay_output_type(0x03) == (1, 1)


def test_remote_attribute_linkage_encoding():
    raw = _encode_remote_attribute_linkage(1, 2050)
    assert raw == bytes([0x01, 0x01, 0x00, 0x01, 0x03, 0x01]) + (
        2050
    ).to_bytes(2, "little", signed=True)


def test_open_window_tlv_decode():
    from sonoff_tp_wgzba import HvacMessageOpenWindowState

    # ZCL array header (uint8, 3 elements) + T=0 L=1 V=1 -> open.
    assert _decode_hvac_message_open_window_state(
        bytes([0x20, 0x03, 0x00, 0x00, 0x01, 0x01])
    ) == HvacMessageOpenWindowState.open
    assert _decode_hvac_message_open_window_state(
        bytes([0x20, 0x03, 0x00, 0x00, 0x01, 0x00])
    ) == HvacMessageOpenWindowState.closed
    assert (
        _decode_hvac_message_open_window_state(b"")
        == HvacMessageOpenWindowState.closed
    )


@pytest.mark.parametrize(
    "raw",
    [-32768, -32512, -32256, -32000, -27316],
)
def test_ntc_sentinel_codes_are_idle(raw):
    from sonoff_tp_wgzba import NtcCurrentTemperatureState

    temperature, state = _decode_ntc_current_temperature(raw)
    assert temperature is None
    assert state == NtcCurrentTemperatureState.idle


def test_ntc_valid_code_is_normal():
    from sonoff_tp_wgzba import NtcCurrentTemperatureState

    temperature, state = _decode_ntc_current_temperature(2350)
    assert temperature == 2350
    assert state == NtcCurrentTemperatureState.normal


# --------------------------------------------------------------------------- #
# Reporting remap
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_reporting_remaps_virtual_attrs_to_real_ones(app):
    private = _private(app)

    with mock.patch(
        "zigpy.zcl.Cluster.configure_reporting_multiple",
        new=mock.AsyncMock(return_value={}),
    ) as base_call:
        await private.configure_reporting_multiple(
            {
                private.AttributeDefs.device_work_mode: ReportingConfig(30, 900, 1),
                private.AttributeDefs.current_ntc_temperature: ReportingConfig(
                    30, 900, 1
                ),
                private.AttributeDefs.hvac_message_open_window_state: (
                    ReportingConfig(30, 900, 1)
                ),
                private.AttributeDefs.child_lock: ReportingConfig(30, 900, 1),
            }
        )

    forwarded = base_call.await_args.args[0]
    # The virtual attributes are re-keyed to their real source attributes...
    assert set(forwarded) == {
        private.AttributeDefs.device_work_mode_source,
        private.AttributeDefs.current_ntc_temperature_raw,
        private.AttributeDefs.hvac_message_notification,
        private.AttributeDefs.child_lock,
    }


@pytest.mark.asyncio
async def test_thermostat_skips_local_temperature_reporting(app):
    thermostat = _thermostat(app)

    with mock.patch(
        "zigpy.zcl.Cluster.configure_reporting_multiple",
        new=mock.AsyncMock(return_value={}),
    ) as base_call:
        await thermostat.configure_reporting_multiple(
            {
                Thermostat.AttributeDefs.local_temperature: ReportingConfig(
                    10, 900, 50
                ),
                Thermostat.AttributeDefs.occupied_heating_setpoint: ReportingConfig(
                    10, 900, 50
                ),
            }
        )

    forwarded = base_call.await_args.args[0]
    # local_temperature is never configured on this device; the setpoint is.
    assert set(forwarded) == {Thermostat.AttributeDefs.occupied_heating_setpoint}


# --------------------------------------------------------------------------- #
# Weekly schedule UI validation
# --------------------------------------------------------------------------- #


def test_ui_minutes_snap_to_thirty_minute_steps(app):
    private = _private(app)

    assert (
        private._normalize_weekly_schedule_ui_minute(37) == 30
    )
    assert (
        private._normalize_weekly_schedule_ui_minute(53) == 60
    )
    assert (
        private._normalize_weekly_schedule_ui_minute(0xFFFF) == 0xFFFF
    )


@pytest.mark.asyncio
async def test_weekly_schedule_ui_rejects_time_after_null(app):
    private = _private(app)

    with pytest.raises(ValueError, match="after NULL must also be NULL"):
        await private.write_attributes(
            {
                "weekly_schedule_ui_time2": 0xFFFF,
                "weekly_schedule_ui_time3": 360,
            }
        )


@pytest.mark.asyncio
async def test_weekly_schedule_ui_first_slot_is_locked_to_midnight(app):
    private = _private(app)

    await private.write_attributes({"weekly_schedule_ui_time1": 120})

    # The first slot is always 00:00 regardless of what was written.
    assert private.get("weekly_schedule_ui_time1") == 0
