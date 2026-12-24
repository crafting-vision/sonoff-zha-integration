"""Every device's temperature source, as stored in the config entry options.

Pure and Home-Assistant-free. One config entry owns every device, so the
per-device selections live together in its options under
``remote_temperature_sources``::

    remote_temperature_sources:
      8f2c...: sensor.living_room_temperature
      1a9b...: sensor.bedroom_temperature

That is configuration, not runtime state: it is what makes a device's choice
survive a restart — and survive the Select being removed while the device's
external-temperature switch is off. Only the mapping is stored; the Select
entity, its listener and its timer are rebuilt from it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .const import CONF_SOURCES


def read_sources(options: Mapping[str, Any] | None) -> dict[str, str]:
    """Every stored ``device_id -> source entity id``, in stored order.

    Anything that is not a ``{str: str}`` mapping is dropped entry by entry:
    one hand-edited row must not lose the others.
    """
    if not isinstance(options, Mapping):
        return {}
    stored = options.get(CONF_SOURCES)
    if not isinstance(stored, Mapping):
        return {}
    return {
        device_id: source
        for device_id, source in stored.items()
        if isinstance(device_id, str)
        and device_id
        and isinstance(source, str)
        and source
    }


def with_source(
    options: Mapping[str, Any] | None, device_id: str, source_entity_id: str
) -> dict[str, Any]:
    """Return a copy of ``options`` with one device's source replaced."""
    new_options = dict(options or {})
    sources = read_sources(options)
    sources[device_id] = source_entity_id
    new_options[CONF_SOURCES] = sources
    return new_options


def without_devices(
    options: Mapping[str, Any] | None, device_ids: Iterable[str]
) -> dict[str, Any]:
    """Return a copy of ``options`` with the given devices' sources dropped."""
    dropped = set(device_ids)
    new_options = dict(options or {})
    sources = {
        device_id: source
        for device_id, source in read_sources(options).items()
        if device_id not in dropped
    }
    new_options[CONF_SOURCES] = sources
    return new_options
