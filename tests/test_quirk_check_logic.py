"""Decision logic for the one-shot cold-boot ZHA reload (quirk_check_logic.py).

On a cold start ZHA resolves the quirks of its devices BEFORE this integration
registers its bundled one: an SNZB-02DR2 lands on the upstream
``zhaquirks.sonoff.snzb02d`` entry and its remote sensor entities are missing.
The integration reloads ZHA once per session; here the pure decision is
verified, without Home Assistant.

Like the predecessor project's tests, the pure module is loaded from file: the
integration package is not importable here (its ``__init__`` requires
homeassistant).
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import types
from unittest import mock

from conftest import build_zigpy_device
import pytest
import sonoff_snzb02dr2
from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR
from zhaquirks import ZHA_DEVICE_REGISTRY
import zhaquirks.sonoff.snzb02d as builtin_snzb02d

_PACKAGE_DIR = pathlib.Path(__file__).parents[1] / "custom_components/sonoff_zha"


def _load(name: str, filename: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, _PACKAGE_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    # @dataclass resolves annotations via sys.modules[cls.__module__].
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


logic = _load("_sonoff_zha_quirk_check_logic", "quirk_check_logic.py")
const = _load("_sonoff_zha_const_quirk_check", "const.py")
decide_zha_reload = logic.decide_zha_reload

#: Placeholders for registry entries: the decision compares by identity.
OURS = object()
BUILTIN = object()
#: A third SNZB-02DR2 quirk, e.g. one from custom_quirks_path.
CUSTOM = object()
ATTR = "_quirk_registry_entry"

MODEL_INFO = ("SONOFF", "SNZB-02DR2")


def _zigpy(manufacturer="SONOFF", model="SNZB-02DR2", entry=None, attr=ATTR):
    """Fake zigpy device; without `entry` the attribute is absent entirely."""
    device = types.SimpleNamespace(manufacturer=manufacturer, model=model)
    if entry is not None:
        setattr(device, attr, entry)
    return device


def _sensor(name="Living room", entry=BUILTIN, manufacturer="SONOFF",
            model="SNZB-02DR2", zha_model=None):
    """Return a ZHA SNZB-02DR2 device resolved onto `entry`."""
    return types.SimpleNamespace(
        name=name,
        model=zha_model if zha_model is not None else model,
        quirk_applied=entry is not None,
        device=_zigpy(manufacturer, model, entry),
    )


def _decide(devices, **overrides):
    kwargs = {
        "already_reloaded": False,
        "model_info": const.SNZB02DR2_MODEL_INFO,
        "builtin_entry": BUILTIN,
        "effective": True,
        "entry_attr": ATTR,
    }
    kwargs.update(overrides)
    return decide_zha_reload(devices, **kwargs)


# --------------------------------------------------------------------------- #
# A device on the built-in entry is the one a reload fixes
# --------------------------------------------------------------------------- #


def test_device_on_builtin_entry_triggers_reload():
    sensor = _sensor()

    decision = _decide([sensor])

    assert decision.reload is True
    assert decision.snzb02dr2_on_builtin_quirk == (sensor,)


def test_device_on_our_entry_does_not_trigger_reload():
    assert _decide([_sensor(entry=OURS)]).reload is False


def test_device_on_a_third_quirk_does_not_trigger_reload():
    # E.g. a SNZB-02DR2 quirk in custom_quirks_path: ZHA re-registers it at
    # every gateway start and it wins again, so a reload would change nothing
    # (a full Zigbee network restart for nothing at every boot).
    assert _decide([_sensor(entry=CUSTOM)]).reload is False


def test_entries_are_compared_by_identity():
    """An entry "equal" to the built-in but not the same does not count.

    Fail-closed: if ZHA ever stored a COPY of the entry on the device, the
    identity comparison does not fire — no spurious reload at every start.
    """

    class LooksLikeBuiltin:
        def __eq__(self, other):
            return True

        __hash__ = object.__hash__

    assert _decide([_sensor(entry=LooksLikeBuiltin())]).reload is False


@pytest.mark.parametrize(
    ("manufacturer", "model"),
    [
        ("SONOFF", "SNZB-02D"),
        ("eWeLink", "SNZB-02DR2"),
        ("SONOFF", "SNZB-02P"),
        ("SONOFF", None),
    ],
)
def test_only_the_sonoff_snzb02dr2_is_checked(manufacturer, model):
    sensor = _sensor(manufacturer=manufacturer, model=model, zha_model="SNZB-02DR2")

    assert _decide([sensor]).reload is False


def test_match_uses_the_zigpy_device_not_the_zha_model():
    # The registry matches the zigpy device's manufacturer/model; the model
    # ZHA shows can be rewritten by a declarative quirk.
    sensor = _sensor(zha_model="AirGuard TH")

    assert _decide([sensor]).snzb02dr2_on_builtin_quirk == (sensor,)


def test_device_without_zigpy_device_is_skipped():
    sensor = types.SimpleNamespace(name="Living room", model="SNZB-02DR2",
                                   quirk_applied=True)

    assert _decide([sensor]).reload is False


def test_device_without_registry_entry_attribute_is_skipped():
    # Attribute absent: an unquirked device and a renamed ZHA attribute look
    # the same, so no reload (fail-closed). On the supported HA floor the
    # upstream quirk always matches first, so this is API-drift territory.
    assert _decide([_sensor(entry=None)]).reload is False


def test_entry_stored_under_another_name_is_skipped():
    sensor = _sensor()
    sensor.device = _zigpy(entry=BUILTIN, attr="_renamed_entry")

    assert _decide([sensor]).reload is False


def test_multiple_devices_share_one_reload():
    living_room, garage = _sensor("Living room"), _sensor("Garage")

    decision = _decide([living_room, _sensor("Mine", entry=OURS), garage])

    assert decision.reload is True
    assert decision.snzb02dr2_on_builtin_quirk == (living_room, garage)


def test_no_devices_no_reload():
    assert _decide([]).reload is False


def test_devices_iterable_is_consumed_once():
    # The caller passes gateway.devices.values(): a single pass.
    devices = iter([_sensor(), _sensor("Garage")])

    decision = _decide(devices)

    assert len(decision.snzb02dr2_on_builtin_quirk) == 2


# --------------------------------------------------------------------------- #
# Fail-closed guards: no auto-heal over a useless network restart
# --------------------------------------------------------------------------- #


def test_already_reloaded_session_never_reloads_again():
    assert _decide([_sensor()], already_reloaded=True).reload is False


def test_quirk_not_registered_never_triggers_reload():
    assert _decide([_sensor()], builtin_entry=None, effective=False).reload is False


def test_quirk_not_effective_does_not_trigger_reload():
    # Another SNZB-02DR2 quirk registered after ours wins: a reload would
    # resolve onto it again, i.e. a network restart for nothing.
    assert _decide([_sensor()], effective=False).reload is False


@pytest.mark.parametrize("entry_attr", [None, "", 42])
def test_missing_registry_entry_api_skips_the_check(entry_attr):
    assert _decide([_sensor()], entry_attr=entry_attr).reload is False


def test_missing_builtin_entry_wins_over_an_inconsistent_effective_flag():
    # Without the built-in entry there is nothing to compare against: even an
    # inconsistent "effective" flag must not start a reload.
    assert _decide([_sensor()], builtin_entry=None, effective=True).reload is False


# --------------------------------------------------------------------------- #
# Log message
# --------------------------------------------------------------------------- #


def test_describe_lists_the_devices():
    decision = _decide([_sensor("Living room"), _sensor("Garage")])

    text = decision.describe()

    assert "SNZB-02DR2" in text
    assert "Living room, Garage" in text
    assert "remote sensor" in text


def test_describe_empty_when_no_reload():
    assert _decide([_sensor(entry=OURS)]).describe() == ""


def test_describe_falls_back_to_the_device_when_nameless():
    sensor = types.SimpleNamespace(
        model="SNZB-02DR2", quirk_applied=True, device=_zigpy(entry=BUILTIN)
    )

    assert str(sensor) in _decide([sensor]).describe()


# --------------------------------------------------------------------------- #
# Quirk state and the ZHA API (read by the integration)
# --------------------------------------------------------------------------- #


def test_registry_entry_attr_is_the_zha_constant():
    assert logic.registry_entry_attr() == QUIRK_REGISTRY_ENTRY_ATTR


def test_registry_entry_attr_is_none_when_zha_api_is_missing():
    with mock.patch.dict(sys.modules, {"zha.quirks": None}):
        assert logic.registry_entry_attr() is None


def test_registry_entry_attr_is_none_when_constant_is_gone():
    fake = types.ModuleType("zha.quirks")
    with mock.patch.dict(sys.modules, {"zha.quirks": fake}):
        assert logic.registry_entry_attr() is None


def test_quirk_state_of_the_real_module():
    builtin_entry, effective = logic.quirk_state(sonoff_snzb02dr2)

    # The entry returned is the upstream built-in one our quirk replaces:
    # the only one a reload really moves a device off.
    assert builtin_entry is sonoff_snzb02dr2.BUILTIN_ENTRY
    assert builtin_entry.source.module == builtin_snzb02d.__name__
    assert (MODEL_INFO) in tuple(builtin_entry.device_match.applies_to)
    assert effective is True


def test_quirk_state_when_module_failed_to_import():
    # quirks/__init__.py leaves sonoff_snzb02dr2 = None if the import fails.
    assert logic.quirk_state(None) == (None, False)


def _module(registry_entry=OURS, builtin_entry=BUILTIN, effective=lambda: True):
    return types.SimpleNamespace(
        REGISTRY_ENTRY=registry_entry,
        BUILTIN_ENTRY=builtin_entry,
        quirk_is_effective=effective,
    )


def test_quirk_state_when_not_registered():
    assert logic.quirk_state(_module(registry_entry=None)) == (None, False)


@pytest.mark.parametrize("builtin_entry", [None, OURS])
def test_quirk_state_without_a_distinct_builtin_entry(builtin_entry):
    # A module version that does not expose a distinct built-in entry, or an
    # inconsistent one pointing at itself.
    assert logic.quirk_state(_module(builtin_entry=builtin_entry)) == (None, False)


def test_quirk_state_of_a_module_without_builtin_entry_attribute():
    module = types.SimpleNamespace(REGISTRY_ENTRY=OURS,
                                   quirk_is_effective=lambda: True)

    assert logic.quirk_state(module) == (None, False)


def test_quirk_state_when_self_check_raises():
    def boom():
        raise RuntimeError("registry changed")

    assert logic.quirk_state(_module(effective=boom)) == (BUILTIN, False)


def test_quirk_state_requires_a_literal_true():
    assert logic.quirk_state(_module(effective=lambda: mock.MagicMock())) == (
        BUILTIN,
        False,
    )


def test_quirk_state_detects_a_later_registration():
    from zha.quirks import DeviceMatch, ModelInfo, QuirkRegistryEntry

    later = QuirkRegistryEntry(
        device_match=DeviceMatch(applies_to=(ModelInfo(*MODEL_INFO),)),
    )
    with ZHA_DEVICE_REGISTRY.preserve_state():
        ZHA_DEVICE_REGISTRY.register(later)
        assert logic.quirk_state(sonoff_snzb02dr2) == (
            sonoff_snzb02dr2.BUILTIN_ENTRY,
            False,
        )


# --------------------------------------------------------------------------- #
# Real scenario: cold boot with the real registry
# --------------------------------------------------------------------------- #


def _zha_device(zigpy_device, name):
    """Minimal ZHA device: exposes the zigpy device as `.device`."""
    return types.SimpleNamespace(
        name=name,
        model=zigpy_device.model,
        quirk_applied=hasattr(zigpy_device, QUIRK_REGISTRY_ENTRY_ATTR),
        device=zigpy_device,
    )


def _decide_live(devices):
    builtin_entry, effective = logic.quirk_state(sonoff_snzb02dr2)
    return decide_zha_reload(
        devices,
        already_reloaded=False,
        model_info=const.SNZB02DR2_MODEL_INFO,
        builtin_entry=builtin_entry,
        effective=effective,
        entry_attr=logic.registry_entry_attr(),
    )


def test_cold_boot_builtin_resolution_reloads_then_settles(app):
    """Before the reload: built-in entry -> reload. After: our entry -> stop."""
    with ZHA_DEVICE_REGISTRY.preserve_state():
        # Cold boot: ZHA resolves its devices when only the built-in quirk
        # exists in the registry.
        ZHA_DEVICE_REGISTRY.remove(sonoff_snzb02dr2.REGISTRY_ENTRY)
        before = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app))
    assert getattr(
        before, QUIRK_REGISTRY_ENTRY_ATTR
    ).source.module == builtin_snzb02d.__name__

    # Then the integration has registered its quirk: ZHA must be reloaded.
    sensor = _zha_device(before, "Living room")
    decision = _decide_live([sensor])
    assert decision.reload is True
    assert decision.snzb02dr2_on_builtin_quirk == (sensor,)

    # The reload recreates the zigpy devices, which now resolve onto ours.
    after = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app))
    assert getattr(after, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb02dr2.REGISTRY_ENTRY
    assert _decide_live([_zha_device(after, "Living room")]).reload is False


def test_cold_boot_with_a_custom_quirk_does_not_reload(app):
    """A SNZB-02DR2 quirk in custom_quirks_path: no useless reload each boot.

    At cold boot zhaquirks.setup() registers the custom quirk after the
    built-in, so the sensor resolves onto it; this integration then registers
    its quirk, which at that point wins. But every ZHA gateway start purges
    and re-imports the custom quirks (they return in front): a reload would
    resolve onto the custom quirk again. Hence no reload.
    """
    from zha.quirks import DeviceMatch, ModelInfo, QuirkRegistryEntry

    custom = QuirkRegistryEntry(
        device_match=DeviceMatch(applies_to=(ModelInfo(*MODEL_INFO),)),
    )
    with ZHA_DEVICE_REGISTRY.preserve_state():
        ZHA_DEVICE_REGISTRY.remove(sonoff_snzb02dr2.REGISTRY_ENTRY)
        ZHA_DEVICE_REGISTRY.register(custom)
        resolved = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app))
        assert getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is custom

        # The integration registers its quirk after: now ours wins...
        ZHA_DEVICE_REGISTRY.register(sonoff_snzb02dr2.REGISTRY_ENTRY)
        assert sonoff_snzb02dr2.quirk_is_effective() is True

        # ...but the sensor is on the custom entry, not the built-in: no reload.
        assert _decide_live([_zha_device(resolved, "Garage")]).reload is False


def test_another_device_is_not_mistaken_for_snzb02dr2(app):
    # A device of another model (raw zigpy device, no resolution needed):
    # the decision only reads its manufacturer/model and entry.
    other = build_zigpy_device(app, model="SWV-ZF2")

    assert _decide_live([_zha_device(other, "Valve")]).reload is False


# --------------------------------------------------------------------------- #
# Integration constants
# --------------------------------------------------------------------------- #


def test_model_info_matches_the_quirk():
    assert const.SNZB02DR2_MODEL_INFO == (
        sonoff_snzb02dr2.MANUFACTURER,
        sonoff_snzb02dr2.MODEL,
    )


def test_manifest_and_const_versions_match():
    manifest = json.loads((_PACKAGE_DIR / "manifest.json").read_text())

    assert manifest["version"] == const.VERSION
