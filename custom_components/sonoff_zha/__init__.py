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
ZHA gateway and, if any bundled-model device still sits without this
package's quirk — either bare (models without upstream support, the common
case) or on the upstream entry a bundled quirk replaces (the SNZB-02DR2) —
reload the ZHA config entry ONCE per HA session: by then the bundled quirks
are registered in-process, so the reload re-resolves the devices with them
applied. The decision is HA-free and unit-tested (``quirk_check_logic.py``).

Blueprints
----------
At setup the bundled blueprints (``blueprints/``) are copied to
``<config>/blueprints/automation/sonoff_zha/`` where HA discovers them. A
destination file that differs from the bundled one is presumed user-modified
and is never overwritten (blueprints are the user's to customize once
imported); deleting the file and reloading the integration restores the
bundled version. The decision is pure and unit-tested
(``blueprint_logic.py``).

Features
--------
Beyond the quirks and the blueprints the integration now owns native
features: behaviour the integration itself runs, through Home Assistant's
public APIs only — no automation and no blueprint. The feature lifecycle
lives in ``features/manager.py`` (``FeatureManager``), which
``async_setup_entry`` starts and ``async_unload_entry`` stops.

Phase 1 ships one feature, ``features/remote_temperature/``: it keeps a
device's external temperature in sync with a temperature sensor in Home
Assistant. Which models are served and how their value reaches the device is
coded per model in ``features/remote_temperature/profiles.py``: a Number
Entity is written through ``number.set_value``, a device whose temperature is
only a vendor cluster attribute (the SNZB-02UL) through ZHA's
``set_zigbee_cluster_attribute`` action. It follows Home Assistant's
helper-integration entity linking — one config entry for every device, one
Select per device that links to the original ZHA device through
``Entity.device_entry`` (see ``select.py``), never through ``DeviceInfo``.
Each device's chosen source is stored in the config entry's options; no
runtime state is written back.

The config flow exists only so the integration can be enabled from the UI
with a single click; the Select entities are where Remote Temperature is
configured.

The ``list_bundled_devices`` service
------------------------------------
A response-returning service that answers "what does installing this
package get me?": every model the package currently registers, with its
display name, bundled blueprints, real-hardware verification label, a
link to its usage guide (``docs/devices/``) and the live registration
state. The response shows only what a user can act on: the catalog's
internal bookkeeping (quirk module, knowledge-base source, upstream
coverage) stays in ``device_catalog.py`` (pure, unit-tested), where the
real-hardware verifications are also recorded per model. The service
only registers the action and builds the response — see
``services.yaml`` and the ``translations/`` files for the UI texts.
"""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
import voluptuous as vol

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
)
from .device_catalog import bundled_devices_response
from .features.manager import FeatureManager
from .quirk_check_logic import (
    bundled_quirk_states,
    decide_zha_reload,
    registry_entry_attr,
)

_LOGGER = logging.getLogger(__name__)

SERVICE_LIST_BUNDLED_DEVICES = "list_bundled_devices"

#: The platforms this integration sets up once, for its single config entry.
PLATFORMS = [Platform.SELECT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the integration from a config entry.

    Quirk registration happened at import time; here the bundled blueprints
    are installed, the quirk-applied check is scheduled, the
    ``list_bundled_devices`` action is registered, the native features are
    started and their platform is loaded once (see the module docstring for
    each).
    """
    hass.data.setdefault(DOMAIN, {})
    await hass.async_add_executor_job(_install_blueprints, hass)
    _async_schedule_quirk_check(hass)
    _register_services(hass)
    await _async_setup_features(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry.

    Nothing quirk- or blueprint-related is undone: quirk registration
    persists for the lifetime of the HA process (devices already resolved
    would keep their quirk anyway) and the installed blueprints stay — they
    are user-visible configuration now. A restart is required to fully
    remove the quirks. The ``list_bundled_devices`` action and the native
    features go away with the entry: every state listener and periodic timer
    a feature registered is removed here, and the platform's entities are
    unloaded with the entry (their registry entries stay, so a reload brings
    them back).
    """
    data = hass.data.pop(DOMAIN, None) or {}
    features = data.get("features")
    if features is not None:
        await features.async_stop()
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    hass.services.async_remove(DOMAIN, SERVICE_LIST_BUNDLED_DEVICES)
    return unloaded


async def _async_setup_features(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Start the native features this config entry owns."""
    features = FeatureManager(hass, entry)
    await features.async_start()
    hass.data.setdefault(DOMAIN, {})["features"] = features


@callback
def _register_services(hass: HomeAssistant) -> None:
    """Register the package's UI-facing actions."""

    async def _list_bundled_devices(call: ServiceCall) -> ServiceResponse:
        """Return every model the package currently registers."""
        return bundled_devices_response(quirks)

    hass.services.async_register(
        DOMAIN,
        SERVICE_LIST_BUNDLED_DEVICES,
        _list_bundled_devices,
        schema=vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )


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
    """Reload ZHA once if a device came up before the bundled quirks registered.

    On a cold HA start ZHA applies quirks before this integration's module is
    imported (see the module docstring). A bundled-model device then comes up
    either bare (models without upstream support) or on the upstream quirk
    (the SNZB-02DR2), without this package's entities. By the time this runs
    the bundled quirks ARE in ZHA's registry, so one ZHA reload re-initializes
    the devices with them applied.

    Which devices count is decided by `decide_zha_reload`, fail-closed on ZHA
    API drift: only a device whose zigpy device identifies as a bundled model
    AND that either has no quirk at all or sits, by identity, on the upstream
    entry the bundled quirk for its model replaces. A device on any other
    quirk (e.g. one from ``custom_quirks_path``, which ZHA re-registers in
    front at every gateway start) would land on it again after a reload, so
    it does not count — better no auto-heal than a spurious full Zigbee
    network restart on every boot forever.

    Guarded to a single reload per HA session: if a quirk still doesn't
    apply after the reload the cause is not ordering, and retrying would
    loop a full Zigbee network restart forever.
    """
    data = hass.data.setdefault(DOMAIN, {})
    try:
        from homeassistant.components.zha.helpers import get_zha_gateway

        gateway = get_zha_gateway(hass)
    except Exception as err:  # noqa: BLE001 - ZHA internals, degrade quietly
        _LOGGER.debug("Cannot inspect the ZHA gateway (%s); skipping check", err)
        return

    decision = decide_zha_reload(
        getattr(gateway, "devices", {}).values(),
        already_reloaded=bool(data.get("zha_reload_done")),
        quirk_states=bundled_quirk_states(quirks),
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
        "%s (ZHA loaded before the bundled quirks were registered); reloading "
        "ZHA once to apply them",
        decision.describe(),
    )
    await hass.config_entries.async_reload(zha_entries[0].entry_id)
