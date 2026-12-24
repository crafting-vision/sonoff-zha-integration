"""Support for the feature tests: package loading and Home Assistant doubles.

The integration package cannot be imported in this dev environment (its
``__init__`` requires homeassistant), so the features are loaded from file as
a synthetic package — the same approach ``test_device_catalog.py`` takes for
the quirks package. The feature modules import no Home Assistant at module
level, so nothing has to be stubbed to load them; the doubles below stand in
for the runtime objects (``hass.states``, ``hass.services``, ``hass.bus``,
``hass.config_entries``), for the two event helpers the manager subscribes
through and for the entity/device registries it reads through its seams.
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import pathlib
import sys
import types
from typing import Any

_PACKAGE_DIR = pathlib.Path(__file__).parents[1] / "custom_components/sonoff_zha"
_FEATURES_NAME = "_sonoff_zha_features"


def _load_package(name: str, directory: pathlib.Path) -> types.ModuleType:
    """Load a package from file, keeping its submodules importable."""
    spec = importlib.util.spec_from_file_location(
        name, directory / "__init__.py", submodule_search_locations=[str(directory)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_features() -> types.ModuleType:
    """Return the features package, loaded from file (once per session)."""
    if _FEATURES_NAME not in sys.modules:
        _load_package(_FEATURES_NAME, _PACKAGE_DIR / "features")
    return importlib.import_module(_FEATURES_NAME)


def module(name: str) -> types.ModuleType:
    """Return one module of the remote_temperature package, by file name."""
    load_features()
    return importlib.import_module(f"{_FEATURES_NAME}.remote_temperature.{name}")


# --------------------------------------------------------------------------- #
# States and entities
# --------------------------------------------------------------------------- #


class FakeState:
    """What ``hass.states.get`` hands back."""

    def __init__(self, state: str, attributes: dict[str, Any] | None = None) -> None:
        """Store the state string and its attributes."""
        self.state = state
        self.attributes = dict(attributes or {})


def source_state(state: str, unit: str = "°C") -> FakeState:
    """Return a temperature sensor state."""
    return FakeState(
        state, {"device_class": "temperature", "unit_of_measurement": unit}
    )


def target_state(
    state: str = "20.0",
    unit: str = "°C",
    minimum: float | None = 0.0,
    maximum: float | None = 99.9,
    step: float | None = 0.1,
) -> FakeState:
    """Return a Number Entity state carrying the limits the feature reads."""
    attributes: dict[str, Any] = {"unit_of_measurement": unit}
    if minimum is not None:
        attributes["min"] = minimum
    if maximum is not None:
        attributes["max"] = maximum
    if step is not None:
        attributes["step"] = step
    return FakeState(state, attributes)


def switch_state(state: str = "on") -> FakeState:
    """Return a device's external-temperature switch state."""
    return FakeState(state, {})


#: The IEEE address :func:`fake_device` registers a device with by default.
DEFAULT_IEEE = "00:12:4b:00:11:22:33:44"


def fake_device(
    device_id: str,
    model: str = "TRVZB",
    manufacturer: str = "SONOFF",
    ieee: str | None = DEFAULT_IEEE,
) -> types.SimpleNamespace:
    """Return something that looks like a device registry entry.

    ``ieee`` is what ZHA registered the device under; ``None`` stands for a
    device ZHA knows nothing about (a Zigbee2MQTT one, for instance).
    """
    identifiers = frozenset({("zha", ieee)}) if ieee else frozenset()
    return types.SimpleNamespace(
        id=device_id,
        manufacturer=manufacturer,
        model=model,
        identifiers=identifiers,
    )


def registry_entry(
    entity_id: str,
    device_id: str | None = None,
    translation_key: str | None = None,
    disabled: bool = False,
    platform: str = "zha",
) -> types.SimpleNamespace:
    """Return something that looks like an entity registry entry."""
    return types.SimpleNamespace(
        entity_id=entity_id,
        device_id=device_id,
        translation_key=translation_key,
        disabled=disabled,
        platform=platform,
    )


def fake_entry(entry_options: dict[str, Any] | None = None) -> types.SimpleNamespace:
    """Return a stand-in config entry; only ``options`` is read or written."""
    return types.SimpleNamespace(
        domain="sonoff_zha", options=dict(entry_options or {})
    )


def stored_sources(**devices: str) -> dict[str, Any]:
    """Return entry options holding one stored source per device id."""
    return {"remote_temperature_sources": dict(devices)}


