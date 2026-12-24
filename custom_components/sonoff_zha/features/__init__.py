"""Native features of the SONOFF ZHA support package.

A feature is behaviour the integration itself owns — it listens to Home
Assistant, converts values and writes to entities through Home Assistant's
public APIs — as opposed to the bundled quirks (device support, applied by
ZHA) and the bundled blueprints (automations the user owns and edits).

The layout is deliberately flat: ``manager.py`` owns the feature lifecycle
inside the integration's config entry and each feature lives in its own
subpackage. Nothing here is a plugin system — a feature is simply an object
with ``async_start`` / ``async_reload`` / ``async_stop``.

Phase 1 ships one feature: ``remote_temperature``.

The package ``__init__`` modules deliberately import nothing: the features
must stay importable (and unit-testable) in the package's Home-Assistant-less
dev environment, the same way ``quirk_check_logic.py`` and
``blueprint_logic.py`` are.
"""

from __future__ import annotations
