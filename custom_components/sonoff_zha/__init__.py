"""SONOFF official ZHA support package.

This integration bundles the SONOFF Zigbee device support that has not (yet)
been merged into the upstream quirk library ZHA ships (``zhaquirks``), plus the
companion automation blueprints. Installing this integration is meant to be
"one install = full SONOFF support": no manual file uploads, no
``zha.custom_quirks_path`` edits, no blueprint imports. When a quirk is merged
upstream, the package slims and stops shipping it.

Its first job is to make sure the bundled quirk modules are imported, which
registers them into ZHA's quirk registry so ZHA applies them on device join /
interrogation — exactly as if they had been dropped into the directory
configured by ``zha.custom_quirks_path``.

The cold-start pitfall
----------------------
Quirks register themselves as a side effect of being imported (a
``QuirkBuilder(...).add_to_registry()`` call). The import below happens at
module load time — but that is NOT guaranteed to precede ZHA's device
enumeration: this integration declares ``zha`` as a manifest dependency, so on
a cold HA start ZHA sets up (and applies quirks to its devices) BEFORE this
module is imported. A device that is already mapped upstream then comes up on
the upstream quirk, without this package's entities — the same failure hit
live by the predecessor ``zha-sonoff-quirks`` package on 2026-08-09 (its SWV
valves came up with every custom entity ``unavailable``; the analysis lives in
that project's ``__init__.py`` docstring). For the SNZB-02DR2 the upstream
``zhaquirks.sonoff.snzb02d`` quirk has mapped the model through ``applies_to``
since PR zigpy/zha-device-handlers#4526 (2026-02-25), so a cold-start
SNZB-02DR2 lands there, without the remote sensor entities.

The fix is ``_async_ensure_quirk_applied``: after HA has started, inspect the
ZHA gateway and, if an SNZB-02DR2 still sits on the upstream built-in entry
while this package's quirk is registered and winning, reload the ZHA config
entry ONCE per HA session — by then the quirk is registered in-process, so the
reload re-resolves the devices with it applied. The decision is HA-free and
unit-tested (``quirk_check_logic.py``).

Blueprints
----------
At setup the bundled blueprints (``blueprints/``) are copied to
``<config>/blueprints/automation/sonoff_zha/`` where HA discovers them. A
destination file that differs from the bundled one is presumed user-modified
and is never overwritten (blueprints are the user's to customize once
imported); deleting the file and reloading the integration restores the
bundled version. The decision is pure and unit-tested
(``blueprint_logic.py``).

The config flow exists only so the integration can be enabled from the UI
with a single click.
"""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import HomeAssistant, callback

