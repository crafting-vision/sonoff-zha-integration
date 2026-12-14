"""SNZB-03PR2 quirk: registration, entities and report propagation.

The protocol semantics are the knowledge-base version (see the quirk module's
docstring for the provenance). The assertions lock the two number entities
(detection interval on the standard occupancy cluster, illuminance offset on
the private cluster) and that a live 0x0010 report reaches the attribute
cache through the current stack's report path.
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import sonoff_snzb03pr2
from sonoff_snzb03pr2 import SonoffOccupancySensingCluster, SonoffPrivateCluster
from zhaquirks.builder.metadata import NumberMetadata


def test_quirk_registered_and_wins():
    assert sonoff_snzb03pr2.REGISTRY_ENTRY is not None
    assert sonoff_snzb03pr2.BUILTIN_ENTRY is None
    assert sonoff_snzb03pr2.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model="SNZB-03PR2")

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb03pr2.REGISTRY_ENTRY
    )
    assert isinstance(resolved.endpoints[1].in_clusters[0x0406],
                      SonoffOccupancySensingCluster)
    assert isinstance(resolved.endpoints[1].in_clusters[0xFC11], SonoffPrivateCluster)


def test_entity_metadata_matches_the_knowledge_base_package():
    by_key = {
        m.translation_key: m
        for m in sonoff_snzb03pr2.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
    }

    detection = by_key["detection_interval"]
    assert isinstance(detection, NumberMetadata)
    assert detection.cluster_id == SonoffOccupancySensingCluster.cluster_id
    assert detection.attribute_name == "pir_o_to_u_delay"
    assert detection.min == 5 and detection.max == 60 and detection.step == 1

    illuminance = by_key["illuminance_offset"]
    assert isinstance(illuminance, NumberMetadata)
    assert illuminance.cluster_id == SonoffPrivateCluster.cluster_id
    assert illuminance.min == -1000 and illuminance.max == 1000


def test_pir_o_to_u_delay_redeclaration_keeps_the_standard_id():
    # The KB subclass re-declares 0x0010 (a standard ZCL attribute) as rw;
    # the id must stay the standard one.
    delay = SonoffOccupancySensingCluster.AttributeDefs.pir_o_to_u_delay

    assert delay.id == 0x0010


def test_illumination_compensation_attribute_definition():
    illumination = SonoffPrivateCluster.AttributeDefs.illumination_compensation

    assert illumination.id == 0x2018


def test_attribute_report_for_the_delay_updates_the_cache(app):
    # The vendored script's handle_attribute_report override was dropped
    # (removed zigpy API; the base already propagates reports); this locks
    # the outcome it existed for: a live 0x0010 report reaches the cache.
    from zigpy.zcl import foundation

    cluster = resolve_zigpy_device(app, model="SNZB-03PR2").endpoints[1].occupancy
    report = mock.MagicMock()
    report.attrid = cluster.AttributeDefs.pir_o_to_u_delay.id
    report.value = mock.MagicMock()
    report.value.value = 30

    header = foundation.ZCLHeader(
        frame_control=foundation.FrameControl(
            frame_type=foundation.FrameType.GLOBAL_COMMAND,
            is_manufacturer_specific=False,
            direction=foundation.Direction.Server_to_Client,
            disable_default_response=True,
            reserved=0,
        ),
        tsn=7,
        command_id=foundation.GeneralCommand.Report_Attributes,
    )

    cluster.handle_cluster_general_request(
        header, mock.MagicMock(attribute_reports=[report])
    )

    assert cluster.get("pir_o_to_u_delay") == 30
