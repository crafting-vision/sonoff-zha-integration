"""Hydro ONE / ONE Lite quirk (SWV-ZFU / ZFE / ZNU / ZNE): two treatments.

The protocol semantics are the knowledge-base version (see the quirk
module's docstring for the provenance and the Hydro-series source
selection). The assertions lock:

- the multi-model registration: the flow-meter treatment (SWV-ZFU/ZFE)
  and the duration-only treatment (SWV-ZNU/ZNE) as two distinct
  registry entries, both winning resolution;
- the entity differences the knowledge base deliberately makes: the ONE
  has the volume sensor, the amount/unit/failsafe manual-irrigation
  entities and the volume schedule mode; the ONE Lite has none of those
  (no flow meter) and only a duration/duration-with-interval schedule
  mode;
- byte-exact encoders shared with the Hydro DUO protocol: the 12-byte
  single-irrigation aggregate (big-endian), the 28-byte plan payload;
- the duration-only treatment writing only the duration portion and
  the plan editor rejecting volume mode;
- the manual rain delay (command 0x08, big-endian end timestamp);
- the valve-state bitmap sensors.
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_hydro_one
from sonoff_hydro_one import (
    CustomSonoffCluster,
    IrrigationPlan,
    IrrigationPlanRepeat,
    SingleIrrigationMode,
    SingleIrrigationState,
    SonoffDurationOnlyIrrigationPlanConfigCluster,
    SonoffDurationOnlySingleIrrigationConfigCluster,
    SonoffIrrigationPlanConfigCluster,
    SonoffManualRainDelayConfigCluster,
    SonoffSingleIrrigationConfigCluster,
    ValveState,
    encode_irrigation_plan_payload,
    encode_single_irrigation_payload,
)
from zigpy.zcl import foundation

FULL_MODELS = ("SWV-ZFU", "SWV-ZFE")
LITE_MODELS = ("SWV-ZNU", "SWV-ZNE")


def _resolved(app, model="SWV-ZFU"):
    return resolve_zigpy_device(app, model=model)


# --------------------------------------------------------------------------- #
# Registration: two treatments, four models
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("model", FULL_MODELS + LITE_MODELS)
def test_every_model_is_registered_and_wins(app, model):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model=model)

    assert sonoff_hydro_one.REGISTRY_ENTRIES[model] is not None
    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_hydro_one.REGISTRY_ENTRIES[model]
    )
    assert sonoff_hydro_one.quirk_is_effective(model) is True


def test_two_entries_cover_the_two_treatments():
    full = sonoff_hydro_one.REGISTRY_ENTRIES["SWV-ZFU"]
    lite = sonoff_hydro_one.REGISTRY_ENTRIES["SWV-ZNU"]
    assert full is not lite
    assert sonoff_hydro_one.REGISTRY_ENTRIES["SWV-ZFE"] is full
    assert sonoff_hydro_one.REGISTRY_ENTRIES["SWV-ZNE"] is lite


def test_state_reader_sees_all_four_models():
    import importlib.util
    import pathlib
    import sys

    spec = importlib.util.spec_from_file_location(
        "_sonoff_zha_logic_one",
        pathlib.Path(__file__).parents[1]
        / "custom_components/sonoff_zha/quirk_check_logic.py",
    )
    logic = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = logic
    spec.loader.exec_module(logic)

    states = logic.module_quirk_states(sonoff_hydro_one)
    assert {state.model_info[1] for state in states} == set(
        FULL_MODELS + LITE_MODELS
    )
    assert all(state.effective for state in states)
    assert all(state.builtin_entry is None for state in states)


# --------------------------------------------------------------------------- #
# Cluster replacement and local config clusters
# --------------------------------------------------------------------------- #


def test_full_treatment_local_clusters(app):
    endpoint = _resolved(app).endpoints[1]

    assert isinstance(endpoint.in_clusters[0xFC11], CustomSonoffCluster)
    assert isinstance(
        endpoint.sonoff_single_irrigation_config,
        SonoffSingleIrrigationConfigCluster,
    )
    assert isinstance(
        endpoint.sonoff_irrigation_plan_config, SonoffIrrigationPlanConfigCluster
    )
    assert isinstance(
        endpoint.sonoff_manual_rain_delay_config, SonoffManualRainDelayConfigCluster
    )


def test_duration_only_treatment_local_clusters(app):
    endpoint = _resolved(app, "SWV-ZNU").endpoints[1]

    assert isinstance(
        endpoint.sonoff_single_irrigation_config,
        SonoffDurationOnlySingleIrrigationConfigCluster,
    )
    assert isinstance(
        endpoint.sonoff_irrigation_plan_config,
        SonoffDurationOnlyIrrigationPlanConfigCluster,
    )
    assert isinstance(
        endpoint.sonoff_manual_rain_delay_config, SonoffManualRainDelayConfigCluster
    )


def _entities(model):
    return {
        m.translation_key: m
        for m in sonoff_hydro_one.REGISTRY_ENTRIES[model]
        .zha_device_factory.quirk_definition.entity_metadata
    }


def test_entity_platforms_match_the_knowledge_base_package():
    entities = {
        key: m.entity_platform.value for key, m in _entities("SWV-ZFU").items()
    }

    assert entities["child_lock"] == "switch"
    assert entities["manual_irrigation_amount_unit"] == "select"
    assert entities["manual_single_irrigation_mode"] == "select"
    assert entities["manual_single_irrigation_total_duration"] == "number"
    assert entities["manual_single_irrigation_amount"] == "number"
    assert entities["manual_single_irrigation_fail_safe_duration"] == "number"
    assert entities["manual_rain_delay_hours"] == "number"
    assert entities["manual_rain_delay_timezone_offset"] == "number"
    assert entities["manual_rain_delay_set"] == "button"
    assert entities["manual_rain_delay_clear"] == "button"
    assert entities["schedule_irrigation_plan_index"] == "number"
    assert entities["schedule_irrigation_mode"] == "select"
    assert entities["schedule_irrigation_plan_repeat_mode"] == "select"
    assert entities["schedule_irrigation_plan_set"] == "button"
    assert entities["schedule_irrigation_plan_remove"] == "button"
    assert entities["schedule_seasonal_adjustment_january"] == "number"
    assert entities["water_leak"] == "binary_sensor"
    assert entities["Water depletion"] == "binary_sensor"
    assert entities["water_usage_duration"] == "sensor"
    assert entities["water_usage_volume"] == "sensor"


def test_lite_drops_the_flow_meter_entities():
    lite = set(_entities("SWV-ZNU"))
    full = set(_entities("SWV-ZFU"))

    # The flow-meter-only entities exist on the full treatment only.
    assert {"water_usage_volume", "manual_irrigation_amount_unit",
            "manual_single_irrigation_amount",
            "manual_single_irrigation_fail_safe_duration",
            "schedule_irrigation_amount",
            "schedule_irrigation_fail_safe_duration"} <= full
    assert not ({"water_usage_volume", "manual_irrigation_amount_unit",
                 "manual_single_irrigation_amount",
                 "manual_single_irrigation_fail_safe_duration",
                 "schedule_irrigation_amount",
                 "schedule_irrigation_fail_safe_duration"} & lite)
    # The shared settings exist on both.
    assert {"child_lock", "manual_rain_delay_hours",
            "schedule_irrigation_plan_index"} <= lite


def test_lite_schedule_mode_is_duration_only():
    full_mode = _entities("SWV-ZFU")["schedule_irrigation_mode"]
    lite_mode = _entities("SWV-ZNU")["schedule_irrigation_mode"]

    # The knowledge base exposes the full 3-mode enum on the ONE and the
    # duration-only 2-mode enum on the ONE Lite.
    assert {m.name for m in full_mode.enum} == {"Duration", "Volume",
                                                "Duration_With_Interval"}
    assert {m.name for m in lite_mode.enum} == {"Duration", "Duration_With_Interval"}


# --------------------------------------------------------------------------- #
# Byte-exact encoders (shared with the DUO protocol)
# --------------------------------------------------------------------------- #


def test_single_irrigation_payload_is_big_endian_12_bytes():
    # Bytes sent = the knowledge-base original's bytes: zb_amount_unit
    # goes straight into payload byte 7 (the original script has no
    # translation; its liter default is 0x01). KNOWN DIFFERENCE with Z2M
    # (kept as the original per the owner's first-version decision): Z2M
    # reads byte 7 with the irrigation mapping (0 = US gallon, 1 =
    # liter) and packs the user's translated unit selection here.
    state = SingleIrrigationState(
        irrigation_mode=SingleIrrigationMode.Duration,
        total_duration_min=10,
        zb_amount_unit=0,
        amount=0,
        fail_safe_duration_min=0,
    )
    assert encode_single_irrigation_payload(state) == bytes(
        [0x00, 0x00, 0x0A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
    )

    volume = SingleIrrigationState(
        irrigation_mode=SingleIrrigationMode.Volume,
        total_duration_min=0,
        zb_amount_unit=0x01,  # payload liter
        amount=30,
        fail_safe_duration_min=10,
    )
    assert encode_single_irrigation_payload(volume) == bytes(
        [0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x1E, 0x00, 0x0A]
    )


def test_irrigation_plan_payload_is_28_bytes():
    plan = IrrigationPlan(
        index=2,
        enabled=1,
        enable_datetime=0x01020304,
        irrigation_mode=SingleIrrigationMode.Volume,
        start_datetime=0,
        total_duration_min=0,
        duration_min=0,
        interval_duration_min=0,
        amount_unit=0x02,  # 0x5021 imperial gallon
        amount=100,
        fail_safe_duration_min=60,
        create_datetime=0x05060708,
        repeat_mode=IrrigationPlanRepeat.Odd_Day,
        repeat_value=0,
    )
    payload = encode_irrigation_plan_payload(plan)
    assert len(payload) == 28
    assert payload[0] == 2
    assert payload[2] == 0x00  # Odd_Day loop
    assert payload[8] == 0x01  # Volume mode
    # Imperial gallon is 2 in both mappings, so the raw state code and
    # Z2M's translated code coincide on the wire here.
    assert payload[19] == 0x02  # the state's raw unit code
    assert payload[20:22] == (100).to_bytes(2, "big")


@pytest.mark.parametrize("amount_unit", [0x00, 0x01, 0x02])
def test_plan_payload_unit_byte_is_the_knowledge_base_original(amount_unit):
    # Bytes sent = the knowledge-base original's bytes: _current_water_
    # flow_unit's 0x5021 code goes straight into plan payload byte 19
    # (the original script has no translation). KNOWN DIFFERENCE with
    # Z2M, kept as the original per the owner's first-version decision:
    # Z2M packs byte 19 with the irrigation mapping (0 = US gallon,
    # 1 = liter, 2 = imperial gallon; sonoff.ts lines 305-320,
    # 6211-6216), so its liter byte is 0x01 where this module sends the
    # raw state code.
    plan = IrrigationPlan(
        amount_unit=amount_unit,
        amount=100,
        fail_safe_duration_min=60,
        repeat_mode=IrrigationPlanRepeat.Odd_Day,
        repeat_value=0,
    )
    assert encode_irrigation_plan_payload(plan)[19] == amount_unit


def test_duration_only_plan_unit_placeholder_encodes_liter(app):
    # The duration-only override returns the original's fixed payload
    # code 0x01, which lands in plan byte 19 unchanged — the
    # knowledge-base original's wire byte.
    resolved = _resolved(app, "SWV-ZNU")
    plan_cluster = resolved.endpoints[1].sonoff_irrigation_plan_config

    plan = plan_cluster._plan_from_current_config()
    assert encode_irrigation_plan_payload(plan)[19] == 0x01


def test_interval_repeat_requires_1_to_30_days():
    plan = IrrigationPlan(repeat_mode=IrrigationPlanRepeat.Interval, repeat_value=0)

    with pytest.raises(ValueError, match="1 and 30 days"):
        encode_irrigation_plan_payload(plan)


# --------------------------------------------------------------------------- #
# The full manual-irrigation merge and the duration-only variant
# --------------------------------------------------------------------------- #


def _transport_write_mock():
    """Intercept at the transport-facing base: returns write success."""
    return mock.patch(
        "zigpy.zcl.Cluster._write_attributes",
        new=mock.AsyncMock(
            return_value=[[foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS
            )]]
        ),
    )


def _record_payload(record):
    """Extract the raw single-irrigation bytes from a write record.

    The full treatment wraps the payload in a nested ZCL array
    (Array(array) -> Array(uint8) -> bytes); the duration-only treatment
    writes the flattened list.
    """
    value = record.value.value
    while isinstance(value, foundation.Array):
        value = value.value
    return bytes(int(item) for item in value)


@pytest.mark.asyncio
async def test_full_local_write_merges_into_the_aggregate(app):
    resolved = _resolved(app)
    local = resolved.endpoints[1].sonoff_single_irrigation_config
    cluster = resolved.endpoints[1].sonoff_cluster

    with _transport_write_mock() as physical_write:
        await local.write_attributes({"total_duration_min": 20})

    physical_write.assert_awaited_once()
    records = physical_write.await_args.args[0]
    assert len(records) == 1
    record = records[0]
    assert record.attrid == cluster.AttributeDefs.single_irrigation_set.id
    # The explicit array type travels with the payload.
    assert int(record.value.type) == int(foundation.DataTypeId.array)
    # Byte 7 is the amount unit: the knowledge-base ONE script's
    # SINGLE_IRRIGATION_ZB_AMOUNT_UNIT_LITER is 0x01 (the DUO script uses
    # 0x00) — kept verbatim and locked here.
    assert _record_payload(record) == bytes(
        [0x00, 0x00, 20, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00]
    )
    assert local.get("total_duration_min") == 20


@pytest.mark.asyncio
async def test_duration_only_write_keeps_volume_fields_zero(app):
    resolved = _resolved(app, "SWV-ZNU")
    local = resolved.endpoints[1].sonoff_single_irrigation_config
    cluster = resolved.endpoints[1].sonoff_cluster

    with _transport_write_mock() as physical_write:
        await local.write_attributes({"total_duration_min": 15})

    physical_write.assert_awaited_once()
    record = physical_write.await_args.args[0][0]
    assert record.attrid == cluster.AttributeDefs.single_irrigation_set.id
    # Duration 15, duration mode: amount and failsafe zeroed; the unit
    # byte carries the knowledge-base ONE-script Liter constant 0x01.
    assert _record_payload(record) == bytes(
        [0x00, 0x00, 15, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00]
    )


@pytest.mark.asyncio
async def test_duration_mode_rejects_amount_write(app):
    resolved = _resolved(app)
    local = resolved.endpoints[1].sonoff_single_irrigation_config

    with pytest.raises(ValueError, match="only configurable in volume mode"):
        await local.write_attributes({"amount": 40})


@pytest.mark.asyncio
async def test_lite_plan_editor_rewrites_volume_mode_to_duration(app):
    resolved = _resolved(app, "SWV-ZNU")
    plan = resolved.endpoints[1].sonoff_irrigation_plan_config

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await plan.write_attributes({"plan_irrigation_mode": 1, "apply_plan": 1})

    # The apply went out through private command 0x06...
    command.assert_awaited_once()
    assert command.await_args.args[0] == 0x06
    payload = bytes(command.await_args.kwargs["payload"])
    # ...and the duration-only editor rewrote the Volume selection (0x01)
    # to Duration (0x00) at the plan payload's mode byte.
    assert payload[8] == 0x00


# --------------------------------------------------------------------------- #
# The rain-delay command and the valve-state sensors
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_rain_delay_apply_sends_command_0x08(app):
    resolved = _resolved(app)
    delay = resolved.endpoints[1].sonoff_manual_rain_delay_config

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await delay.write_attributes({"delay_hours": 48, "apply_delay": 1})

    command.assert_awaited_once()
    assert command.await_args.args[0] == 0x08
    payload = bytes(command.await_args.kwargs["payload"])
    assert len(payload) == 4


@pytest.mark.asyncio
async def test_rain_delay_clear_sends_zero(app):
    resolved = _resolved(app, "SWV-ZNE")
    delay = resolved.endpoints[1].sonoff_manual_rain_delay_config

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await delay.write_attributes({"clear_delay": 1})

    command.assert_awaited_once()
    assert bytes(command.await_args.kwargs["payload"]) == b"\x00\x00\x00\x00"


def test_valve_state_bitmap():
    assert int(ValveState.Water_Leakage) == 0x02
    assert int(ValveState.Water_Shortage) == 0x01
    assert int(ValveState.Water_Shortage_Channel_2) == 0x10


def test_valve_state_sensors_decode_the_bitmap():
    by_key = _entities("SWV-ZFU")

    leak = by_key["water_leak"]
    assert leak.attribute_converter(0x02) == ValveState.Water_Leakage
    assert not leak.attribute_converter(0x01)

    shortage = by_key["Water depletion"]
    assert shortage.attribute_converter(0x01)
    assert shortage.attribute_converter(0x10)
    assert not shortage.attribute_converter(0x02)
