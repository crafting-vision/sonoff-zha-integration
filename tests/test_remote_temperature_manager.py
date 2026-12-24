"""The Remote Temperature device manager, against a fake Home Assistant.

The manager is the feature's only Home-Assistant-facing module: it discovers
the eligible ZHA devices, watches their switches, adds and removes their
source Selects through the platform callback, keeps the chosen source per
device and syncs the temperature. Every registry read and event subscription
goes through module-level seams, so the whole lifecycle runs here without Home
Assistant and without a Zigbee radio.
"""

from __future__ import annotations

import logging
from typing import Any

from features_support import (
    AsyncAdder,
    FakeAdder,
    FakeHass,
    FakeSelect,
    FakeState,
    FeatureSeams,
    fake_device,
    fake_entry,
    module,
    registry_entry,
    source_state,
    stored_sources,
    switch_state,
    target_state,
)
import pytest

const = module("const")
manager_module = module("manager")

RemoteTemperatureManager = manager_module.RemoteTemperatureManager

#: The suite runs pytest-asyncio in strict mode (see pyproject.toml), so the
#: module's coroutine tests carry the marker themselves.
pytestmark = pytest.mark.asyncio

DEVICE_ID = "dev_trvzb"
OTHER_DEVICE_ID = "dev_hall"
SOURCE_ID = "sensor.room_temperature"
OTHER_SOURCE_ID = "sensor.hall_temperature"
SWITCH_ID = "switch.trvzb_external_temperature_sensor"
NUMBER_ID = "number.trvzb_external_temperature_sensor_value"
OTHER_SWITCH_ID = "switch.hall_external_temperature_sensor"
OTHER_NUMBER_ID = "number.hall_external_temperature_sensor_value"

#: The SNZB-02UL: an attribute target, with no Number Entity of its own.
DISPLAY_DEVICE_ID = "dev_02ul"
DISPLAY_SWITCH_ID = "switch.bedroom_remote_sensor_source"
DISPLAY_IEEE = "00:12:4b:00:01:02:03:04"


def build(
    *,
    switch: str = "on",
    source: str | None = "21.5",
    target: bool = True,
    stored: str | None = SOURCE_ID,
) -> tuple[FakeHass, FeatureSeams, object]:
    """Return a Home Assistant, its seams and the entry for one device."""
    states = {SWITCH_ID: switch_state(switch)}
    if source is not None:
        states[SOURCE_ID] = source_state(source)
    if target:
        states[NUMBER_ID] = target_state()
    hass = FakeHass(states)
    seams = FeatureSeams(
        entries=[
            registry_entry(SWITCH_ID, DEVICE_ID, "external_temperature_sensor"),
            registry_entry(NUMBER_ID, DEVICE_ID, "external_temperature_sensor_value"),
        ],
        devices={
            SWITCH_ID: fake_device(DEVICE_ID),
            NUMBER_ID: fake_device(DEVICE_ID),
        },
    )
    entry = fake_entry(stored_sources(**{DEVICE_ID: stored}) if stored else None)
    return hass, seams, entry


async def start(
    hass: FakeHass,
    entry: object,
    seams: FeatureSeams,
    monkeypatch,
    adder_class: type = FakeAdder,
) -> tuple[RemoteTemperatureManager, FakeAdder]:
    """Start a manager, register the platform and let discovery settle."""
    seams.install(monkeypatch, manager_module)
    manager = RemoteTemperatureManager(hass, entry)
    adder = adder_class()
    await manager.async_start()
    manager.async_register_platform(adder, FakeSelect)
    await hass.drain()
    return manager, adder


def written(hass: FakeHass) -> list[float]:
    """Every value written through ``number.set_value``, in order."""
    return [data["value"] for data in hass.services.calls_to("number", "set_value")]


def attribute_writes(hass: FakeHass) -> list[dict[str, Any]]:
    """Every ``zha.set_zigbee_cluster_attribute`` payload, in order."""
    return hass.services.calls_to("zha", "set_zigbee_cluster_attribute")


# --------------------------------------------------------------------------- #
# The Select
# --------------------------------------------------------------------------- #


