"""SONOFF SNZB-03PR2 (motion sensor) ZHA quirk — official SONOFF package version.

Vendored from the official SONOFF knowledge base package
(https://help.sonoff.tech/docs/SNZB-03PR2 → "SNZB-03PR2_ZHA_Script.zip",
ZIP sha256 9057509c4c9ad24c41842bf59c2ee4d8b50a764a9f5298e40e166c122461348e,
file "SNZB-03PR2_ZHA_Script/SNZB-03PR2.py", sha256
8171bc84af3ce499ce174c468c0b42b6761fe21df405408614bc84e5f825dc9c). The ZIP
was extracted to an isolated directory, reviewed file by file (pure protocol
logic; no network/file/executable code) and adapted here; the protocol
semantics below are the knowledge-base version verbatim. Review date:
2026-12-14. Upstream zhaquirks has no module matching this model (verified
against zha-device-handlers @0365b80, 2026-12-08; open PR #4714 exists but is
unmerged — the upstream SNZB-03P, a different model, is covered by
zhaquirks.sonoff.snzb03p).

What this quirk adds
--------------------
- Detection interval (the PIR occupancy→unoccupied delay, cluster 0x0406
  attribute 0x0010) as a number entity (5..60 s). The vendored script also
  overrode ``handle_attribute_report`` to propagate 0x0010 reports "so the
  config UI updates immediately" — on the current zigpy that method no
  longer exists and ``handle_cluster_general_request`` already updates the
  attribute cache for every report, so the override is a no-op vestige (see
  the adaptations below);
- illuminance compensation/offset on the private cluster 0xFC11
  (attribute 0x2018, −1000..1000 lx).

Structural adaptations to the vendored file (protocol untouched)
---------------------------------------------------------------
- Imports moved from the deprecated ``zigpy.quirks``/``zigpy.quirks.v2``
  shims to their canonical ``zhaquirks.builder``/``zhaquirks.clusters``
  locations.
- The ``handle_attribute_report`` override of the vendored occupancy
  cluster dropped: its ``super().handle_attribute_report(...)`` no longer
  exists in current zigpy (the method was removed), and the report
  propagation it performed manually is now the base
  ``handle_cluster_general_request`` behavior. The attribute declaration
  and the entity it feeds are unchanged.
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
from zhaquirks.builder import LIGHT_LUX, NumberDeviceClass, QuirkBuilder, UnitOfTime
from zhaquirks.clusters import CustomCluster
import zigpy.types as t
from zigpy.zcl.clusters.measurement import OccupancySensing
from zigpy.zcl.foundation import BaseAttributeDefs, ZCLAttributeDef

MANUFACTURER = "SONOFF"
MODEL = "SNZB-03PR2"


class SonoffPrivateCluster(CustomCluster):
    """Manufacturer-specific cluster for Sonoff SNZB-03PR2."""

    cluster_id = 0xFC11
    ep_attribute = "sonoff_private"

    class AttributeDefs(BaseAttributeDefs):
        """Attribute definitions for the Sonoff private cluster."""

        try:
            illumination_compensation = ZCLAttributeDef(
                id=0x2018,
                type=t.int16s,
                access="rw",
                manufacturer_code=0x1286,
            )
        except TypeError:
            illumination_compensation = ZCLAttributeDef(
                id=0x2018,
                type=t.int16s,
                access="rw",
                is_manufacturer_specific=True,
            )


class SonoffOccupancySensingCluster(CustomCluster, OccupancySensing):
    """Occupancy Sensing cluster declaring the detection-interval attribute.

    The vendored script additionally overrode ``handle_attribute_report`` to
    propagate 0x0010 reports; current zigpy removed that method and its
    ``handle_cluster_general_request`` already updates the cache for every
    report, so the override is not carried over (see the module docstring).
    """

    cluster_id = OccupancySensing.cluster_id
    ep_attribute = "occupancy"

    class AttributeDefs(OccupancySensing.AttributeDefs):
        """Override to ensure 0x0010 is treated as a standard attribute."""

        pir_o_to_u_delay = ZCLAttributeDef(
            id=0x0010,
            type=t.uint16_t,
            access="rw",
        )


def quirk_is_effective() -> bool:
    """Return True if a SNZB-03PR2 resolved now would get this quirk.

    False if this quirk is not registered or another SNZB-03PR2 quirk was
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
    .replaces(SonoffPrivateCluster)
    .replaces(SonoffOccupancySensingCluster)
    .number(
        attribute_name=SonoffOccupancySensingCluster.AttributeDefs.pir_o_to_u_delay.name,
        cluster_id=SonoffOccupancySensingCluster.cluster_id,
        min_value=5,
        max_value=60,
        step=1,
        unit=UnitOfTime.SECONDS,
        translation_key="detection_interval",
        fallback_name="Detection interval",
    )
    .number(
        SonoffPrivateCluster.AttributeDefs.illumination_compensation.id,
        SonoffPrivateCluster.cluster_id,
        min_value=-1000,
        max_value=1000,
        step=1,
        device_class=NumberDeviceClass.ILLUMINANCE,
        unit=LIGHT_LUX,
        translation_key="illuminance_offset",
        fallback_name="Illuminance offset",
    )
)

#: Registry entry of this quirk, or None if it failed to register.
REGISTRY_ENTRY = _builder.add_to_registry()
#: Upstream has no entry for this model: nothing to replace, None by design.
BUILTIN_ENTRY: Any = None
#: Whether this quirk is registered and wins resolution.
REGISTERED = REGISTRY_ENTRY is not None
