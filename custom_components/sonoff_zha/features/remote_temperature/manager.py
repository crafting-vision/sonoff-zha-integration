"""The Remote Temperature device manager: discovery, Selects and syncing.

One manager owns every device this integration can serve, behind one config
entry. Which devices those are, and how each one's temperature is written,
come from the model profiles (see ``profiles.py``): a device whose quirk pairs
an external-temperature switch with a Number Entity is written through
``number.set_value``, and one whose temperature only exists as a vendor
cluster attribute is written through ``zha.set_zigbee_cluster_attribute``. For
every served device it

- resolves the original ZHA device with Home Assistant's official
  ``async_entity_id_to_device`` (no ZHA private API, no zigpy object);
- watches the device's own switch: ``on`` creates the device's source Select
  and starts syncing, ``off`` stops syncing and removes the Select;
- adds and removes that Select through the platform's ``async_add_entities``
  callback, so the select platform is loaded once and never reloaded;
- keeps the chosen source per device in the entry options, so it survives a
  restart and the Select being removed while the switch is off.

Home Assistant is imported lazily (inside the seams below) and only for
typing, so this module stays importable — and unit-testable — in this
package's Home-Assistant-less dev environment, the same way the integration's
other glue is. The seams are also the test doubles for the subscriptions.

Every device is independent: its own switch listener, source listener, timer
and lock, its own try/except and its own log prefix. One device that cannot
sync never stops or delays another.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from enum import Enum
import inspect
import logging
from typing import TYPE_CHECKING, Any

from .const import (
    CLUSTER_TYPE_IN,
    DEFAULT_REFRESH_INTERVAL,
    DOMAIN_NUMBER,
    DOMAIN_ZHA,
    EVENT_ENTITY_REGISTRY_UPDATED,
    EVENT_HOMEASSISTANT_STARTED,
    SELECT_UNIQUE_ID_PREFIX,
    SERVICE_NUMBER_SET_VALUE,
    SERVICE_ZHA_SET_ATTRIBUTE,
    SOURCE_DOMAIN,
    STATE_OFF,
    STATE_ON,
    UNUSABLE_STATES,
)
from .discovery import (
    AttributeWriter,
    DeviceLink,
    NumberWriter,
    find_targets,
    records_from_entries,
    unknown_device_ids,
)
from .sources import temperature_sources
from .store import read_sources, with_source, without_devices
from .sync import (
    PreparedValue,
    SourceReading,
    attribute_spec,
    prepare_value,
    read_source,
    read_target,
    scale_value,
    should_write,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

#: What a Home Assistant event subscription hands back.
Unsub = Callable[[], None]

#: The domain the feature's own Select entities live in.
SELECT_DOMAIN = "select"


class SyncTrigger(Enum):
    """Why a sync runs — which decides whether an unchanged value may be kept."""

    #: The device's switch turned on, or its source was (re)selected.
    STARTED = "started"
    #: The source entity's state changed.
    STATE_CHANGE = "state_change"
    #: The device's periodic timer fired.
    PERIODIC = "periodic"

    @property
    def force(self) -> bool:
        """Whether the value is written even when it did not change.

        Only a state change may skip an unchanged value: the first sync after
        the switch comes on or the source changes, and every periodic refresh,
        rewrite on purpose — the device may have been restarted meanwhile.
        """
        return self is not SyncTrigger.STATE_CHANGE


@dataclass
class _DeviceRuntime:
    """Everything one device owns: its subscriptions, its Select, its sync."""

    link: DeviceLink
    #: The original ZHA device entry the Select is linked to.
    device_entry: Any
    switch_unsub: Unsub | None = None
    #: The device's source Select, while the device's switch is on.
    select: Any | None = None
    source_entity_id: str | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    last_written: float | None = None
    last_issue: str | None = None
    state_unsub: Unsub | None = None
    timer_unsub: Unsub | None = None


def _track_state_changes(
    hass: HomeAssistant, entity_ids: list[str], action: Callable[[Any], None]
) -> Unsub:
    """Subscribe to state changes of ``entity_ids`` (Home Assistant helper)."""
    from homeassistant.helpers.event import async_track_state_change_event

    return async_track_state_change_event(hass, entity_ids, action)


def _track_interval(
    hass: HomeAssistant, action: Callable[[Any], None], interval: timedelta
) -> Unsub:
    """Subscribe to a periodic timer (Home Assistant helper)."""
    from homeassistant.helpers.event import async_track_time_interval

    return async_track_time_interval(hass, action, interval)


def _track_events(hass: HomeAssistant, event_type: str, action: Any) -> Unsub:
    """Subscribe to one Home Assistant event type."""
    return hass.bus.async_listen(event_type, action)


def _entity_records(hass: HomeAssistant) -> tuple[Any, ...]:
    """Every entity registry entry, as plain records discovery can read."""
    from homeassistant.helpers import entity_registry as er

    return records_from_entries(er.async_get(hass).entities.values())


def _device_entry_of_entity(hass: HomeAssistant, entity_id: str) -> Any | None:
    """Return the original device of an entity, through the official helper."""
    from homeassistant.helpers.device import async_entity_id_to_device

    return async_entity_id_to_device(hass, entity_id)


def _device_exists(hass: HomeAssistant, device_id: str) -> bool:
    """Whether a device still exists in the device registry."""
    from homeassistant.helpers import device_registry as dr

    return dr.async_get(hass).async_get(device_id) is not None


def _remove_registry_entity(hass: HomeAssistant, entity_id: str) -> None:
    """Remove one of this integration's own entities for good.

    Removing the registry entry is what makes Home Assistant drop the entity
    and its state; the platform's ``async_add_entities`` cannot take an entity
    back.
    """
    from homeassistant.helpers import entity_registry as er

    er.async_get(hass).async_remove(entity_id)


def _own_select_entries(hass: HomeAssistant) -> tuple[tuple[str, str | None], ...]:
    """Return this feature's own Select registry entries, as (id, device id)."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    return tuple(
        (entry.entity_id, getattr(entry, "device_id", None))
        for entry in registry.entities.values()
        if entry.entity_id.startswith(f"{SELECT_DOMAIN}.")
        and str(getattr(entry, "unique_id", "") or "").startswith(
            SELECT_UNIQUE_ID_PREFIX
        )
    )


