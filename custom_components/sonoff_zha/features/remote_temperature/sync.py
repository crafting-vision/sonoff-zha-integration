"""Reading a source, reading a target's limits, and the write decision.

Pure and Home-Assistant-free: everything here works on a state string plus an
attributes mapping, exactly what ``hass.states.get()`` hands back, so the
whole conversion/clamp/precision/skip logic is unit-testable without Home
Assistant and without a Zigbee radio.

The rules, in one place:

- a source must declare ``device_class: temperature``, carry a numeric state
  and a unit this feature converts (°C, °F, K) — anything else is unusable
  and nothing is written;
- a Number target's unit, minimum, maximum and step are read from the entity's
  own state attributes; a bound that is present but unreadable makes the target
  unusable rather than being guessed. An Attribute target's bounds come from
  its profile instead (``attribute_spec``), and its value is an integer the
  profile's scale produced (``scale_value``);
- the reading is converted to the target's unit, clamped into the target's
  range and snapped to the target's step;
- whether the prepared value is written depends on the trigger: a state change
  may skip an unchanged value, a periodic refresh never does.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math
from typing import Any

from .const import (
    SOURCE_DEVICE_CLASS,
    UNIT_CELSIUS,
    UNIT_FAHRENHEIT,
    UNIT_KELVIN,
    UNUSABLE_STATES,
)
from .profiles import AttributeTarget

#: Attribute names a Home Assistant Number Entity exposes its limits under.
ATTR_MIN = "min"
ATTR_MAX = "max"
ATTR_STEP = "step"
ATTR_UNIT = "unit_of_measurement"
ATTR_DEVICE_CLASS = "device_class"


@dataclass(frozen=True)
class SourceReading:
    """A temperature read from a source entity's state."""

    value: float
    unit: str


@dataclass(frozen=True)
class TargetSpec:
    """What a target Number Entity accepts, read from its state attributes."""

    unit: str
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None


@dataclass(frozen=True)
class PreparedValue:
    """The value to write, and how it was derived from the reading.

    ``converted`` is the reading in the target's unit before any clamping or
    snapping, so a log line can show what was dropped and why.
    """

    value: float
    converted: float
    clamped: bool


def coerce_float(value: Any) -> float | None:
    """Return a finite float, or None when the value is not a number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _unit(attributes: Mapping[str, Any]) -> str | None:
    """Return the temperature unit of an entity's attributes, when supported."""
    unit = attributes.get(ATTR_UNIT)
    if not isinstance(unit, str):
        return None
    unit = unit.strip()
    return unit if unit in (UNIT_CELSIUS, UNIT_FAHRENHEIT, UNIT_KELVIN) else None


def _is_unusable_state(state: Any) -> bool:
    """Whether a state string carries no value (``unknown``/``unavailable``)."""
    return isinstance(state, str) and state.strip().lower() in UNUSABLE_STATES


def read_source(state: Any, attributes: Any) -> SourceReading | None:
    """Return the temperature a source state carries, or None when unusable.

    None means "do not write anything this time": the entity is not a
    temperature sensor, is unknown/unavailable, does not hold a number, or
    reports a unit this feature does not convert.
    """
    if not isinstance(attributes, Mapping):
        return None
    device_class = attributes.get(ATTR_DEVICE_CLASS)
    if not isinstance(device_class, str):
        return None
    if device_class.strip().lower() != SOURCE_DEVICE_CLASS:
        return None
    if state is None or _is_unusable_state(state):
        return None
    value = coerce_float(state)
    if value is None:
        return None
    unit = _unit(attributes)
    if unit is None:
        return None
    return SourceReading(value=value, unit=unit)


def read_target(state: Any, attributes: Any) -> TargetSpec | None:
    """Return what a target Number Entity accepts, or None when unusable.

    The unit is required (writing a temperature without knowing the target's
    unit would be a guess); ``min``/``max``/``step`` are optional, but one
    that is present and unreadable fails the whole target — better to skip a
    sync than to write a value the entity may reject or misread.

    Everything is read as the entity exposes it, which is the unit Home
    Assistant shows and the one ``number.set_value`` takes — including when
    Home Assistant converts a temperature entity for display. One caveat
    comes from Home Assistant itself: ``min``/``max`` are converted to that
    unit, ``step`` is reported in the entity's native unit. Snapping is
    therefore exact when no display conversion happens (the usual case) and
    approximate when it does; the service call converts the value back.
    """
    if not isinstance(attributes, Mapping):
        return None
    if _is_unusable_state(state):
        return None
    unit = _unit(attributes)
    if unit is None:
        return None

    bounds: dict[str, float | None] = {}
    for key in (ATTR_MIN, ATTR_MAX):
        raw = attributes.get(key)
        if raw is None:
            bounds[key] = None
            continue
        number = coerce_float(raw)
        if number is None:
            return None
        bounds[key] = number
    minimum, maximum = bounds[ATTR_MIN], bounds[ATTR_MAX]
    if minimum is not None and maximum is not None and minimum > maximum:
        return None

    step: float | None = None
    raw_step = attributes.get(ATTR_STEP)
    if raw_step is not None:
        step = coerce_float(raw_step)
        if step is None:
            return None
        if step <= 0:
            # Not a step at all; the target just has no precision to snap to.
            step = None

    return TargetSpec(unit=unit, min_value=minimum, max_value=maximum, step=step)


