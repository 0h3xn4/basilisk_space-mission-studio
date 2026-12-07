#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#
"""The execution errors of a spacecraft's burns in a Monte Carlo run (Monte
Carlo plan C1, decision MC-42).

**Why the Mission Sequence draws them.** Basilisk's Monte Carlo
``Controller`` sets a value on the simulation object before the run
starts. A burn is a command of the Mission Sequence
(``engine.mission_engine``), not an attribute of the simulation: the
Controller cannot reach it, and a run can execute a different number of
burns (``if`` and ``while``). So the Controller draws one seed per run and
quantity (``magnitude_seed``, ``direction_seed``; the path
``get_burn_errors_<name>().magnitude_seed``, ``engine.monte_carlo``). The
seed goes to the run's ``run<N>.json`` like every draw, so a batch seed
gives the same seeds again and a case run again draws the same errors.
The Mission Sequence then draws the errors of each burn it executes from
that seed, in the order of execution (:meth:`BurnErrors.apply`).

**The error model.** For each executed ``maneuver`` and
``lambert_transfer`` of the spacecraft, the commanded delta-V (in the
inertial frame, after the frame conversion or the Lambert solution) becomes:

* its magnitude times ``1 + e / 100``, with ``e`` [%] drawn from the
  dispersion (normal: mean and 1-sigma, optional bounds; uniform: bounds).
  A normal draw without bounds is held at -100 % or above: a burn does not
  turn round;
* its direction turned by a small rotation about the two axes across it,
  each angle drawn from a normal distribution with mean 0 and the
  dispersion's 1-sigma [deg]. The angle between the commanded and the
  executed direction is the length of that rotation.

Magnitude and direction come from two independent streams (NumPy's
``default_rng`` of each seed), so a direction error added to a batch does
not change the magnitude errors. Each executed burn is recorded
(:attr:`BurnErrors.applied`): the batch keeps the drawn errors as the run's
drawn values.
"""

from __future__ import annotations

import math

import numpy as np

from ..schema.scenario import MIN_BURN_MAGNITUDE_ERROR_PCT

#: The accessor of a spacecraft's burn errors on the simulation object, before the sanitized name.
ACCESSOR_PREFIX = "get_burn_errors_"
#: The attribute each burn quantity's seed goes to.
SEED_ATTRIBUTES = {"burn_magnitude_error": "magnitude_seed", "burn_direction_error": "direction_seed"}


def magnitude_label(spacecraft: str, burn: int) -> str:
    """The drawn-value label of burn ``burn`` (from 1) of ``spacecraft``: its magnitude error."""
    return f"{spacecraft} burn {burn} magnitude error [%]"


def direction_label(spacecraft: str, burn: int) -> str:
    """The drawn-value label of burn ``burn`` (from 1) of ``spacecraft``: its direction error."""
    return f"{spacecraft} burn {burn} direction error [deg]"


