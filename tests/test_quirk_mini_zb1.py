"""MINI-ZB1 family quirk: registration, entities, fast-scene protocol.

The protocol semantics are the knowledge-base version (see the quirk
module's docstring for the provenance and the source selection among the
three knowledge-base scripts). The assertions lock:

- the multi-model registration: three models, one module, each winning
  resolution;
- the per-model entity sets, which the knowledge base deliberately
  differs (the 1GS is settings-only; the 1GP drops the delayed-power-on /
  external-trigger / detach-relay / auto-recover entities, removes the
  OnOff cluster and suppresses its default entities, and labels its
  run-time sensors MEASUREMENT where the 1GSP labels them TOTAL);
- the fast-scene aggregate protocol: byte-exact encode/decode of the
  protection payload, the 0x7016 reports syncing the local config
  cluster, and local writes merging back into one aggregate write;
- the external-trigger action events and the electrical fault events
  (deduplication, first "normal" suppressed).
"""

from __future__ import annotations

from unittest import mock

from conftest import build_zigpy_device, resolve_zigpy_device
import pytest
import sonoff_mini_zb1
from sonoff_mini_zb1 import (
    FAULT_EVENT_MAP,
    SonoffElectricalStatusEventCluster,
    SonoffExternalAction,
    decode_fast_scene_payload,
    encode_fast_scene_payload,
    fast_scene_array_from_payload,
)
from zhaquirks import ZHA_DEVICE_REGISTRY
from zhaquirks.builder.metadata import ZCLSensorMetadata
from zigpy.zcl import foundation

MODELS = ("MINI-ZB1GSP", "MINI-ZB1GS", "MINI-ZB1GP")


def _cluster(app, model="MINI-ZB1GSP"):
    resolved = resolve_zigpy_device(app, model=model)
    return resolved.endpoints[1].in_clusters[0xFC11]


def _states(model):
    entry = sonoff_mini_zb1.REGISTRY_ENTRIES[model]
    factory = entry.zha_device_factory
    by_key = {
        m.translation_key: m for m in factory.quirk_definition.entity_metadata
    }
    return {key: metadata for key, metadata in by_key.items()}


# --------------------------------------------------------------------------- #
# Registration: three models, one module
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("model", MODELS)
def test_every_model_is_registered_and_wins(app, model):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model=model)

    assert sonoff_mini_zb1.REGISTRY_ENTRIES[model] is not None
    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR)
        is sonoff_mini_zb1.REGISTRY_ENTRIES[model]
    )
    assert sonoff_mini_zb1.quirk_is_effective(model) is True


def test_module_is_multi_model_only():
    # No single-model protocol attributes: quirk_state() must not pick it
    # up; module_quirk_states() reads it through REGISTRY_ENTRIES.
    assert not hasattr(sonoff_mini_zb1, "MODEL")
    assert not hasattr(sonoff_mini_zb1, "REGISTRY_ENTRY")

    import importlib.util
    import pathlib
    import sys

    spec = importlib.util.spec_from_file_location(
        "_sonoff_zha_logic_multi",
        pathlib.Path(__file__).parents[1]
        / "custom_components/sonoff_zha/quirk_check_logic.py",
    )
    logic = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = logic
    spec.loader.exec_module(logic)

    assert logic.quirk_state(sonoff_mini_zb1) is None
    states = logic.module_quirk_states(sonoff_mini_zb1)
    assert {state.model_info[1] for state in states} == set(MODELS)
    assert all(state.effective for state in states)
    assert all(state.builtin_entry is None for state in states)


def test_ineffective_model_fails_closed_in_the_state_reader():
    import importlib.util
    import pathlib
    import sys
    import types

    spec = importlib.util.spec_from_file_location(
        "_sonoff_zha_logic_multi2",
        pathlib.Path(__file__).parents[1]
        / "custom_components/sonoff_zha/quirk_check_logic.py",
    )
    logic = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = logic
    spec.loader.exec_module(logic)

    module = types.SimpleNamespace(
        MANUFACTURER="SONOFF",
        REGISTRY_ENTRIES={"A": object(), "B": object()},
        BUILTIN_ENTRIES={},
        quirk_is_effective=lambda model: model == "A",
    )
    states = logic.module_quirk_states(module)
    assert {state.model_info[1] for state in states} == {"A", "B"}
    assert {state.effective for state in states} == {True, False}


