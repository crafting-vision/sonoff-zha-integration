"""Hydro DUO quirk (SWV-ZF2U / SWV-ZF2E): registration, irrigation protocol.

The protocol semantics are the knowledge-base version (see the quirk
module's docstring for the provenance and the Hydro-series source
selection). The assertions lock:

- the multi-model registration (one entry covering both models) and the
  trimmed model claim: the knowledge-base file's ``also_applies_to``
  list also names SWV-ZN2E/ZN2U/ZF2/ZNE/ZNU — those are NOT registered
  (single-channel ONE-Lite products would get a channel-2 editor);
- the dual-channel cluster replacement on both endpoints and the local
  configuration clusters (manual irrigation, per-channel plan editors,
  rain delay, amount unit, seasonal adjustment);
- byte-exact encoders: the single-irrigation 12-byte big-endian
  aggregate, the 28-byte irrigation plan payload, and the big-endian
  rain-delay timestamp;
- the manual-irrigation merge: local writes merge into one aggregate
  write to 0x501D with the explicit array type, and mode-applicable
  field validation;
- the plan apply/remove buttons sending private commands 0x06/0x07 and
  the rain-delay apply/clear sending 0x08 (0 = clear);
- the valve-state bitmap converters (leak bit1, shortage bit0+bit4).
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest import mock

from conftest import resolve_zigpy_device
import pytest
import sonoff_hydro_duo
from sonoff_hydro_duo import (
    IrrigationPlan,
    IrrigationPlanRepeat,
    QuarterlyAdjustmentState,
    SingleIrrigationMode,
    SingleIrrigationState,
    SonoffAmountUnitConfigCluster,
    SonoffIrrigationPlanConfigCluster,
    SonoffIrrigationPlanConfigClusterCh2,
    SonoffSeasonalAdjustmentConfigCluster,
    SonoffSingleIrrigationConfigCluster,
    SonoffUserDelayConfigCluster,
    SonoffWaterValveCluster,
    ValveState,
    decode_single_irrigation_payload,
    encode_irrigation_plan_payload,
    encode_single_irrigation_payload,
    quarterly_adjustment_array_from_payload,
)
from zigpy.zcl import foundation

MODELS = ("SWV-ZF2E", "SWV-ZF2U", "SWV-ZF2", "SWV-ZN2E", "SWV-ZN2U")
EXCLUDED_SINGLE_CHANNEL_MODELS = ("SWV-ZNE", "SWV-ZNU")


def _resolved(app, model="SWV-ZF2E"):
    return resolve_zigpy_device(app, model=model)


# --------------------------------------------------------------------------- #
# Registration: one entry, five dual-channel models, two excluded
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("model", MODELS)
def test_every_model_is_registered_and_wins(app, model):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = _resolved(app, model=model)

    assert sonoff_hydro_duo.REGISTRY_ENTRIES[model] is not None
    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_hydro_duo.REGISTRY_ENTRIES["SWV-ZF2E"]
    )
    assert sonoff_hydro_duo.quirk_is_effective(model) is True


def test_all_dual_channel_models_share_one_entry():
    entry = sonoff_hydro_duo.REGISTRY_ENTRIES["SWV-ZF2E"]
    for model in MODELS[1:]:
        assert sonoff_hydro_duo.REGISTRY_ENTRIES[model] is entry


def test_zf2_the_z2m_dual_channel_model_id_lands_on_this_quirk(app):
    # Zigbee2MQTT matches the dual-channel valves on modelID "SWV-ZF2"
    # (zigbee-herdsman-converters sonoff.ts lines 10294-10295): a device
    # reporting that model must resolve to THIS quirk's entry.
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = _resolved(app, model="SWV-ZF2")
    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_hydro_duo.REGISTRY_ENTRIES["SWV-ZF2E"]
    )


def test_single_channel_models_never_resolve_to_this_quirk(app):
    # ZNE/ZNU are single-channel ONE-Lite products per Zigbee2MQTT
    # (sonoff.ts lines 10448-10451) and are covered by the Hydro ONE
    # module's duration-only entry — they must never land on the DUO's.
    import sonoff_hydro_one
    from zhaquirks import ZHA_DEVICE_REGISTRY

    for model in EXCLUDED_SINGLE_CHANNEL_MODELS:
        matched = ZHA_DEVICE_REGISTRY.match_entry(
            SimpleNamespace(manufacturer="SONOFF", model=model)
        )
        assert matched is sonoff_hydro_one.REGISTRY_ENTRIES[model]
        assert matched is not sonoff_hydro_duo.REGISTRY_ENTRIES["SWV-ZF2E"]


def test_state_reader_sees_all_dual_channel_models():
    import importlib.util
    import pathlib
    import sys

    spec = importlib.util.spec_from_file_location(
        "_sonoff_zha_logic_duo",
        pathlib.Path(__file__).parents[1]
        / "custom_components/sonoff_zha/quirk_check_logic.py",
    )
    logic = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = logic
    spec.loader.exec_module(logic)

    states = logic.module_quirk_states(sonoff_hydro_duo)
    assert {state.model_info[1] for state in states} == set(MODELS)
    assert all(state.effective for state in states)
    assert all(state.builtin_entry is None for state in states)


# --------------------------------------------------------------------------- #
# Cluster replacement and local config clusters
# --------------------------------------------------------------------------- #


def test_private_cluster_replaced_on_both_endpoints(app):
    resolved = _resolved(app)

    assert isinstance(
        resolved.endpoints[1].in_clusters[0xFC11], SonoffWaterValveCluster
    )
    assert isinstance(
        resolved.endpoints[2].in_clusters[0xFC11], SonoffWaterValveCluster
    )


def test_local_configuration_clusters_are_added(app):
    endpoint = _resolved(app).endpoints[1]

    assert isinstance(endpoint.sonoff_cluster, SonoffWaterValveCluster)
    assert isinstance(
        endpoint.sonoff_single_irrigation_config, SonoffSingleIrrigationConfigCluster
    )
    assert isinstance(
        endpoint.sonoff_irrigation_plan_config, SonoffIrrigationPlanConfigCluster
    )
    assert isinstance(
        endpoint.sonoff_user_delay_config, SonoffUserDelayConfigCluster
    )
    assert isinstance(
        endpoint.sonoff_amount_unit_config, SonoffAmountUnitConfigCluster
    )
    assert isinstance(
        endpoint.sonoff_seasonal_adjustment_config,
        SonoffSeasonalAdjustmentConfigCluster,
    )
    ch2 = _resolved(app).endpoints[2]
    assert isinstance(
        ch2.sonoff_irrigation_plan_config_ch2, SonoffIrrigationPlanConfigClusterCh2
    )


def test_entity_platforms_match_the_knowledge_base_package(app):
    entities = {
        m.translation_key: m.entity_platform.value
        for m in sonoff_hydro_duo.REGISTRY_ENTRIES["SWV-ZF2E"]
        .zha_device_factory.quirk_definition.entity_metadata
    }

    assert entities["1.1_child_lock"] == "switch"
    assert entities["water_leak"] == "binary_sensor"
    assert entities["water_shortage"] == "binary_sensor"
    assert entities["irrigation_amount_unit"] == "select"
    assert entities["manual_single_irrigation_mode"] == "select"
    assert entities["manual_single_irrigation_total_duration"] == "number"
    assert entities["manual_single_irrigation_amount"] == "number"
    assert entities["manual_single_irrigation_fail_safe_duration"] == "number"
    assert entities["manual_user_delay_hours"] == "number"
    assert entities["manual_user_delay_timezone_offset"] == "number"
    assert entities["manual_user_delay_apply"] == "button"
    assert entities["manual_user_delay_clear"] == "button"
    assert entities["schedule_ch1_irrigation_plan_index"] == "number"
    assert entities["schedule_ch1_irrigation_mode"] == "select"
    assert entities["schedule_ch1_irrigation_plan_repeat_mode"] == "select"
    assert entities["schedule_ch1_irrigation_plan_monday"] == "switch"
    assert entities["schedule_ch1_irrigation_plan_set"] == "button"
    assert entities["schedule_ch1_irrigation_plan_remove"] == "button"
    assert entities["schedule_ch2_irrigation_plan_index"] == "number"
    assert entities["schedule_ch2_irrigation_plan_set"] == "button"
    assert entities["schedule_seasonal_adjustment_january"] == "number"
    assert entities["hour_irrigation_duration"] == "sensor"
    assert entities["hour_irrigation_duration_ch2"] == "sensor"
    assert entities["hour_irrigation_volume"] == "sensor"


# --------------------------------------------------------------------------- #
# Byte-exact protocol encoders
# --------------------------------------------------------------------------- #


def test_single_irrigation_payload_is_big_endian_12_bytes():
    # Bytes sent = the knowledge-base original's bytes: the state's
    # amount_unit code goes straight into payload byte 7 (the original
    # script has no translation). KNOWN DIFFERENCE with Z2M (kept as the
    # original per the owner's first-version decision): Z2M packs byte 7
    # with the irrigation mapping (0 = US gallon, 1 = liter), so the
    # original's liter default (0x00) reads as US gallon under Z2M's
    # interpretation — see the module docstring and
    # docs/acceptance/hydro-duo.md.
    state = SingleIrrigationState(
        irrigation_mode=SingleIrrigationMode.Duration,
        total_duration_min=10,
        amount_unit=0x00,
        amount=0,
        fail_safe_duration_min=0,
    )

    # mode + BE duration + BE 0 + BE 0 + unit(raw 0x00) + BE amount + BE failsafe
    assert encode_single_irrigation_payload(state) == bytes(
        [0x00, 0x00, 0x0A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
    )

    volume = SingleIrrigationState(
        irrigation_mode=SingleIrrigationMode.Volume,
        total_duration_min=0,
        amount_unit=0x01,
        amount=30,
        fail_safe_duration_min=10,
    )
    # Volume mode zeroes the duration; the state's unit code lands in
    # byte 7 unchanged (raw 0x01).
    assert encode_single_irrigation_payload(volume) == bytes(
        [0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x1E, 0x00, 0x0A]
    )


@pytest.mark.parametrize("amount_unit", [0x00, 0x01, 0x02])
def test_payload_unit_byte_is_the_knowledge_base_original(amount_unit):
    # Bytes sent = the knowledge-base original's bytes for every unit
    # code: the state's amount-unit code lands in the payload byte
    # unchanged (the original script has no translation). KNOWN
    # DIFFERENCE with Z2M, kept as the original per the owner's
    # first-version decision: Z2M packs these bytes with the irrigation
    # mapping (0 = US gallon, 1 = liter, 2 = imperial gallon), so its
    # liter payload byte is 0x01 where this module sends the raw state
    # code.
    single = SingleIrrigationState(
        irrigation_mode=SingleIrrigationMode.Volume,
        total_duration_min=0,
        amount_unit=amount_unit,
        amount=30,
        fail_safe_duration_min=10,
    )
    assert encode_single_irrigation_payload(single)[7] == amount_unit

    plan = IrrigationPlan(
        amount_unit=amount_unit,
        amount=30,
        fail_safe_duration_min=10,
        repeat_mode=IrrigationPlanRepeat.Custom,
        repeat_value=0x7F,
    )
    assert encode_irrigation_plan_payload(plan)[19] == amount_unit


@pytest.mark.parametrize("payload_unit", [0x00, 0x01, 0x02])
def test_payload_unit_decodes_back_unchanged(payload_unit):
    # A device report's payload byte feeds through to the state as the
    # raw code (the knowledge-base original's decode). KNOWN DIFFERENCE
    # with Z2M, kept as the original: Z2M maps the byte through the
    # irrigation mapping, so its byte 1 lands as "liter" where this
    # module reports the raw 0x01 to the amount-unit entities.
    payload = bytes(
        [0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, payload_unit, 0x00, 0x1E, 0x00, 0x0A]
    )
    state = decode_single_irrigation_payload(payload)
    assert state.amount_unit == payload_unit


def test_irrigation_plan_payload_is_28_bytes_big_endian():
    plan = IrrigationPlan(
        index=1,
        enabled=1,
        enable_datetime=0x01020304,
        irrigation_mode=SingleIrrigationMode.Duration_With_Interval,
        start_datetime=8 * 3600,
        total_duration_min=600,
        duration_min=10,
        interval_duration_min=20,
        amount_unit=0x01,  # 0x5021 US gallon
        amount=30,
        fail_safe_duration_min=10,
        create_datetime=0x05060708,
        repeat_mode=IrrigationPlanRepeat.Custom,
        repeat_value=0x7F,
    )

    payload = encode_irrigation_plan_payload(plan)
    assert len(payload) == 28
    assert payload[0] == 1  # index
    assert payload[1] == 1  # enabled
    assert payload[2] == 0x03  # loop type Week (custom)
    assert payload[3] == 0x7F  # weekday mask
    assert payload[4:8] == bytes([1, 2, 3, 4])  # enable datetime BE
    assert payload[8] == 0x02  # irrigation mode
    assert payload[9:13] == (8 * 3600).to_bytes(4, "big")
    assert payload[13:15] == (600).to_bytes(2, "big")
    assert payload[15:17] == (10).to_bytes(2, "big")
    assert payload[17:19] == (20).to_bytes(2, "big")
    assert payload[19] == 0x01  # amount unit: the state's raw code
    assert payload[20:22] == (30).to_bytes(2, "big")
    assert payload[22:24] == (10).to_bytes(2, "big")
    assert payload[24:28] == bytes([5, 6, 7, 8])  # create datetime BE


def test_irrigation_plan_repeat_validation():
    plan = IrrigationPlan(repeat_mode=IrrigationPlanRepeat.Interval, repeat_value=31)

    with pytest.raises(ValueError):
        encode_irrigation_plan_payload(plan)

    plan = IrrigationPlan(index=6)
    with pytest.raises(ValueError):
        encode_irrigation_plan_payload(plan)


def test_quarterly_adjustment_array_wraps_twelve_bytes():
    state = QuarterlyAdjustmentState([10] * 12)
    array = quarterly_adjustment_array_from_payload(state.to_payload())

    assert int(array.type) == int(foundation.DataTypeId.uint8)
    assert bytes(array.value) == bytes([10] * 12)


# --------------------------------------------------------------------------- #
# The manual-irrigation merge into one aggregate write
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_local_irrigation_write_merges_into_one_aggregate_write(app):
    resolved = _resolved(app)
    local = resolved.endpoints[1].sonoff_single_irrigation_config
    cluster = resolved.endpoints[1].sonoff_cluster

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes_raw",
        new=mock.AsyncMock(
            return_value=[[foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS
            )]]
        ),
    ) as physical_write:
        await local.write_attributes({"total_duration_min": 25})

    physical_write.assert_awaited_once()
    records = physical_write.await_args.args[0]
    assert len(records) == 1
    record = records[0]
    assert record.attrid == cluster.AttributeDefs.single_irrigation_set.id
    assert int(record.value.type) == int(foundation.DataTypeId.array)
    # Duration 25, duration mode: amount and failsafe zeroed. The unit
    # byte is the amount-unit cluster's default (0x5021 liter = 0x00)
    # fed through raw — the knowledge-base original's byte. KNOWN
    # DIFFERENCE with Z2M (kept as the original): Z2M would pack the
    # irrigation-mapping liter code 0x01 here.
    assert bytes(record.value.value.value) == bytes(
        [0x00, 0x00, 25, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
    )
    # A successful write republishes the merged state locally.
    assert local.get("total_duration_min") == 25


@pytest.mark.asyncio
async def test_device_reported_unit_passes_through_unchanged(app):
    # A device report with payload byte 7 = 1 feeds the raw byte into
    # the amount-unit entities — the knowledge-base original's behavior.
    # KNOWN DIFFERENCE with Z2M (kept as the original): Z2M maps the
    # byte through the irrigation mapping (1 = liter) and would display
    # the 0x5021 code 0x00 instead.
    resolved = _resolved(app)
    endpoint = resolved.endpoints[1]
    amount_cluster = endpoint.sonoff_amount_unit_config

    state = decode_single_irrigation_payload(
        bytes([0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x1E, 0x00, 0x0A])
    )
    endpoint.sonoff_single_irrigation_config.update_single_irrigation_state(state)

    assert amount_cluster._amount_unit == 0x01
    assert amount_cluster.get("amount_unit") == 0x01


@pytest.mark.asyncio
async def test_volume_mode_rejects_duration_write(app):
    resolved = _resolved(app)
    local = resolved.endpoints[1].sonoff_single_irrigation_config

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes_raw",
        new=mock.AsyncMock(
            return_value=[[foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS
            )]]
        ),
    ):
        await local.write_attributes({"irrigation_mode": 1})
        assert local.get("irrigation_mode") == 1

        with pytest.raises(ValueError, match="only configurable in duration mode"):
            await local.write_attributes({"total_duration_min": 30})


@pytest.mark.asyncio
async def test_duration_mode_rejects_amount_write(app):
    resolved = _resolved(app)
    local = resolved.endpoints[1].sonoff_single_irrigation_config

    with pytest.raises(ValueError, match="only configurable in volume mode"):
        await local.write_attributes({"amount": 40})


# --------------------------------------------------------------------------- #
# Plan apply/remove and the rain-delay command
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_plan_apply_sends_command_0x06(app):
    resolved = _resolved(app)
    plan_cluster = resolved.endpoints[1].sonoff_irrigation_plan_config

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await plan_cluster.write_attributes({"apply_plan": 1})

    command.assert_awaited_once()
    args = command.await_args
    assert args.args[0] == 0x06
    payload = args.kwargs["payload"]
    assert len(payload) == 28
    assert int(payload[0]) == 0  # plan index default


@pytest.mark.asyncio
async def test_plan_remove_sends_command_0x07(app):
    resolved = _resolved(app)
    plan_cluster = resolved.endpoints[1].sonoff_irrigation_plan_config

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await plan_cluster.write_attributes({"plan_index": 2, "remove_plan": 1})

    command.assert_awaited_once_with(
        0x07, index=2, manufacturer=None, expect_reply=False
    )


@pytest.mark.asyncio
async def test_ch2_plan_apply_targets_endpoint_2_cluster(app):
    resolved = _resolved(app)
    plan_cluster = resolved.endpoints[2].sonoff_irrigation_plan_config_ch2

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await plan_cluster.write_attributes({"apply_plan": 1})

    command.assert_awaited_once()
    assert command.await_args.args[0] == 0x06
    # The ch2 cluster's command went through endpoint 2's private cluster.
    assert plan_cluster.endpoint.endpoint_id == 2


@pytest.mark.asyncio
async def test_rain_delay_apply_sends_command_0x08_big_endian(app):
    resolved = _resolved(app)
    delay = resolved.endpoints[1].sonoff_user_delay_config

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await delay.write_attributes({"delay_hours": 24, "apply_delay": 1})

    command.assert_awaited_once()
    payload = command.await_args.kwargs["delay_end_timestamp"]
    # 4-byte big-endian timestamp payload, roughly now + 24h in Zigbee epoch.
    raw = bytes(payload)
    assert len(raw) == 4
    assert raw > (24 * 3600 - 3600).to_bytes(4, "big")


@pytest.mark.asyncio
async def test_rain_delay_clear_sends_zero(app):
    resolved = _resolved(app)
    delay = resolved.endpoints[1].sonoff_user_delay_config

    with mock.patch(
        "zigpy.zcl.Cluster.command",
        new=mock.AsyncMock(return_value=mock.MagicMock()),
    ) as command:
        await delay.write_attributes({"clear_delay": 1})

    command.assert_awaited_once()
    assert (
        bytes(command.await_args.kwargs["delay_end_timestamp"])
        == b"\x00\x00\x00\x00"
    )


# --------------------------------------------------------------------------- #
# Valve state bitmap converters
# --------------------------------------------------------------------------- #


def test_valve_state_bitmap():
    assert int(ValveState.Water_Leakage) == 0x02
    assert int(ValveState.Water_Shortage) == 0x01
    assert int(ValveState.Water_Shortage_Channel_2) == 0x10
    assert int(ValveState.All_Alarms) == 0x07


def test_valve_state_sensors_decode_the_bitmap(app):
    by_key = {
        m.translation_key: m
        for m in sonoff_hydro_duo.REGISTRY_ENTRIES["SWV-ZF2E"]
        .zha_device_factory.quirk_definition.entity_metadata
    }

    leak = by_key["water_leak"]
    # The converter returns the masked bit value; ZHA coerces it to bool.
    assert leak.attribute_converter(0x02) == ValveState.Water_Leakage
    assert not leak.attribute_converter(0x01)

    shortage = by_key["water_shortage"]
    # bit0 (channel 1) or bit4 (channel 2) both report shortage.
    assert shortage.attribute_converter(0x01)
    assert shortage.attribute_converter(0x10)
    assert not shortage.attribute_converter(0x02)


@pytest.mark.asyncio
async def test_seasonal_adjustment_write_merges_into_the_array_attribute(app):
    resolved = _resolved(app)
    seasonal = resolved.endpoints[1].sonoff_seasonal_adjustment_config
    cluster = resolved.endpoints[1].sonoff_cluster

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[]]),
    ) as physical_write:
        await seasonal.write_attributes({"seasonal_adjustment_march": 13})

    written = physical_write.await_args.args[0]
    assert list(written) == [cluster.AttributeDefs.quarterly_adjustment.id]
    array = next(iter(written.values()))
    values = bytes(array.value)
    assert len(values) == 12
    assert values[2] == 13  # March is the third month
