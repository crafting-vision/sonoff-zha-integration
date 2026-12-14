"""The bundled-device catalog: the "one install = full support" list.

Pure data, deliberately free of any Home Assistant import so it is
unit-testable in the package's HA-less dev environment: the
``list_bundled_devices`` service (see ``__init__.py``) returns this
catalog enriched with the live quirk-registration state, and the tests
cross-check it against the actually registered quirks.

Every row mirrors the README's device table. ``real_device_verification``
is uniformly "未验证 / not verified": no bundled model has been verified
against real hardware yet (hardware is out of scope for this package's
development; the owner coordinates the hardware tests).

The upstream status text is intentionally bilingual and short — the
service response doubles as the owner's one-click acceptance view, and
the PR numbers are the actionable part. Each row also carries the path
of its usage guide (``documentation``, relative to this integration's
directory) — the per-device "what you get / how to use it" files under
``docs/devices/``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: Uniform verification label for every bundled model.
NOT_VERIFIED = "未验证 / not verified"

#: The manufacturer string every bundled quirk matches on.
MANUFACTURER = "SONOFF"


@dataclass(frozen=True)
class BundledDevice:
    """One model this package supports."""

    #: The Zigbee model string the quirk matches on.
    model: str
    #: Human product name (the README's "Device" column).
    name: str
    #: This package's quirk module (inside ``quirks/``).
    quirk_module: str
    #: The knowledge-base script the quirk was vendored from.
    source_file: str
    #: The knowledge-base package (ZIP / direct attachment) it came in.
    source_package: str
    #: Bundled blueprint file names, if any (the "one install" set).
    blueprints: tuple[str, ...] = ()
    #: Short bilingual upstream coverage note (open PRs are actionable).
    upstream_status: str = ""
    #: Always "未验证 / not verified" until real hardware says otherwise.
    real_device_verification: str = NOT_VERIFIED
    #: Path of the usage guide, relative to this integration's
    #: directory (e.g. "docs/devices/snzb-02dr2.md").
    documentation: str = ""


BUNDLED_DEVICES: tuple[BundledDevice, ...] = (
    BundledDevice(
        model="SNZB-02DR2",
        name="AirGuard TH",
        quirk_module="sonoff_snzb02dr2",
        source_file="snzb02dr2.py",
        source_package="SNZB-02DR2_HA_ConfigFiles.zip",
        documentation="docs/devices/snzb-02dr2.md",
        blueprints=("Remote-SNZB-02DR2.yaml",),
        upstream_status=(
            "upstream maps the model (comfort settings only); this package's "
            "entry wins and adds the remote sensor slots / "
            "上游已映射该型号（仅舒适设置），本包 entry 占优并增加远程传感器槽"
        ),
    ),
    BundledDevice(
        model="SNZB-02B",
        name="AirGuard TH Lite",
        quirk_module="sonoff_snzb02b",
        source_file="snzb02b.py",
        source_package="SNZB-02B_ZHA_Script.zip",
        documentation="docs/devices/snzb-02b.md",
        upstream_status=(
            "not covered upstream (open PRs #5783/#5968/#5340) / "
            "上游未覆盖（开放 PR #5783/#5968/#5340）"
        ),
    ),
    BundledDevice(
        model="SNZB-02M",
        name="AirGuard TH Pressure",
        quirk_module="sonoff_snzb02m",
        source_file="snzb02m(Td&es).py",
        source_package="SNZB-02M_AirGuard_TH_Pressure_ZHA_Script.zip",
        documentation="docs/devices/snzb-02m.md",
        upstream_status=(
            "not covered upstream (open PR #5955) / 上游未覆盖（开放 PR #5955）"
        ),
    ),
    BundledDevice(
        model="SNZB-02UL",
        name="E-ink temp/humidity sensor",
        quirk_module="sonoff_snzb02ul",
        source_file="snzb02ul.py",
        source_package="SNZB-02UL_HA_Config.zip",
        documentation="docs/devices/snzb-02ul.md",
        blueprints=(
            "remote_sources_snzb02ul.yaml",
            "weather_response_snzb02ul.yaml",
        ),
        upstream_status=(
            "not covered upstream (open PR #5340) / 上游未覆盖（开放 PR #5340）"
        ),
    ),
    BundledDevice(
        model="SNZB-03PR2",
        name="Motion sensor",
        quirk_module="sonoff_snzb03pr2",
        source_file="SNZB-03PR2.py",
        source_package="SNZB-03PR2_ZHA_Script.zip",
        documentation="docs/devices/snzb-03pr2.md",
        upstream_status=(
            "not covered upstream (open PR #4714) / 上游未覆盖（开放 PR #4714）"
        ),
    ),
    BundledDevice(
        model="SNZB-04PR2",
        name="SenseGuard DW Gen2",
        quirk_module="sonoff_snzb04pr2",
        source_file="SNZB-04PR2_ZHA_Script.py",
        source_package="SenseGuardDWGen2_ZHA_Script.zip",
        documentation="docs/devices/snzb-04pr2.md",
        upstream_status=(
            "not covered upstream (open PRs #5690/#5131) / "
            "上游未覆盖（开放 PR #5690/#5131）"
        ),
    ),
    BundledDevice(
        model="SNZB-06P24",
        name="mmWave presence sensor",
        quirk_module="sonoff_snzb06p24",
        source_file="SNZB-06P24.py",
        source_package="SNZB-06P24_ZHA_Script.zip",
        documentation="docs/devices/snzb-06p24.md",
        upstream_status=(
            "not covered upstream (open PR #4907) / 上游未覆盖（开放 PR #4907）"
        ),
    ),
    BundledDevice(
        model="SNZB-09P",
        name="SenseGuard indoor siren",
        quirk_module="sonoff_snzb09p",
        source_file="SNZB-09P.py",
        source_package="SNZB-09P_ZHA_Script.zip",
        documentation="docs/devices/snzb-09p.md",
        upstream_status=(
            "not covered upstream (open PR #5136) / 上游未覆盖（开放 PR #5136）"
        ),
    ),
    BundledDevice(
        model="MINI-ZB1GSP",
        name="Smart relay (metered)",
        quirk_module="sonoff_mini_zb1",
        source_file="mini-zb1 family (4).py",
        source_package="mini-zb1_family_(4).zip",
        documentation="docs/devices/mini-zb1-family.md",
        upstream_status=(
            "not covered upstream (open PRs #5155/#5186) / "
            "上游未覆盖（开放 PR #5155/#5186）"
        ),
    ),
    BundledDevice(
        model="MINI-ZB1GS",
        name="Smart relay",
        quirk_module="sonoff_mini_zb1",
        source_file="mini-zb1 family (4).py",
        source_package="mini-zb1_family_(4).zip",
        documentation="docs/devices/mini-zb1-family.md",
        upstream_status=(
            "not covered upstream (open PRs #5155/#5186) / "
            "上游未覆盖（开放 PR #5155/#5186）"
        ),
    ),
    BundledDevice(
        model="MINI-ZB1GP",
        name="Smart relay (dry contact)",
        quirk_module="sonoff_mini_zb1",
        source_file="mini-zb1 family (4).py",
        source_package="mini-zb1_family_(4).zip",
        documentation="docs/devices/mini-zb1-family.md",
        upstream_status=(
            "not covered upstream (open PRs #5155/#5186) / "
            "上游未覆盖（开放 PR #5155/#5186）"
        ),
    ),
    BundledDevice(
        model="MINI-ZBDIM",
        name="Dimmer switch",
        quirk_module="sonoff_mini_zbdim",
        source_file="mini-zbdim.py",
        source_package="mini-zbdim.py (direct attachment)",
        documentation="docs/devices/mini-zbdim.md",
        upstream_status=(
            "not covered upstream (open PRs #5759/#4492) / "
            "上游未覆盖（开放 PR #5759/#4492）"
        ),
    ),
    BundledDevice(
        model="BASIC-ZB1GSP",
        name="Smart socket",
        quirk_module="sonoff_basic_zb1gsp",
        source_file="basic-zb1gsp (3).py",
        source_package="basic-zb1gsp_(3).zip",
        documentation="docs/devices/basic-zb1gsp.md",
        upstream_status=(
            "not covered upstream (open PR #5033) / 上游未覆盖（开放 PR #5033）"
        ),
    ),
    BundledDevice(
        model="SWV-ZF2E",
        name="Water valve (dual channel, Hydro DUO)",
        quirk_module="sonoff_hydro_duo",
        source_file="Hydro DUO ZHA script.py",
        source_package="Hydro_DUO_ZHA_Script.zip",
        documentation="docs/devices/hydro-duo.md",
        upstream_status=(
            "not covered upstream (open PRs #5110/#5378) / "
            "上游未覆盖（开放 PR #5110/#5378）"
        ),
    ),
    BundledDevice(
        model="SWV-ZF2U",
        name="Water valve (dual channel, Hydro DUO)",
        quirk_module="sonoff_hydro_duo",
        source_file="Hydro DUO ZHA script.py",
        source_package="Hydro_DUO_ZHA_Script.zip",
        documentation="docs/devices/hydro-duo.md",
        upstream_status=(
            "not covered upstream (open PRs #5110/#5378) / "
            "上游未覆盖（开放 PR #5110/#5378）"
        ),
    ),
    BundledDevice(
        model="SWV-ZF2",
        name="Water valve (dual channel — the Zigbee2MQTT modelID)",
        quirk_module="sonoff_hydro_duo",
        source_file="Hydro DUO ZHA script.py",
        source_package="Hydro_DUO_ZHA_Script.zip",
        documentation="docs/devices/hydro-duo.md",
        upstream_status=(
            "not covered upstream (open PRs #5110/#5378) / "
            "上游未覆盖（开放 PR #5110/#5378）"
        ),
    ),
    BundledDevice(
        model="SWV-ZN2E",
        name="Water valve (dual channel — knowledge-base claim)",
        quirk_module="sonoff_hydro_duo",
        source_file="Hydro DUO ZHA script.py",
        source_package="Hydro_DUO_ZHA_Script.zip",
        documentation="docs/devices/hydro-duo.md",
        upstream_status=(
            "not covered upstream; model unknown to Zigbee2MQTT, claimed by the "
            "knowledge-base script / 上游未覆盖；Z2M 无此型号，知识库脚本声明"
        ),
    ),
    BundledDevice(
        model="SWV-ZN2U",
        name="Water valve (dual channel — knowledge-base claim)",
        quirk_module="sonoff_hydro_duo",
        source_file="Hydro DUO ZHA script.py",
        source_package="Hydro_DUO_ZHA_Script.zip",
        documentation="docs/devices/hydro-duo.md",
        upstream_status=(
            "not covered upstream; model unknown to Zigbee2MQTT, claimed by the "
            "knowledge-base script / 上游未覆盖；Z2M 无此型号，知识库脚本声明"
        ),
    ),
    BundledDevice(
        model="SWV-ZFU",
        name="Water valve (Hydro ONE, flow meter)",
        quirk_module="sonoff_hydro_one",
        source_file="Hydro One ZHA script.py",
        source_package="Hydro_ONE_Lite_ZHA_Script.zip",
        documentation="docs/devices/hydro-one.md",
        upstream_status=(
            "not covered upstream (open PRs #4927/#5114/#5258) / "
            "上游未覆盖（开放 PR #4927/#5114/#5258）"
        ),
    ),
    BundledDevice(
        model="SWV-ZFE",
        name="Water valve (Hydro ONE, flow meter)",
        quirk_module="sonoff_hydro_one",
        source_file="Hydro One ZHA script.py",
        source_package="Hydro_ONE_Lite_ZHA_Script.zip",
        documentation="docs/devices/hydro-one.md",
        upstream_status=(
            "not covered upstream (open PRs #4927/#5114/#5258) / "
            "上游未覆盖（开放 PR #4927/#5114/#5258）"
        ),
    ),
    BundledDevice(
        model="SWV-ZNU",
        name="Water valve (Hydro ONE Lite)",
        quirk_module="sonoff_hydro_one",
        source_file="Hydro One ZHA script.py",
        source_package="Hydro_ONE_Lite_ZHA_Script.zip",
        documentation="docs/devices/hydro-one-lite.md",
        upstream_status=(
            "not covered upstream (open PRs #5114/#5258) / "
            "上游未覆盖（开放 PR #5114/#5258）"
        ),
    ),
    BundledDevice(
        model="SWV-ZNE",
        name="Water valve (Hydro ONE Lite)",
        quirk_module="sonoff_hydro_one",
        source_file="Hydro One ZHA script.py",
        source_package="Hydro_ONE_Lite_ZHA_Script.zip",
        documentation="docs/devices/hydro-one-lite.md",
        upstream_status=(
            "not covered upstream (open PRs #5114/#5258) / "
            "上游未覆盖（开放 PR #5114/#5258）"
        ),
    ),
    BundledDevice(
        model="TP-WGZBA",
        name="Thermostat Core",
        quirk_module="sonoff_tp_wgzba",
        source_file="tp_wgzba.py",
        source_package="TP-WGZBA_ZHA_Script.zip",
        documentation="docs/devices/tp-wgzba.md",
        upstream_status=(
            "not covered upstream (open PR #5201) / 上游未覆盖（开放 PR #5201）"
        ),
    ),
    BundledDevice(
        model="S61SZBTPB",
        name="Smart socket",
        quirk_module="sonoff_s61szbtpb",
        source_file="S61SZBTPB.py",
        source_package="S61SZBTPB_ZHA_Script.zip",
        documentation="docs/devices/s61szbtpb.md",
        upstream_status=(
            "not covered upstream (open PR #5298) / 上游未覆盖（开放 PR #5298）"
        ),
    ),
)


def _model_registered(quirks_package: Any, model: str) -> bool:
    """Return whether the model's bundled quirk is registered and winning.

    ``quirks_package`` is this integration's ``quirks`` package (or any
    object exposing ``BUNDLED_QUIRK_MODULES`` plus the imported module of
    the same name). Multi-model modules expose ``REGISTRY_ENTRIES`` and
    ``quirk_is_effective(model)``; single-model modules expose
    ``MODEL``/``REGISTRY_ENTRY`` and ``quirk_is_effective()``. Anything
    unexpected fails closed to False.
    """
    for module_name in getattr(quirks_package, "BUNDLED_QUIRK_MODULES", ()):
        module = getattr(quirks_package, module_name, None)
        if module is None:
            continue
        if isinstance(getattr(module, "REGISTRY_ENTRIES", None), dict):
            if model not in module.REGISTRY_ENTRIES:
                continue
            try:
                return module.quirk_is_effective(model) is True
            except Exception:  # noqa: BLE001 - a failing check means "no"
                return False
        if getattr(module, "MODEL", None) == model:
            try:
                return module.quirk_is_effective() is True
            except Exception:  # noqa: BLE001 - a failing check means "no"
                return False
    return False


def bundled_devices_response(quirks_package: Any) -> dict[str, Any]:
    """Build the ``list_bundled_devices`` service response.

    The catalog (README order) enriched with each model's live
    quirk-registration state. Pure function: ``quirks_package`` is passed
    in so the whole response is unit-testable without Home Assistant.
    """
    devices: list[dict[str, Any]] = []
    for device in BUNDLED_DEVICES:
        devices.append(
            {
                "model": device.model,
                "manufacturer": MANUFACTURER,
                "name": device.name,
                "quirk_module": device.quirk_module,
                "source_file": device.source_file,
                "source_package": device.source_package,
                "blueprints": list(device.blueprints),
                "upstream_status": device.upstream_status,
                "real_device_verification": device.real_device_verification,
                "documentation": device.documentation,
                "registered": _model_registered(quirks_package, device.model),
            }
        )
    return {
        "count": len(devices),
        "devices": devices,
        "real_device_verification": NOT_VERIFIED,
    }


#: Field order of one device row, for documentation and tests.
DEVICE_FIELDS: tuple[str, ...] = (
    "model",
    "manufacturer",
    "name",
    "quirk_module",
    "source_file",
    "source_package",
    "blueprints",
    "upstream_status",
    "real_device_verification",
    "documentation",
    "registered",
)


def catalog_models() -> tuple[str, ...]:
    """Return the catalog's models, in catalog (README) order."""
    return tuple(device.model for device in BUNDLED_DEVICES)
