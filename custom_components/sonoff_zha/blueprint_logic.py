"""Decision logic for installing the bundled automation blueprints.

Pure and Home-Assistant-free so it is unit-testable with plain pytest; the
file-IO glue lives in ``__init__.py``.

The integration ships blueprints inside the package
(``custom_components/sonoff_zha/blueprints/``) and copies them to
``<config>/blueprints/automation/sonoff_zha/`` at setup, so an install is
"one package = everything works" with no manual import. HA reads blueprints
from the config directory and offers no read-only mount, so a copy is the only
option — which means the copy must never clobber user work:

- destination missing  -> install;
- destination identical -> nothing to do (already up to date);
- destination differs   -> presumed user-modified (blueprints are meant to be
  customized: the imported copy in the UI is the user's to edit) -> never
  overwritten; the user can delete the file and reload the integration to
  take the bundled version back.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

#: Decision for one bundled blueprint file.
ACTION_INSTALL = "install"
ACTION_SKIP_IDENTICAL = "skip_identical"
ACTION_KEEP_USER_MODIFIED = "keep_user_modified"


@dataclass(frozen=True)
class BlueprintDecision:
    """What to do with one bundled blueprint file."""

    filename: str
    action: str

    @property
    def changes_something(self) -> bool:
        """Whether applying this decision writes to the config directory."""
        return self.action == ACTION_INSTALL


def decide_blueprint_install(
    bundled: Mapping[str, bytes],
    existing: Mapping[str, bytes | None],
) -> tuple[BlueprintDecision, ...]:
    """Decide how to sync `bundled` blueprint files onto the config directory.

    `bundled` maps filename -> content for every blueprint shipped with the
    package; `existing` maps the SAME filenames to the content currently on
    disk, or None when the file is absent. One decision per bundled file, in
    `bundled` order. Files on disk that the package does not bundle are never
    touched (they can only be the user's).
    """
    decisions = []
    for filename, content in bundled.items():
        current = existing.get(filename)
        if current is None:
            action = ACTION_INSTALL
        elif current == content:
            action = ACTION_SKIP_IDENTICAL
        else:
            action = ACTION_KEEP_USER_MODIFIED
        decisions.append(BlueprintDecision(filename, action))
    return tuple(decisions)


def describe_install(decisions: tuple[BlueprintDecision, ...]) -> str:
    """Human-readable summary of what a blueprint sync did, for logging."""
    if not decisions:
        return "no bundled blueprints found"
    parts = []
    installed = [d.filename for d in decisions if d.action == ACTION_INSTALL]
    kept = [d.filename for d in decisions if d.action == ACTION_KEEP_USER_MODIFIED]
    if installed:
        parts.append("installed " + ", ".join(sorted(installed)))
    if kept:
        parts.append(
            "kept user-modified " + ", ".join(sorted(kept)) + " (not overwritten)"
        )
    if not parts:
        return "all bundled blueprints already up to date"
    return "; ".join(parts)
