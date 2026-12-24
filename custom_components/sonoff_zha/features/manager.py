"""Feature lifecycle for the SONOFF ZHA support package.

One object the integration's config entry owns: it starts the features this
package ships when the entry is set up and stops them when it is unloaded.
Phase 1 ships a single feature, Remote Temperature — this is not a plugin
system, just the place the integration's own behaviour is started and stopped.

The Remote Temperature manager behind it is what discovers the eligible ZHA
devices, watches their switches, adds and removes their source Selects and
releases every listener and timer; this class only owns its lifecycle.

A feature that fails to start is logged and skipped: the integration's other
jobs (quirk registration, the cold-start check, the blueprints) must not be
taken down by a feature bug.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .remote_temperature.manager import RemoteTemperatureManager

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


class FeatureManager:
    """Start and stop the integration's native features."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Hold the handles every feature works on; start nothing yet."""
        self._hass = hass
        self._entry = entry
        self._features: list[tuple[str, Any]] = []

    @property
    def remote_temperature(self) -> RemoteTemperatureManager | None:
        """The running Remote Temperature feature, if it was started."""
        for _, feature in self._features:
            if isinstance(feature, RemoteTemperatureManager):
                return feature
        return None

    async def async_start(self) -> None:
        """Start every feature this package ships (phase 1: Remote Temperature)."""
        features = (
            ("remote_temperature", RemoteTemperatureManager(self._hass, self._entry)),
        )
        for name, feature in features:
            try:
                await feature.async_start()
            except Exception:  # noqa: BLE001 - a feature must not break setup
                _LOGGER.exception(
                    "Could not start the %s feature; the integration keeps "
                    "running without it",
                    name,
                )
                continue
            self._features.append((name, feature))

    async def async_stop(self) -> None:
        """Stop every started feature and release its resources."""
        features, self._features = self._features, []
        for name, feature in reversed(features):
            try:
                await feature.async_stop()
            except Exception:  # noqa: BLE001 - cleanup must always finish
                _LOGGER.exception("Could not stop the %s feature", name)
