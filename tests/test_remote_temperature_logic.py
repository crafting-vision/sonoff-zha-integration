"""The pure logic of the Remote Temperature feature.

``discovery.py``, ``sources.py``, ``store.py`` and ``sync.py`` are loaded from
file, without Home Assistant: every decision the feature makes about which
devices are eligible, which sensors may be picked, how a choice is stored and
what is written is made there, so it is tested directly. The two checks at the
end cover the glue that cannot be imported here.
"""

from __future__ import annotations

import pathlib
import types

from features_support import (
    DEFAULT_IEEE,
    fake_device,
    module,
    registry_entry,
    stored_sources,
)
import pytest

const = module("const")
discovery = module("discovery")
profiles = module("profiles")
sources = module("sources")
store = module("store")
sync = module("sync")
manager_module = module("manager")

_PACKAGE_DIR = pathlib.Path(__file__).parents[1] / "custom_components/sonoff_zha"

AttributeTarget = profiles.AttributeTarget
AttributeWriter = discovery.AttributeWriter
DeviceLink = discovery.DeviceLink
EntityRecord = discovery.EntityRecord
NumberTarget = profiles.NumberTarget
NumberWriter = discovery.NumberWriter
SourceReading = sync.SourceReading
TargetSpec = sync.TargetSpec

#: What a plain temperature sensor's state attributes look like.
SOURCE_ATTRIBUTES = {"device_class": "temperature", "unit_of_measurement": "°C"}

#: What a TRVZB-style external temperature Number Entity exposes.
TARGET_ATTRIBUTES = {
    "unit_of_measurement": "°C",
    "min": 0.0,
    "max": 99.9,
    "step": 0.1,
}

SWITCH_ID = "switch.trvzb_external_temperature_sensor"
NUMBER_ID = "number.trvzb_external_temperature_sensor_value"
OTHER_SWITCH_ID = "switch.hall_external_temperature_sensor"
OTHER_NUMBER_ID = "number.hall_external_temperature_input"

#: The SNZB-02UL only has its remote-source switch; its temperature is an
#: attribute, so no entity of this device ever takes part in discovery.
DISPLAY_SWITCH_ID = "switch.bedroom_remote_sensor_source"
DISPLAY_IEEE = "00:12:4b:00:01:02:03:04"


# --------------------------------------------------------------------------- #
# The constants that mirror Home Assistant
# --------------------------------------------------------------------------- #


def test_units_and_events_match_home_assistant():
    """The spelled-out constants are Home Assistant's own, when it is there."""
    ha_const = pytest.importorskip("homeassistant.const")
    ha_er = pytest.importorskip("homeassistant.helpers.entity_registry")

    assert const.UNIT_CELSIUS == ha_const.UnitOfTemperature.CELSIUS
    assert const.UNIT_FAHRENHEIT == ha_const.UnitOfTemperature.FAHRENHEIT
    assert const.UNIT_KELVIN == ha_const.UnitOfTemperature.KELVIN
    assert const.STATE_UNKNOWN == ha_const.STATE_UNKNOWN
    assert const.STATE_UNAVAILABLE == ha_const.STATE_UNAVAILABLE
    assert const.STATE_ON == ha_const.STATE_ON
    assert const.STATE_OFF == ha_const.STATE_OFF
    assert const.EVENT_HOMEASSISTANT_STARTED == ha_const.EVENT_HOMEASSISTANT_STARTED
    assert const.EVENT_ENTITY_REGISTRY_UPDATED == ha_er.EVENT_ENTITY_REGISTRY_UPDATED


# --------------------------------------------------------------------------- #
# Profiles: which models this feature serves
# --------------------------------------------------------------------------- #


def test_a_profiled_model_is_found_by_manufacturer_and_model():
    profile = profiles.profile_for("SONOFF", "TRVZB")

    assert profile is not None
    assert profile.switch_keys == ("external_temperature_sensor",)
    assert profile.target == NumberTarget(keys=("external_temperature_sensor_value",))


