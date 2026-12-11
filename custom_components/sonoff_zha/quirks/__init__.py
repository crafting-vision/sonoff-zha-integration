"""ZHA quirks bundled with the SONOFF ZHA support package.

Importing this package as a side effect registers each quirk with ZHA's
QuirkBuilder registry (``add_to_registry()``). ZHA then applies them on device
join / interrogation, exactly as if they had been dropped into the directory
configured by ``zha.custom_quirks_path``.

The integration's top-level ``__init__.py`` imports this package at module
load time, which happens AFTER ZHA set up on a cold start (``zha`` is a
manifest dependency) — the gap this leaves is closed by
``_async_ensure_quirk_applied`` there.

Bundled quirks:

- `sonoff_snzb02dr2`: SONOFF SNZB-02DR2 (AirGuard TH) LCD temperature and
  humidity sensor. Vendored from the official SONOFF knowledge-base package
  and reviewed before inclusion; see that module's docstring for the
  provenance and the upstream conflict notes.

No quirk import can break the integration: an error importing a quirk is
logged with its traceback and leaves the module attribute set to None, so the
rest of the integration (and the other quirks, once there are more) keeps
working.

Each quirk module must be self-contained (it must not import from
``custom_components.sonoff_zha.*`` other than ``quirks.*``) so it keeps working
even if ZHA loads it via ``custom_quirks_path`` instead of via this
integration's import path.
"""

import logging

_LOGGER = logging.getLogger(__name__)

try:
    from . import sonoff_snzb02dr2  # noqa: F401  -- import for side-effect
except Exception:  # e.g. a ZHA API it relies on removed by a later HA release
    # Fail here, loudly, rather than taking the whole integration down with it.
    sonoff_snzb02dr2 = None
    _LOGGER.exception(
        "Could not load the SONOFF SNZB-02DR2 quirk; SNZB-02DR2 devices keep "
        "ZHA's built-in quirk, without the remote sensor entities"
    )