class FakeSelect:
    """Stands in for the Select entity the platform would add."""

    def __init__(self, manager: Any, link: Any, device_entry: Any) -> None:
        """Build the entity the way the real one does, device entry included."""
        self.manager = manager
        self.link = link
        self.device_entry = device_entry
        self.entity_id = f"select.sonoff_zha_{link.device_id}"
        self.unique_id = module("discovery").select_unique_id(link.device_id)
        self.options = list(manager.temperature_sources(link.device_id))
        self.current_option = manager.current_source(link.device_id)
        self.updates: list[tuple[list[str], str | None]] = []

    def update_options(self, options: list[str], current_option: str | None) -> None:
        """Refresh the options and the selection, as the real entity does."""
        self.options = list(options)
        self.current_option = current_option
        self.updates.append((list(options), current_option))


class FakeAdder:
    """Stands in for the platform's ``async_add_entities`` callback.

    Home Assistant hands a platform a plain callback that schedules the add
    itself and returns ``None`` — this double does exactly that, so the tests
    cannot pass on an ``await`` the real callback would not survive.
    """

    def __init__(self) -> None:
        """Start with nothing added."""
        self.added: list[Any] = []

    def __call__(self, entities: Any) -> None:
        """Take the entities the feature hands over."""
        self.added.extend(entities)


class AsyncAdder(FakeAdder):
    """An add-entities callback that is awaitable instead."""

    async def __call__(self, entities: Any) -> None:  # type: ignore[override]
        """Take the entities the feature hands over, asynchronously."""
        self.added.extend(entities)


# --------------------------------------------------------------------------- #
# Home Assistant doubles
# --------------------------------------------------------------------------- #


class FakeServices:
    """Records every service call and can be told to fail."""

    def __init__(self) -> None:
        """Start with no recorded call and no service told to fail."""
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.errors: dict[tuple[str, str], Exception] = {}

    async def async_call(
        self,
        domain: str,
        service: str,
        service_data: dict[str, Any] | None = None,
        blocking: bool = False,
        **_kwargs: Any,
    ) -> None:
        """Record one service call, then raise if it was told to fail."""
        self.calls.append((domain, service, dict(service_data or {})))
        error = self.errors.get((domain, service))
        if error is not None:
            raise error

    def calls_to(self, domain: str, service: str) -> list[dict[str, Any]]:
        """Return the service data of every call to one service, in order."""
        return [
            data
            for called_domain, called_service, data in self.calls
            if (called_domain, called_service) == (domain, service)
        ]


class FakeBus:
    """Records ``async_listen`` registrations."""

    def __init__(self) -> None:
        """Start with no registration recorded."""
        self.listeners: list[dict[str, Any]] = []

    def async_listen(self, event_type: str, action: Any) -> Any:
        """Record one listener and return its unsubscriber."""
        entry = {"event": event_type, "action": action, "active": True}
        self.listeners.append(entry)

        def _unsub() -> None:
            entry["active"] = False

        return _unsub

    def async_listen_once(self, event_type: str, action: Any) -> Any:
        """Record one listen-once registration and return its unsubscriber."""
        return self.async_listen(event_type, action)

    def fire(self, event_type: str) -> None:
        """Fire every active listener of one event type."""
        for entry in list(self.listeners):
            if entry["event"] == event_type and entry["active"]:
                entry["action"](None)

    @property
    def active(self) -> list[dict[str, Any]]:
        """Every listener that has not been removed."""
        return [entry for entry in self.listeners if entry["active"]]


class FakeConfigEntries:
    """Applies ``async_update_entry`` to the fake entry."""

    def __init__(self) -> None:
        """Start with no update recorded."""
        self.updates: list[dict[str, Any]] = []

    def async_update_entry(
        self, entry: Any, options: dict[str, Any] | None = None, **_kwargs: Any
    ) -> bool:
        """Store new options on the entry, as Home Assistant would."""
        if options is not None:
            entry.options = dict(options)
            self.updates.append(dict(options))
            return True
        return False


class _FakeStates:
    def __init__(self, hass: FakeHass) -> None:
        self._hass = hass

    def get(self, entity_id: str) -> FakeState | None:
        return self._hass.states_by_id.get(entity_id)

    def async_all(self, domain: str) -> list[Any]:
        return [
            types.SimpleNamespace(entity_id=entity_id, attributes=state.attributes)
            for entity_id, state in self._hass.states_by_id.items()
            if entity_id.startswith(f"{domain}.")
        ]


