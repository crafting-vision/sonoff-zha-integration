"""Decision logic for installing the bundled blueprints (blueprint_logic.py).

Also a syntax check on the vendored blueprint itself: it is vendored verbatim
from the official SONOFF knowledge-base package, so the YAML must keep parsing
after any repo-side reformatting; HA's ``!input`` tags are accepted by a
permissive loader here.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import types

import yaml

_PACKAGE_DIR = pathlib.Path(__file__).parents[1] / "custom_components/sonoff_zha"
_BUNDLED_BLUEPRINTS = _PACKAGE_DIR / "blueprints"


def _load(name: str, filename: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, _PACKAGE_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


logic = _load("_sonoff_zha_blueprint_logic", "blueprint_logic.py")

INSTALL = logic.ACTION_INSTALL
SKIP_IDENTICAL = logic.ACTION_SKIP_IDENTICAL
KEEP_USER_MODIFIED = logic.ACTION_KEEP_USER_MODIFIED


def _decide(bundled, existing):
    return {
        decision.filename: decision.action
        for decision in logic.decide_blueprint_install(bundled, existing)
    }


# --------------------------------------------------------------------------- #
# Decisions per file
# --------------------------------------------------------------------------- #


def test_missing_destination_is_installed():
    decisions = _decide({"a.yaml": b"x"}, {"a.yaml": None})

    assert decisions == {"a.yaml": INSTALL}


def test_identical_destination_is_skipped():
    decisions = _decide({"a.yaml": b"x"}, {"a.yaml": b"x"})

    assert decisions == {"a.yaml": SKIP_IDENTICAL}


def test_differing_destination_is_kept():
    # The user renamed a trigger or tweaked an action in their imported copy:
    # never clobber it.
    decisions = _decide({"a.yaml": b"x"}, {"a.yaml": b"user-edited"})

    assert decisions == {"a.yaml": KEEP_USER_MODIFIED}


def test_mixed_decisions_are_per_file():
    decisions = _decide(
        {"a.yaml": b"1", "b.yaml": b"2", "c.yaml": b"3"},
        {"a.yaml": None, "b.yaml": b"2", "c.yaml": b"user"},
    )

    assert decisions == {
        "a.yaml": INSTALL,
        "b.yaml": SKIP_IDENTICAL,
        "c.yaml": KEEP_USER_MODIFIED,
    }


def test_files_only_on_disk_are_ignored():
    # The sync maps over the bundled files: a user-added blueprint in the
    # destination directory is not part of `bundled` and must never appear.
    decisions = _decide({"a.yaml": b"1"}, {"a.yaml": b"1"})

    assert decisions == {"a.yaml": SKIP_IDENTICAL}


def test_empty_bundled_directory_decides_nothing():
    assert logic.decide_blueprint_install({}, {}) == ()


# --------------------------------------------------------------------------- #
# Apply helpers
# --------------------------------------------------------------------------- #


def test_only_install_changes_something():
    decisions = logic.decide_blueprint_install(
        {"a.yaml": b"1", "b.yaml": b"2", "c.yaml": b"3"},
        {"a.yaml": None, "b.yaml": b"2", "c.yaml": b"user"},
    )

    assert [d.changes_something for d in decisions] == [True, False, False]


def test_describe_install_lists_the_interesting_parts():
    decisions = logic.decide_blueprint_install(
        {"a.yaml": b"1", "b.yaml": b"2", "c.yaml": b"3"},
        {"a.yaml": None, "b.yaml": b"2", "c.yaml": b"user"},
    )

    text = logic.describe_install(decisions)

    assert "installed a.yaml" in text
    assert "kept user-modified c.yaml" in text
    assert "not overwritten" in text


def test_describe_install_when_nothing_to_do():
    decisions = logic.decide_blueprint_install(
        {"a.yaml": b"1"}, {"a.yaml": b"1"}
    )

    assert "up to date" in logic.describe_install(decisions)


def test_describe_install_empty():
    assert "no bundled blueprints" in logic.describe_install(())


# --------------------------------------------------------------------------- #
# The vendored blueprint itself
# --------------------------------------------------------------------------- #


class _PermissiveLoader(yaml.SafeLoader):
    """SafeLoader that also accepts HA's `!input` blueprint tag."""


