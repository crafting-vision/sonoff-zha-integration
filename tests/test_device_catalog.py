"""The bundled-device catalog behind the list_bundled_devices action.

The catalog (``device_catalog.py``) is the data source of the
``sonoff_zha.list_bundled_devices`` service. Both modules are loaded
standalone (the service registration itself needs Home Assistant; the
data and the response builder deliberately do not). The assertions lock:

- the catalog's shape: 24 models, unique, in the README's device-table
  order, every row carrying the full field set with the uniform
  "未验证 / not verified" verification label;
- the blueprint rows: exactly the three bundled blueprint files on the
  two models that ship them, none on the others;
- catalog <-> registry consistency: the catalog's models are exactly the
  models the quirk package registers (both directions — nothing in the
  catalog is stale, nothing registered is missing), and in the response
  every model reports ``registered`` live-true;
- the response envelope: count matches, field order, manufacturer;
- the usage-guide paths: every row's ``documentation`` points at an
  existing file under ``docs/devices/``, one guide per device page;
- fail-closed: a quirk module whose effectiveness check raises reports
  ``registered`` false without breaking the response.
"""

from __future__ import annotations

import importlib.util
import pathlib
import re
import sys
import types

import pytest

_PACKAGE_DIR = pathlib.Path(__file__).parents[1] / "custom_components/sonoff_zha"


