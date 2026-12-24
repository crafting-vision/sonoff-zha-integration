"""The Remote Temperature feature: an external temperature, kept in sync.

One mapping reads a temperature sensor in Home Assistant and writes it to the
device's external temperature, optionally switching its external-temperature
mode on first (``switch.turn_on``). Which models are served and how their
value is written is configured per model (see ``profiles.py``): either a
Number Entity through ``number.set_value``, or a vendor cluster attribute
through ``zha.set_zigbee_cluster_attribute``. Every mapping runs on its own:
its own state listener, its own periodic timer and its own lock, so one
failing mapping never stops another.

The modules are split the way the rest of this integration is split — pure and
Home-Assistant-free where a decision is made, Home Assistant only where an
event is subscribed to or a service is called:

- ``const.py``   — the option keys, units, defaults and service names;
- ``profiles.py`` — the models this feature serves and what to write to;
- ``discovery.py`` — pairing a device's switch with the entity or attribute its
  profile names;
- ``sources.py`` — which sensors a device's Select may offer;
- ``store.py``   — the per-device choice in the config entry's options;
- ``sync.py``    — reading a source, reading a target's limits, converting,
  clamping, snapping to the target's precision, scaling for an attribute and
  the write/skip decision;
- ``manager.py`` — the Home Assistant glue: listeners, timers, locks, writes
  and cleanup.

Nothing here touches a zigpy object or a ZHA private API: a device is written
through a Home Assistant service. A Number target is the pair a ZHA quirk
exposes (``number.*`` and ``switch.*``, the TRVZB-style
``external_temperature_sensor_value`` / ``external_temperature_sensor``); an
attribute target goes through ZHA's own ``set_zigbee_cluster_attribute``
action, which the device's quirk turns into the traffic the hardware expects —
the SNZB-02UL writes its temperature to attribute 0xFFF1 of cluster 0xFC11
that way.
"""

from __future__ import annotations