async def test_a_switched_on_device_gets_a_select(monkeypatch):
    hass, seams, entry = build()

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert len(adder.added) == 1
    select = adder.added[0]
    assert select.link.device_id == DEVICE_ID
    # The helper-integration linking: the device entry, no identifiers.
    assert select.device_entry is seams.devices[SWITCH_ID]
    assert select.unique_id == f"remote_temperature_{DEVICE_ID}"
    assert select.options == [SOURCE_ID]
    assert select.current_option == SOURCE_ID
    assert manager.device_ids == (DEVICE_ID,)


async def test_an_awaitable_add_entities_callback_is_awaited(monkeypatch):
    hass, seams, entry = build()

    manager, adder = await start(hass, entry, seams, monkeypatch, AsyncAdder)

    assert len(adder.added) == 1
    assert manager.selects == (adder.added[0],)


async def test_nothing_is_created_before_the_platform_registers(monkeypatch):
    hass, seams, entry = build()
    seams.install(monkeypatch, manager_module)
    manager = RemoteTemperatureManager(hass, entry)

    await manager.async_start()
    await hass.drain()

    assert manager.device_ids == ()
    assert seams.active_state == []
    assert written(hass) == []


async def test_a_device_without_a_stored_source_gets_a_select_but_no_sync(monkeypatch):
    hass, seams, entry = build(stored=None)

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert len(adder.added) == 1
    assert adder.added[0].current_option is None
    assert seams.subscribed_entities() == [SWITCH_ID]
    assert written(hass) == []


async def test_selecting_a_source_stores_it_and_syncs(monkeypatch):
    hass, seams, entry = build(stored=None)
    manager, adder = await start(hass, entry, seams, monkeypatch)

    await manager.async_set_source(DEVICE_ID, SOURCE_ID)
    await hass.drain()

    assert entry.options["remote_temperature_sources"] == {DEVICE_ID: SOURCE_ID}
    assert adder.added[0].current_option == SOURCE_ID
    assert SOURCE_ID in seams.subscribed_entities()
    assert written(hass) == [21.5]


async def test_the_stored_source_survives_a_restart(monkeypatch):
    hass, seams, entry = build()
    manager, _ = await start(hass, entry, seams, monkeypatch)
    await manager.async_stop()

    second, adder = await start(hass, entry, seams, monkeypatch)

    assert adder.added[0].current_option == SOURCE_ID
    assert second.device_ids == (DEVICE_ID,)
    assert written(hass) == [21.5, 21.5]


async def test_the_options_are_refreshed_when_a_sensor_appears(monkeypatch):
    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)

    hass.set_state(OTHER_SOURCE_ID, source_state("18.0"))
    hass.bus.fire(const.EVENT_ENTITY_REGISTRY_UPDATED)
    await hass.drain()

    assert adder.added[0].options == [OTHER_SOURCE_ID, SOURCE_ID]


# --------------------------------------------------------------------------- #
# The device's own switch
# --------------------------------------------------------------------------- #


async def test_switching_the_device_off_removes_the_select(monkeypatch):
    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)

    hass.set_state(SWITCH_ID, switch_state("off"))
    seams.fire_state_change(SWITCH_ID)
    await hass.drain()

    assert seams.removed_entities == [adder.added[0].entity_id]
    assert manager.selects == ()
    assert seams.subscribed_entities() == [SWITCH_ID]
    assert written(hass) == [21.5]


async def test_switching_the_device_on_again_recreates_the_select(monkeypatch):
    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)
    hass.set_state(SWITCH_ID, switch_state("off"))
    seams.fire_state_change(SWITCH_ID)
    await hass.drain()

    hass.set_state(SWITCH_ID, switch_state("on"))
    seams.fire_state_change(SWITCH_ID)
    await hass.drain()

    assert len(adder.added) == 2
    assert adder.added[1].current_option == SOURCE_ID
    assert written(hass) == [21.5, 21.5]