# Imported first of all for its side effect: registers the bundled quirks into
# ZHA's quirk registry. On a cold start this still happens AFTER ZHA set up
# (zha is a manifest dependency); _async_ensure_quirk_applied closes that gap
# and reads the quirk's state from quirks.sonoff_snzb02dr2.
from . import quirks
from .blueprint_logic import decide_blueprint_install, describe_install
from .const import (
    BLUEPRINTS_BUNDLED_DIR,
    BLUEPRINTS_SUBDIR,
    DOMAIN,
    SNZB02DR2_MODEL_INFO,
)
from .quirk_check_logic import (
    decide_zha_reload,
    quirk_state,
    registry_entry_attr,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the integration from a config entry.

    Quirk registration happened at import time; here the bundled blueprints
    are installed and the quirk-applied check is scheduled (see the module
    docstring for both).
    """
    hass.data.setdefault(DOMAIN, {})
    await hass.async_add_executor_job(_install_blueprints, hass)
    _async_schedule_quirk_check(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry.

    Nothing is undone: quirk registration persists for the lifetime of the HA
    process (devices already resolved would keep their quirk anyway) and the
    installed blueprints stay — they are user-visible configuration now. A
    restart is required to fully remove the quirks.
    """
    hass.data.pop(DOMAIN, None)
    return True


def _install_blueprints(hass: HomeAssistant) -> None:
    """Copy the bundled blueprints into the config directory (executor job).

    Never overwrites a destination that differs from the bundled version
    (presumed user-modified); see ``blueprint_logic.py``.
    """
    bundled_dir = Path(__file__).parent / BLUEPRINTS_BUNDLED_DIR
    destination_dir = Path(hass.config.path(*BLUEPRINTS_SUBDIR))
    bundled = {
        path.name: path.read_bytes() for path in sorted(bundled_dir.glob("*.yaml"))
    }
    existing = {
        name: _read_bytes_optional(destination_dir / name) for name in bundled
    }
    decisions = decide_blueprint_install(bundled, existing)
    if any(decision.changes_something for decision in decisions):
        destination_dir.mkdir(parents=True, exist_ok=True)
        for decision in decisions:
            if decision.action == "install":
                (destination_dir / decision.filename).write_bytes(
                    bundled[decision.filename]
                )
    _LOGGER.info(
        "SONOFF ZHA blueprints (%s): %s",
        destination_dir,
        describe_install(decisions),
    )


def _read_bytes_optional(path: Path) -> bytes | None:
    """Return the file content, or None if the file does not exist."""
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError:
        _LOGGER.warning("Could not read existing blueprint %s; skipping it", path)
        return None


@callback
def _async_schedule_quirk_check(hass: HomeAssistant) -> None:
    """Run the quirk-applied check once HA is fully started.

    At startup the check must wait for EVENT_HOMEASSISTANT_STARTED so ZHA has
    finished restoring its devices; when the entry is set up later (user just
    added or reloaded the integration) it can run immediately.
    """

    async def _check(_event=None) -> None:
        await _async_ensure_quirk_applied(hass)

    if hass.is_running:
        hass.async_create_task(_check())
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _check)


async def _async_ensure_quirk_applied(hass: HomeAssistant) -> None:
    """Reload ZHA once if a device came up before the bundled quirk registered.

    On a cold HA start ZHA applies quirks before this integration's module is
    imported (see the module docstring): an SNZB-02DR2 sits on the upstream
    built-in quirk, without the remote sensor entities. By the time this runs
    the bundled quirk IS in ZHA's registry, so one ZHA reload re-initializes
    the devices with it applied.

    Which devices count is decided by `decide_zha_reload`, fail-closed on ZHA
    API drift: only a device whose zigpy device identifies as an SNZB-02DR2 and
    whose stored registry entry is, by identity, the upstream built-in entry
    the bundled quirk replaces. A device on any other quirk (e.g. one from
    ``custom_quirks_path``, which ZHA re-registers in front at every gateway
    start) would land on it again after a reload, so it does not count —
    better no auto-heal than a spurious full Zigbee network restart on every
    boot forever.

    Guarded to a single reload per HA session: if the quirk still doesn't
    apply after the reload the cause is not ordering, and retrying would loop
    a full Zigbee network restart forever.
    """
    data = hass.data.setdefault(DOMAIN, {})
    try:
        from homeassistant.components.zha.helpers import get_zha_gateway

        gateway = get_zha_gateway(hass)
    except Exception as err:  # noqa: BLE001 - ZHA internals, degrade quietly
        _LOGGER.debug("Cannot inspect the ZHA gateway (%s); skipping check", err)
        return

    # quirks.sonoff_snzb02dr2 is None when that module failed to load.
    builtin_entry, effective = quirk_state(getattr(quirks, "sonoff_snzb02dr2", None))
    decision = decide_zha_reload(
        getattr(gateway, "devices", {}).values(),
        already_reloaded=bool(data.get("zha_reload_done")),
        model_info=SNZB02DR2_MODEL_INFO,
        builtin_entry=builtin_entry,
        effective=effective,
        entry_attr=registry_entry_attr(),
    )
    if not decision.reload:
        return

    zha_entries = [
        e
        for e in hass.config_entries.async_entries("zha")
        if e.state is ConfigEntryState.LOADED
    ]
    if not zha_entries:
        return
    data["zha_reload_done"] = True
    _LOGGER.warning(
        "%s (ZHA loaded before the bundled quirk was registered); reloading "
        "ZHA once to apply it",
        decision.describe(),
    )
    await hass.config_entries.async_reload(zha_entries[0].entry_id)