def test_metering_clusters_are_removed_on_all_models(app):
    for model in MODELS:
        resolved = resolve_zigpy_device(app, model=model)
        endpoint = resolved.endpoints[1]
        assert 0x0B04 not in endpoint.in_clusters, model
        assert 0x0702 not in endpoint.in_clusters, model


def test_zb1gp_removes_and_suppresses_the_onoff_cluster(app):
    resolved_gp = resolve_zigpy_device(app, model="MINI-ZB1GP")
    resolved_gsp = resolve_zigpy_device(app, model="MINI-ZB1GSP")

    assert 0x0006 not in resolved_gp.endpoints[1].in_clusters
    # The other models keep the standard OnOff cluster.
    assert 0x0006 in resolved_gsp.endpoints[1].in_clusters

    gp_filters = (
        sonoff_mini_zb1.REGISTRY_ENTRIES["MINI-ZB1GP"]
        .zha_device_factory.quirk_definition.disabled_default_entities
    )
    assert {(f.cluster_id, f.endpoint_id) for f in gp_filters} == {(0x0006, 1)}


# --------------------------------------------------------------------------- #
# Per-model entity sets (knowledge-base differences kept verbatim)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("model", "present", "absent"),
    [
        (
            "MINI-ZB1GSP",
            {
                "network_led", "turbo_mode", "delayed_power_on_state",
                "delayed_power_on_time", "external_trigger_mode",
                "detach_relay", "overcurrent_monitoring_ma",
                "overload_monitoring_mw", "protection_only_ext_mode_restore",
                "over_voltage_monitoring_threshold_mv", "over_voltage_enabled",
                "under_voltage_monitoring_threshold_mv",
                "under_voltage_enabled", "protection_auto_recover",
                "accurrent_current_value", "accurrent_voltage_value",
                "accurrent_power_value", "daily_forward_energy",
                "monthly_forward_energy", "daily_reverse_energy",
                "monthly_reverse_energy", "total_forward_energy",
                "total_reverse_energy", "total_run_time", "daily_run_time",
                "voltage_frequency",
            },
            set(),
        ),
        (
            "MINI-ZB1GS",
            {
                "network_led", "turbo_mode", "delayed_power_on_state",
                "delayed_power_on_time", "external_trigger_mode",
                "detach_relay",
            },
            {
                "overcurrent_monitoring_ma", "accurrent_current_value",
                "total_forward_energy", "protection_auto_recover",
            },
        ),
        (
            "MINI-ZB1GP",
            {
                "network_led", "turbo_mode", "overcurrent_monitoring_ma",
                "overload_monitoring_mw", "over_voltage_monitoring_threshold_mv",
                "over_voltage_enabled", "under_voltage_monitoring_threshold_mv",
                "under_voltage_enabled", "accurrent_current_value",
                "accurrent_voltage_value", "accurrent_power_value",
                "total_forward_energy", "voltage_frequency",
            },
            {
                "delayed_power_on_state", "delayed_power_on_time",
                "external_trigger_mode", "detach_relay",
                "protection_only_ext_mode_restore", "protection_auto_recover",
            },
        ),
    ],
)
def test_per_model_entity_sets_match_the_knowledge_base(model, present, absent):
    entities = set(_states(model))

    assert present <= entities
    assert absent.isdisjoint(entities)


def test_run_time_state_class_differs_between_1gsp_and_1gp():
    # The knowledge base labels the 1GSP run-time sensors TOTAL but the
    # 1GP's MEASUREMENT — a KB inconsistency kept verbatim and locked here.
    gsp = _states("MINI-ZB1GSP")["total_run_time"]
    gp = _states("MINI-ZB1GP")["total_run_time"]

    assert isinstance(gsp, ZCLSensorMetadata)
    assert isinstance(gp, ZCLSensorMetadata)
    assert gsp.state_class is not gp.state_class


def test_power_sensor_decodes_twos_complement():
    from sonoff_mini_zb1 import _convert_signed_power

    assert _convert_signed_power(1500000) == 1500.0
    assert _convert_signed_power(0xFFFFFC18) == -1.0
    assert _convert_signed_power(0xFFFFFC18) is not -1000.0


# --------------------------------------------------------------------------- #
# The fast-scene aggregate protocol
# --------------------------------------------------------------------------- #


