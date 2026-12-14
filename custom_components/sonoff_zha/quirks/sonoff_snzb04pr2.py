"""SONOFF SNZB-04PR2 (SenseGuard DW Gen2) ZHA quirk — official package version.

Vendored from the official SONOFF knowledge base package
(https://help.sonoff.tech/docs/SNZB-04PR2 → "SenseGuardDWGen2_ZHA_Script.zip",
ZIP sha256 bf5717585d348873e6639705dda5bf756c213dff941ff2790ea5524700d5370f,
file "SenseGuardDWGen2 ZHA Script/SNZB-04PR2_ZHA_Script.py", sha256
423fd41886e2656e9389fa3c034c0488c028410613f040546cdfe97fb732f849). The ZIP
was extracted to an isolated directory, reviewed file by file (pure protocol
logic; no network/file/executable code) and adapted here; the protocol
semantics below are the knowledge-base version verbatim. Review date:
2026-12-14. Upstream zhaquirks has no module matching this model (verified
against zha-device-handlers @0365b80, 2026-12-08; open PRs #5690/#5131/#4263
exist but are unmerged — the upstream SNZB-04P, a different model, is covered
by zhaquirks.sonoff.snzb04p).

What this quirk adds
--------------------
The SNZB-04PR2 reports its tamper switch on the private cluster 0xFC11,
attribute 0x2000. The knowledge-base script (already an evolution of
SONOFF's first version, per its own changelog header) declares the attribute
as a plain ``uint8_t`` with report-only access — the device sends a normal
ZCL Report Attributes frame, not a manufacturer-coded one — and adds a
``handle_cluster_general_request`` hook so live tamper reports update the
binary sensor immediately. It also suppresses the default entities ZHA would
otherwise create from the device's IAS OnOff-style output cluster.

Device signature (recorded in the knowledge-base script):

    endpoint 1, profile 260, device_type 1026
    in:  0x0000, 0x0001, 0x0003, 0x0020, 0x0500, 0xFC11, 0xFC57
    out: 0x0003, 0x0006, 0x0019

Structural adaptations to the vendored file (protocol untouched)
---------------------------------------------------------------
- Imports moved from the deprecated ``zigpy.quirks``/``zigpy.quirks.v2``
  shims to their canonical ``zhaquirks.builder``/``zhaquirks.clusters``
  locations.
- The vendored cluster class set a legacy ``name = "Sonoff contact
  cluster"`` class attribute, which shadows zigpy's ``Cluster.name``
  property in current versions; dropped (``ep_attribute`` provides the
  cluster name).
- Registration captured as ``REGISTRY_ENTRY``; ``BUILTIN_ENTRY`` stays None
  (upstream has no entry for this model); ``quirk_is_effective()`` and
  MANUFACTURER/MODEL constants exported.

The module is deliberately self-contained (no imports from outside
``quirks.*``) so it keeps working even if ZHA loads it through
``zha.custom_quirks_path`` instead of through this integration.
"""

from types import SimpleNamespace
from typing import Any

from zhaquirks import ZHA_DEVICE_REGISTRY
from zhaquirks.builder import (
    BinarySensorDeviceClass,
    EntityType,
    QuirkBuilder,
    ReportingConfig,
)
from zhaquirks.clusters import CustomCluster
from zigpy import types
from zigpy.zcl.clusters.general import OnOff
from zigpy.zcl.foundation import BaseAttributeDefs, ZCLAttributeDef

MANUFACTURER = "SONOFF"
MODEL = "SNZB-04PR2"


class SonoffContactCluster(CustomCluster):
    """Sonoff manufacturer specific cluster for contact sensor."""

    cluster_id = 64529  # 0xfc11
    ep_attribute = "sonoff_contact_cluster"

    class AttributeDefs(BaseAttributeDefs):
        """Attribute definitions."""

        tamper = ZCLAttributeDef(
            id=0x2000,
            type=types.uint8_t,
            access="rp",
        )

    def handle_cluster_general_request(self, hdr, args, *extra, **kwargs):
        """Handle reported tamper attribute updates."""
        if hdr.command_id == 0x0A:  # Report Attributes
            for attr in getattr(args, "attribute_reports", []):
                if attr.attrid == self.AttributeDefs.tamper.id:
                    self._update_attribute(attr.attrid, int(attr.value.value))
                    return

        super().handle_cluster_general_request(hdr, args, *extra, **kwargs)


def quirk_is_effective() -> bool:
    """Return True if a SNZB-04PR2 resolved now would get this quirk.

    False if this quirk is not registered or another SNZB-04PR2 quirk was
    registered after it (e.g. one from ``custom_quirks_path``).
    """
    if REGISTRY_ENTRY is None:
        return False
    probe = SimpleNamespace(manufacturer=MANUFACTURER, model=MODEL)
    try:
        return ZHA_DEVICE_REGISTRY.match_entry(probe) is REGISTRY_ENTRY
    except Exception:  # a failing self-check means "not ours"
        return False


_builder = (
    QuirkBuilder(MANUFACTURER, MODEL)
    .prevent_default_entity_creation(endpoint_id=1, cluster_id=OnOff.cluster_id)
    .replaces(SonoffContactCluster, endpoint_id=1)
    .binary_sensor(
        "tamper",
        SonoffContactCluster.cluster_id,
        endpoint_id=1,
        reporting_config=ReportingConfig(
            min_interval=0,
            max_interval=900,
            reportable_change=1,
        ),
        device_class=BinarySensorDeviceClass.TAMPER,
        entity_type=EntityType.DIAGNOSTIC,
        fallback_name="Tamper",
    )
)

#: Registry entry of this quirk, or None if it failed to register.
REGISTRY_ENTRY = _builder.add_to_registry()
#: Upstream has no entry for this model: nothing to replace, None by design.
BUILTIN_ENTRY: Any = None
#: Whether this quirk is registered and wins resolution.
REGISTERED = REGISTRY_ENTRY is not None