def test_the_trv_zbt_model_shares_the_trvzb_profile():
    assert profiles.profile_for("SONOFF", "TRV-ZBT") is profiles.profile_for(
        "SONOFF", "TRVZB"
    )


def test_the_snzb_02ul_profile_names_a_cluster_attribute():
    """The E-ink display has no Number Entity, only a virtual attribute."""
    profile = profiles.profile_for("SONOFF", "SNZB-02UL")

    assert profile is not None
    assert profile.switch_keys == ("remote_sensor_source",)
    assert profile.target == AttributeTarget(
        cluster=0xFC11,
        attribute=0xFFF1,
        endpoint=1,
        unit="°C",
        scale=100.0,
        min_value=-20.0,
        max_value=60.0,
        step=0.1,
    )


@pytest.mark.parametrize(
    ("manufacturer", "model"),
    [
        ("SONOFF", "TP-WGZBA"),  # deliberately not served yet
        ("SONOFF", "SNZB-02DR2"),
        ("sonoff", "TRVZB"),  # the match is exact
        ("Other", "TRVZB"),
        ("", "TRVZB"),
    ],
)
def test_an_unlisted_device_has_no_profile(manufacturer, model):
    assert profiles.profile_for(manufacturer, model) is None


@pytest.mark.parametrize(
    ("manufacturer", "model"), [(None, "TRVZB"), ("SONOFF", None), ("SONOFF", 42)]
)
def test_a_device_without_a_usable_model_has_no_profile(manufacturer, model):
    assert profiles.profile_for(manufacturer, model) is None


# --------------------------------------------------------------------------- #
# Discovery: which devices are served
# --------------------------------------------------------------------------- #


def _devices(
    *entity_ids: str,
    device_id: str = "dev1",
    model: str = "TRVZB",
    manufacturer: str = "SONOFF",
    ieee: str | None = DEFAULT_IEEE,
):
    """Resolve every given entity id to one device of that make and model."""
    device = fake_device(device_id, model=model, manufacturer=manufacturer, ieee=ieee)
    return {entity_id: device for entity_id in entity_ids}.get


def _record(entity_id, translation_key=None, device_id="dev1", **kwargs):
    """One entity registry record, platform and state filled in by default."""
    return EntityRecord(
        entity_id=entity_id,
        device_id=device_id,
        translation_key=translation_key,
        platform=kwargs.pop("platform", "zha"),
        disabled=kwargs.pop("disabled", False),
    )