async def test_an_unavailable_switch_keeps_the_select_and_pauses_syncing(monkeypatch):
    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)

    hass.set_state(SWITCH_ID, switch_state("unavailable"))
    seams.fire_state_change(SWITCH_ID)
    await hass.drain()

    assert seams.removed_entities == []
    assert len(manager.selects) == 1
    assert seams.subscribed_entities() == [SWITCH_ID]


async def test_a_select_left_over_from_a_previous_run_is_removed(monkeypatch):
    """The switch turned off while the integration was not running."""
    hass, seams, entry = build(switch="off")
    leftover = "select.trvzb_external_temperature_source"
    seams.own_selects = [(leftover, DEVICE_ID)]

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert adder.added == []
    assert seams.removed_entities == [leftover]


async def test_a_leftover_select_is_kept_while_the_switch_is_unusable(monkeypatch):
    hass, seams, entry = build(switch="unavailable")
    seams.own_selects = [("select.trvzb_external_temperature_source", DEVICE_ID)]

    await start(hass, entry, seams, monkeypatch)

    assert seams.removed_entities == []


async def test_a_leftover_select_of_an_undiscovered_device_is_kept(monkeypatch):
    """A discovery gap must never delete a user's entity."""
    hass, seams, entry = build(switch="off")
    seams.own_selects = [("select.gone_external_temperature_source", "dev_gone")]

    await start(hass, entry, seams, monkeypatch)

    assert seams.removed_entities == []


# --------------------------------------------------------------------------- #
# Syncing
# --------------------------------------------------------------------------- #


async def test_the_first_sync_writes_the_source_temperature(monkeypatch):
    hass, seams, entry = build()

    await start(hass, entry, seams, monkeypatch)

    assert hass.services.calls_to("number", "set_value") == [
        {"entity_id": NUMBER_ID, "value": 21.5}
    ]


async def test_a_source_state_change_syncs_immediately(monkeypatch):
    hass, seams, entry = build()
    await start(hass, entry, seams, monkeypatch)

    hass.set_state(SOURCE_ID, source_state("22.5"))
    seams.fire_state_change(SOURCE_ID)
    await hass.drain()

    assert written(hass) == [21.5, 22.5]


async def test_an_unchanged_value_is_not_written_again(monkeypatch):
    hass, seams, entry = build()
    await start(hass, entry, seams, monkeypatch)

    hass.set_state(SOURCE_ID, source_state("21.5"))
    seams.fire_state_change(SOURCE_ID)
    await hass.drain()

    assert written(hass) == [21.5]


async def test_a_periodic_refresh_rewrites_the_same_value(monkeypatch):
    hass, seams, entry = build()
    await start(hass, entry, seams, monkeypatch)

    seams.fire_interval()
    await hass.drain()

    assert written(hass) == [21.5, 21.5]
    assert seams.active_intervals[0]["interval"].total_seconds() == (
        const.DEFAULT_REFRESH_INTERVAL
    )


@pytest.mark.parametrize(
    ("state", "unit", "expected"),
    [("68", "°F", 20.0), ("293.15", "K", 20.0), ("21.5", "°C", 21.5)],
)
async def test_the_source_unit_is_converted(monkeypatch, state, unit, expected):
    hass, seams, entry = build(source=state)
    hass.set_state(SOURCE_ID, source_state(state, unit))

    await start(hass, entry, seams, monkeypatch)

    assert written(hass) == [pytest.approx(expected)]


async def test_a_value_outside_the_target_range_is_clamped(monkeypatch):
    hass, seams, entry = build(source="150")

    await start(hass, entry, seams, monkeypatch)

    assert written(hass) == [99.9]


async def test_the_target_precision_is_respected(monkeypatch):
    hass, seams, entry = build(source="21.26")

    await start(hass, entry, seams, monkeypatch)

    assert written(hass) == [21.3]


@pytest.mark.parametrize("state", ["unknown", "unavailable", "warm"])
async def test_an_unusable_source_writes_nothing(monkeypatch, state):
    hass, seams, entry = build(source=state)

    manager, _ = await start(hass, entry, seams, monkeypatch)

    assert written(hass) == []
    assert manager.running is True