def _load_standalone(name: str, path: pathlib.Path):
    """Load a module from a file without importing its HA-facing package."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _catalog():
    return _load_standalone(
        "_sonoff_zha_device_catalog", _PACKAGE_DIR / "device_catalog.py"
    )


_QUIRKS_PKG_NAME = "_sonoff_zha_quirks_pkg"
_QUIRKS_PKG = None


def _quirks_package():
    """Load quirks/__init__.py standalone WITHOUT re-registering anything.

    Loading it naively would re-import every quirk module as
    ``_sonoff_zha_quirks_pkg.sonoff_*`` and RE-REGISTER it into the global
    quirk registry (a later registration wins resolution, breaking every
    other test). So the submodule names the package's relative imports
    resolve to are pre-seeded in ``sys.modules`` with the module objects
    conftest already imported — the imports inside ``__init__.py`` then
    hit the cache and no quirk module is executed a second time.
    """
    global _QUIRKS_PKG
    if _QUIRKS_PKG is not None:
        return _QUIRKS_PKG

    # Pre-seed the submodules: conftest imported them as top-level names.
    init_source = (_PACKAGE_DIR / "quirks" / "__init__.py").read_text()
    module_names = sorted(
        set(
            name
            for line in init_source.splitlines()
            for name in re.findall(r'"(sonoff_[a-z0-9_]+)"', line)
        )
    )
    assert len(module_names) == 15, module_names
    for name in module_names:
        submodule_name = f"{_QUIRKS_PKG_NAME}.{name}"
        assert name in sys.modules, name  # conftest imported it
        sys.modules[submodule_name] = sys.modules[name]

    spec = importlib.util.spec_from_file_location(
        _QUIRKS_PKG_NAME, _PACKAGE_DIR / "quirks" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.__path__ = [str(_PACKAGE_DIR / "quirks")]
    sys.modules[_QUIRKS_PKG_NAME] = module
    spec.loader.exec_module(module)
    _QUIRKS_PKG = module
    return module


# --------------------------------------------------------------------------- #
# Catalog shape
# --------------------------------------------------------------------------- #


def test_catalog_covers_24_unique_models_in_readme_order():
    catalog = _catalog()

    models = catalog.catalog_models()

    assert len(models) == 24
    assert len(set(models)) == 24
    assert models[0] == "SNZB-02DR2"
    assert models[1] == "SNZB-02B"
    assert "TP-WGZBA" in models and "S61SZBTPB" in models
    # README order ends with the batch-3 models.
    assert models[-2:] == ("TP-WGZBA", "S61SZBTPB")


def test_every_row_carries_the_full_field_set():
    catalog = _catalog()

    for device in catalog.BUNDLED_DEVICES:
        assert device.model
        assert device.name
        assert device.quirk_module
        assert device.source_file
        assert device.source_package
        assert device.upstream_status
        assert device.real_device_verification == "未验证 / not verified"
        # The upstream note is bilingual and mentions an upstream PR
        # where actionable.
        assert "/" in device.upstream_status


def test_blueprint_rows_match_the_bundled_blueprint_files():
    catalog = _catalog()

    with_blueprints = {
        d.model: d.blueprints for d in catalog.BUNDLED_DEVICES if d.blueprints
    }

    assert with_blueprints == {
        "SNZB-02DR2": ("Remote-SNZB-02DR2.yaml",),
        "SNZB-02UL": (
            "remote_sources_snzb02ul.yaml",
            "weather_response_snzb02ul.yaml",
        ),
    }


def test_quirk_module_names_point_at_real_files():
    for device in _catalog().BUNDLED_DEVICES:
        assert (_PACKAGE_DIR / "quirks" / f"{device.quirk_module}.py").is_file(), (
            device.quirk_module
        )


# --------------------------------------------------------------------------- #
# Catalog <-> registry consistency
# --------------------------------------------------------------------------- #


def _registered_models(quirks):
    models = set()
    for module_name in quirks.BUNDLED_QUIRK_MODULES:
        module = getattr(quirks, module_name)
        assert module is not None, module_name
        if hasattr(module, "REGISTRY_ENTRIES"):
            models.update(module.REGISTRY_ENTRIES)
        else:
            models.add(module.MODEL)
    return models


def test_catalog_models_are_exactly_the_registered_models():
    catalog = _catalog()
    quirks = _quirks_package()

    assert set(catalog.catalog_models()) == _registered_models(quirks)


@pytest.mark.parametrize("index", range(24))
def test_response_reports_every_model_registered_true(index):
    catalog = _catalog()
    quirks = _quirks_package()

    response = catalog.bundled_devices_response(quirks)

    row = response["devices"][index]
    assert row["registered"] is True, row["model"]


# --------------------------------------------------------------------------- #
# The response envelope
# --------------------------------------------------------------------------- #


def test_response_envelope_shape():
    catalog = _catalog()
    quirks = _quirks_package()

    response = catalog.bundled_devices_response(quirks)

    assert response["count"] == 24
    assert response["real_device_verification"] == "未验证 / not verified"
    assert len(response["devices"]) == 24
    assert [d["model"] for d in response["devices"]] == list(
        catalog.catalog_models()
    )
    for row in response["devices"]:
        assert tuple(row) == catalog.DEVICE_FIELDS
        assert row["manufacturer"] == "SONOFF"
        assert isinstance(row["blueprints"], list)
        assert row["upstream_status"]
        assert row["real_device_verification"] == "未验证 / not verified"


def test_response_sources_are_the_knowledge_base_files():
    catalog = _catalog()
    quirks = _quirks_package()

    response = catalog.bundled_devices_response(quirks)
    by_model = {d["model"]: d for d in response["devices"]}

    assert by_model["SNZB-02DR2"]["source_file"] == "snzb02dr2.py"
    assert by_model["SNZB-02DR2"]["source_package"] == "SNZB-02DR2_HA_ConfigFiles.zip"
    assert by_model["MINI-ZB1GS"]["source_file"] == "mini-zb1 family (4).py"
    assert by_model["SWV-ZF2U"]["source_file"] == "Hydro DUO ZHA script.py"
    assert by_model["SWV-ZNU"]["source_file"] == "Hydro One ZHA script.py"
    assert by_model["TP-WGZBA"]["source_file"] == "tp_wgzba.py"
    assert by_model["S61SZBTPB"]["source_file"] == "S61SZBTPB.py"


# --------------------------------------------------------------------------- #
# Usage-guide paths (docs/devices/)
# --------------------------------------------------------------------------- #


def test_every_row_points_at_a_real_usage_guide():
    catalog = _catalog()

    for device in catalog.BUNDLED_DEVICES:
        assert device.documentation.startswith("docs/devices/"), device.model
        assert (_PACKAGE_DIR / device.documentation).is_file(), device.documentation


def test_usage_guide_paths_follow_the_device_pages():
    catalog = _catalog()
    by_model = {d.model: d for d in catalog.BUNDLED_DEVICES}

    # one guide per knowledge-base device page, shared by its models
    assert by_model["SNZB-02DR2"].documentation == "docs/devices/snzb-02dr2.md"
    assert by_model["SNZB-02UL"].documentation == "docs/devices/snzb-02ul.md"
    for model in ("MINI-ZB1GSP", "MINI-ZB1GS", "MINI-ZB1GP"):
        assert by_model[model].documentation == "docs/devices/mini-zb1-family.md"
    for model in ("SWV-ZF2E", "SWV-ZF2U", "SWV-ZF2", "SWV-ZN2E", "SWV-ZN2U"):
        assert by_model[model].documentation == "docs/devices/hydro-duo.md"
    for model in ("SWV-ZFU", "SWV-ZFE"):
        assert by_model[model].documentation == "docs/devices/hydro-one.md"
    for model in ("SWV-ZNU", "SWV-ZNE"):
        assert by_model[model].documentation == "docs/devices/hydro-one-lite.md"
    assert by_model["TP-WGZBA"].documentation == "docs/devices/tp-wgzba.md"
    assert by_model["S61SZBTPB"].documentation == "docs/devices/s61szbtpb.md"


def test_response_carries_the_usage_guide_path():
    catalog = _catalog()
    quirks = _quirks_package()

    response = catalog.bundled_devices_response(quirks)

    by_model = {d["model"]: d for d in response["devices"]}
    assert by_model["SNZB-02B"]["documentation"] == "docs/devices/snzb-02b.md"
    for row in response["devices"]:
        assert row["documentation"].startswith("docs/devices/")


# --------------------------------------------------------------------------- #
# Fail-closed live state
# --------------------------------------------------------------------------- #


def test_ineffective_module_reports_registered_false():
    catalog = _catalog()
    quirks = _quirks_package()

    response = catalog.bundled_devices_response(quirks)
    row = response["devices"][0]
    model = row["model"]

    # A poisoned package whose effectiveness check raises: the response
    # degrades to registered=False instead of failing.
    poisoned = _package_with_raising_check(model)

    degraded = catalog.bundled_devices_response(poisoned)
    assert degraded["devices"][0]["registered"] is False


def _package_with_raising_check(model):
    """Build a stand-in package whose effectiveness check raises."""

    def boom(_model=None):
        raise RuntimeError("poisoned")

    module = types.SimpleNamespace(
        REGISTRY_ENTRIES={model: object()},
        quirk_is_effective=boom,
    )
    return types.SimpleNamespace(
        BUNDLED_QUIRK_MODULES=("stub",),
        stub=module,
    )