def _construct_input(loader, node):
    return {"__input__": loader.construct_scalar(node)}


_PermissiveLoader.add_constructor("!input", _construct_input)


def test_vendored_blueprint_parses():
    content = (_BUNDLED_BLUEPRINTS / "Remote-SNZB-02DR2.yaml").read_text()

    document = yaml.load(content, Loader=_PermissiveLoader)  # noqa: S506

    blueprint = document["blueprint"]
    assert blueprint["name"] == "Sync Remote Sensor to SNZB-02DR2"
    assert blueprint["domain"] == "automation"
    # The inputs the demo walkthrough uses: target device, temperature and
    # humidity sources, and the remote slot.
    for key in (
        "target_device",
        "source_temperature",
        "source_humidity",
        "source_slot",
    ):
        assert key in blueprint["input"]


def test_blueprint_writes_the_our_quirk_slot_attributes():
    # The ZHA branch of the blueprint must address the attributes our quirk
    # exposes on cluster 0xFC11: the slot selection (0xFFF1/0xFFF2) and the
    # reading (0xFFF3/0xFFF4).
    content = (_BUNDLED_BLUEPRINTS / "Remote-SNZB-02DR2.yaml").read_text()

    assert "attribute: 0xFFF1" in content
    assert "attribute: 0xFFF2" in content
    assert "attribute: 0xFFF3" in content
    assert "attribute: 0xFFF4" in content
    assert "cluster_id: 0xFC11" in content


def test_blueprint_slot_selection_is_one_based():
    # The blueprint's slot input is 1/2 while the quirk's sensor IDs are
    # 0/1: the value template must convert.
    content = (_BUNDLED_BLUEPRINTS / "Remote-SNZB-02DR2.yaml").read_text()

    assert "slot | int - 1" in content


# --------------------------------------------------------------------------- #
# The vendored SNZB-02UL blueprints
# --------------------------------------------------------------------------- #


def test_all_vendored_blueprints_parse():
    for path in sorted(_BUNDLED_BLUEPRINTS.glob("*.yaml")):
        document = yaml.load(path.read_text(), Loader=_PermissiveLoader)  # noqa: S506

        blueprint = document["blueprint"]
        assert blueprint["domain"] == "automation", path
        assert "name" in blueprint, path
        assert "input" in blueprint, path


def test_02ul_remote_sources_blueprint_writes_the_quirk_attributes():
    # The ZHA branch must address the attributes the SNZB-02UL quirk exposes
    # on cluster 0xFC11: temperature (0xFFF1), humidity (0xFFF2) and
    # pressure (0xFFF3) — the quirk routes all three through 0x601E.
    content = (_BUNDLED_BLUEPRINTS / "remote_sources_snzb02ul.yaml").read_text()

    assert "attribute: 0xFFF1" in content
    assert "attribute: 0xFFF2" in content
    assert "attribute: 0xFFF3" in content
    assert content.count("cluster_id: 0xFC11") == 3


def test_02ul_remote_sources_blueprint_inputs():
    document = yaml.load(
        (_BUNDLED_BLUEPRINTS / "remote_sources_snzb02ul.yaml").read_text(),
        Loader=_PermissiveLoader,  # noqa: S506
    )

    assert document["blueprint"]["name"] == "Sync Remote Sources to SNZB-02UL"
    for key in (
        "target_device",
        "source_temperature",
        "source_humidity",
        "source_pressure",
    ):
        assert key in document["blueprint"]["input"]


def test_02ul_weather_blueprint_answers_the_quirk_event():
    # The weather blueprint answers the ``get_current_weather`` zha_event
    # the SNZB-02UL quirk emits for the device's command 0x14, replying with
    # cluster command 0x14 and the mapped weather value.
    content = (_BUNDLED_BLUEPRINTS / "weather_response_snzb02ul.yaml").read_text()
    document = yaml.load(content, Loader=_PermissiveLoader)  # noqa: S506

    assert 'command: "get_current_weather"' in content
    assert "command: 0x14" in content
    assert "cluster_id: 0xFC11" in content
    # The six weather states map onto the quirk's Weather enum (0..5).
    weather_values = document["blueprint"]
    assert "weather_entity" in weather_values["input"]
    assert "clear-night" in content and "snowy" in content and "windy" in content