class FakeHass:
    """Just enough of Home Assistant for the feature's glue to run."""

    def __init__(
        self,
        states: dict[str, FakeState] | None = None,
        *,
        is_running: bool = True,
    ) -> None:
        """Hold the entity states and the doubles the feature talks to."""
        self.is_running = is_running
        self.states_by_id: dict[str, FakeState] = dict(states or {})
        self.states = _FakeStates(self)
        self.services = FakeServices()
        self.bus = FakeBus()
        self.config_entries = FakeConfigEntries()
        self.tasks: list[asyncio.Task[Any]] = []

    def async_create_task(
        self, target: Any, name: str | None = None, eager_start: bool = True
    ) -> asyncio.Task[Any]:
        """Queue one coroutine and remember the task it becomes."""
        task = asyncio.ensure_future(target)
        self.tasks.append(task)
        return task

    def set_state(self, entity_id: str, state: FakeState) -> None:
        """Replace one entity's state."""
        self.states_by_id[entity_id] = state

    def remove_state(self, entity_id: str) -> None:
        """Make one entity disappear."""
        self.states_by_id.pop(entity_id, None)

    async def drain(self) -> None:
        """Await every task the manager queued."""
        for _ in range(10):
            pending = [task for task in self.tasks if not task.done()]
            if not pending:
                return
            await asyncio.gather(*pending, return_exceptions=True)


class FeatureSeams:
    """Stands in for the registry reads and event helpers the manager uses.

    Everything the manager takes from Home Assistant goes through a
    module-level seam, so a test points the seams at these doubles instead of
    importing Home Assistant.
    """

    def __init__(
        self,
        entries: list[Any] | None = None,
        devices: dict[str, Any] | None = None,
    ) -> None:
        """Hold the registry entries and the entity -> device resolution."""
        self.entries = list(entries or [])
        self.devices = dict(devices or {})
        self.known_devices = {device.id for device in self.devices.values()}
        self.state_subscriptions: list[dict[str, Any]] = []
        self.interval_subscriptions: list[dict[str, Any]] = []
        self.removed_entities: list[str] = []
        #: This feature's own Select registry entries, as (entity id, device id).
        self.own_selects: list[tuple[str, str | None]] = []

    def install(self, monkeypatch: Any, manager_module: types.ModuleType) -> None:
        """Point the manager module's seams at this recorder."""
        discovery = module("discovery")
        monkeypatch.setattr(
            manager_module,
            "_entity_records",
            lambda hass: discovery.records_from_entries(self.entries),
        )
        monkeypatch.setattr(
            manager_module,
            "_device_entry_of_entity",
            lambda hass, entity_id: self.devices.get(entity_id),
        )
        monkeypatch.setattr(
            manager_module,
            "_device_exists",
            lambda hass, device_id: device_id in self.known_devices,
        )
        monkeypatch.setattr(
            manager_module, "_remove_registry_entity", self._remove_registry_entity
        )
        monkeypatch.setattr(
            manager_module, "_own_select_entries", lambda hass: tuple(self.own_selects)
        )
        monkeypatch.setattr(
            manager_module, "_track_state_changes", self._track_state_changes
        )
        monkeypatch.setattr(manager_module, "_track_interval", self._track_interval)
        monkeypatch.setattr(manager_module, "_track_events", self._track_events)

    # -- the seams themselves --------------------------------------------- #

    def _remove_registry_entity(self, hass: Any, entity_id: str) -> None:
        self.removed_entities.append(entity_id)

    def _track_state_changes(
        self, hass: Any, entity_ids: list[str], action: Any
    ) -> Any:
        entry = {"entity_ids": list(entity_ids), "action": action, "active": True}
        self.state_subscriptions.append(entry)

        def _unsub() -> None:
            entry["active"] = False

        return _unsub

    def _track_interval(self, hass: Any, action: Any, interval: Any) -> Any:
        entry = {"action": action, "interval": interval, "active": True}
        self.interval_subscriptions.append(entry)

        def _unsub() -> None:
            entry["active"] = False

        return _unsub

    def _track_events(self, hass: Any, event_type: str, action: Any) -> Any:
        return hass.bus.async_listen(event_type, action)

    # -- what the tests look at ------------------------------------------- #

    @property
    def active_state(self) -> list[dict[str, Any]]:
        """Every state subscription that has not been removed."""
        return [entry for entry in self.state_subscriptions if entry["active"]]

    @property
    def active_intervals(self) -> list[dict[str, Any]]:
        """Every periodic timer that has not been removed."""
        return [entry for entry in self.interval_subscriptions if entry["active"]]

    def subscribed_entities(self) -> list[str]:
        """Every entity id with an active state subscription."""
        return sorted(
            entity_id
            for entry in self.active_state
            for entity_id in entry["entity_ids"]
        )

    def fire_state_change(self, entity_id: str) -> None:
        """Fire every active state listener of one entity."""
        for entry in self.active_state:
            if entity_id in entry["entity_ids"]:
                entry["action"](None)

    def fire_interval(self, index: int = 0) -> None:
        """Fire one active periodic timer."""
        self.active_intervals[index]["action"](None)