def _across(direction: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two unit vectors across the unit vector ``direction``, at right angles
    to it and to each other: the first is across the inertial axis least in
    line with ``direction``."""
    axis = np.zeros(3)
    axis[int(np.argmin(np.abs(direction)))] = 1.0
    first = np.cross(direction, axis)
    first /= np.linalg.norm(first)
    return first, np.cross(direction, first)


def _rotate(vector: np.ndarray, rotation: np.ndarray) -> np.ndarray:
    """``vector`` turned by the rotation vector ``rotation`` [rad] (Rodrigues' formula)."""
    angle = float(np.linalg.norm(rotation))
    if angle == 0.0:
        return vector.copy()
    axis = rotation / angle
    return (vector * math.cos(angle) + np.cross(axis, vector) * math.sin(angle)
            + axis * float(np.dot(axis, vector)) * (1.0 - math.cos(angle)))


class BurnErrors:
    """The burn execution errors of one spacecraft in one run.

    ``magnitude`` and ``direction`` are the scenario's dispersions
    (``schema.scenario.DispersionConfig``) of ``burn_magnitude_error`` and
    ``burn_direction_error``, or None. The Controller sets
    ``magnitude_seed`` and ``direction_seed`` before the run starts;
    :meth:`apply` draws from them."""

    def __init__(self, spacecraft: str, magnitude=None, direction=None):
        self.spacecraft = spacecraft
        self.magnitude = magnitude
        self.direction = direction
        self.magnitude_seed: int | None = None
        self.direction_seed: int | None = None
        self._magnitude_rng = None
        self._direction_rng = None
        # One entry per executed burn: command path, commanded and executed delta-V [m/s], errors.
        self.applied: list[dict] = []

    def _generator(self, name: str):
        """The stream of ``name`` ("magnitude" or "direction"), started from its seed at the first burn."""
        attribute = f"_{name}_rng"
        if getattr(self, attribute) is None:
            seed = getattr(self, f"{name}_seed")
            if seed is None:
                raise ValueError(f"burn {name} error of {self.spacecraft!r}: no seed was set for the run")
            setattr(self, attribute, np.random.default_rng(int(seed)))
        return getattr(self, attribute)

    def _magnitude_error_pct(self) -> float:
        """[%] the next burn's magnitude error, or 0 without the dispersion."""
        config = self.magnitude
        if config is None:
            return 0.0
        rng = self._generator("magnitude")
        if config.kind == "uniform":
            low, high = config.bounds
            return float(rng.uniform(low, high))
        value = float(rng.normal(config.mean, config.std_deviation))
        low, high = config.bounds if config.bounds is not None else (MIN_BURN_MAGNITUDE_ERROR_PCT, math.inf)
        return min(max(value, low), high)

    def _direction_rotation(self, unit: np.ndarray) -> np.ndarray:
        """[rad] the next burn's rotation vector, across ``unit``; zero without the dispersion."""
        config = self.direction
        if config is None:
            return np.zeros(3)
        first, second = _across(unit)
        angles = self._generator("direction").normal(0.0, math.radians(config.std_deviation), 2)  # [rad]
        return angles[0] * first + angles[1] * second

    def apply(self, delta_v_n, path: str = "") -> np.ndarray:
        """[m/s] the executed delta-V of the commanded ``delta_v_n`` [m/s]
        (inertial frame), with the next errors drawn. A burn of zero
        delta-V stays zero; it still takes its draws, so the burns after it
        keep theirs."""
        commanded = np.asarray(delta_v_n, dtype=float)
        error_pct = self._magnitude_error_pct()
        size = float(np.linalg.norm(commanded))
        unit = commanded / size if size > 0.0 else np.array([1.0, 0.0, 0.0])
        rotation = self._direction_rotation(unit)
        executed = _rotate(commanded, rotation) * (1.0 + error_pct / 100.0)
        self.applied.append({"command": path, "commanded_m_s": commanded.tolist(), "executed_m_s": executed.tolist(),
                             "magnitude_error_pct": error_pct,
                             "direction_error_deg": math.degrees(float(np.linalg.norm(rotation)))})
        return executed

    def drawn(self) -> dict[str, float]:
        """The drawn errors of each executed burn, by label (:func:`magnitude_label`,
        :func:`direction_label`): only the quantities the batch disperses."""
        values: dict[str, float] = {}
        for burn, entry in enumerate(self.applied, start=1):
            if self.magnitude is not None:
                values[magnitude_label(self.spacecraft, burn)] = float(entry["magnitude_error_pct"])
            if self.direction is not None:
                values[direction_label(self.spacecraft, burn)] = float(entry["direction_error_deg"])
        return values


def from_scenario(scenario) -> dict[str, BurnErrors]:
    """The :class:`BurnErrors` of each spacecraft that the scenario's batch
    disperses the burns of, by name; empty when it disperses none."""
    errors: dict[str, BurnErrors] = {}
    for dispersion in scenario.monte_carlo.dispersions:
        if dispersion.quantity not in SEED_ATTRIBUTES:
            continue
        entry = errors.setdefault(dispersion.spacecraft, BurnErrors(dispersion.spacecraft))
        if dispersion.quantity == "burn_magnitude_error":
            entry.magnitude = dispersion
        else:
            entry.direction = dispersion
    return errors
