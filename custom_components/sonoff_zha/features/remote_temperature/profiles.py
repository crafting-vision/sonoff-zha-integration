"""Which models this feature serves, and how its temperature is written.

Pure data, no Home Assistant import: a profile tells the feature which entity
on a device switches its external temperature on and what the temperature
itself is — one of two target kinds:

- :class:`NumberTarget` — the quirk exposes the temperature as a Number
  Entity, identified by its registry ``translation_key`` and written through
  ``number.set_value``. The entity itself says what it accepts, so the profile
  carries no bounds.
- :class:`AttributeTarget` — the quirk has no writable Number Entity: the
  temperature only exists as a vendor cluster attribute (which the quirk turns
  into a read-only Sensor). It is written through
  ``zha.set_zigbee_cluster_attribute``, so the profile has to state the
  cluster, the attribute, the endpoint, the scaling and the bounds.

Both keys are matched on the entity registry's ``translation_key`` exactly,
never by substring.

A model without a profile is not served at all: an unknown device must never
be written to, so a missing profile means "no Select, no sync" instead of a
guess. Profiles are keyed by the device registry's manufacturer and model, the
strings ZHA fills in from the quirk (the same ones ``device_catalog.py``
lists).

Deliberately absent:

- TP-WGZBA. Its quirk folds the switch, the source selector and the
  temperature into one vendor attribute and refuses to switch to an external
  source before a temperature has been written, so its settings do not fit the
  switch-gated flow this feature implements — it joins once it has been
  verified on real hardware.
- SNZB-02DR2. Its remote slot is a pair of attributes: the sensor id has to be
  written to 0xFFF1 before the reading lands in 0xFFF3, and the id depends on
  which Zigbee device the source sensor is — something a target description
  here cannot express. The bundled blueprint keeps covering it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .const import UNIT_CELSIUS


@dataclass(frozen=True)
class NumberTarget:
    """A device whose external temperature is a Number Entity."""

    #: Translation keys of the device's external-temperature Number Entity.
    keys: tuple[str, ...]


@dataclass(frozen=True)
class AttributeTarget:
    """A device whose external temperature is a Zigbee cluster attribute."""

    #: The Zigbee cluster the attribute belongs to.
    cluster: int
    #: The attribute the temperature is written to.
    attribute: int
    #: The endpoint that carries the cluster.
    endpoint: int
    #: The unit the bounds and the precision below are in.
    unit: str
    #: What the device stores the value multiplied by (100 for centidegrees).
    scale: float
    #: The lowest and highest value the device is used to showing.
    min_value: float
    max_value: float
    #: The precision the value is snapped to before it is scaled.
    step: float


#: How a device's temperature is written; one of the two target kinds.
Target = NumberTarget | AttributeTarget


@dataclass(frozen=True)
class ModelProfile:
    """What one model calls its external-temperature settings."""

    #: The device registry's manufacturer string.
    manufacturer: str
    #: The device registry's model strings this profile covers.
    models: tuple[str, ...]
    #: Translation keys of the device's external-temperature switch.
    switch_keys: tuple[str, ...]
    #: Where the temperature itself lives on this model.
    target: Target


#: Every model this feature serves. TRVZB and TRV-ZBT share one upstream quirk
#: (``zhaquirks.sonoff.trvzb``) and therefore one pair of entities.
PROFILES: tuple[ModelProfile, ...] = (
    ModelProfile(
        manufacturer="SONOFF",
        models=("TRVZB", "TRV-ZBT"),
        switch_keys=("external_temperature_sensor",),
        target=NumberTarget(keys=("external_temperature_sensor_value",)),
    ),
    ModelProfile(
        manufacturer="SONOFF",
        models=("SNZB-02UL",),
        # The E-ink display's master switch for remote readings; the bundled
        # blueprint gates on the same switch, and so does this feature.
        switch_keys=("remote_sensor_source",),
        # 0xFFF1 is a signed centidegree attribute the quirk forwards as a
        # physical 0x601E packet. The bounds and the 0.1 °C precision are the
        # ones the bundled SNZB-02UL blueprint accepts for a source reading.
        target=AttributeTarget(
            cluster=0xFC11,
            attribute=0xFFF1,
            endpoint=1,
            unit=UNIT_CELSIUS,
            scale=100.0,
            min_value=-20.0,
            max_value=60.0,
            step=0.1,
        ),
    ),
)


def profile_for(manufacturer: Any, model: Any) -> ModelProfile | None:
    """Return the profile of a device, or None when the model is unknown."""
    if not isinstance(manufacturer, str) or not isinstance(model, str):
        return None
    manufacturer = manufacturer.strip()
    model = model.strip()
    for profile in PROFILES:
        if profile.manufacturer == manufacturer and model in profile.models:
            return profile
    return None
