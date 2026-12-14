"""Shared fixtures for the SONOFF ZHA package tests."""

from __future__ import annotations

from unittest import mock

import pytest
import sonoff_basic_zb1gsp  # noqa: F401
import sonoff_hydro_duo  # noqa: F401
import sonoff_hydro_one  # noqa: F401
import sonoff_mini_zb1  # noqa: F401
import sonoff_mini_zbdim  # noqa: F401
import sonoff_s61szbtpb  # noqa: F401
import sonoff_snzb02b  # noqa: F401

# Importing registers the quirk (and, for the 02DR2 first, the built-in
# snzb02d) into ZHA's global registry. Each module is imported the same way
# the integration's quirks package imports them.
import sonoff_snzb02dr2  # noqa: F401
import sonoff_snzb02m  # noqa: F401
import sonoff_snzb02ul  # noqa: F401
import sonoff_snzb03pr2  # noqa: F401
import sonoff_snzb04pr2  # noqa: F401
import sonoff_snzb06p24  # noqa: F401
import sonoff_snzb09p  # noqa: F401
import sonoff_tp_wgzba  # noqa: F401
import zigpy.application
import zigpy.device
import zigpy.endpoint
import zigpy.types as t
from zigpy.zdo import types as zdo_t


def _signature(
    in_clusters: list[int], out_clusters: list[int] | None = None
) -> dict[int, dict]:
    """Build a plausible single-endpoint battery-device signature."""
    return {
        1: {
            "profile_id": 260,
            "device_type": zdo_t.LogicalType.EndDevice,
            "in_clusters": in_clusters,
            "out_clusters": [0x0019] if out_clusters is None else out_clusters,
        }
    }


def _router_signature(
    in_clusters: list[int], out_clusters: list[int] | None = None
) -> dict[int, dict]:
    """Build a plausible single-endpoint mains-powered-router signature."""
    return {
        1: {
            "profile_id": 260,
            "device_type": zdo_t.LogicalType.Router,
            "in_clusters": in_clusters,
            "out_clusters": [0x0019] if out_clusters is None else out_clusters,
        }
    }


