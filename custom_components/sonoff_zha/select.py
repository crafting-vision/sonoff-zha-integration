"""Select platform for the SONOFF ZHA support package.

The platform is loaded once, when the integration's single config entry is set
up. It hands its ``async_add_entities`` callback to the Remote Temperature
feature, which adds and removes one Select per eligible device from then on —
the platform is never loaded a second time for a device appearing or
disappearing.

Each Select is linked to the device's original ZHA device the way Home
Assistant's helper integrations link entities: the device entry is set on the
entity in its constructor (``self.device_entry``), resolved by the feature with
the official ``async_entity_id_to_device``. No ``DeviceInfo.identifiers`` and
no ``DeviceInfo.connections`` are used, and this integration's config entry is
never added to the ZHA device — a device belongs to one config entry, and a
helper entity links to it through its ``device_id``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .features.remote_temperature.const import SELECT_TRANSLATION_KEY
from .features.remote_temperature.discovery import DeviceLink, select_unique_id


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: Any,
) -> None:
    """Hand this platform's add-entities callback to the feature, once."""
    features = hass.data.get(DOMAIN, {}).get("features")
    manager = getattr(features, "remote_temperature", None)
    if manager is None:
        # The feature could not start; the integration keeps running without it.
        return
    manager.async_register_platform(async_add_entities, RemoteTemperatureSourceSelect)


class RemoteTemperatureSourceSelect(SelectEntity):
    """The temperature sensor one device's external temperature follows.

    The entity exists only while the device's own external-temperature switch
    is on: the feature adds it when the switch turns on and removes it (with
    its registry entry) when the switch turns off. The choice itself outlives
    the entity — it is stored per device in the config entry's options.
    """

    _attr_has_entity_name = True
    _attr_translation_key = SELECT_TRANSLATION_KEY
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, manager: Any, link: DeviceLink, device_entry: Any) -> None:
        """Link the entity to the device's original ZHA device.

        ``device_entry`` is what ``async_entity_id_to_device`` resolved for the
        device's switch; assigning it here is the whole linking mechanism — the
        entity is registered against that device without this integration
        claiming it.
        """
        self._manager = manager
        self._device_id = link.device_id
        self._attr_unique_id = select_unique_id(link.device_id)
        self.device_entry = device_entry
        self._attr_options = list(manager.temperature_sources(link.device_id))
        self._attr_current_option = manager.current_source(link.device_id)

    @property
    def device_id(self) -> str:
        """The id of the device this Select belongs to."""
        return self._device_id

    def update_options(self, options: list[str], current_option: str | None) -> None:
        """Refresh the options and the selection, then rewrite the state.

        The feature calls this when a sensor appears or disappears and after a
        source was stored; ``options``/``current_option`` are cached
        properties, so they are set through their ``_attr_`` counterparts.
        """
        self._attr_options = options
        self._attr_current_option = current_option
        if self.hass is not None and self.entity_id:
            self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        """Store the device's new source and switch its syncing over to it."""
        await self._manager.async_set_source(self._device_id, option)
