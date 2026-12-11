"""Shared fixtures for the SONOFF ZHA package tests."""

from __future__ import annotations

from unittest import mock

import pytest

# Importing registers the quirk (and, first, the built-in snzb02d) into ZHA's
# global registry.
import sonoff_snzb02dr2  # noqa: F401
import zigpy.application
import zigpy.device
import zigpy.endpoint
import zigpy.types as t
from zigpy.zdo import types as zdo_t

#: Placeholder endpoint signature for the SNZB-02DR2 (battery temperature and
#: humidity sensor). The quirk v2 match is on manufacturer/model only, so the
#: cluster lists below do not gate registration/resolution tests; they only
#: need 0xFC11 present so the replaced custom cluster exists on the quirked
#: device. NOT a real-device capture — real-device verification is owned by
#: the demo owner (hardware out of scope here).
SNZB02DR2_SIGNATURE = {
    1: {
        "profile_id": 260,
        "device_type": zdo_t.LogicalType.EndDevice,
        "in_clusters": [0x0000, 0x0001, 0x0003, 0x0402, 0x0405, 0xFC11],
        "out_clusters": [0x0003, 0x0019],
    },
}


@pytest.fixture
def app() -> mock.MagicMock:
    """Fake ControllerApplication: no network IO in tests."""
    application = mock.MagicMock(spec=zigpy.application.ControllerApplication)
    application.request = mock.AsyncMock(
        return_value=(mock.MagicMock(), mock.MagicMock())
    )
    application.get_sequence = mock.MagicMock(return_value=123)
    # No database: adding clusters/endpoints must not attempt appdb
    # persistence during tests.
    application._dblistener = None
    return application


def build_zigpy_device(
    app: mock.MagicMock,
    manufacturer: str = "SONOFF",
    model: str = "SNZB-02DR2",
    signature: dict | None = None,
) -> zigpy.device.Device:
    """Build a raw (not yet quirk-resolved) zigpy device."""
    device = zigpy.device.Device(
        app, t.EUI64.convert("00:0d:6f:00:11:22:33:44"), 0x1234
    )
    device.manufacturer = manufacturer
    device.model = model
    device.node_desc = zdo_t.NodeDescriptor(
        logical_type=zdo_t.LogicalType.EndDevice,
        complex_descriptor_available=0,
        user_descriptor_available=0,
        reserved=0,
        aps_flags=0,
        frequency_band=zdo_t.NodeDescriptor.FrequencyBand.Freq2400MHz,
        mac_capability_flags=zdo_t.NodeDescriptor.MACCapabilityFlags.AllocateAddress,
        manufacturer_code=0x1286,
        maximum_buffer_size=82,
        maximum_incoming_transfer_size=128,
        server_mask=0,
        maximum_outgoing_transfer_size=128,
        descriptor_capability_field=zdo_t.NodeDescriptor.DescriptorCapability.NONE,
    )

    for ep_id, ep_signature in (signature or SNZB02DR2_SIGNATURE).items():
        endpoint = device.add_endpoint(ep_id)
        endpoint.status = zigpy.endpoint.Status.ZDO_INIT
        endpoint.profile_id = ep_signature["profile_id"]
        endpoint.device_type = ep_signature["device_type"]
        for cluster_id in ep_signature["in_clusters"]:
            endpoint.add_input_cluster(cluster_id)
        for cluster_id in ep_signature["out_clusters"]:
            endpoint.add_output_cluster(cluster_id)

    return device


@pytest.fixture
def zigpy_device(app: mock.MagicMock) -> zigpy.device.Device:
    """Return a raw SNZB-02DR2, before quirk resolution."""
    return build_zigpy_device(app)


@pytest.fixture
def quirked_device(zigpy_device: zigpy.device.Device) -> zigpy.device.Device:
    """Return the SNZB-02DR2 with the bundled quirk applied."""
    from zhaquirks import ZHA_DEVICE_REGISTRY

    return ZHA_DEVICE_REGISTRY.resolve(zigpy_device)


@pytest.fixture
def sonoff_cluster(quirked_device):
    """Return the quirked 0xFC11 cluster on endpoint 1 (by id: no ep_attribute)."""
    return quirked_device.endpoints[1].in_clusters[0xFC11]
