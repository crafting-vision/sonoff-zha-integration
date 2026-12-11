"""Decision logic for the one-shot cold-boot ZHA reload.

No Home Assistant imports on purpose: everything here is unit-testable with
plain pytest (the venv has no ``homeassistant`` package), and the HA-facing
glue in ``__init__.py`` stays thin.

Why a reload is sometimes needed
-------------------------------
On a cold start ZHA resolves the quirks of its devices before this
integration's quirks are registered (``zha`` is a manifest dependency, so ZHA
sets up first; see the ``__init__.py`` docstring). A SNZB-02DR2 then comes up
on the upstream ``zhaquirks.sonoff.snzb02d`` entry — which maps the model
through ``applies_to`` but carries none of the remote-sensor entities — and its
remote temperature/humidity sensors and the "enable remote sensor readings"
switch are missing.

One ZHA reload, once the bundled quirk is registered, fixes it. Every check
here is fail-closed: when an API it relies on is missing or looks different,
it reports "no reload" rather than risk a full Zigbee network restart on
every boot. In particular a device counts only when it sits on the upstream
built-in entry itself (by identity): on any other entry (e.g. a quirk from
``custom_quirks_path``, which ZHA purges and re-registers in front at every
gateway start, or a copy of an entry should ZHA ever store one) a reload would
land on that quirk again — better no auto-heal than a spurious full Zigbee
restart on every boot forever.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ReloadDecision:
    """ZHA devices that a reload would fix, grouped by the reason."""

    #: SNZB-02DR2 devices resolved to the upstream entry the quirk replaces.
    snzb02dr2_on_builtin_quirk: tuple[Any, ...] = ()

    @property
    def reload(self) -> bool:
        """Whether ZHA should be reloaded."""
        return bool(self.snzb02dr2_on_builtin_quirk)

    def describe(self) -> str:
        """Human-readable list of the devices that triggered the reload."""
        if not self.snzb02dr2_on_builtin_quirk:
            return ""
        return (
            f"SNZB-02DR2 device(s) {_names(self.snzb02dr2_on_builtin_quirk)} "
            "initialized on ZHA's built-in quirk, without the remote sensor "
            "entities"
        )


def _names(devices: Iterable[Any]) -> str:
    return ", ".join(str(getattr(device, "name", device)) for device in devices)


def decide_zha_reload(
    devices: Iterable[Any],
    *,
    already_reloaded: bool,
    model_info: tuple[str, str],
    builtin_entry: Any,
    effective: bool,
    entry_attr: Any,
) -> ReloadDecision:
    """Decide whether ZHA must be reloaded once to apply the bundled quirk.

    `devices` are ZHA devices (``gateway.devices.values()``). A device counts
    when the zigpy device it wraps (``device.device``) identifies as
    `model_info` — matching on the zigpy device, like the registry does, since
    the model ZHA shows can be rewritten by a declarative quirk — and the
    registry entry stored on it (attribute `entry_attr`, i.e.
    ``zha.quirks.QUIRK_REGISTRY_ENTRY_ATTR``) is, by identity,
    `builtin_entry`: the upstream entry the bundled quirk replaces, the only
    one a reload is sure to move the device off. A device without that
    attribute is skipped too: an unquirked device and a renamed ZHA attribute
    look the same.

    Nothing is reported when ZHA was already reloaded in this HA session, the
    bundled quirk is not registered (`builtin_entry` None — nothing was
    registered to move the device ONTO), a later registration keeps winning
    (`effective` not True — a reload would resolve to that other quirk again)
    or the ZHA API for storing entries on devices is unusable (`entry_attr`
    not a non-empty string).
    """
    if already_reloaded:
        return ReloadDecision()
    if builtin_entry is None or effective is not True:
        return ReloadDecision()
    if not isinstance(entry_attr, str) or not entry_attr:
        return ReloadDecision()

    needing_reload: list[Any] = []
    for device in devices:
        zigpy_device = getattr(device, "device", None)
        if zigpy_device is None:
            continue
        if _on_builtin_quirk(zigpy_device, model_info, builtin_entry, entry_attr):
            needing_reload.append(device)
    return ReloadDecision(tuple(needing_reload))


def _on_builtin_quirk(
    zigpy_device: Any,
    model_info: tuple[str, str],
    builtin_entry: Any,
    entry_attr: str,
) -> bool:
    """Whether `zigpy_device` is an SNZB-02DR2 resolved to exactly `builtin_entry`."""
    manufacturer, model = model_info
    if (
        getattr(zigpy_device, "manufacturer", None) != manufacturer
        or getattr(zigpy_device, "model", None) != model
    ):
        return False
    return getattr(zigpy_device, entry_attr, None) is builtin_entry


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


def quirk_state(module: Any) -> tuple[Any, bool]:
    """Return the upstream entry the bundled quirk replaces and whether it wins.

    `module` is ``quirks.sonoff_snzb02dr2``, which is None when it failed to
    import. Returns (None, False) when the quirk is not registered or does
    not expose an upstream entry distinct from its own; any error in the
    self-check counts as "does not win".
    """
    entry = getattr(module, "REGISTRY_ENTRY", None)
    builtin_entry = getattr(module, "BUILTIN_ENTRY", None)
    if entry is None or builtin_entry is None or builtin_entry is entry:
        return None, False
    try:
        effective = module.quirk_is_effective() is True
    except Exception:  # noqa: BLE001 - a failing self-check means "not ours"
        effective = False
    return builtin_entry, effective