async def test_an_unavailable_target_is_skipped_and_retried(monkeypatch):
    hass, seams, entry = build()
    hass.set_state(NUMBER_ID, target_state("unavailable"))
    await start(hass, entry, seams, monkeypatch)

    assert written(hass) == []

    hass.set_state(NUMBER_ID, target_state())
    seams.fire_state_change(SOURCE_ID)
    await hass.drain()

    assert written(hass) == [21.5]


async def test_a_failing_write_is_reported_and_retried(monkeypatch, caplog):
    hass, seams, entry = build()
    hass.services.errors[("number", "set_value")] = RuntimeError("device is asleep")

    with caplog.at_level(logging.WARNING, logger=manager_module.__name__):
        await start(hass, entry, seams, monkeypatch)

    assert "device is asleep" in caplog.text

    hass.services.errors.clear()
    seams.fire_state_change(SOURCE_ID)
    await hass.drain()

    assert written(hass) == [21.5, 21.5]


# --------------------------------------------------------------------------- #
# An attribute target: the SNZB-02UL
# --------------------------------------------------------------------------- #


def build_display(
    *,
    switch: str = "on",
    source: str | None = "21.5",
    ieee: str | None = DISPLAY_IEEE,
) -> tuple[FakeHass, FeatureSeams, object]:
    """Return a Home Assistant holding one SNZB-02UL and a source sensor."""
    states = {DISPLAY_SWITCH_ID: switch_state(switch)}
    if source is not None:
        states[SOURCE_ID] = source_state(source)
    hass = FakeHass(states)
    seams = FeatureSeams(
        entries=[
            registry_entry(
                DISPLAY_SWITCH_ID, DISPLAY_DEVICE_ID, "remote_sensor_source"
            )
        ],
        devices={
            DISPLAY_SWITCH_ID: fake_device(
                DISPLAY_DEVICE_ID, model="SNZB-02UL", ieee=ieee
            )
        },
    )
    entry = fake_entry(
        stored_sources(**{DISPLAY_DEVICE_ID: SOURCE_ID}) if source else None
    )
    return hass, seams, entry


async def test_a_display_is_served_without_a_number_entity(monkeypatch):
    hass, seams, entry = build_display()

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert manager.device_ids == (DISPLAY_DEVICE_ID,)
    assert len(adder.added) == 1
    assert seams.subscribed_entities() == [SOURCE_ID, DISPLAY_SWITCH_ID]


async def test_the_attribute_is_written_through_the_zha_service(monkeypatch):
    hass, seams, entry = build_display()

    await start(hass, entry, seams, monkeypatch)

    assert attribute_writes(hass) == [
        {
            "ieee": DISPLAY_IEEE,
            "endpoint_id": 1,
            "cluster_id": 0xFC11,
            "cluster_type": "in",
            "attribute": 0xFFF1,
            "value": 2150,
        }
    ]
    # There is no Number Entity on this device, so none is ever called.
    assert written(hass) == []


@pytest.mark.parametrize(
    ("state", "unit", "value"),
    [("21.5", "°C", 2150), ("68", "°F", 2000), ("293.15", "K", 2000)],
)
async def test_the_reading_is_converted_then_scaled(
    monkeypatch, state, unit, value
):
    hass, seams, entry = build_display(source=state)
    hass.set_state(SOURCE_ID, source_state(state, unit))

    await start(hass, entry, seams, monkeypatch)

    assert [call["value"] for call in attribute_writes(hass)] == [value]


async def test_a_reading_outside_the_display_window_is_clamped(monkeypatch):
    hass, seams, entry = build_display(source="75")

    await start(hass, entry, seams, monkeypatch)

    assert [call["value"] for call in attribute_writes(hass)] == [6000]


async def test_an_unchanged_attribute_value_is_written_again_only_on_a_timer(
    monkeypatch,
):
    hass, seams, entry = build_display()
    await start(hass, entry, seams, monkeypatch)

    hass.set_state(SOURCE_ID, source_state("21.5"))
    seams.fire_state_change(SOURCE_ID)
    await hass.drain()

    assert len(attribute_writes(hass)) == 1

    seams.fire_interval()
    await hass.drain()

    assert len(attribute_writes(hass)) == 2


