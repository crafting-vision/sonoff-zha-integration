"""The feature lifecycle: start and stop.

``FeatureManager`` is what the integration's config entry owns; it must start
the features on setup and give everything back on unload — and one broken
feature must never take the integration down with it.
"""

from __future__ import annotations

import importlib

from features_support import (
    FakeHass,
    FeatureSeams,
    fake_entry,
    load_features,
    module,
)
import pytest

const = module("const")
remote_manager_module = module("manager")
features = load_features()
feature_manager_module = importlib.import_module(f"{features.__name__}.manager")

FeatureManager = feature_manager_module.FeatureManager

#: The suite runs pytest-asyncio in strict mode (see pyproject.toml), so the
#: module's coroutine tests carry the marker themselves.
pytestmark = pytest.mark.asyncio


@pytest.fixture
def seams(monkeypatch):
    """Point the Remote Temperature manager's seams at empty doubles."""
    seams = FeatureSeams()
    seams.install(monkeypatch, remote_manager_module)
    return seams


async def test_starting_starts_remote_temperature(seams):
    hass = FakeHass()
    manager = FeatureManager(hass, fake_entry())

    await manager.async_start()
    await hass.drain()

    assert manager.remote_temperature is not None
    assert manager.remote_temperature.running is True


async def test_stopping_releases_the_features(seams):
    hass = FakeHass()
    manager = FeatureManager(hass, fake_entry())
    await manager.async_start()
    await hass.drain()

    await manager.async_stop()

    assert manager.remote_temperature is None
    assert hass.bus.active == []


async def test_stopping_without_a_started_feature_is_harmless():
    manager = FeatureManager(FakeHass(), fake_entry())

    await manager.async_stop()

    assert manager.remote_temperature is None


async def test_a_feature_that_fails_to_start_does_not_break_setup(monkeypatch):
    class BrokenFeature:
        """A feature whose start blows up."""

        def __init__(self, hass, entry) -> None:
            self.stopped = False

        async def async_start(self) -> None:
            raise RuntimeError("boom")

        async def async_stop(self) -> None:
            self.stopped = True

    monkeypatch.setattr(
        feature_manager_module, "RemoteTemperatureManager", BrokenFeature
    )
    manager = FeatureManager(FakeHass(), fake_entry())

    await manager.async_start()

    assert manager.remote_temperature is None
    await manager.async_stop()


async def test_a_feature_that_fails_to_stop_does_not_break_unload(monkeypatch):
    class StubbornFeature:
        """A feature that refuses to stop."""

        def __init__(self, hass, entry) -> None:
            self.started = False

        async def async_start(self) -> None:
            self.started = True

        async def async_stop(self) -> None:
            raise RuntimeError("boom")

    monkeypatch.setattr(
        feature_manager_module, "RemoteTemperatureManager", StubbornFeature
    )
    manager = FeatureManager(FakeHass(), fake_entry())
    await manager.async_start()

    await manager.async_stop()

    assert manager.remote_temperature is None