def _protection_state():
    from sonoff_mini_zb1 import FastSceneProtection, FastSceneState

    return FastSceneState(
        packet_type=0x01,
        total_num=1,
        current_data_index=1,
        protection=FastSceneProtection(
            scene_switch=1,
            over_current_ma=1600,
            over_load_mw=3680000,
            only_ext_mode_restore=1,
            over_voltage_mv=265000,
            over_voltage_en=1,
            under_voltage_mv=195000,
            under_voltage_en=1,
            auto_recover_en=1,
            notify_en=0,
        ),
    )


def test_encode_fast_scene_payload_bytes():
    # encode() defaults to the MODIFY packet type (0x00) regardless of the
    # state's own packet_type field — knowledge-base behavior verbatim.
    payload = encode_fast_scene_payload(_protection_state())

    # Header (modify, 1 scene, index 1), TLV (type 2, len 20), then the
    # protection fields with the voltage enable bits folded into bit 31.
    assert payload == bytes.fromhex(
        "000101"
        "0214"
        "01"            # scene_switch
        "40060000"      # over_current_ma = 1600
        "00273800"      # over_load_mw = 3680000
        "01"            # only_ext_mode_restore
        "280b0480"      # over_voltage: 0x80000000 | 265000
        "b8f90280"      # under_voltage: 0x80000000 | 195000
        "01"            # auto_recover
        "00"            # notify
    )

    report_payload = encode_fast_scene_payload(
        _protection_state(), packet_type=0x01
    )
    assert report_payload[0] == 0x01


def test_decode_fast_scene_payload_round_trip():
    state = decode_fast_scene_payload(
        encode_fast_scene_payload(_protection_state(), packet_type=0x01)
    )

    assert state == _protection_state()


def test_decode_voltage_enable_bits_are_split():
    state = _protection_state()
    protection = decode_fast_scene_payload(
        encode_fast_scene_payload(state)
    ).protection

    assert protection.over_voltage_mv == 265000
    assert protection.over_voltage_en == 1


def test_decode_rejects_truncated_payload():
    with pytest.raises(ValueError):
        decode_fast_scene_payload(bytes([0x01]))
    with pytest.raises(ValueError):
        decode_fast_scene_payload(bytes([0x01, 0x01, 0x01, 0x02, 0x20]))


def test_a_7016_report_populates_the_local_config_entities(app):
    cluster = _cluster(app)
    payload = encode_fast_scene_payload(_protection_state())

    cluster._update_attribute(
        cluster.AttributeDefs.local_fast_scene_configuration.id,
        fast_scene_array_from_payload(payload),
    )

    local = cluster.endpoint.sonoff_fast_scene_config
    assert local.get("protection_over_current_ma") == 1600
    assert local.get("protection_over_load_mw") == 3680000
    assert local.get("protection_over_voltage_mv") == 265000
    assert local.get("protection_over_voltage_enabled") is True
    assert local.get("protection_under_voltage_mv") == 195000
    assert local.get("protection_under_voltage_enabled") is True
    assert local.get("protection_auto_recover") is True


@pytest.mark.asyncio
async def test_local_protection_write_merges_into_one_aggregate_write(app):
    cluster = _cluster(app)
    local = cluster.endpoint.sonoff_fast_scene_config

    with mock.patch(
        "zigpy.zcl.Cluster.write_attributes",
        new=mock.AsyncMock(return_value=[[
            foundation.WriteAttributesStatusRecord(
                status=foundation.Status.SUCCESS,
                attrid=cluster.AttributeDefs.local_fast_scene_configuration.id,
            )
        ]]),
    ) as physical_write:
        await local.write_attributes({"protection_over_current_ma": 3200})

    # One aggregate write to the physical 0x7016 attribute.
    physical_write.assert_awaited_once()
    written = physical_write.await_args.args[0]
    assert list(written) == [cluster.AttributeDefs.local_fast_scene_configuration.id]
    array = next(iter(written.values()))
    decoded = decode_fast_scene_payload(bytes(array.value))
    assert decoded.protection.over_current_ma == 3200
    # A successful write republishes the merged state locally.
    assert local.get("protection_over_current_ma") == 3200


# --------------------------------------------------------------------------- #
# External trigger action events and electrical fault events
# --------------------------------------------------------------------------- #


def test_external_trigger_events_fire_zha_events(app):
    cluster = _cluster(app)
    listener = mock.MagicMock()
    cluster.add_listener(listener)

    cluster._update_attribute(
        cluster.AttributeDefs.external_trigger_event.id,
        SonoffExternalAction.Double_click,
    )

    listener.zha_send_event.assert_called_once_with(
        "double", {"value": SonoffExternalAction.Double_click}
    )