async def test_a_display_without_a_zha_address_is_not_served(monkeypatch):
    hass, seams, entry = build_display(ieee=None)

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert manager.device_ids == ()
    assert adder.added == []
    assert attribute_writes(hass) == []


async def test_a_failing_attribute_write_is_reported_and_retried(monkeypatch, caplog):
    hass, seams, entry = build_display()
    hass.services.errors[("zha", "set_zigbee_cluster_attribute")] = RuntimeError(
        "the display is asleep"
    )

    with caplog.at_level(logging.WARNING, logger=manager_module.__name__):
        await start(hass, entry, seams, monkeypatch)

    assert "the display is asleep" in caplog.text
    assert len(attribute_writes(hass)) == 1

    hass.services.errors.clear()
    seams.fire_interval()
    await hass.drain()

    assert len(attribute_writes(hass)) == 2


async def test_the_attribute_target_is_described_in_the_log(monkeypatch, caplog):
    hass, seams, entry = build_display()

    with caplog.at_level(logging.INFO, logger=manager_module.__name__):
        await start(hass, entry, seams, monkeypatch)

    assert "cluster 0xFC11 attribute 0xFFF1" in caplog.text
    assert "wrote 2150" in caplog.text


# --------------------------------------------------------------------------- #
# Discovery and several devices
# --------------------------------------------------------------------------- #


async def test_a_new_device_is_discovered_on_a_registry_event(monkeypatch):
    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)

    hass.set_state(OTHER_SWITCH_ID, switch_state("on"))
    hass.set_state(OTHER_NUMBER_ID, target_state())
    hass.set_state(OTHER_SOURCE_ID, source_state("18.0"))
    seams.entries += [
        registry_entry(OTHER_SWITCH_ID, OTHER_DEVICE_ID, "external_temperature_sensor"),
        registry_entry(
            OTHER_NUMBER_ID, OTHER_DEVICE_ID, "external_temperature_sensor_value"
        ),
    ]
    seams.devices[OTHER_SWITCH_ID] = fake_device(OTHER_DEVICE_ID)
    seams.devices[OTHER_NUMBER_ID] = fake_device(OTHER_DEVICE_ID)
    seams.known_devices.add(OTHER_DEVICE_ID)
    entry.options["remote_temperature_sources"][OTHER_DEVICE_ID] = OTHER_SOURCE_ID
    hass.bus.fire(const.EVENT_ENTITY_REGISTRY_UPDATED)
    await hass.drain()

    assert manager.device_ids == (OTHER_DEVICE_ID, DEVICE_ID)
    assert len(adder.added) == 2
    assert sorted(written(hass)) == [18.0, 21.5]


async def test_a_device_that_stops_offering_the_entities_is_dropped(monkeypatch):
    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)

    seams.entries.clear()
    hass.bus.fire(const.EVENT_ENTITY_REGISTRY_UPDATED)
    await hass.drain()

    assert manager.device_ids == ()
    assert seams.removed_entities == [adder.added[0].entity_id]
    assert seams.subscribed_entities() == []


async def test_a_device_without_a_number_entity_is_ignored(monkeypatch):
    hass, seams, entry = build(target=False)
    seams.entries = [
        registry_entry(SWITCH_ID, DEVICE_ID, "external_temperature_sensor")
    ]

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert manager.device_ids == ()
    assert adder.added == []


async def test_a_device_of_an_unlisted_model_is_not_served(monkeypatch):
    """TP-WGZBA exposes the entities but has no profile: nothing is written."""
    hass, seams, entry = build()
    seams.devices = {
        SWITCH_ID: fake_device(DEVICE_ID, model="TP-WGZBA"),
        NUMBER_ID: fake_device(DEVICE_ID, model="TP-WGZBA"),
    }

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert manager.device_ids == ()
    assert adder.added == []
    assert written(hass) == []


