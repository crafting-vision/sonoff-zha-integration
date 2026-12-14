"""Decision logic for the one-shot cold-boot ZHA reload — generalized.

No Home Assistant imports on purpose: everything here is unit-testable with
plain pytest (the venv has no ``homeassistant`` package), and the HA-facing
glue in ``__init__.py`` stays thin.

Why a reload is sometimes needed
-------------------------------
On a cold start ZHA resolves the quirks of its devices before this
integration's quirks are registered (``zha`` is a manifest dependency, so ZHA
sets up first; see the ``__init__.py`` docstring). What a bundled-model device
comes up as depends on whether upstream also maps the model:

- a model with NO upstream entry (most of the bundled ones: SNZB-02B, -02M,
  -02UL, -03PR2, -04PR2, -06P24, -09P) comes up as a BARE device with no
  quirk at all — every quirk entity missing;
- a model upstream ALSO maps (SNZB-02DR2 via ``zhaquirks.sonoff.snzb02d``'s
  ``applies_to``) comes up on the upstream entry — the entities upstream
  defines exist, the ones only this package defines are missing.

One ZHA reload, once the bundled quirks are registered, fixes both. Every
check here is fail-closed: when an API it relies on is missing or looks
different, it reports "no reload" rather than risk a full Zigbee network
restart on every boot. In particular a device counts only when its zigpy
device identifies as a bundled model AND the quirk it currently sits on is
either nothing (the bare-device case) or, by identity, the upstream entry
that the bundled quirk replaces. A device on any other entry — e.g. a quirk
from ``custom_quirks_path``, which ZHA purges and re-registers in front at
every gateway start — would land on that quirk again, so it does not count;
better no auto-heal than a spurious full Zigbee restart on every boot
forever.

Bundled quirk modules come in two shapes — the usual one-model module and
the multi-model module (a single knowledge-base script registering a device
family, e.g. MINI-ZB1GSP/GS/GP; see ``module_quirk_states``). Both feed the
same per-model state table and the same decision; only the state extraction
differs.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

#: Sentinel distinguishing "the attribute is absent" from "it is None".
_MISSING = object()


@dataclass(frozen=True)
class QuirkModelCheck:
    """The registration state of one bundled quirk, as the decision reads it."""

    #: (manufacturer, model) the quirk matches, from the quirk module.
    model_info: tuple[str, str]
    #: This package's registry entry for the model, or None if it failed to
    #: register (nothing to move a device ONTO, so the model never counts).
    registry_entry: Any
    #: The upstream entry the quirk replaces, or None when upstream does not
    #: map the model. A device on THIS entry, by identity, is one a reload
    #: moves onto the bundled quirk.
    builtin_entry: Any
    #: Whether a fresh resolution of the model would land on the bundled
    #: quirk (a later registration, e.g. from ``custom_quirks_path``, wins
    #: instead and a reload would resolve onto it again).
    effective: bool


@dataclass(frozen=True)
class ReloadDecision:
    """ZHA devices that a reload would fix, grouped by the reason."""

    #: Bundled-model devices that came up with no quirk at all.
    unquirked: tuple[Any, ...] = ()
    #: Bundled-model devices resolved to an upstream entry a bundled quirk
    #: replaces (the SNZB-02DR2 case).
    on_builtin_quirk: tuple[Any, ...] = ()

    @property
    def reload(self) -> bool:
        """Whether ZHA should be reloaded."""
        return bool(self.unquirked or self.on_builtin_quirk)

    def describe(self) -> str:
        """Human-readable list of the devices that triggered the reload."""
        parts = []
        if self.unquirked:
            parts.append(
                f"device(s) {_names(self.unquirked)} initialized without their "
                "bundled quirk"
            )
        if self.on_builtin_quirk:
            parts.append(
                f"device(s) {_names(self.on_builtin_quirk)} initialized on "
                "ZHA's built-in quirk, without the bundled one"
            )
        return "; ".join(parts)


def _names(devices: Iterable[Any]) -> str:
    return ", ".join(str(getattr(device, "name", device)) for device in devices)


def quirk_state(module: Any) -> QuirkModelCheck | None:
    """Read the registration state of one bundled quirk module.

    `module` is the quirk module (e.g. ``quirks.sonoff_snzb02b``), which the
    package's ``__init__`` leaves set to None when its import failed. None
    is returned when the module does not expose the expected attributes or
    its self-check fails — any surprise counts as "not registered" and the
    model is skipped (fail-closed).
    """
    manufacturer = getattr(module, "MANUFACTURER", None)
    model = getattr(module, "MODEL", None)
    entry = getattr(module, "REGISTRY_ENTRY", None)
    builtin_entry = getattr(module, "BUILTIN_ENTRY", None)
    if not isinstance(manufacturer, str) or not isinstance(model, str):
        return None
    if entry is None:
        return None
    try:
        effective = module.quirk_is_effective() is True
    except Exception:  # noqa: BLE001 - a failing self-check means "not ours"
        effective = False
    if builtin_entry is entry:
        builtin_entry = None
    return QuirkModelCheck(
        model_info=(manufacturer, model),
        registry_entry=entry,
        builtin_entry=builtin_entry,
        effective=effective,
    )


def module_quirk_states(module: Any) -> tuple[QuirkModelCheck, ...]:
    """Read the registration state of ONE bundled quirk module.

    Two module shapes exist; both fail closed on anything unexpected:

    - the usual single-model module (MANUFACTURER/MODEL/REGISTRY_ENTRY/
      BUILTIN_ENTRY/quirk_is_effective()) — one state, or none;
    - a multi-model module (one knowledge-base script registering a device
      family, e.g. the MINI-ZB1 script): it exposes REGISTRY_ENTRIES (a
      mapping model -> registry entry), optionally BUILTIN_ENTRIES (a
      mapping model -> upstream entry replaced; empty where upstream has
      none) and quirk_is_effective(model) — one state per model whose
      entry registered. A module exposing BOTH shapes is read through the
      multi-model mapping only.

    The decision logic (``decide_zha_reload``) and the reload mechanism
    are identical for both shapes: this only enumerates the state table.
    """
    entries = getattr(module, "REGISTRY_ENTRIES", None)
    if isinstance(entries, Mapping) and entries:
        manufacturer = getattr(module, "MANUFACTURER", None)
        if not isinstance(manufacturer, str):
            return ()
        builtin_entries = getattr(module, "BUILTIN_ENTRIES", None)
        if not isinstance(builtin_entries, Mapping):
            builtin_entries = {}
        states = []
        for model, entry in entries.items():
            if entry is None:
                continue
            try:
                effective = module.quirk_is_effective(model) is True
            except Exception:  # noqa: BLE001 - fail closed
                effective = False
            builtin_entry = builtin_entries.get(model)
            if builtin_entry is entry:
                builtin_entry = None
            states.append(
                QuirkModelCheck(
                    model_info=(manufacturer, model),
                    registry_entry=entry,
                    builtin_entry=builtin_entry,
                    effective=effective,
                )
            )
        return tuple(states)

    state = quirk_state(module)
    return (state,) if state is not None else ()


def bundled_quirk_states(quirks_package: Any) -> tuple[QuirkModelCheck, ...]:
    """Read the registration state of every bundled quirk of the package.

    `quirks_package` is this integration's ``quirks`` package (or any object
    exposing ``BUNDLED_QUIRK_MODULES`` and the imported module under the
    same name). Modules that failed to import (attribute None) or to
    register are skipped here; they never trigger a reload.
    """
    names = getattr(quirks_package, "BUNDLED_QUIRK_MODULES", ())
    states = []
    for name in names:
        states.extend(module_quirk_states(getattr(quirks_package, name, None)))
    return tuple(states)


def decide_zha_reload(
    devices: Iterable[Any],
    *,
    already_reloaded: bool,
    quirk_states: Iterable[QuirkModelCheck],
    entry_attr: Any,
) -> ReloadDecision:
    """Decide whether ZHA must be reloaded once to apply the bundled quirks.

    `devices` are ZHA devices (``gateway.devices.values()``); `quirk_states`
    are the bundled quirks' registration states (see ``bundled_quirk_states``).
    A device counts when its zigpy device (``device.device`` — matching on
    the zigpy device, like the registry does, since the model ZHA shows can
    be rewritten by a declarative quirk) identifies as one of the bundled
    models AND one of:

    - it has no quirk at all (no ``entry_attr`` attribute on the zigpy
      device): the bare-device cold-start case for models without upstream
      support;
    - its stored registry entry is, by identity, the upstream entry the
      bundled quirk for its model replaces: the SNZB-02DR2 cold-start case.

    A device whose quirk entry is already the bundled one is fine; a device
    on any OTHER entry (e.g. a ``custom_quirks_path`` quirk that ZHA
    re-registers in front at every gateway start) does not count — a reload
    would resolve onto that quirk again.

    Nothing is reported when ZHA was already reloaded in this HA session,
    the model's quirk failed to register (nothing to move onto), a later
    registration keeps winning (`effective` False) or the ZHA API for
    storing entries on devices is unusable (`entry_attr` not a non-empty
    string). All of those fail closed.
    """
    if already_reloaded:
        return ReloadDecision()
    if not isinstance(entry_attr, str) or not entry_attr:
        return ReloadDecision()

    table = _states_by_model(quirk_states)
    if not table:
        return ReloadDecision()

    unquirked: list[Any] = []
    on_builtin: list[Any] = []
    for device in devices:
        zigpy_device = getattr(device, "device", None)
        if zigpy_device is None:
            continue
        state = table.get(
            (getattr(zigpy_device, "manufacturer", None),
             getattr(zigpy_device, "model", None))
        )
        if state is None or state.registry_entry is None or not state.effective:
            continue
        current = getattr(zigpy_device, entry_attr, _MISSING)
        if current is _MISSING or current is None:
            unquirked.append(device)
        elif current is state.registry_entry:
            continue
        elif current is state.builtin_entry:
            on_builtin.append(device)
        # any other entry: not one a reload is sure to fix — fail closed.
    return ReloadDecision(tuple(unquirked), tuple(on_builtin))


def _states_by_model(
    quirk_states: Iterable[QuirkModelCheck],
) -> Mapping[tuple[str, str], QuirkModelCheck]:
    """Index the quirk states by (manufacturer, model); later wins."""
    table: dict[tuple[str, str], QuirkModelCheck] = {}
    for state in quirk_states:
        table[state.model_info] = state
    return table


def registry_entry_attr() -> str | None:
    """Name of the attribute ZHA stores a resolved device's quirk entry under.

    None if the ZHA library does not expose it (API drift): the reload check
    is then skipped.
    """
    try:
        from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR
    except Exception:  # noqa: BLE001 - ZHA library internals, fail closed
        return None
    if isinstance(QUIRK_REGISTRY_ENTRY_ATTR, str) and QUIRK_REGISTRY_ENTRY_ATTR:
        return QUIRK_REGISTRY_ENTRY_ATTR
    return None
