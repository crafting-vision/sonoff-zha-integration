"""Constants for the Remote Temperature feature.

Pure data, no Home Assistant import: the feature's decision logic stays
unit-testable in this package's Home-Assistant-less dev environment (the same
split ``quirk_check_logic.py`` and ``blueprint_logic.py`` use).

The feature follows Home Assistant's helper-integration entity linking: one
config entry owns every device's source Select, and each Select links to the
original ZHA device through ``Entity.device_entry`` (see ``select.py``) — never
through ``DeviceInfo.identifiers`` / ``connections``.
"""

from __future__ import annotations

#: Key holding the per-device temperature sources inside the entry options:
#: ``{device_id: source_entity_id}``.
CONF_SOURCES = "remote_temperature_sources"

#: The Select entity's translation key (see ``translations/*.json``).
SELECT_TRANSLATION_KEY = "remote_temperature_source"

#: Every device's Select is identified by this prefix plus the device id, which
#: is what tells this feature's own registry entries apart from anyone else's.
SELECT_UNIQUE_ID_PREFIX = "remote_temperature_"

#: Periodic refresh, in seconds. There is no per-mapping UI any more — the
#: Select only picks the source — so every device uses this interval.
DEFAULT_REFRESH_INTERVAL = 900

#: The device class a source entity must declare to be offered as an option.
SOURCE_DEVICE_CLASS = "temperature"
SOURCE_DOMAIN = "sensor"

#: The domains a device's external-temperature settings live in. Which
#: translation keys they carry and how the value is written is decided per
#: model (see ``profiles.py``).
SWITCH_DOMAIN = "switch"
NUMBER_DOMAIN = "number"

#: Only entities this platform owns are ever read or written.
ZHA_PLATFORM = "zha"

#: ZHA's device registry identifier domain. An ``AttributeTarget`` is addressed
#: by IEEE address, which is the second half of this identifier — the same
#: thing the bundled blueprints read with ``device_attr(…, 'identifiers')``.
ZHA_IDENTIFIER = ZHA_PLATFORM

#: The service an ``AttributeTarget`` is written through, and the fixed parts
#: of its payload. They are Home Assistant's and ZHA's own names; spelling them
#: out here keeps this package importable without Home Assistant, the same way
#: the units above are.
DOMAIN_ZHA = "zha"
SERVICE_ZHA_SET_ATTRIBUTE = "set_zigbee_cluster_attribute"
CLUSTER_TYPE_IN = "in"

#: Temperature units this feature converts between. They are Home Assistant's
#: ``UnitOfTemperature`` values; the constants are spelled out here so this
#: module stays importable without Home Assistant (the feature's test suite
#: asserts they match Home Assistant's enum whenever it is installed). The
#: same goes for ``EVENT_HOMEASSISTANT_STARTED``.
UNIT_CELSIUS = "°C"
UNIT_FAHRENHEIT = "°F"
UNIT_KELVIN = "K"
SUPPORTED_UNITS = frozenset({UNIT_CELSIUS, UNIT_FAHRENHEIT, UNIT_KELVIN})

#: States that carry no value, whatever the entity is.
STATE_UNKNOWN = "unknown"
STATE_UNAVAILABLE = "unavailable"
UNUSABLE_STATES = frozenset({STATE_UNKNOWN, STATE_UNAVAILABLE})
STATE_ON = "on"
STATE_OFF = "off"

#: The service a Number target is written through — Home Assistant's public
#: one. An Attribute target goes to ZHA's service instead (see above).
DOMAIN_NUMBER = "number"
SERVICE_NUMBER_SET_VALUE = "set_value"

#: Home Assistant's start event (see the units note above).
EVENT_HOMEASSISTANT_STARTED = "homeassistant_started"

#: Home Assistant's entity registry event, which drives re-discovery.
EVENT_ENTITY_REGISTRY_UPDATED = "entity_registry_updated"
