"""Config flow for the SONOFF ZHA support package.

The integration has no user-visible options — its job is to register the
bundled ZHA quirks into the quirk registry at import time, to install the
bundled blueprints at setup and to run the native features. This flow exists
purely so the user can enable the integration from the UI (Settings → Devices
& Services → Add Integration, or the one-click prompt in the Marketplace)
instead of editing configuration.yaml.

A single config entry is sufficient; repeated attempts abort as
'already_configured'. Everything Remote Temperature needs is configured on the
device itself, through the Select entity the feature adds to each eligible
ZHA device (see ``select.py``) — there is deliberately no options flow.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class SonoffZhaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Singleton config flow: one click, no inputs."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user clicking 'Add Integration'."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="SONOFF ZHA Support", data={})