def _fault_report(cluster, code):
    """Feed a fault-code REPORT through the report event the KB listens to."""
    from zigpy.zcl import AttributeReportedEvent

    # The event is a keyword-only dataclass whose field set differs between
    # the two stacks this suite runs on: zigpy 2.5 added a mandatory
    # ``data_type`` field that zigpy 2.4.1 (what HA 2026.11.3's zha 2.4.3
    # pins, i.e. what real users run) does not have. The quirk's handler
    # reads only ``attribute_id``/``value``, so both versions get the same
    # report and the test asserts the same behaviour on each.
    event_kwargs = {
        "device_ieee": "00:0d:6f:00:11:22:33:44",
        "endpoint_id": cluster.endpoint.endpoint_id,
        "cluster_id": cluster.cluster_id,
        "cluster_type": cluster._type,
        "attribute_id": cluster.AttributeDefs.fault_code.id,
        "value": code,
        "raw_value": code,
        "manufacturer_code": None,
        "attribute_name": None,
    }
    if "data_type" in AttributeReportedEvent.__dataclass_fields__:
        event_kwargs["data_type"] = None
    event = AttributeReportedEvent(**event_kwargs)
    cluster.emit(AttributeReportedEvent.event_type, event)


def test_fault_event_fires_once_per_code(app):
    cluster = _cluster(app)
    assert isinstance(cluster, SonoffElectricalStatusEventCluster)
    listener = mock.MagicMock()
    cluster.add_listener(listener)

    # The FIRST "normal" report never fires (startup noise suppression).
    _fault_report(cluster, 0x07020000)
    listener.zha_send_event.assert_not_called()

    # Overheat fires...
    _fault_report(cluster, 0x07020001)
    listener.zha_send_event.assert_called_once_with(
        FAULT_EVENT_MAP[0x07020001], []
    )

    # ...and the same code again does not (deduplication).
    listener.zha_send_event.reset_mock()
    _fault_report(cluster, 0x07020001)
    listener.zha_send_event.assert_not_called()

    # A change back to normal fires too.
    listener.zha_send_event.reset_mock()
    _fault_report(cluster, 0x07020000)
    listener.zha_send_event.assert_called_once_with(
        FAULT_EVENT_MAP[0x07020000], []
    )


def test_device_automation_triggers_cover_the_external_switch(app):
    for model in ("MINI-ZB1GSP", "MINI-ZB1GS"):
        triggers = (
            sonoff_mini_zb1.REGISTRY_ENTRIES[model]
            .zha_device_factory.quirk_definition.device_automation_triggers
        )

        assert {trigger[0] for trigger in triggers} == {
            "Single Click", "Double Click", "Long Press", "on", "off",
        }

    # The 1GP has no external-trigger entities and no triggers.
    gp_triggers = (
        sonoff_mini_zb1.REGISTRY_ENTRIES["MINI-ZB1GP"]
        .zha_device_factory.quirk_definition.device_automation_triggers
    )
    assert not gp_triggers


def test_a_family_model_counts_in_the_cold_boot_decision(app):
    # The generalized check reads the family module through its multi-model
    # mapping: a bare MINI-ZB1GS triggers the reload; on our entry it
    # does not.
    import importlib.util
    import pathlib
    import sys
    import types

    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    spec = importlib.util.spec_from_file_location(
        "_sonoff_zha_logic_family_boot",
        pathlib.Path(__file__).parents[1]
        / "custom_components/sonoff_zha/quirk_check_logic.py",
    )
    logic = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = logic
    spec.loader.exec_module(logic)

    with ZHA_DEVICE_REGISTRY.preserve_state():
        ZHA_DEVICE_REGISTRY.remove(sonoff_mini_zb1.REGISTRY_ENTRIES["MINI-ZB1GS"])
        bare = ZHA_DEVICE_REGISTRY.resolve(
            build_zigpy_device(app, model="MINI-ZB1GS")
        )
        assert not hasattr(bare, QUIRK_REGISTRY_ENTRY_ATTR)

    device = types.SimpleNamespace(
        name="Garage", model="MINI-ZB1GS", quirk_applied=False, device=bare
    )
    decision = logic.decide_zha_reload(
        [device],
        already_reloaded=False,
        quirk_states=logic.module_quirk_states(sonoff_mini_zb1),
        entry_attr=logic.registry_entry_attr(),
    )
    assert decision.reload is True
    assert decision.unquirked == (device,)