async def test_an_entity_from_another_platform_is_ignored(monkeypatch):
    hass, seams, entry = build()
    seams.entries = [
        registry_entry(
            SWITCH_ID, DEVICE_ID, "external_temperature_sensor", platform="mqtt"
        ),
        registry_entry(
            NUMBER_ID,
            DEVICE_ID,
            "external_temperature_sensor_value",
            platform="mqtt",
        ),
    ]

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert manager.device_ids == ()
    assert adder.added == []


async def test_a_sensor_on_the_device_itself_is_neither_offered_nor_written(
    monkeypatch,
):
    hass, seams, entry = build()
    seams.devices[SOURCE_ID] = fake_device(DEVICE_ID)

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert adder.added[0].options == []
    assert written(hass) == []


async def test_an_entity_without_a_device_is_ignored(monkeypatch):
    hass, seams, entry = build()
    seams.devices = {}

    manager, adder = await start(hass, entry, seams, monkeypatch)

    assert manager.device_ids == ()
    assert adder.added == []


async def test_a_missing_target_does_not_stop_the_other_devices(monkeypatch):
    hass, seams, entry = build()
    hass.set_state(OTHER_SWITCH_ID, switch_state("on"))
    hass.set_state(OTHER_SOURCE_ID, source_state("18.0"))
    seams.entries += [
        registry_entry(OTHER_SWITCH_ID, OTHER_DEVICE_ID, "external_temperature_sensor"),
        registry_entry(
            OTHER_NUMBER_ID, OTHER_DEVICE_ID, "external_temperature_sensor_value"
        ),
    ]
    seams.devices[OTHER_SWITCH_ID] = fake_device(OTHER_DEVICE_ID)
    seams.devices[OTHER_NUMBER_ID] = fake_device(OTHER_DEVICE_ID)
    seams.known_devices.add(OTHER_DEVICE_ID)
    entry.options["remote_temperature_sources"][OTHER_DEVICE_ID] = OTHER_SOURCE_ID

    manager, _ = await start(hass, entry, seams, monkeypatch)

    assert manager.device_ids == (OTHER_DEVICE_ID, DEVICE_ID)
    assert written(hass) == [21.5]


async def test_a_broken_device_does_not_stop_the_others(monkeypatch):
    class ExplodingState:
        """A source whose state cannot even be read."""

        attributes = {"device_class": "temperature", "unit_of_measurement": "°C"}

        @property
        def state(self):
            raise RuntimeError("the state machine is on fire")

    hass, seams, entry = build()
    hass.set_state(OTHER_SWITCH_ID, switch_state("on"))
    hass.set_state(OTHER_NUMBER_ID, target_state())
    hass.states_by_id[OTHER_SOURCE_ID] = ExplodingState()
    seams.entries += [
        registry_entry(OTHER_SWITCH_ID, OTHER_DEVICE_ID, "external_temperature_sensor"),
        registry_entry(
            OTHER_NUMBER_ID, OTHER_DEVICE_ID, "external_temperature_sensor_value"
        ),
    ]
    seams.devices[OTHER_SWITCH_ID] = fake_device(OTHER_DEVICE_ID)
    seams.devices[OTHER_NUMBER_ID] = fake_device(OTHER_DEVICE_ID)
    seams.known_devices.add(OTHER_DEVICE_ID)
    entry.options["remote_temperature_sources"][OTHER_DEVICE_ID] = OTHER_SOURCE_ID

    manager, _ = await start(hass, entry, seams, monkeypatch)

    assert len(manager.device_ids) == 2
    assert written(hass) == [21.5]


