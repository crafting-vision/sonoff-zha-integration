"""Pairing every device's external-temperature switch with its target.

Pure and Home-Assistant-free: discovery works on plain records (an entity id,
its device id, its platform and its translation key) plus a callable that
resolves an entity id to its device, so the pairing rules are unit-testable
without Home Assistant.

The feature reads Home Assistant's entity registry and resolves the original
device with the official ``async_entity_id_to_device`` helper, then reuses the
entities the ZHA quirk already exposes. Which entities those are is decided by
the device's model profile (see ``profiles.py``), matched on the registry's
``translation_key`` exactly, and only for entities the ZHA integration owns. A
device whose model has no profile is not served at all.

A profile's target decides what the link carries as its writer: a Number
Entity, or a Zigbee cluster attribute addressed by the device's IEEE — taken
from the ``("zha", ieee)`` identifier ZHA registered the device with. A device
whose model wants an attribute but has no such identifier (a Zigbee2MQTT
device, for one) is not served either.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .const import (
    NUMBER_DOMAIN,
    SELECT_UNIQUE_ID_PREFIX,
    SWITCH_DOMAIN,
    ZHA_IDENTIFIER,
    ZHA_PLATFORM,
)
from .profiles import AttributeTarget, ModelProfile, NumberTarget, profile_for


@dataclass(frozen=True)
class EntityRecord:
    """One entity registry entry, reduced to what discovery needs."""

    entity_id: str
    device_id: str | None = None
    translation_key: str | None = None
    platform: str | None = None
    disabled: bool = False

    @property
    def domain(self) -> str:
        """The entity's domain, taken from its entity id."""
        return self.entity_id.partition(".")[0]


@dataclass(frozen=True)
class NumberWriter:
    """Write the device's temperature through one of its Number Entities."""

    entity_id: str

    @property
    def description(self) -> str:
        """What to call this target in a log line."""
        return self.entity_id


@dataclass(frozen=True)
class AttributeWriter:
    """Write the device's temperature straight to one of its cluster attributes."""

    ieee: str
    target: AttributeTarget

    @property
    def description(self) -> str:
        """What to call this target in a log line."""
        return (
            f"{self.ieee} endpoint {self.target.endpoint}"
            f" cluster 0x{self.target.cluster:04X}"
            f" attribute 0x{self.target.attribute:04X}"
        )


#: How one device's temperature is written, as discovery resolved it.
Writer = NumberWriter | AttributeWriter


@dataclass(frozen=True)
class DeviceLink:
    """One device's external-temperature entities, as the feature uses them."""

    device_id: str
    switch_entity_id: str
    writer: Writer


def select_unique_id(device_id: str) -> str:
    """Return the unique id of one device's source Select."""
    return f"{SELECT_UNIQUE_ID_PREFIX}{device_id}"


def zha_ieee(device: Any) -> str | None:
    """Return the IEEE address ZHA registered a device under, or None.

    ``identifiers`` is a set of ``(domain, key)`` pairs; ZHA puts the IEEE
    address in the second half of its own one. Anything that does not look like
    an identifier is skipped rather than trusted.
    """
    for identifier in getattr(device, "identifiers", None) or ():
        if not isinstance(identifier, tuple) or len(identifier) != 2:
            continue
        domain, value = identifier
        if domain == ZHA_IDENTIFIER and isinstance(value, str) and value.strip():
            return value.strip()
    return None


def find_targets(
    records: Iterable[EntityRecord],
    device_of: Callable[[str], Any],
    profile_of: Callable[[Any, Any], ModelProfile | None] = profile_for,
) -> tuple[DeviceLink, ...]:
    """Pair every device's external-temperature switch with its target.

    ``device_of`` resolves an entity id to the device it belongs to (the
    integration passes Home Assistant's ``async_entity_id_to_device``); the
    device's manufacturer and model select the profile, and the profile's keys
    select the entities. A device is served only when its model has a profile
    and everything that profile needs is there — its switch plus a Number
    Entity, or its switch plus a ZHA IEEE address; a device with several
    candidate entities takes the first of each in entity-id order, so the
    result is stable across restarts.
    """
    switches: dict[str, str] = {}
    numbers: dict[str, str] = {}
    devices: dict[str, Any] = {}
    profiles: dict[str, ModelProfile | None] = {}
    for record in sorted(records, key=lambda item: item.entity_id):
        if record.disabled or record.platform != ZHA_PLATFORM:
            continue
        device = device_of(record.entity_id)
        device_id = getattr(device, "id", None)
        if not device_id:
            continue
        if device_id not in profiles:
            devices[device_id] = device
            profiles[device_id] = profile_of(
                getattr(device, "manufacturer", None), getattr(device, "model", None)
            )
        profile = profiles[device_id]
        if profile is None:
            continue
        if (
            record.domain == SWITCH_DOMAIN
            and record.translation_key in profile.switch_keys
        ):
            switches.setdefault(device_id, record.entity_id)
        elif (
            record.domain == NUMBER_DOMAIN
            and isinstance(profile.target, NumberTarget)
            and record.translation_key in profile.target.keys
        ):
            numbers.setdefault(device_id, record.entity_id)

    links = []
    for device_id in sorted(switches):
        target = profiles[device_id].target
        if isinstance(target, NumberTarget):
            entity_id = numbers.get(device_id)
            if entity_id is None:
                continue
            writer: Writer = NumberWriter(entity_id=entity_id)
        else:
            ieee = zha_ieee(devices[device_id])
            if ieee is None:
                continue
            writer = AttributeWriter(ieee=ieee, target=target)
        links.append(
            DeviceLink(
                device_id=device_id,
                switch_entity_id=switches[device_id],
                writer=writer,
            )
        )
    return tuple(links)


def records_from_entries(entries: Iterable[Any]) -> tuple[EntityRecord, ...]:
    """Reduce Home Assistant registry entries to :class:`EntityRecord`.

    Anything that does not look like a registry entry is skipped: discovery
    must never raise because of an unexpected object in the registry.
    """
    records = []
    for entry in entries:
        entity_id = getattr(entry, "entity_id", None)
        if not isinstance(entity_id, str) or "." not in entity_id:
            continue
        translation_key = getattr(entry, "translation_key", None)
        platform = getattr(entry, "platform", None)
        records.append(
            EntityRecord(
                entity_id=entity_id,
                device_id=getattr(entry, "device_id", None),
                translation_key=(
                    translation_key if isinstance(translation_key, str) else None
                ),
                platform=platform if isinstance(platform, str) else None,
                disabled=bool(getattr(entry, "disabled", False)),
            )
        )
    return tuple(records)


def unknown_device_ids(
    stored: Mapping[str, str], known_device_ids: Iterable[str]
) -> tuple[str, ...]:
    """Return the stored device ids whose device no longer exists, sorted."""
    known = set(known_device_ids)
    return tuple(sorted(device_id for device_id in stored if device_id not in known))
