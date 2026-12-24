"""Which models this feature serves, and which entities are their settings.

Pure data, no Home Assistant import: a profile tells the feature which
entities on a device are its external-temperature switch and its
external-temperature number, matched on the entity registry's
``translation_key`` — exactly, never by substring.

A model without a profile is not served at all: an unknown device must never
be written to, so a missing profile means "no Select, no sync" instead of a
guess. Profiles are keyed by the device registry's manufacturer and model, the
strings ZHA fills in from the quirk (the same ones ``device_catalog.py`` lists).

Deliberately absent: TP-WGZBA. Its quirk folds the switch, the source selector
and the temperature into one vendor attribute and refuses to switch to an
external source before a temperature has been written, so its settings do not
fit the switch-gated flow this feature implements — it joins once it has been
verified on real hardware.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ModelProfile:
    """What one model calls its external-temperature settings."""

    #: The device registry's manufacturer string.
    manufacturer: str
    #: The device registry's model strings this profile covers.
    models: tuple[str, ...]
    #: Translation keys of the device's external-temperature switch.
    switch_keys: tuple[str, ...]
    #: Translation keys of the device's external-temperature number entity.
    target_keys: tuple[str, ...]


#: Every model this feature serves. TRVZB and TRV-ZBT share one upstream quirk
#: (``zhaquirks.sonoff.trvzb``) and therefore one pair of entities.
PROFILES: tuple[ModelProfile, ...] = (
    ModelProfile(
        manufacturer="SONOFF",
        models=("TRVZB", "TRV-ZBT"),
        switch_keys=("external_temperature_sensor",),
        target_keys=("external_temperature_sensor_value",),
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
