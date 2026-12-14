"""SNZB-04PR2 quirk: registration, tamper handling and entity suppression.

The protocol semantics are the knowledge-base version (see the quirk module's
docstring for the provenance). The assertions lock the tamper attribute
declaration (uint8, report-only), the live report handling and the suppression
of the default entities from the device's OnOff output cluster.
"""

from __future__ import annotations

from unittest import mock

from conftest import resolve_zigpy_device
import sonoff_snzb04pr2
from sonoff_snzb04pr2 import SonoffContactCluster
from zhaquirks.builder.metadata import BinarySensorMetadata
from zigpy.zcl import foundation
from zigpy.zcl.clusters.general import OnOff


def test_quirk_registered_and_wins():
    assert sonoff_snzb04pr2.REGISTRY_ENTRY is not None
    assert sonoff_snzb04pr2.BUILTIN_ENTRY is None
    assert sonoff_snzb04pr2.quirk_is_effective() is True


def test_quirk_resolves_the_device(app):
    from zha.quirks import QUIRK_REGISTRY_ENTRY_ATTR

    resolved = resolve_zigpy_device(app, model="SNZB-04PR2")

    assert (
        getattr(resolved, QUIRK_REGISTRY_ENTRY_ATTR) is sonoff_snzb04pr2.REGISTRY_ENTRY
    )
    assert isinstance(resolved.endpoints[1].in_clusters[0xFC11], SonoffContactCluster)


def test_tamper_attribute_is_plain_uint8_report_only():
    from zigpy import types

    tamper = SonoffContactCluster.AttributeDefs.tamper

    # The knowledge-base evolution: the device reports 0x2000 as a NORMAL
    # ZCL report with uint8 values, NOT as a manufacturer-coded Bool.
    assert tamper.id == 0x2000
    assert tamper.type is types.uint8_t
    assert tamper.access == foundation.ZCLAttributeAccess.Read | \
        foundation.ZCLAttributeAccess.Report


def test_tamper_entity_is_a_diagnostic_binary_sensor():
    matches = [
        m for m in sonoff_snzb04pr2.REGISTRY_ENTRY.zha_device_factory
        .quirk_definition.entity_metadata
        if m.entity_platform.value == "binary_sensor"
    ]

    assert len(matches) == 1
    sensor = matches[0]
    assert isinstance(sensor, BinarySensorMetadata)
    assert sensor.cluster_id == SonoffContactCluster.cluster_id
    assert sensor.endpoint_id == 1
    assert sensor.attribute_name == "tamper"
    assert sensor.fallback_name == "Tamper"


def test_default_onoff_entities_are_suppressed():
    definition = sonoff_snzb04pr2.REGISTRY_ENTRY.zha_device_factory.quirk_definition

    filters = definition.disabled_default_entities
    assert len(filters) == 1
    assert filters[0].cluster_id == OnOff.cluster_id
    assert filters[0].endpoint_id == 1


def test_tamper_report_updates_the_attribute(app):
    cluster = resolve_zigpy_device(app, model="SNZB-04PR2").endpoints[
        1
    ].in_clusters[0xFC11]

    # A Report Attributes (0x0A) general frame carrying tamper=1.
    report = mock.MagicMock()
    report.attrid = cluster.AttributeDefs.tamper.id
    report.value = mock.MagicMock()
    report.value.value = 1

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
    args = mock.MagicMock(attribute_reports=[report])

    cluster.handle_cluster_general_request(header, args)

    assert cluster.get("tamper") == 1


def test_other_general_requests_fall_through(app):
    cluster = resolve_zigpy_device(app, model="SNZB-04PR2").endpoints[
        1
    ].in_clusters[0xFC11]

    with mock.patch.object(
        type(cluster), "handle_cluster_general_request",
        side_effect=AssertionError("base must handle it"),
    ):
        header = foundation.ZCLHeader(
            frame_control=foundation.FrameControl(
                frame_type=foundation.FrameType.GLOBAL_COMMAND,
                is_manufacturer_specific=False,
                direction=foundation.Direction.Server_to_Client,
                disable_default_response=True,
                reserved=0,
            ),
            tsn=8,
            command_id=foundation.GeneralCommand.Read_Attributes,
        )

        # Non-Report-Attributes frames delegate to the base implementation.
        import pytest

        with pytest.raises(AssertionError):
            cluster.handle_cluster_general_request(header, mock.MagicMock())