async def test_a_device_that_cannot_be_followed_does_not_stop_the_others(monkeypatch):
    """An exploding device must not cost the user every device after it."""

    class ExplodingSwitch:
        """A switch whose state cannot even be read."""

        attributes: dict[str, Any] = {}

        @property
        def state(self):
            raise RuntimeError("the state machine is on fire")

    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)
    # dev_02ul sorts before dev_hall, so the broken one is followed first.
    hass.states_by_id[DISPLAY_SWITCH_ID] = ExplodingSwitch()
    seams.entries.append(
        registry_entry(DISPLAY_SWITCH_ID, DISPLAY_DEVICE_ID, "remote_sensor_source")
    )
    seams.devices[DISPLAY_SWITCH_ID] = fake_device(
        DISPLAY_DEVICE_ID, model="SNZB-02UL"
    )
    seams.known_devices.add(DISPLAY_DEVICE_ID)
    hass.set_state(OTHER_SWITCH_ID, switch_state("on"))
    hass.set_state(OTHER_NUMBER_ID, target_state())
    hass.set_state(OTHER_SOURCE_ID, source_state("18.0"))
    seams.entries += [
        registry_entry(OTHER_SWITCH_ID, OTHER_DEVICE_ID, "external_temperature_sensor"),
        registry_entry(
            OTHER_NUMBER_ID, OTHER_DEVICE_ID, "external_temperature_sensor_value"
        ),
    ]
    seams.devices[OTHER_SWITCH_ID] = fake_device(OTHER_DEVICE_ID)
    seams.devices[OTHER_NUMBER_ID] = fake_device(OTHER_DEVICE_ID)
    seams.known_devices.add(OTHER_DEVICE_ID)
    entry.options["remote_temperature_sources"][OTHER_DEVICE_ID] = OTHER_SOURCE_ID

    hass.bus.fire(const.EVENT_ENTITY_REGISTRY_UPDATED)
    await hass.drain()

    assert OTHER_DEVICE_ID in manager.device_ids
    assert len(adder.added) == 2
    assert written(hass) == [21.5, 18.0]


# --------------------------------------------------------------------------- #
# Stopping and stored state
# --------------------------------------------------------------------------- #


async def test_stopping_releases_everything_and_keeps_the_selects(monkeypatch):
    hass, seams, entry = build()
    manager, adder = await start(hass, entry, seams, monkeypatch)

    await manager.async_stop()

    assert seams.active_state == []
    assert seams.active_intervals == []
    assert hass.bus.active == []
    # A reload must bring the Selects back: only a switch going off removes one.
    assert seams.removed_entities == []
    assert manager.running is False
    assert manager.device_ids == ()


async def test_the_source_of_a_removed_device_is_forgotten(monkeypatch):
    hass, seams, entry = build()
    seams.entries = []
    seams.devices = {}
    seams.known_devices = set()

    await start(hass, entry, seams, monkeypatch)

    assert entry.options["remote_temperature_sources"] == {}


# --------------------------------------------------------------------------- #
# Logging
# --------------------------------------------------------------------------- #


async def test_a_periodic_refresh_stays_at_debug_level(monkeypatch, caplog):
    hass, seams, entry = build()
    await start(hass, entry, seams, monkeypatch)
    caplog.clear()

    with caplog.at_level(logging.DEBUG, logger=manager_module.__name__):
        seams.fire_interval()
        await hass.drain()

    assert written(hass) == [21.5, 21.5]
    assert [record for record in caplog.records if record.levelno > logging.DEBUG] == []


async def test_a_repeated_skip_reason_is_logged_once(monkeypatch, caplog):
    hass, seams, entry = build(source="unknown")
    await start(hass, entry, seams, monkeypatch)
    caplog.clear()

    with caplog.at_level(logging.DEBUG, logger=manager_module.__name__):
        seams.fire_interval()
        await hass.drain()
        seams.fire_interval()
        await hass.drain()

    assert [r for r in caplog.records if r.levelno == logging.WARNING] == []


async def test_the_switch_state_is_not_written_by_the_feature(monkeypatch):
    """The device's own switch is the user's control; the feature only reads it."""
    hass, seams, entry = build(switch="off")

    await start(hass, entry, seams, monkeypatch)

    assert hass.services.calls == []


async def test_a_fake_state_is_never_written(monkeypatch):
    """A sanity check on the doubles: an unknown state object is not synced."""
    hass, seams, entry = build(source=None)
    hass.states_by_id[SOURCE_ID] = FakeState("21.5", {})

    await start(hass, entry, seams, monkeypatch)

    assert written(hass) == []