#: Placeholder endpoint signatures per model. The quirks v2 match is on
#: manufacturer/model only, so the cluster lists below do not gate
#: registration/resolution tests; they only need the replaced clusters
#: present so the quirked device exposes them. NOT real-device captures —
#: the 02DR2/04PR2 lists come from the knowledge-base material, the rest are
#: reconstructions from the quirk modules' clusters. Real-device verification
#: is owned by the demo owner (hardware out of scope here).
MODEL_SIGNATURES = {
    # Knowledge base: "Device signature (confirmed via ZHA diagnostics)".
    "SNZB-02DR2": _signature(
        [0x0000, 0x0001, 0x0003, 0x0402, 0x0405, 0xFC11]
    ),
    # Battery temperature/humidity sensor with the private 0xFC11 cluster.
    "SNZB-02B": _signature([0x0000, 0x0001, 0x0003, 0x0402, 0x0405, 0xFC11]),
    # Same, plus the pressure measurement cluster.
    "SNZB-02M": _signature(
        [0x0000, 0x0001, 0x0003, 0x0402, 0x0403, 0x0405, 0xFC11]
    ),
    # E-ink temperature/humidity sensor with remote sources and weather.
    "SNZB-02UL": _signature([0x0000, 0x0001, 0x0003, 0x0402, 0x0405, 0xFC11]),
    # Motion sensor: occupancy + illuminance + private cluster.
    "SNZB-03PR2": _signature(
        [0x0000, 0x0001, 0x0003, 0x0400, 0x0406, 0xFC11]
    ),
    # Contact sensor; signature recorded in the knowledge-base script:
    # in 0,1,3,32,1280,64529,64567 out 3,6,25.
    "SNZB-04PR2": {
        1: {
            "profile_id": 260,
            "device_type": zdo_t.LogicalType.EndDevice,
            "in_clusters": [0x0000, 0x0001, 0x0003, 0x0020, 0x0500, 0xFC11, 0xFC57],
            "out_clusters": [0x0003, 0x0006, 0x0019],
        }
    },
    # mmWave presence sensor: occupancy + illuminance + private cluster.
    "SNZB-06P24": _signature(
        [0x0000, 0x0001, 0x0003, 0x0400, 0x0406, 0xFC11]
    ),
    # Indoor siren: IAS zone + IAS WD + power + private cluster.
    "SNZB-09P": _signature(
        [0x0000, 0x0001, 0x0003, 0x0500, 0x0502, 0xFC11]
    ),
    # MINI-ZB1 smart relay family (GSP/GS/GP): the quirk removes the
    # ElectricalMeasurement and Metering clusters (the firmware reports
    # through 0xFC11) and, on the 1GP, the OnOff cluster as well.
    "MINI-ZB1GSP": _signature(
        [0x0000, 0x0003, 0x0006, 0x0702, 0x0B04, 0xFC11]
    ),
    "MINI-ZB1GS": _signature(
        [0x0000, 0x0003, 0x0006, 0x0702, 0x0B04, 0xFC11]
    ),
    "MINI-ZB1GP": _signature(
        [0x0000, 0x0003, 0x0006, 0x0702, 0x0B04, 0xFC11]
    ),
    # Dimmer switch: OnOff + Level + ElectricalMeasurement + private.
    "MINI-ZBDIM": _signature(
        [0x0000, 0x0003, 0x0006, 0x0008, 0x0B04, 0xFC11]
    ),
    # Smart socket: OnOff + Metering + ElectricalMeasurement + private.
    "BASIC-ZB1GSP": _signature(
        [0x0000, 0x0003, 0x0006, 0x0702, 0x0B04, 0xFC11]
    ),
    # Water valves (mains-powered routers): Basic + private + OnOff on
    # endpoint 1; the Hydro DUO is dual-channel (endpoint 2 mirrors it).
    # Reconstructed from the quirk modules' clusters, not real captures.
    "SWV-ZF2U": {
        1: {
            "profile_id": 260,
            "device_type": zdo_t.LogicalType.Router,
            "in_clusters": [0x0000, 0x0003, 0x0006, 0xFC11],
            "out_clusters": [0x0019],
        },
        2: {
            "profile_id": 260,
            "device_type": zdo_t.LogicalType.Router,
            "in_clusters": [0x0003, 0x0006, 0xFC11],
            "out_clusters": [],
        },
    },
    "SWV-ZF2E": "alias:SWV-ZF2U",
    # The other dual-channel modelIDs (the Z2M primary and the two
    # knowledge-base claims) share the DUO's two-endpoint signature.
    "SWV-ZF2": "alias:SWV-ZF2U",
    "SWV-ZN2E": "alias:SWV-ZF2U",
    "SWV-ZN2U": "alias:SWV-ZF2U",
    "SWV-ZFU": _router_signature([0x0000, 0x0003, 0x0006, 0xFC11]),
    "SWV-ZFE": "alias:SWV-ZFU",
    "SWV-ZNU": "alias:SWV-ZFU",
    "SWV-ZNE": "alias:SWV-ZFU",
    # Thermostat Core: Basic + Thermostat + private (both replaced by the
    # bundled quirk) + standard measurement/diagnostics clusters.
    "TP-WGZBA": _signature(
        [0x0000, 0x0003, 0x0201, 0x0402, 0x0405, 0x0702, 0xFC11]
    ),
    # Smart socket (EU Schuko variant family of S60ZBTPF): OnOff +
    # Metering + ElectricalMeasurement + private.
    "S61SZBTPB": _signature(
        [0x0000, 0x0003, 0x0006, 0x0702, 0x0B04, 0xFC11]
    ),
}

SNZB02DR2_SIGNATURE = MODEL_SIGNATURES["SNZB-02DR2"]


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

    model_signature = signature or MODEL_SIGNATURES.get(model, SNZB02DR2_SIGNATURE)
    if isinstance(model_signature, str) and model_signature.startswith("alias:"):
        model_signature = MODEL_SIGNATURES[model_signature.removeprefix("alias:")]
    for ep_id, ep_signature in model_signature.items():
        endpoint = device.add_endpoint(ep_id)
        endpoint.status = zigpy.endpoint.Status.ZDO_INIT
        endpoint.profile_id = ep_signature["profile_id"]
        endpoint.device_type = ep_signature["device_type"]
        for cluster_id in ep_signature["in_clusters"]:
            endpoint.add_input_cluster(cluster_id)
        for cluster_id in ep_signature["out_clusters"]:
            endpoint.add_output_cluster(cluster_id)

    return device


def resolve_zigpy_device(
    app: mock.MagicMock,
    manufacturer: str = "SONOFF",
    model: str = "SNZB-02DR2",
    signature: dict | None = None,
) -> zigpy.device.Device:
    """Build a raw zigpy device and resolve it through ZHA's real registry."""
    from zhaquirks import ZHA_DEVICE_REGISTRY

    return ZHA_DEVICE_REGISTRY.resolve(
        build_zigpy_device(app, manufacturer, model, signature)
    )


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