def _safe_unsub(unsub: Unsub, what: str) -> None:
    """Remove a subscription; a failing unsubscribe must not break cleanup."""
    try:
        unsub()
    except Exception:  # noqa: BLE001 - cleanup must always finish
        _LOGGER.debug("Could not remove the %s", what, exc_info=True)


class RemoteTemperatureManager:
    """Discover eligible devices, own their Selects and keep them in sync."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Hold the Home Assistant and config-entry handles; start nothing."""
        self._hass = hass
        self._entry = entry
        self._devices: dict[str, _DeviceRuntime] = {}
        self._tasks: set[asyncio.Task[Any]] = set()
        self._adder: Callable[..., Any] | None = None
        self._entity_class: type | None = None
        self._event_unsubs: list[Unsub] = []
        self._reconcile_scheduled = False
        self._running = False

    # -- public surface ---------------------------------------------------- #

    @property
    def running(self) -> bool:
        """Whether the feature is started."""
        return self._running

    @property
    def device_ids(self) -> tuple[str, ...]:
        """The ids of every eligible device currently known."""
        return tuple(sorted(self._devices))

    @property
    def selects(self) -> tuple[Any, ...]:
        """The source Selects currently added, one per switched-on device."""
        return tuple(
            runtime.select
            for device_id in sorted(self._devices)
            if (runtime := self._devices[device_id]).select is not None
        )

    async def async_start(self) -> None:
        """Start following Home Assistant.

        Nothing is created until the select platform has handed over its
        ``async_add_entities`` callback.
        """
        if self._running:
            return
        self._running = True
        self._event_unsubs.append(
            _track_events(
                self._hass,
                EVENT_ENTITY_REGISTRY_UPDATED,
                self._handle_registry_event,
            )
        )
        if not getattr(self._hass, "is_running", True):
            self._event_unsubs.append(
                _track_events(
                    self._hass, EVENT_HOMEASSISTANT_STARTED, self._handle_ha_started
                )
            )
        self._async_schedule_reconcile()

    async def async_stop(self) -> None:
        """Release every listener, timer and task.

        The Selects' registry entries are left alone: Home Assistant tears the
        platform's entities down with the entry, and a reload must bring them
        back — only a device whose switch is off loses its Select.
        """
        self._running = False

        unsubs, self._event_unsubs = self._event_unsubs, []
        for unsub in unsubs:
            _safe_unsub(unsub, "event listener")

        devices, self._devices = self._devices, {}
        for runtime in devices.values():
            self._async_stop_sync(runtime)
            self._async_unsub_switch(runtime)
            runtime.select = None

        tasks, self._tasks = self._tasks, set()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def async_register_platform(
        self, adder: Callable[..., Any], entity_class: type
    ) -> None:
        """Take the select platform's add-entities callback and entity class.

        Called once, when the select platform is set up. From then on every
        Select is added and removed through this callback — the platform is
        never loaded a second time. Home Assistant hands over a plain callback
        that schedules the add itself, so the callback is not awaited.
        """
        self._adder = adder
        self._entity_class = entity_class
        self._async_schedule_reconcile()

    def temperature_sources(self, device_id: str | None = None) -> tuple[str, ...]:
        """Return the sensors one device's Select may offer, in a stable order.

        Sensors on the device itself are left out: a device must not be fed
        its own reading back.
        """
        entries = [
            (state.entity_id, state.attributes)
            for state in self._hass.states.async_all(SOURCE_DOMAIN)
        ]
        return temperature_sources(
            entries, device_of=self._device_id_of, exclude_device_id=device_id
        )

    def current_source(self, device_id: str) -> str | None:
        """Return the source stored for one device, or None when none was chosen."""
        runtime = self._devices.get(device_id)
        if runtime is not None:
            return runtime.source_entity_id
        return read_sources(getattr(self._entry, "options", None)).get(device_id)

    async def async_set_source(self, device_id: str, source_entity_id: str) -> None:
        """Store one device's source and switch its sync over to it."""
        if not source_entity_id:
            return
        options = with_source(
            getattr(self._entry, "options", None), device_id, source_entity_id
        )
        self._hass.config_entries.async_update_entry(self._entry, options=options)

        runtime = self._devices.get(device_id)
        if runtime is None:
            return
        runtime.source_entity_id = source_entity_id
        self._async_refresh_select(runtime)
        if self._async_switch_is_on(runtime):
            self._async_stop_sync(runtime)
            self._async_start_sync(runtime)

    # -- discovery --------------------------------------------------------- #

    def _handle_registry_event(self, _event: Any = None) -> None:
        """Re-run discovery after an entity was added, removed or changed."""
        self._async_schedule_reconcile()

    def _handle_ha_started(self, _event: Any = None) -> None:
        """Home Assistant finished starting: discover again."""
        self._async_schedule_reconcile()

    def _async_schedule_reconcile(self) -> None:
        """Queue one discovery pass; repeated events collapse into one."""
        if not self._running or self._reconcile_scheduled:
            return
        self._reconcile_scheduled = True
        task = self._hass.async_create_task(self._async_reconcile())
        self._tasks.add(task)
        task.add_done_callback(self._on_task_done)

    def _on_task_done(self, task: asyncio.Task[Any]) -> None:
        """Forget a finished task."""
        self._tasks.discard(task)

    async def _async_reconcile(self) -> None:
        """Bring the known devices in line with the entity registry."""
        self._reconcile_scheduled = False
        if not self._running or self._adder is None or self._entity_class is None:
            return
        try:
            records = _entity_records(self._hass)
            links = find_targets(
                records,
                lambda entity_id: _device_entry_of_entity(self._hass, entity_id),
            )
        except Exception:  # noqa: BLE001 - a bad registry must not break setup
            _LOGGER.exception("Could not discover the external temperature devices")
            return

        wanted = {link.device_id: link for link in links}
        for device_id, runtime in list(self._devices.items()):
            link = wanted.get(device_id)
            if link is None or link != runtime.link:
                _LOGGER.info(
                    "Device %s no longer offers external temperature", device_id
                )
                self._async_remove_device(runtime)
                del self._devices[device_id]

        stored = read_sources(getattr(self._entry, "options", None))
        for device_id, link in wanted.items():
            try:
                await self._async_follow_device(device_id, link, stored)
            except Exception:  # noqa: BLE001 - one device must not stop discovery
                _LOGGER.exception("Device %s: could not be followed", device_id)

        self._async_prune_stored_sources()
        self._async_prune_stale_selects()
        for runtime in list(self._devices.values()):
            self._async_refresh_select(runtime)

    def _device_id_of(self, entity_id: str) -> str | None:
        """Return the id of the device an entity belongs to, or None."""
        device_entry = _device_entry_of_entity(self._hass, entity_id)
        return getattr(device_entry, "id", None)

    async def _async_follow_device(
        self, device_id: str, link: DeviceLink, stored: Mapping[str, str]
    ) -> None:
        """Start following one discovered device and apply its switch state.

        The first time a device is seen its runtime — its listener and its
        stored source — is built here; every later pass only re-reads the
        switch, so a device whose state changed while the feature was not
        running is brought back in line.
        """
        runtime = self._devices.get(device_id)
        if runtime is None:
            device_entry = _device_entry_of_entity(self._hass, link.switch_entity_id)
            if device_entry is None:
                return
            runtime = _DeviceRuntime(link=link, device_entry=device_entry)
            runtime.source_entity_id = stored.get(device_id)
            self._devices[device_id] = runtime
            runtime.switch_unsub = _track_state_changes(
                self._hass,
                [link.switch_entity_id],
                self._switch_handler(runtime),
            )
            _LOGGER.info(
                "Device %s offers external temperature (%s -> %s)",
                device_id,
                link.switch_entity_id,
                link.writer.description,
            )
        await self._async_apply_switch_state(runtime)

    def _async_prune_stored_sources(self) -> None:
        """Forget the stored source of a device that no longer exists."""
        options = getattr(self._entry, "options", None)
        stored = read_sources(options)
        gone = [
            device_id
            for device_id in unknown_device_ids(stored, self._devices)
            if not _device_exists(self._hass, device_id)
        ]
        if not gone:
            return
        self._hass.config_entries.async_update_entry(
            self._entry, options=without_devices(options, gone)
        )
        _LOGGER.info("Forgot the stored source of removed device(s) %s", gone)

    def _async_prune_stale_selects(self) -> None:
        """Remove a Select left over from a previous run of this feature.

        A Select is removed the moment its device's switch turns off — unless
        the switch changed while the integration was not running, because the
        registry entry outlives the unload. Such an entry belongs to a device
        that is switched off and has no live Select, and is dropped here.
        Nothing else is touched: a device that has not been discovered (yet)
        keeps its entry, so a discovery gap never deletes a user's entity.
        """
        try:
            entries = _own_select_entries(self._hass)
        except Exception:  # noqa: BLE001 - pruning must never break discovery
            _LOGGER.debug("Could not read the select registry entries", exc_info=True)
            return
        for entity_id, device_id in entries:
            runtime = self._devices.get(device_id) if device_id else None
            if runtime is None or runtime.select is not None:
                continue
            if not self._async_switch_is_off(runtime):
                continue
            _remove_registry_entity(self._hass, entity_id)
            _LOGGER.info("Removed the leftover temperature source select %s", entity_id)

    # -- the device's own switch ------------------------------------------- #

    def _switch_handler(self, runtime: _DeviceRuntime) -> Callable[[Any], None]:
        """Return the callback a device's switch state change arrives on."""

        def _handle(_event: Any) -> None:
            self._async_schedule(self._async_apply_switch_state(runtime))

        return _handle

    def _async_switch_is_on(self, runtime: _DeviceRuntime) -> bool:
        """Whether the device's external-temperature switch is on."""
        state = self._hass.states.get(runtime.link.switch_entity_id)
        return state is not None and state.state == STATE_ON

    def _async_switch_is_off(self, runtime: _DeviceRuntime) -> bool:
        """Whether the device's switch is explicitly off (not just unusable)."""
        state = self._hass.states.get(runtime.link.switch_entity_id)
        return state is not None and state.state == STATE_OFF

    async def _async_apply_switch_state(self, runtime: _DeviceRuntime) -> None:
        """React to the device's switch: create or remove its Select."""
        if not self._running:
            return
        state = self._hass.states.get(runtime.link.switch_entity_id)
        device_id = runtime.link.device_id
        if state is None:
            _LOGGER.debug(
                "Device %s: switch %s is gone; keeping the select",
                device_id,
                runtime.link.switch_entity_id,
            )
            self._async_stop_sync(runtime)
            return
        if state.state == STATE_ON:
            await self._async_ensure_select(runtime)
            self._async_start_sync(runtime)
            return
        if state.state == STATE_OFF:
            _LOGGER.info("Device %s: external temperature switched off", device_id)
            self._async_stop_sync(runtime)
            self._async_remove_select(runtime)
            return
        # unavailable / unknown: not an explicit "off", so the Select stays
        # and only the syncing stops — a Zigbee hiccup must not delete a
        # user-visible entity.
        _LOGGER.debug(
            "Device %s: switch is %s; syncing paused", device_id, state.state
        )
        self._async_stop_sync(runtime)

    # -- the device's Select ----------------------------------------------- #

    async def _async_ensure_select(self, runtime: _DeviceRuntime) -> None:
        """Add the device's source Select if it does not exist yet."""
        if runtime.select is not None:
            return
        if self._adder is None or self._entity_class is None:
            return
        entity = self._entity_class(self, runtime.link, runtime.device_entry)
        try:
            # Home Assistant's callback schedules the add itself and returns
            # None; only an awaitable result is awaited.
            result = self._adder([entity])
            if inspect.isawaitable(result):
                await result
        except Exception:  # noqa: BLE001 - one device must not break the rest
            _LOGGER.exception(
                "Device %s: could not add the temperature source select",
                runtime.link.device_id,
            )
            return
        runtime.select = entity
        _LOGGER.info(
            "Device %s: added the temperature source select", runtime.link.device_id
        )

    def _async_remove_select(self, runtime: _DeviceRuntime) -> None:
        """Remove the device's source Select, registry entry included."""
        entity = runtime.select
        runtime.select = None
        if entity is None:
            return
        entity_id = getattr(entity, "entity_id", None)
        if not entity_id:
            return
        _remove_registry_entity(self._hass, entity_id)
        _LOGGER.info(
            "Device %s: removed the temperature source select %s",
            runtime.link.device_id,
            entity_id,
        )

    def _async_refresh_select(self, runtime: _DeviceRuntime) -> None:
        """Push the current options and selection into the device's Select."""
        entity = runtime.select
        if entity is None:
            return
        update = getattr(entity, "update_options", None)
        if update is None:
            return
        try:
            update(
                list(self.temperature_sources(runtime.link.device_id)),
                runtime.source_entity_id,
            )
        except Exception:  # noqa: BLE001 - one device must not break the rest
            _LOGGER.debug(
                "Device %s: could not refresh the temperature source select",
                runtime.link.device_id,
                exc_info=True,
            )

    # -- syncing ----------------------------------------------------------- #

    def _async_start_sync(self, runtime: _DeviceRuntime) -> None:
        """Subscribe the device's source and timer and sync once."""
        if not self._running or runtime.source_entity_id is None:
            return
        if runtime.state_unsub is not None or runtime.timer_unsub is not None:
            return
        runtime.state_unsub = _track_state_changes(
            self._hass,
            [runtime.source_entity_id],
            self._source_handler(runtime),
        )
        runtime.timer_unsub = _track_interval(
            self._hass,
            self._timer_handler(runtime),
            timedelta(seconds=DEFAULT_REFRESH_INTERVAL),
        )
        self._async_schedule_sync(runtime, SyncTrigger.STARTED)

    def _async_stop_sync(self, runtime: _DeviceRuntime) -> None:
        """Unsubscribe the device's source and timer."""
        for unsub, what in (
            (runtime.state_unsub, "source listener"),
            (runtime.timer_unsub, "periodic timer"),
        ):
            if unsub is None:
                continue
            _safe_unsub(unsub, f"{what} of device {runtime.link.device_id}")
        runtime.state_unsub = None
        runtime.timer_unsub = None

    def _async_unsub_switch(self, runtime: _DeviceRuntime) -> None:
        """Unsubscribe the device's own switch listener."""
        if runtime.switch_unsub is None:
            return
        _safe_unsub(
            runtime.switch_unsub, f"switch listener of device {runtime.link.device_id}"
        )
        runtime.switch_unsub = None

    def _async_remove_device(self, runtime: _DeviceRuntime) -> None:
        """Release everything one device owns, its Select included."""
        self._async_stop_sync(runtime)
        self._async_unsub_switch(runtime)
        self._async_remove_select(runtime)

    def _source_handler(self, runtime: _DeviceRuntime) -> Callable[[Any], None]:
        """Return the callback a source state change arrives on."""

        def _handle(_event: Any) -> None:
            self._async_schedule_sync(runtime, SyncTrigger.STATE_CHANGE)

        return _handle

    def _timer_handler(self, runtime: _DeviceRuntime) -> Callable[[Any], None]:
        """Return the callback the device's periodic timer fires."""

        def _handle(_now: Any = None) -> None:
            self._async_schedule_sync(runtime, SyncTrigger.PERIODIC)

        return _handle

    def _async_schedule(self, coro: Any) -> None:
        """Queue one coroutine as a tracked task."""
        if not self._running:
            return
        task = self._hass.async_create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._on_task_done)

    def _async_schedule_sync(
        self, runtime: _DeviceRuntime, trigger: SyncTrigger
    ) -> None:
        """Queue one sync of one device."""
        if not self._running or runtime.source_entity_id is None:
            return
        self._async_schedule(self._async_sync(runtime, trigger))

    async def _async_sync(self, runtime: _DeviceRuntime, trigger: SyncTrigger) -> None:
        """Run one sync under the device's lock; never raise into the loop."""
        try:
            async with runtime.lock:
                await self._async_sync_locked(runtime, trigger)
        except Exception:  # noqa: BLE001 - one device must not break the rest
            _LOGGER.exception(
                "Device %s: unexpected error while syncing", runtime.link.device_id
            )

    async def _async_sync_locked(
        self, runtime: _DeviceRuntime, trigger: SyncTrigger
    ) -> None:
        """Read the device's source and hand the value to its writer."""
        device_id = runtime.link.device_id
        source_entity_id = runtime.source_entity_id
        if source_entity_id is None:
            return

        if self._device_id_of(source_entity_id) == device_id:
            self._log_issue(
                runtime,
                "source-on-device",
                "source %s belongs to the device itself; skipping",
                source_entity_id,
            )
            return

        source_state = self._hass.states.get(source_entity_id)
        if source_state is None:
            self._log_issue(
                runtime,
                "source-missing",
                "source entity %s does not exist; skipping",
                source_entity_id,
            )
            return
        reading = read_source(source_state.state, source_state.attributes)
        if reading is None:
            self._log_issue(
                runtime,
                "source-unusable",
                "source %s has no usable temperature (state %s); skipping",
                source_entity_id,
                source_state.state,
            )
            return

        writer = runtime.link.writer
        if isinstance(writer, NumberWriter):
            await self._async_write_number(runtime, writer, reading, trigger)
        else:
            await self._async_write_attribute(runtime, writer, reading, trigger)

    async def _async_write_number(
        self,
        runtime: _DeviceRuntime,
        writer: NumberWriter,
        reading: SourceReading,
        trigger: SyncTrigger,
    ) -> None:
        """Write the reading to the device's external-temperature Number Entity."""
        device_id = runtime.link.device_id
        target_entity_id = writer.entity_id
        target_state = self._hass.states.get(target_entity_id)
        if target_state is None:
            self._log_issue(
                runtime,
                "target-missing",
                "target entity %s does not exist; skipping",
                target_entity_id,
            )
            return
        if _is_unusable(target_state.state):
            self._log_issue(
                runtime,
                "target-unavailable",
                "target %s is %s; skipping until it comes back",
                target_entity_id,
                target_state.state,
            )
            return
        target = read_target(target_state.state, target_state.attributes)
        if target is None:
            self._log_issue(
                runtime,
                "target-unusable",
                "target %s exposes no usable unit or range; skipping",
                target_entity_id,
            )
            return

        prepared = prepare_value(reading, target)
        if not should_write(prepared.value, runtime.last_written, force=trigger.force):
            _LOGGER.debug(
                "Device %s: %s is already on %s; nothing to write",
                device_id,
                prepared.value,
                target_entity_id,
            )
            return

        try:
            await self._hass.services.async_call(
                DOMAIN_NUMBER,
                SERVICE_NUMBER_SET_VALUE,
                {"entity_id": target_entity_id, "value": prepared.value},
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001 - reported, retried next time
            _LOGGER.warning(
                "Device %s: writing %s to %s failed (%s)",
                device_id,
                prepared.value,
                target_entity_id,
                err,
            )
            return

        runtime.last_written = prepared.value
        runtime.last_issue = None
        self._log_written(
            runtime, target_entity_id, reading, prepared, trigger, prepared.value
        )

    async def _async_write_attribute(
        self,
        runtime: _DeviceRuntime,
        writer: AttributeWriter,
        reading: SourceReading,
        trigger: SyncTrigger,
    ) -> None:
        """Write the reading to one of the device's Zigbee cluster attributes.

        The device's quirk turns the attribute write into whatever traffic the
        hardware expects, so this stays ZHA's public service call: no ZHA
        private API and no zigpy object is reached for. A battery device that
        is asleep fails the call; that is reported and retried by the next
        sync, exactly as a failing Number Entity is.
        """
        device_id = runtime.link.device_id
        target = writer.target
        prepared = prepare_value(reading, attribute_spec(target))
        raw = scale_value(prepared.value, target.scale)
        if not should_write(prepared.value, runtime.last_written, force=trigger.force):
            _LOGGER.debug(
                "Device %s: %s is already on %s; nothing to write",
                device_id,
                raw,
                writer.description,
            )
            return

        try:
            await self._hass.services.async_call(
                DOMAIN_ZHA,
                SERVICE_ZHA_SET_ATTRIBUTE,
                {
                    "ieee": writer.ieee,
                    "endpoint_id": target.endpoint,
                    "cluster_id": target.cluster,
                    "cluster_type": CLUSTER_TYPE_IN,
                    "attribute": target.attribute,
                    "value": raw,
                },
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001 - reported, retried next time
            _LOGGER.warning(
                "Device %s: writing %s to %s failed (%s)",
                device_id,
                raw,
                writer.description,
                err,
            )
            return

        runtime.last_written = prepared.value
        runtime.last_issue = None
        self._log_written(
            runtime, writer.description, reading, prepared, trigger, raw
        )

    # -- logging ----------------------------------------------------------- #

    def _log_issue(
        self, runtime: _DeviceRuntime, key: str, message: str, *args: Any
    ) -> None:
        """Log why a sync was skipped, once per reason.

        A periodic refresh that keeps failing for the same reason would
        otherwise repeat the same warning every interval; the first occurrence
        is a warning, the repeats are debug lines.
        """
        first_time = runtime.last_issue != key
        runtime.last_issue = key
        log = _LOGGER.warning if first_time else _LOGGER.debug
        log(f"Device {runtime.link.device_id}: {message}", *args)

    def _log_written(
        self,
        runtime: _DeviceRuntime,
        description: str,
        reading: SourceReading,
        prepared: PreparedValue,
        trigger: SyncTrigger,
        value: Any,
    ) -> None:
        """Log a successful write; a periodic refresh stays at debug level.

        ``value`` is what left the integration — the Number Entity's value or
        the scaled integer of a cluster attribute.
        """
        log = _LOGGER.debug if trigger is SyncTrigger.PERIODIC else _LOGGER.info
        log(
            "Device %s: wrote %s to %s (%s %s -> %s%s, trigger %s)",
            runtime.link.device_id,
            value,
            description,
            reading.value,
            reading.unit,
            prepared.converted,
            ", clamped to the target's range" if prepared.clamped else "",
            trigger.value,
        )


def _is_unusable(state: Any) -> bool:
    """Whether a state string carries no value (``unknown``/``unavailable``)."""
    return isinstance(state, str) and state.strip().lower() in UNUSABLE_STATES
