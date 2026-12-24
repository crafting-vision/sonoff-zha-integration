"""The temperature sensors a device's Select can offer as its source.

Pure and Home-Assistant-free: the option list is built from entity ids and
their state attributes, exactly what Home Assistant hands back, so the rule
("which sensors may be picked") is unit-testable without Home Assistant.

A sensor qualifies on its attributes, not on its current state: a sensor that
is ``unavailable`` right now is still a valid choice and must stay in the
list — the sync simply skips while it has no reading.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .const import SOURCE_DEVICE_CLASS, SOURCE_DOMAIN, SUPPORTED_UNITS

ATTR_DEVICE_CLASS = "device_class"
ATTR_UNIT = "unit_of_measurement"


def is_temperature_source(attributes: Any) -> bool:
    """Whether an entity's attributes describe a usable temperature sensor."""
    if not isinstance(attributes, Mapping):
        return False
    device_class = attributes.get(ATTR_DEVICE_CLASS)
    if not isinstance(device_class, str):
        return False
    if device_class.strip().lower() != SOURCE_DEVICE_CLASS:
        return False
    unit = attributes.get(ATTR_UNIT)
    return isinstance(unit, str) and unit.strip() in SUPPORTED_UNITS


def temperature_sources(
    entries: Iterable[tuple[str, Any]],
    *,
    device_of: Callable[[str], str | None] | None = None,
    exclude_device_id: str | None = None,
) -> tuple[str, ...]:
    """Return the entity ids of every sensor that may be picked, sorted.

    ``entries`` are ``(entity_id, attributes)`` pairs. Sorting keeps the Select
    options stable, so an option does not jump around when an unrelated sensor
    appears.

    A sensor on the device itself is never offered (``exclude_device_id``
    resolved through ``device_of``): feeding a device its own reading back is
    what the bundled blueprints rule out as well.
    """

    def _offered(entity_id: str, attributes: Any) -> bool:
        if not entity_id.startswith(f"{SOURCE_DOMAIN}."):
            return False
        if not is_temperature_source(attributes):
            return False
        if exclude_device_id is None or device_of is None:
            return True
        return device_of(entity_id) != exclude_device_id

    return tuple(
        sorted(
            entity_id
            for entity_id, attributes in entries
            if _offered(entity_id, attributes)
        )
    )
