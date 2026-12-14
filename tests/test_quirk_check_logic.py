"""Generalized decision logic for the one-shot cold-boot ZHA reload.

On a cold start ZHA resolves the quirks of its devices BEFORE this
integration registers its bundled ones. Two shapes occur: a bundled-model
device without upstream support comes up BARE (no quirk at all), and the
SNZB-02DR2 — which upstream also maps — comes up on the upstream entry. The
integration reloads ZHA once per session; here the pure decision is verified,
without Home Assistant.

Like the predecessor project's tests, the pure module is loaded from file:
the integration package is not importable here (its ``__init__`` requires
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
import sonoff_snzb02b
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
QuirkModelCheck = logic.QuirkModelCheck

#: Placeholders for registry entries: the decision compares by identity.
OURS = object()
BUILTIN = object()
#: A third quirk for a bundled model, e.g. one from custom_quirks_path.
CUSTOM = object()
ATTR = "_quirk_registry_entry"

MODEL_02DR2 = ("SONOFF", "SNZB-02DR2")
MODEL_02B = ("SONOFF", "SNZB-02B")
MODEL_09P = ("SONOFF", "SNZB-09P")

#: The quirk modules as the integration's quirks package sees them. The real
#  package cannot be imported here (its parent __init__ requires homeassistant
#  and re-importing the modules through it would register duplicate entries),
#  so this namespace mirrors it over the already-imported modules.
import sonoff_snzb02m  # noqa: E402
import sonoff_snzb02ul  # noqa: E402
import sonoff_snzb03pr2  # noqa: E402
import sonoff_snzb04pr2  # noqa: E402
import sonoff_snzb06p24  # noqa: E402
import sonoff_snzb09p  # noqa: E402

_QUIRKS_PACKAGE = types.SimpleNamespace(
    BUNDLED_QUIRK_MODULES=(
        "sonoff_snzb02dr2",
        "sonoff_snzb02b",
        "sonoff_snzb02m",
        "sonoff_snzb02ul",
        "sonoff_snzb03pr2",
        "sonoff_snzb04pr2",
        "sonoff_snzb06p24",
        "sonoff_snzb09p",
    ),
    sonoff_snzb02dr2=sonoff_snzb02dr2,
    sonoff_snzb02b=sonoff_snzb02b,
    sonoff_snzb02m=sonoff_snzb02m,
    sonoff_snzb02ul=sonoff_snzb02ul,
    sonoff_snzb03pr2=sonoff_snzb03pr2,
    sonoff_snzb04pr2=sonoff_snzb04pr2,
    sonoff_snzb06p24=sonoff_snzb06p24,
    sonoff_snzb09p=sonoff_snzb09p,
)


#: Sentinel for "no quirk entry at all" in the helpers below.
_NO_QUIRK = object()


def _zigpy(manufacturer="SONOFF", model="SNZB-02B", entry=_NO_QUIRK, attr=ATTR):
    """Fake zigpy device; the default `entry` leaves the attribute absent."""
    device = types.SimpleNamespace(manufacturer=manufacturer, model=model)
    if entry is not _NO_QUIRK:
        setattr(device, attr, entry)
    return device


def _device(name="Sensor", model="SNZB-02B", entry=_NO_QUIRK, zha_model=None):
    """Return a ZHA device of a bundled model, resolved onto `entry`."""
    return types.SimpleNamespace(
        name=name,
        model=zha_model if zha_model is not None else model,
        quirk_applied=entry is not _NO_QUIRK and entry is not None,
        device=_zigpy(model=model, entry=entry),
    )


def _check(
    model_info,
    registry_entry=OURS,
    builtin_entry=None,
    effective=True,
):
    return QuirkModelCheck(
        model_info=model_info,
        registry_entry=registry_entry,
        builtin_entry=builtin_entry,
        effective=effective,
    )


#: Default states for _decide: the bare-device shape of the SNZB-02B.
_DEFAULT_STATES = (_check(MODEL_02B),)


def _decide(devices, states=None, **overrides):
    kwargs = {
        "already_reloaded": False,
        "quirk_states": _DEFAULT_STATES if states is None else states,
        "entry_attr": ATTR,
    }
    kwargs.update(overrides)
    return decide_zha_reload(devices, **kwargs)


# --------------------------------------------------------------------------- #
# The bare-device case: bundled model, upstream has no entry
# --------------------------------------------------------------------------- #


def test_unquirked_bundled_device_triggers_reload():
    sensor = _device("Living room")

    decision = _decide([sensor])

    assert decision.reload is True
    assert decision.unquirked == (sensor,)
    assert decision.on_builtin_quirk == ()


def test_device_on_our_entry_does_not_trigger_reload():
    assert _decide([_device(entry=OURS)]).reload is False


def test_entry_stored_as_none_counts_as_unquirked():
    # The attribute exists but holds None: indistinguishable in effect from
    # a bare device, and a reload is exactly what fixes it.
    sensor = _device(entry=None)

    decision = _decide([sensor])

    assert decision.unquirked == (sensor,)
    assert decision.reload is True


def test_device_on_a_third_quirk_does_not_trigger_reload():
    # E.g. a quirk for the same model in custom_quirks_path: ZHA re-registers
    # it at every gateway start and it wins again, so a reload would change
    # nothing (a full Zigbee network restart for nothing at every boot).
    assert _decide([_device(entry=CUSTOM)]).reload is False


def test_devices_of_other_models_are_ignored():
    other = _device("Valve", model="SWV-ZF2", zha_model="SWV-ZF2")

    assert _decide([other]).reload is False


def test_match_uses_the_zigpy_device_not_the_zha_model():
    # The registry matches the zigpy device's manufacturer/model; the model
    # ZHA shows can be rewritten by a declarative quirk.
    sensor = _device(zha_model="AirGuard TH Lite")

    assert _decide([sensor]).unquirked == (sensor,)


def test_device_without_zigpy_device_is_skipped():
    sensor = types.SimpleNamespace(name="Sensor", model="SNZB-02B", quirk_applied=True)

    assert _decide([sensor]).reload is False


def test_entry_stored_under_another_name_is_treated_as_missing():
    # A renamed ZHA attribute looks exactly like a bare device... but the
    # entry_attr passed in matches the new name, so resolution still works;
    # a DIFFERENT name means the API drifted and fail-closed applies via
    # the entry_attr guard. Here: attr present under the wrong name and the
    # check reading the right one sees a bare device -> reload.
    sensor = _device()
    sensor.device = _zigpy(entry=OURS, attr="_renamed_entry")

    assert _decide([sensor]).unquirked == (sensor,)


# --------------------------------------------------------------------------- #
# The upstream-entry case: the SNZB-02DR2 shape
# --------------------------------------------------------------------------- #


def _dr2_states(effective=True):
    return (
        _check(MODEL_02B),
        _check(
            MODEL_02DR2,
            registry_entry=OURS,
            builtin_entry=BUILTIN,
            effective=effective,
        ),
    )


def _dr2(name="Display", entry=BUILTIN):
    return _device(name, model="SNZB-02DR2", entry=entry)


def test_device_on_the_replaced_builtin_entry_triggers_reload():
    decision = _decide([_dr2()], states=_dr2_states())

    assert decision.reload is True
    assert decision.on_builtin_quirk == (_dr2(),)
    assert decision.unquirked == ()


def test_builtin_entries_are_compared_by_identity():
    """An entry "equal" to the builtin but not the same does not count.

    Fail-closed: if ZHA ever stored a COPY of the entry on the device, the
    identity comparison does not fire — no spurious reload at every start.
    """

    class LooksLikeBuiltin:
        def __eq__(self, other):
            return True

        __hash__ = object.__hash__

    sensor = _device(model="SNZB-02DR2", entry=LooksLikeBuiltin())

    assert _decide([sensor], states=_dr2_states()).reload is False


def test_our_entry_and_builtin_can_be_the_same_object_without_consequence():
    # quirk_state() normalizes a module whose BUILTIN_ENTRY is REGISTRY_ENTRY
    # (inconsistent) to None; a decision built directly from that state must
    # treat the device as unquirked only if it truly is.
    states = (_check(MODEL_02DR2, registry_entry=OURS, builtin_entry=OURS),)

    assert _decide([_dr2(entry=OURS)], states=states).reload is False


# --------------------------------------------------------------------------- #
# Mixed fleets and multiple bundled models
# --------------------------------------------------------------------------- #


def test_mixed_fleet_groups_both_reasons():
    bare_02b = _device("Basement")
    dr2_on_builtin = _dr2("Display")
    states = (_check(MODEL_02B), _check(MODEL_02DR2, builtin_entry=BUILTIN))

    decision = _decide(
        [_device("Fine", entry=OURS), dr2_on_builtin, bare_02b], states=states
    )

    assert decision.reload is True
    assert decision.unquirked == (bare_02b,)
    assert decision.on_builtin_quirk == (dr2_on_builtin,)


def test_states_for_the_same_model_last_one_wins():
    # The table is built per (manufacturer, model); a duplicate is a
    # programming error, but it must not crash.
    states = (_check(MODEL_02B, effective=True), _check(MODEL_02B, effective=False))

    assert _decide([_device()], states=states).reload is False


def test_no_devices_no_reload():
    assert _decide([]).reload is False


def test_devices_iterable_is_consumed_once():
    # The caller passes gateway.devices.values(): a single pass.
    devices = iter([_device("One"), _device("Two"), _dr2()])

    decision = _decide(devices, states=_dr2_states())

    assert len(decision.unquirked) == 2
    assert len(decision.on_builtin_quirk) == 1


# --------------------------------------------------------------------------- #
# Fail-closed guards: no auto-heal over a useless network restart
# --------------------------------------------------------------------------- #


def test_already_reloaded_session_never_reloads_again():
    decision = _decide([_device(), _dr2()], states=_dr2_states(), already_reloaded=True)

    assert decision.reload is False
    assert decision.unquirked == ()
    assert decision.on_builtin_quirk == ()


def test_ineffective_quirk_never_triggers_reload():
    # Another quirk for the model registered after ours wins: a reload would
    # resolve onto it again, i.e. a network restart for nothing. With every
    # bundled model shadowed, nothing can trigger.
    states = (_check(MODEL_02B, effective=False), _check(MODEL_09P, effective=False))

    assert _decide(
        [_device(), _device("Siren", model="SNZB-09P")], states=states
    ).reload is False


def test_effectiveness_is_per_model():
    # A custom quirk shadowing only the 02B leaves the 09P decision intact.
    states = (_check(MODEL_02B, effective=False), _check(MODEL_09P))
    siren = _device("Siren", model="SNZB-09P")

    decision = _decide([_device("Shadowed"), siren], states=states)

    assert decision.unquirked == (siren,)


def test_unregistered_quirk_never_triggers_reload():
    states = (_check(MODEL_02B, registry_entry=None),)

    assert _decide([_device()], states=states).reload is False


def test_no_states_no_reload():
    assert _decide([_device()], states=()).reload is False


@pytest.mark.parametrize("entry_attr", [None, "", 42])
def test_missing_registry_entry_api_skips_everything(entry_attr):
    assert _decide([_device(), _dr2()], states=_dr2_states(), entry_attr=entry_attr) \
        .reload is False


# --------------------------------------------------------------------------- #
# Log message
# --------------------------------------------------------------------------- #


def test_describe_lists_both_kinds_with_names():
    decision = _decide(
        [_device("Basement"), _dr2("Kitchen")], states=_dr2_states()
    )

    text = decision.describe()

    assert "Basement" in text and "without their bundled quirk" in text
    assert "Kitchen" in text and "built-in quirk" in text


def test_describe_empty_when_no_reload():
    assert _decide([_device(entry=OURS)]).describe() == ""


def test_describe_falls_back_to_the_device_when_nameless():
    sensor = types.SimpleNamespace(model="SNZB-02B", device=_zigpy())

    assert str(sensor) in _decide([sensor]).describe()


# --------------------------------------------------------------------------- #
# Reading the state of the real bundled modules
# --------------------------------------------------------------------------- #


def test_states_of_all_real_modules():
    for module in (sonoff_snzb02dr2, sonoff_snzb02b):
        state = logic.quirk_state(module)

        assert state is not None
        assert state.registry_entry is module.REGISTRY_ENTRY
        assert state.effective is True

    dr2 = logic.quirk_state(sonoff_snzb02dr2)
    assert dr2.builtin_entry is sonoff_snzb02dr2.BUILTIN_ENTRY
    assert dr2.builtin_entry.source.module == builtin_snzb02d.__name__

    bare = logic.quirk_state(sonoff_snzb02b)
    assert bare.builtin_entry is None


def test_bundled_quirk_states_reads_the_real_modules():
    states = logic.bundled_quirk_states(_QUIRKS_PACKAGE)

    assert len(states) == len(_QUIRKS_PACKAGE.BUNDLED_QUIRK_MODULES)
    assert {state.model_info[1] for state in states} == {
        "SNZB-02DR2", "SNZB-02B", "SNZB-02M", "SNZB-02UL",
        "SNZB-03PR2", "SNZB-04PR2", "SNZB-06P24", "SNZB-09P",
    }
    assert all(state.effective for state in states)


def test_quirk_state_when_module_failed_to_import():
    # quirks/__init__.py leaves a failed module set to None.
    assert logic.quirk_state(None) is None


def _module(**overrides):
    module = types.SimpleNamespace(
        MANUFACTURER="SONOFF",
        MODEL="SNZB-02B",
        REGISTRY_ENTRY=OURS,
        BUILTIN_ENTRY=None,
        quirk_is_effective=lambda: True,
    )
    for key, value in overrides.items():
        setattr(module, key, value)
    return module


@pytest.mark.parametrize(
    "overrides",
    [
        {"MODEL": None},
        {"MANUFACTURER": 42},
        {"REGISTRY_ENTRY": None},
    ],
)
def test_quirk_state_of_incomplete_modules(overrides):
    assert logic.quirk_state(_module(**overrides)) is None


def test_quirk_state_without_a_self_check_reads_as_ineffective():
    # A module whose quirk_is_effective is missing/unusable must fail closed:
    # a state comes back (the quirk IS registered) but never counts.
    state = logic.quirk_state(_module(quirk_is_effective=None))

    assert state is not None
    assert state.effective is False


def test_quirk_state_when_self_check_raises():
    def boom():
        raise RuntimeError("registry changed")

    state = logic.quirk_state(_module(quirk_is_effective=boom))

    assert state is not None
    assert state.effective is False


def test_quirk_state_requires_a_literal_true():
    state = logic.quirk_state(_module(quirk_is_effective=lambda: mock.MagicMock()))

    assert state.effective is False


def test_quirk_state_normalizes_self_referential_builtin_entry():
    state = logic.quirk_state(_module(BUILTIN_ENTRY=OURS))

    assert state.builtin_entry is None


def test_bundled_quirk_states_skips_failed_modules():
    package = types.SimpleNamespace(
        BUNDLED_QUIRK_MODULES=("gone", "present"),
        gone=None,
        present=_module(),
    )

    states = logic.bundled_quirk_states(package)

    assert len(states) == 1
    assert states[0].model_info == MODEL_02B


# --------------------------------------------------------------------------- #
# ZHA API (read by the integration)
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


# --------------------------------------------------------------------------- #
# Real scenario: cold boot with the real registry, both shapes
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
    return decide_zha_reload(
        devices,
        already_reloaded=False,
        quirk_states=logic.bundled_quirk_states(_QUIRKS_PACKAGE),
        entry_attr=logic.registry_entry_attr(),
    )


def test_cold_boot_bare_device_reloads_then_settles(app):
    """A model without upstream support: bare before, ours after the reload."""
    with ZHA_DEVICE_REGISTRY.preserve_state():
        # Cold boot: ZHA resolves its devices when our quirk is not yet
        # registered — the model still comes out of the interview bare.
        ZHA_DEVICE_REGISTRY.remove(sonoff_snzb02b.REGISTRY_ENTRY)
        before = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app, model="SNZB-02B"))
    assert not hasattr(before, QUIRK_REGISTRY_ENTRY_ATTR)

    # Then the integration has registered its quirk: ZHA must be reloaded.
    sensor = _zha_device(before, "Basement")
    decision = _decide_live([sensor])
    assert decision.reload is True
    assert decision.unquirked == (sensor,)

    # The reload recreates the zigpy devices, which now resolve onto ours.
    after = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app, model="SNZB-02B"))
    assert (
        getattr(after, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb02b.REGISTRY_ENTRY
    )
    assert _decide_live([_zha_device(after, "Basement")]).reload is False


def test_cold_boot_builtin_resolution_reloads_then_settles(app):
    """The SNZB-02DR2: on the upstream entry before, ours after the reload."""
    with ZHA_DEVICE_REGISTRY.preserve_state():
        ZHA_DEVICE_REGISTRY.remove(sonoff_snzb02dr2.REGISTRY_ENTRY)
        before = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app))
    assert getattr(
        before, QUIRK_REGISTRY_ENTRY_ATTR
    ).source.module == builtin_snzb02d.__name__

    sensor = _zha_device(before, "Display")
    decision = _decide_live([sensor])
    assert decision.reload is True
    assert decision.on_builtin_quirk == (sensor,)

    after = ZHA_DEVICE_REGISTRY.resolve(build_zigpy_device(app))
    assert getattr(after, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb02dr2.REGISTRY_ENTRY
    assert _decide_live([_zha_device(after, "Display")]).reload is False


def test_cold_boot_with_a_custom_quirk_does_not_reload(app):
    """A bundled model's quirk in custom_quirks_path: no useless reload.

    At cold boot zhaquirks.setup() registers the custom quirk after the
    built-in, so the device resolves onto it; this integration then registers
    its quirk, which at that point wins. But every ZHA gateway start purges
    and re-imports the custom quirks (they return in front): a reload would
    resolve onto the custom quirk again. Hence no reload.
    """
    from zha.quirks import DeviceMatch, ModelInfo, QuirkRegistryEntry

    custom = QuirkRegistryEntry(
        device_match=DeviceMatch(applies_to=(ModelInfo(*MODEL_02B),)),
    )
    with ZHA_DEVICE_REGISTRY.preserve_state():
        ZHA_DEVICE_REGISTRY.remove(sonoff_snzb02b.REGISTRY_ENTRY)
        ZHA_DEVICE_REGISTRY.register(custom)
        resolved = ZHA_DEVICE_REGISTRY.resolve(
            build_zigpy_device(app, model="SNZB-02B")
        )
        assert getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is custom

        # The integration registers its quirk after: now ours wins...
        ZHA_DEVICE_REGISTRY.register(sonoff_snzb02b.REGISTRY_ENTRY)
        assert sonoff_snzb02b.quirk_is_effective() is True

        # ...but the device is on the custom entry: no reload.
        assert _decide_live([_zha_device(resolved, "Garage")]).reload is False


def test_cold_boot_shadowed_model_does_not_mask_other_models(app):
    """A custom quirk on the 02B must not stop the 09P's bare case."""
    import sonoff_snzb09p
    from zha.quirks import DeviceMatch, ModelInfo, QuirkRegistryEntry

    custom = QuirkRegistryEntry(
        device_match=DeviceMatch(applies_to=(ModelInfo(*MODEL_02B),)),
    )
    with ZHA_DEVICE_REGISTRY.preserve_state():
        ZHA_DEVICE_REGISTRY.remove(sonoff_snzb02b.REGISTRY_ENTRY)
        ZHA_DEVICE_REGISTRY.register(custom)
        ZHA_DEVICE_REGISTRY.remove(sonoff_snzb09p.REGISTRY_ENTRY)
        bare_siren = ZHA_DEVICE_REGISTRY.resolve(
            build_zigpy_device(app, model="SNZB-09P")
        )

        ZHA_DEVICE_REGISTRY.register(sonoff_snzb02b.REGISTRY_ENTRY)
        ZHA_DEVICE_REGISTRY.register(sonoff_snzb09p.REGISTRY_ENTRY)

        decision = _decide_live([_zha_device(bare_siren, "Siren")])

    assert decision.unquirked == (_zha_device(bare_siren, "Siren"),)
    assert decision.reload is True


def test_another_device_is_not_mistaken_for_a_bundled_model(app):
    other = build_zigpy_device(app, model="SWV-ZF2")

    assert _decide_live([_zha_device(other, "Valve")]).reload is False


# --------------------------------------------------------------------------- #
# Integration constants
# --------------------------------------------------------------------------- #


def test_manifest_and_const_versions_match():
    manifest = json.loads((_PACKAGE_DIR / "manifest.json").read_text())

    assert manifest["version"] == const.VERSION