def convert_temperature(value: float, from_unit: str, to_unit: str) -> float:
    """Convert a temperature between two supported units.

    Raises ``ValueError`` for a unit this feature does not convert; callers
    only pass units ``read_source``/``read_target`` already accepted.
    """
    if from_unit == to_unit:
        return value
    celsius = value
    if from_unit == UNIT_FAHRENHEIT:
        celsius = (value - 32.0) * 5.0 / 9.0
    elif from_unit == UNIT_KELVIN:
        celsius = value - 273.15
    elif from_unit != UNIT_CELSIUS:
        raise ValueError(f"unsupported source unit: {from_unit!r}")

    if to_unit == UNIT_CELSIUS:
        return celsius
    if to_unit == UNIT_FAHRENHEIT:
        return celsius * 9.0 / 5.0 + 32.0
    if to_unit == UNIT_KELVIN:
        return celsius + 273.15
    raise ValueError(f"unsupported target unit: {to_unit!r}")


def _decimals(step: float) -> int:
    """How many decimals a step keeps (0.5 -> 1, 0.01 -> 2, 1 -> 0)."""
    text = f"{step:.10f}".rstrip("0").rstrip(".")
    if "." not in text:
        return 0
    return len(text.partition(".")[2])


def _snap(value: float, step: float, base: float) -> float:
    """Snap a value onto the target's step grid, counted from ``base``."""
    snapped = base + round((value - base) / step) * step
    # Kill the float dust (0.1 * 3 = 0.30000000000000004) the snapping leaves.
    # A base with more decimals than the step (min 0.05, step 0.1) keeps them.
    return round(snapped, max(_decimals(step), _decimals(base)))


def prepare_value(reading: SourceReading, target: TargetSpec) -> PreparedValue:
    """Convert a reading to what the target accepts.

    The reading is converted to the target's unit, clamped into the target's
    ``min``/``max`` and snapped to its ``step`` (the grid is counted from the
    target's minimum when it has one, the way a Number Entity's slider does).
    A value outside the range is clamped rather than dropped: the service call
    would reject it anyway, and the nearest legal value keeps the device in
    sync. ``clamped`` says that happened, so it can be logged.
    """
    converted = convert_temperature(reading.value, reading.unit, target.unit)
    value = converted
    clamped = False

    if target.min_value is not None and value < target.min_value:
        value = target.min_value
        clamped = True
    if target.max_value is not None and value > target.max_value:
        value = target.max_value
        clamped = True

    if target.step is not None:
        base = target.min_value if target.min_value is not None else 0.0
        value = _snap(value, target.step, base)
        if target.min_value is not None and value < target.min_value:
            value = target.min_value
            clamped = True
        if target.max_value is not None and value > target.max_value:
            value = target.max_value
            clamped = True

    return PreparedValue(value=value, converted=converted, clamped=clamped)


def should_write(value: float, last_written: float | None, *, force: bool) -> bool:
    """Whether a prepared value must be written to the target.

    ``force`` is the periodic refresh (and the first sync after a start or a
    re-enable): those rewrite the same value on purpose, because the device
    may have lost it. A state change skips a value that is already there.
    """
    if force or last_written is None:
        return True
    return not math.isclose(value, last_written, rel_tol=0.0, abs_tol=1e-9)


def attribute_spec(target: AttributeTarget) -> TargetSpec:
    """Return what an Attribute Target accepts, as the sync can use it.

    A Number Entity hands out its own unit and bounds; an attribute has no
    state to read, so the profile's description of it becomes the spec — the
    same convert, clamp and snap applies.
    """
    return TargetSpec(
        unit=target.unit,
        min_value=target.min_value,
        max_value=target.max_value,
        step=target.step,
    )


def scale_value(value: float, scale: float) -> int:
    """Turn a value in the target's unit into the integer an attribute stores.

    ``scale`` is what the device keeps the value multiplied by (100 for a
    centidegree attribute). Halfway values go away from zero, which is what the
    bundled blueprints' ``| round(0) | int`` does — the native feature and a
    blueprint write the same number for the same reading.
    """
    scaled = value * scale
    if scaled >= 0:
        return int(math.floor(scaled + 0.5))
    return -int(math.floor(-scaled + 0.5))