def test_a_profiled_device_with_both_entities_is_linked():
    records = [
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    links = discovery.find_targets(records, _devices(SWITCH_ID, NUMBER_ID))

    assert links == (
        DeviceLink(
            device_id="dev1",
            switch_entity_id=SWITCH_ID,
            writer=NumberWriter(NUMBER_ID),
        ),
    )


def test_the_trv_zbt_model_is_served_too():
    records = [
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    links = discovery.find_targets(
        records, _devices(SWITCH_ID, NUMBER_ID, model="TRV-ZBT")
    )

    assert len(links) == 1


def test_an_attribute_target_is_linked_without_a_number_entity():
    records = [_record(DISPLAY_SWITCH_ID, "remote_sensor_source")]
    device_of = _devices(DISPLAY_SWITCH_ID, model="SNZB-02UL", ieee=DISPLAY_IEEE)

    links = discovery.find_targets(records, device_of)

    assert len(links) == 1
    assert links[0].device_id == "dev1"
    assert links[0].switch_entity_id == DISPLAY_SWITCH_ID
    writer = links[0].writer
    assert isinstance(writer, AttributeWriter)
    assert writer.ieee == DISPLAY_IEEE
    assert writer.target is profiles.profile_for("SONOFF", "SNZB-02UL").target


def test_an_attribute_target_needs_a_zha_address():
    """A display ZHA cannot reach over the air has nothing to write to."""
    records = [_record(DISPLAY_SWITCH_ID, "remote_sensor_source")]
    device_of = _devices(DISPLAY_SWITCH_ID, model="SNZB-02UL", ieee=None)

    assert discovery.find_targets(records, device_of) == ()


def test_a_number_target_does_not_need_a_zha_address():
    records = [
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    links = discovery.find_targets(records, _devices(SWITCH_ID, NUMBER_ID, ieee=None))

    assert links == (DeviceLink("dev1", SWITCH_ID, NumberWriter(NUMBER_ID)),)


def test_a_device_of_an_unlisted_model_is_not_served():
    """TP-WGZBA has the entities but no profile: nothing is ever written."""
    records = [
        _record(
            "switch.thermostat_external_temperature_sensor",
            "external_temperature_sensor",
        ),
        _record(
            "number.thermostat_external_temperature_input",
            "external_temperature_input",
        ),
    ]
    device_of = _devices(
        "switch.thermostat_external_temperature_sensor",
        "number.thermostat_external_temperature_input",
        model="TP-WGZBA",
    )

    assert discovery.find_targets(records, device_of) == ()


def test_a_device_of_another_manufacturer_is_not_served():
    records = [
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    links = discovery.find_targets(
        records, _devices(SWITCH_ID, NUMBER_ID, manufacturer="Other")
    )

    assert links == ()


def test_an_entity_from_another_platform_is_ignored():
    records = [
        _record(SWITCH_ID, "external_temperature_sensor", platform="mqtt"),
        _record(NUMBER_ID, "external_temperature_sensor_value", platform="mqtt"),
    ]

    assert discovery.find_targets(records, _devices(SWITCH_ID, NUMBER_ID)) == ()


def test_a_key_that_only_contains_the_profile_key_is_not_matched():
    offset_id = "number.trvzb_external_temperature_sensor_value_offset"
    records = [
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(offset_id, "external_temperature_offset"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    links = discovery.find_targets(
        records, _devices(SWITCH_ID, NUMBER_ID, offset_id)
    )

    assert links == (DeviceLink("dev1", SWITCH_ID, NumberWriter(NUMBER_ID)),)


def test_an_entity_id_alone_is_not_enough():
    """The entity id is never matched: only the registry's translation key."""
    records = [
        _record("switch.trvzb_external_temperature_sensor"),
        _record("number.trvzb_external_temperature_sensor_value"),
    ]
    device_of = _devices(*(record.entity_id for record in records))

    assert discovery.find_targets(records, device_of) == ()


def test_a_device_without_a_number_entity_is_not_served():
    records = [_record(SWITCH_ID, "external_temperature_sensor")]

    assert discovery.find_targets(records, _devices(SWITCH_ID)) == ()


def test_a_device_without_a_switch_is_not_served():
    records = [_record(NUMBER_ID, "external_temperature_sensor_value")]

    assert discovery.find_targets(records, _devices(NUMBER_ID)) == ()


def test_an_entity_without_a_device_is_skipped():
    records = [
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    assert discovery.find_targets(records, lambda entity_id: None) == ()


def test_a_disabled_entity_is_skipped():
    records = [
        _record(SWITCH_ID, "external_temperature_sensor", disabled=True),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    assert discovery.find_targets(records, _devices(SWITCH_ID, NUMBER_ID)) == ()


def test_unrelated_entities_are_ignored():
    records = [
        _record("switch.trvzb_child_lock", "child_lock"),
        _record("number.trvzb_local_temperature_calibration"),
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]

    links = discovery.find_targets(records, _devices(*(r.entity_id for r in records)))

    assert links == (DeviceLink("dev1", SWITCH_ID, NumberWriter(NUMBER_ID)),)


def test_several_devices_are_linked_in_a_stable_order():
    records = [
        _record(OTHER_SWITCH_ID, "external_temperature_sensor", device_id="dev2"),
        _record(
            OTHER_NUMBER_ID,
            "external_temperature_sensor_value",
            device_id="dev2",
        ),
        _record(SWITCH_ID, "external_temperature_sensor"),
        _record(NUMBER_ID, "external_temperature_sensor_value"),
    ]
    device_of = {
        SWITCH_ID: fake_device("dev1"),
        NUMBER_ID: fake_device("dev1"),
        OTHER_SWITCH_ID: fake_device("dev2"),
        OTHER_NUMBER_ID: fake_device("dev2"),
    }.get

    links = discovery.find_targets(records, device_of)

    assert [link.device_id for link in links] == ["dev1", "dev2"]


def test_registry_entries_are_reduced_to_records():
    entries = [
        registry_entry(SWITCH_ID, "dev1", "external_temperature_sensor"),
        registry_entry("switch.broken"),  # no device
        "not an entry",
        registry_entry("no-domain"),
    ]

    records = discovery.records_from_entries(entries)

    assert [record.entity_id for record in records] == [SWITCH_ID, "switch.broken"]
    assert records[0].translation_key == "external_temperature_sensor"
    assert records[0].device_id == "dev1"
    assert records[0].platform == "zha"
    assert records[1].device_id is None


def test_the_devices_that_no_longer_exist_are_reported():
    stored = {"dev1": "sensor.a", "dev2": "sensor.b"}

    assert discovery.unknown_device_ids(stored, ["dev1"]) == ("dev2",)
    assert discovery.unknown_device_ids(stored, ["dev1", "dev2"]) == ()


def test_a_device_select_has_its_own_unique_id():
    unique_id = discovery.select_unique_id("dev1")

    assert unique_id == "remote_temperature_dev1"
    assert unique_id.startswith(const.SELECT_UNIQUE_ID_PREFIX)


@pytest.mark.parametrize(
    "identifiers",
    [
        frozenset(),
        {("mqtt", "0x1234")},  # a Zigbee2MQTT device
        {("zha", "")},
        {("zha", "   ")},
        {("zha", None)},
        {("not-a-pair",)},
        {"not-a-tuple"},
        None,
    ],
)
def test_a_device_without_a_zha_address_has_no_ieee(identifiers):
    device = types.SimpleNamespace(identifiers=identifiers)

    assert discovery.zha_ieee(device) is None


def test_the_zha_address_wins_among_several_identifiers():
    device = types.SimpleNamespace(
        identifiers={("zha", " 00:12:4b:00:01 "), ("mqtt", "0x1234")}
    )

    assert discovery.zha_ieee(device) == "00:12:4b:00:01"


# --------------------------------------------------------------------------- #
# Sources: what a Select may offer
# --------------------------------------------------------------------------- #


def test_a_temperature_sensor_is_offered():
    entries = [("sensor.room", SOURCE_ATTRIBUTES)]

    assert sources.temperature_sources(entries) == ("sensor.room",)


@pytest.mark.parametrize("unit", ["°C", "°F", "K"])
def test_every_supported_unit_is_offered(unit):
    attributes = {**SOURCE_ATTRIBUTES, "unit_of_measurement": unit}

    result = sources.temperature_sources([("sensor.room", attributes)])

    assert result == ("sensor.room",)


@pytest.mark.parametrize(
    "attributes",
    [
        {"unit_of_measurement": "°C"},
        {"device_class": "humidity", "unit_of_measurement": "°C"},
        {"device_class": "temperature"},
        {"device_class": "temperature", "unit_of_measurement": "°Ré"},
        None,
    ],
)
def test_a_sensor_that_is_not_a_supported_temperature_is_not_offered(attributes):
    assert sources.temperature_sources([("sensor.room", attributes)]) == ()


def test_only_sensors_are_offered():
    entries = [
        ("sensor.room", SOURCE_ATTRIBUTES),
        ("number.trvzb_value", TARGET_ATTRIBUTES),
        ("switch.trvzb_sensor", {}),
    ]

    assert sources.temperature_sources(entries) == ("sensor.room",)


def test_a_sensor_on_the_device_itself_is_not_offered():
    entries = [("sensor.room", SOURCE_ATTRIBUTES), ("sensor.trvzb", SOURCE_ATTRIBUTES)]
    device_of = {"sensor.room": "dev_other", "sensor.trvzb": "dev1"}.get

    result = sources.temperature_sources(
        entries, device_of=device_of, exclude_device_id="dev1"
    )

    assert result == ("sensor.room",)


def test_the_options_are_sorted_and_an_unavailable_sensor_stays():
    entries = [
        ("sensor.zulu", SOURCE_ATTRIBUTES),
        ("sensor.alpha", SOURCE_ATTRIBUTES),
    ]

    assert sources.temperature_sources(entries) == ("sensor.alpha", "sensor.zulu")


# --------------------------------------------------------------------------- #
# Store: every device's choice, in the entry options
# --------------------------------------------------------------------------- #


def test_the_stored_sources_round_trip():
    options = stored_sources(dev1="sensor.a", dev2="sensor.b")

    assert store.read_sources(options) == {"dev1": "sensor.a", "dev2": "sensor.b"}


def test_options_without_the_key_hold_nothing():
    assert store.read_sources({}) == {}
    assert store.read_sources(None) == {}
    assert store.read_sources({"remote_temperature_sources": "nope"}) == {}


def test_a_broken_row_does_not_lose_the_others():
    options = {"remote_temperature_sources": {"dev1": "sensor.a", "dev2": 42, "": "x"}}

    assert store.read_sources(options) == {"dev1": "sensor.a"}


def test_one_device_source_is_replaced():
    options = stored_sources(dev1="sensor.a", dev2="sensor.b")

    result = store.with_source(options, "dev1", "sensor.new")

    assert result["remote_temperature_sources"] == {
        "dev1": "sensor.new",
        "dev2": "sensor.b",
    }
    # the original options are untouched
    assert options["remote_temperature_sources"]["dev1"] == "sensor.a"


def test_other_options_are_kept():
    result = store.with_source({"other": 1}, "dev1", "sensor.a")

    assert result["other"] == 1
    assert result["remote_temperature_sources"] == {"dev1": "sensor.a"}


def test_devices_can_be_forgotten():
    options = stored_sources(dev1="sensor.a", dev2="sensor.b")

    result = store.without_devices(options, ["dev1"])

    assert result["remote_temperature_sources"] == {"dev2": "sensor.b"}


# --------------------------------------------------------------------------- #
# Reading a source
# --------------------------------------------------------------------------- #


def test_a_temperature_sensor_is_read():
    reading = sync.read_source("21.5", SOURCE_ATTRIBUTES)

    assert reading == SourceReading(value=21.5, unit="°C")


@pytest.mark.parametrize(
    "state", ["unknown", "unavailable", "", "warm", "nan", "inf", None]
)
def test_a_source_state_without_a_number_is_not_read(state):
    assert sync.read_source(state, SOURCE_ATTRIBUTES) is None


@pytest.mark.parametrize(
    "attributes",
    [
        {"unit_of_measurement": "°C"},
        {"device_class": "humidity", "unit_of_measurement": "°C"},
        {"device_class": "temperature"},
        {"device_class": "temperature", "unit_of_measurement": "°Ré"},
        {"device_class": "temperature", "unit_of_measurement": 42},
    ],
)
def test_a_source_that_is_not_a_supported_temperature_is_not_read(attributes):
    assert sync.read_source("21.5", attributes) is None


# --------------------------------------------------------------------------- #
# Reading a target's limits
# --------------------------------------------------------------------------- #


def test_a_target_is_read_from_its_attributes():
    spec = sync.read_target("20.0", TARGET_ATTRIBUTES)

    assert spec == TargetSpec(unit="°C", min_value=0.0, max_value=99.9, step=0.1)


def test_a_target_without_limits_is_still_usable():
    spec = sync.read_target("20.0", {"unit_of_measurement": "°F"})

    assert spec == TargetSpec(unit="°F")


@pytest.mark.parametrize(
    ("state", "attributes"),
    [
        ("unavailable", {"unit_of_measurement": "°C"}),
        ("unknown", {"unit_of_measurement": "°C"}),
        ("20.0", {"unit_of_measurement": "°Ré"}),
        ("20.0", {}),
        ("20.0", {"unit_of_measurement": "°C", "min": "cold"}),
        ("20.0", {"unit_of_measurement": "°C", "max": object()}),
        ("20.0", {"unit_of_measurement": "°C", "min": 10, "max": 5}),
        ("20.0", {"unit_of_measurement": "°C", "step": "fine"}),
    ],
)
def test_an_unusable_target_is_not_read(state, attributes):
    assert sync.read_target(state, attributes) is None


def test_a_non_positive_step_is_ignored():
    spec = sync.read_target("20.0", {"unit_of_measurement": "°C", "step": 0})

    assert spec is not None
    assert spec.step is None


# --------------------------------------------------------------------------- #
# Converting, clamping and snapping
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("value", "from_unit", "to_unit", "expected"),
    [
        (20.0, "°C", "°C", 20.0),
        (20.0, "°C", "°F", 68.0),
        (68.0, "°F", "°C", 20.0),
        (0.0, "°C", "K", 273.15),
        (293.15, "K", "°C", 20.0),
        (68.0, "°F", "K", 293.15),
        (293.15, "K", "°F", 68.0),
    ],
)
def test_every_conversion(value, from_unit, to_unit, expected):
    converted = sync.convert_temperature(value, from_unit, to_unit)

    assert converted == pytest.approx(expected)


@pytest.mark.parametrize(("from_unit", "to_unit"), [("°Ré", "°C"), ("°C", "°Ré")])
def test_an_unsupported_unit_is_refused(from_unit, to_unit):
    with pytest.raises(ValueError):
        sync.convert_temperature(20.0, from_unit, to_unit)


def test_a_value_in_range_is_written_as_read():
    prepared = sync.prepare_value(
        SourceReading(21.5, "°C"),
        TargetSpec(unit="°C", min_value=0.0, max_value=99.9, step=0.1),
    )

    assert prepared.value == 21.5
    assert prepared.converted == 21.5
    assert prepared.clamped is False


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [(68.0, "°F", 20.0), (293.15, "K", 20.0)],
)
def test_the_reading_is_converted_to_the_target_unit(value, unit, expected):
    prepared = sync.prepare_value(
        SourceReading(value, unit),
        TargetSpec(unit="°C", min_value=0.0, max_value=99.9, step=0.1),
    )

    assert prepared.value == pytest.approx(expected)


@pytest.mark.parametrize(("value", "expected"), [(65.0, 60.0), (-5.0, 0.0)])
def test_a_value_outside_the_target_range_is_clamped(value, expected):
    prepared = sync.prepare_value(
        SourceReading(value, "°C"),
        TargetSpec(unit="°C", min_value=0.0, max_value=60.0, step=0.1),
    )

    assert prepared.value == expected
    assert prepared.converted == value
    assert prepared.clamped is True


@pytest.mark.parametrize(("value", "expected"), [(21.24, 21.2), (21.26, 21.3)])
def test_the_value_is_snapped_to_the_target_step(value, expected):
    prepared = sync.prepare_value(
        SourceReading(value, "°C"),
        TargetSpec(unit="°C", min_value=0.0, max_value=99.9, step=0.1),
    )

    assert prepared.value == expected


def test_a_coarser_step_is_respected():
    target = TargetSpec(unit="°C", min_value=0.0, max_value=99.9, step=0.5)

    assert sync.prepare_value(SourceReading(21.3, "°C"), target).value == 21.5
    assert sync.prepare_value(SourceReading(21.2, "°C"), target).value == 21.0


def test_the_step_grid_is_counted_from_the_target_minimum():
    target = TargetSpec(unit="°C", min_value=0.05, max_value=10.0, step=0.1)

    prepared = sync.prepare_value(SourceReading(0.34, "°C"), target)

    assert prepared.value == 0.35


def test_snapping_leaves_no_float_dust():
    target = TargetSpec(unit="°C", min_value=0.0, max_value=99.9, step=0.1)

    prepared = sync.prepare_value(SourceReading(21.1, "°C"), target)

    assert repr(prepared.value) == "21.1"


def test_snapping_never_leaves_the_target_range():
    target = TargetSpec(unit="°C", min_value=0.0, max_value=99.95, step=0.1)

    for value in (0.0, 0.04, 99.9, 99.94, 99.95, 99.96, 120.0):
        prepared = sync.prepare_value(SourceReading(value, "°C"), target)

        assert target.min_value <= prepared.value <= target.max_value, value


def test_a_target_without_a_step_gets_the_converted_value():
    prepared = sync.prepare_value(SourceReading(21.123456, "°C"), TargetSpec(unit="°C"))

    assert prepared.value == 21.123456
    assert prepared.clamped is False


# --------------------------------------------------------------------------- #
# Whether to write at all
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("last_written", "force", "expected"),
    [
        (None, False, True),
        (None, True, True),
        (21.5, False, False),
        (21.5, True, True),
        (21.4, False, True),
    ],
)
def test_whether_an_unchanged_value_is_written(last_written, force, expected):
    assert sync.should_write(21.5, last_written, force=force) is expected


# --------------------------------------------------------------------------- #
# Writing an attribute target
# --------------------------------------------------------------------------- #


def _ultra_target() -> AttributeTarget:
    """Return the SNZB-02UL's temperature attribute as its profile has it."""
    return profiles.profile_for("SONOFF", "SNZB-02UL").target


def test_an_attribute_target_brings_its_own_bounds():
    assert sync.attribute_spec(_ultra_target()) == TargetSpec(
        unit="°C", min_value=-20.0, max_value=60.0, step=0.1
    )


@pytest.mark.parametrize(
    ("value", "scale", "expected"),
    [
        (21.5, 100.0, 2150),
        (-12.34, 100.0, -1234),
        (0.0, 100.0, 0),
        (21.26, 100.0, 2126),
        (21.5, 1.0, 22),  # half goes away from zero, as in the blueprints
        (-21.5, 1.0, -22),
    ],
)
def test_the_value_is_scaled_to_what_the_attribute_stores(value, scale, expected):
    assert sync.scale_value(value, scale) == expected


def test_an_attribute_target_is_converted_clamped_and_scaled():
    target = _ultra_target()
    reading = SourceReading(68.0, "°F")

    prepared = sync.prepare_value(reading, sync.attribute_spec(target))

    assert prepared.value == 20.0
    assert sync.scale_value(prepared.value, target.scale) == 2000


def test_a_reading_outside_the_window_is_clamped_to_its_edge():
    target = _ultra_target()
    reading = SourceReading(75.0, "°C")

    prepared = sync.prepare_value(reading, sync.attribute_spec(target))

    assert prepared.value == 60.0
    assert prepared.clamped is True
    assert sync.scale_value(prepared.value, target.scale) == 6000


# --------------------------------------------------------------------------- #
# The glue that cannot be imported here
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("trigger", "force"),
    [
        (manager_module.SyncTrigger.STARTED, True),
        (manager_module.SyncTrigger.PERIODIC, True),
        (manager_module.SyncTrigger.STATE_CHANGE, False),
    ],
)
def test_which_triggers_force_a_rewrite(trigger, force):
    assert trigger.force is force


@pytest.mark.parametrize(
    "filename",
    [
        "__init__.py",
        "config_flow.py",
        "select.py",
        "features/manager.py",
        "features/remote_temperature/manager.py",
    ],
)
def test_the_home_assistant_facing_modules_compile(filename):
    """They cannot be imported here (no homeassistant), but must stay valid."""
    path = _PACKAGE_DIR / filename

    compile(path.read_text(encoding="utf-8"), str(path), "exec")
