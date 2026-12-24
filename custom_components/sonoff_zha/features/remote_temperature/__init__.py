"""The Remote Temperature feature: an external temperature, kept in sync.

One mapping reads a temperature sensor in Home Assistant and writes it to a
device's external-temperature Number Entity (``number.set_value``), optionally
switching the device's external-temperature mode on first
(``switch.turn_on``). Every mapping runs on its own: its own state listener,
its own periodic timer and its own lock, so one failing mapping never stops
another.

The modules are split the way the rest of this integration is split — pure and
Home-Assistant-free where a decision is made, Home Assistant only where an
event is subscribed to or a service is called:

- ``const.py``   — the option keys, units, defaults and service names;
- ``models.py``  — the mapping model and its config-entry options storage;
- ``sync.py``    — reading a source, reading a target's limits, converting,
  clamping, snapping to the target's precision and the write/skip decision;
- ``manager.py`` — the Home Assistant glue: listeners, timers, locks, writes
  and cleanup.

Nothing in this package touches a Zigbee cluster or a ZHA private API: the
target is written through Home Assistant services only, so any Number Entity
works — the first target in mind is the TRVZB-style pair a ZHA quirk exposes
(``number.*_external_temperature_sensor_value`` /
``switch.*_external_temperature_sensor``; the bundled TP-WGZBA quirk exposes
the same shape as ``external_temperature_input`` /
``external_temperature_sensor``).
"""

from __future__ import annotations
