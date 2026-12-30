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
"""What the 3D View's card of values takes from a scenario and its run,
besides the positions and attitudes that the view has (decision VAL-10).

:func:`hints` is what the scenario says about a spacecraft: whom it flies
with, what its attitude is held to, and whether burns change its orbit. The
C++ view (``cpp/view3d/craft_values.cpp``) works out the numbers of each
frame with it, also while a run goes on.

:func:`rows` is what only the results have: the pointing error, the battery,
the stored data and more, each sampled once at the scene's frames when the
scene is built. Every number is a recorded series of the run, in a unit to
read; nothing is estimated. A row appears when the run recorded its series,
so a new scenario of the user has it too.

The **rank** of a row says how soon the closed card shows it: the view shows
the six lowest ranks of all rows and keeps the rest for the open sections.
Basilisk-free.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from ..schema.attitude_names import PLAN_ATTITUDE_MODES
from . import target_pointing
from .attitude import mrp_to_dcm_one
from .pointing_budget import ERROR_SERIES
from .run_summary import DELTA_V_CONTROLLERS, PROPELLANT_SUFFIXES

_NEVER_CLOSED = None  # the rank of a row that only the open section has
_RPM = 60.0 / (2.0 * np.pi)  # [rpm/(rad/s)]
#: What each pointing mode holds the attitude to: the aim that the C++ view knows, and how the card names it.
_AIMS = {"hillPoint": ("orbit", "orbit frame"), "velocityPoint": ("velocity", "velocity frame"),
         "inertial3D": ("inertial", "inertial attitude"), "sunSafePoint": ("sun", "Sun pointing"),
         "momentumBias": ("", "orbit frame")}
#: The aims of target pointing, whose error the run records (engine.target_pointing); "target": a body that the
#: C++ view has no exact place of, so its error shows once the run has finished.
_TARGET_AIMS = ("centre", "station", "target")


@dataclass(frozen=True)
class Row:
    """A row of the card: ``values`` at the scene's frames, or, with
    ``words``, the place in ``words`` of each frame's text."""

    section: str  # "orbit", "attitude" or "systems"
    name: str
    unit: str
    values: np.ndarray  # (n,)
    decimals: int = 0  # of the open section
    brief: int = 0  # decimals of the closed card
    rank: float | None = _NEVER_CLOSED
    words: list[str] = field(default_factory=list)

    def numbers(self, window: slice = slice(None)) -> list:
        """The values of the frames in ``window`` for JSON: None where there is no number."""
        return [round(value, self.decimals + 2) if np.isfinite(value) else None for value in self.values[window].tolist()]

    def after(self, before: Row | None) -> Row:
        """This row with the values of ``before``, the same one of the frames up to here, in front."""
        return self if before is None else replace(self, values=np.concatenate([before.values, self.values]))

    def payload(self) -> dict:
        """The row as the C++ view reads it (``mission_data.cpp``)."""
        return {"section": self.section, "name": self.name, "unit": self.unit, "v": self.numbers(),
                "digits": self.decimals, "brief": self.brief, "rank": -1.0 if self.rank is None else self.rank,
                "words": self.words}


def _partner(scenario, sc) -> str:
    """The spacecraft that ``sc`` flies with: the chief of its formation, the
    other one of its docking, or the other end of its link; "" for none."""
    for formation in (sc.phasing_keeping, sc.roe_formation):
        if formation is not None:
            return formation.chief_spacecraft
    for docking in scenario.dockings:
        if sc.name in (docking.spacecraft_1, docking.spacecraft_2):
            return docking.spacecraft_2 if sc.name == docking.spacecraft_1 else docking.spacecraft_1
    for other in scenario.spacecraft:  # a chief has its first follower
        if any(f is not None and f.chief_spacecraft == sc.name for f in (other.phasing_keeping, other.roe_formation)):
            return other.name
    flying = {other.name for other in scenario.spacecraft}
    for link in scenario.links:
        if sc.name in (link.transmitter, link.receiver):
            far = link.receiver if sc.name == link.transmitter else link.transmitter
            if far in flying:
                return far
    return ""


def _one_mode(scenario, sc, result) -> bool:
    """Whether ``fsw_mode`` alone says what the attitude is held to, all
    through the run: not when a plan, comms pointing or further modes of the
    flight software can change it. A run that goes on (no ``result``) does
    not say whether it flies the plan."""
    if result is None:
        planned = scenario.operations is not None and any(
            planning.spacecraft == sc.name for planning in scenario.operations.spacecraft)
    else:
        planned = f"{sc.name}.plan.mode" in result.series
    changes = sc.flight_software is not None and bool(sc.flight_software.modes)
    return bool(sc.fsw_mode) and not (planned or changes or sc.comms_pointing or sc.attitude_timeline)


def _aim(scenario, sc) -> tuple[str, str]:
    """What ``fsw_mode`` holds the attitude to, for the C++ view and in words."""
    if sc.fsw_mode != target_pointing.MODE:
        return _AIMS.get(sc.fsw_mode, ("", ""))
    body = sc.fsw_params.get("target_body")
    if not body:
        return "station", sc.fsw_params.get("target_ground_station", "")
    return "centre" if body == scenario.gravity.central_body else "target", body.capitalize()


def hints(scenario, sc, result=None) -> dict:
    """What the scenario says about ``sc``: see the module's docstring."""
    params = sc.fsw_params or {}
    aim, aim_name = _aim(scenario, sc) if _one_mode(scenario, sc, result) else ("", "")
    axis = params.get("pHat_B" if aim in _TARGET_AIMS else "sHatBdyCmd", (0.0, 0.0, 1.0))
    along_orbit = sc.fsw_mode in ("hillPoint", "velocityPoint", "momentumBias") or (
        not sc.fsw_mode and sc.enable_gravity_gradient)
    burns = sc.constant_thrust is not None or _has_burn(scenario.mission_sequence, sc.name)
    return {"partner": _partner(scenario, sc), "aim": aim, "aim_name": aim_name,
            "axis": list(axis), "asked": mrp_to_dcm_one(params.get("sigma_R0N", (0.0,) * 3)).tolist(),
            "along_orbit": along_orbit, "controlled": bool(sc.fsw_mode), "burns": burns,
            "more_later": has_more_later(sc), "needs_sun": sc.power is not None or sc.fsw_mode == "sunSafePoint"}


def _has_burn(commands, name: str) -> bool:
    """Whether the mission sequence has an enabled burn of the spacecraft ``name``."""
    return any(command.enabled and ((command.kind in ("maneuver", "lambert_transfer")
                                     and command.params.get("spacecraft") == name) or _has_burn(command.children, name))
               for command in commands)


def _angles_to(vectors: np.ndarray, axis) -> np.ndarray:
    """[deg] between each of ``vectors`` (n, 3) and ``axis``."""
    axis = np.asarray(axis, dtype=float)
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(vectors, axis), axis=1), vectors @ axis))


class _Reader:
    """The recorded series of one spacecraft at the scene's frames."""

    def __init__(self, result, name: str, times_s: np.ndarray):
        self._series, self._name, self._times_s = result.series, name, times_s

    def _found(self, leaf: str):
        series = self._series.get(f"{self._name}.{leaf}")
        return series if series is not None and len(series.time_s) else None

    def between(self, leaf: str, column: int = 0) -> np.ndarray | None:
        """A smooth quantity, linearly between its samples; None without the series."""
        series = self._found(leaf)
        if series is None:
            return None
        return np.interp(self._times_s, series.time_s, np.asarray(series.data, dtype=float)[:, column])

    def before(self, leaf: str) -> np.ndarray | None:
        """A quantity that jumps: its last sample at or before each frame."""
        series = self._found(leaf)
        if series is None:
            return None
        index = np.searchsorted(series.time_s, self._times_s, side="right") - 1
        return np.asarray(series.data, dtype=float)[np.maximum(index, 0), 0]

    def vectors(self, leaf: str) -> np.ndarray | None:
        """The three first columns (n, 3), linearly between samples."""
        columns = [found for found in (self.between(leaf, column) for column in range(3)) if found is not None]
        return np.column_stack(columns) if columns else None

    def impulses(self) -> np.ndarray | None:
        """[m/s] the size of all impulsive burns up to each frame."""
        series = self._found("impulsive_burn.delta_v_N")
        if series is None:
            return None
        sums = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.asarray(series.data, dtype=float)[:, :3], axis=1))])
        return sums[np.searchsorted(series.time_s, self._times_s, side="right")]

    def total(self, leaves) -> np.ndarray | None:
        """The sum of the series of ``leaves`` that the run has; None without any."""
        parts = [part for part in (self.before(leaf) for leaf in leaves) if part is not None]
        return np.sum(parts, axis=0) if parts else None


def _attitude_rows(read: _Reader, sc, aim: str) -> list[Row]:
    """The pointing error where the run recorded one, or its Sun heading gives it, and the detumble."""
    rows = []
    active = read.before("detumble.active")
    if active is not None:
        rows.append(Row("attitude", "Detumble", "", active, rank=1.8, words=["ended", "active"]))
    recorded = (*ERROR_SERIES, "attitude_timeline.primary_error_deg", "spin.axis_error",
                *([target_pointing.LEAF] if aim in _TARGET_AIMS else []))
    error = next((found for found in map(read.between, recorded) if found is not None), None)
    if error is None and aim == "sun":
        heading = read.vectors("sun_heading_body")  # the true one
        if heading is not None:
            error = _angles_to(heading, (sc.fsw_params or {}).get("sHatBdyCmd", (0.0, 0.0, 1.0)))
    if error is not None:
        rows.append(Row("attitude", "Pointing error", "deg", np.abs(error), 4, 3, 2.0))
    for name, leaf, rank in (("Pitch error", "momentum_bias.pitch_error", 2.0),
                             ("Roll and yaw error", "momentum_bias.roll_yaw_error", 2.1)):
        values = read.between(leaf)
        if values is not None:
            rows.append(Row("attitude", name, "deg", values, 4, 2, rank))
    return rows


def _mode_row(read: _Reader, sc) -> list[Row]:
    """What the flight software does now, in a word."""
    changes = sc.flight_software.modes if sc.flight_software is not None else []
    for leaf, words in (("plan.mode", list(PLAN_ATTITUDE_MODES)), ("comms_pointing.active_mode", ["sun", "station"]),
                        ("pointing_modes.mode", ["nominal", *(mode.name for mode in changes)]),
                        ("attitude_timeline.entry", ["before the first", *(e.name for e in sc.attitude_timeline)])):
        mode = read.before(leaf)
        if mode is not None:
            return [Row("systems", "Attitude mode", "", mode, rank=2.5, words=words)]
    return []


def _navigation_rows(read: _Reader) -> list[Row]:
    """The position error of a camera navigation, and what the attitude is known to."""
    rows = []
    for leaf in ("optical_navigation.position_error", "landmark_navigation.position_error"):
        error_m = read.between(leaf, 3)  # its fourth column is the length
        if error_m is not None:
            far = float(np.nanmedian(error_m)) >= 1000.0  # [m]
            rows.append(Row("systems", "Navigation error", "km" if far else "m", error_m / (1000.0 if far else 1.0),
                            3, 1, 1.5))
    knowledge = read.between("navigation_error.attitude")
    if knowledge is not None:
        rows.append(Row("systems", "Attitude knowledge error", "deg", knowledge, 4, 3, 11.0))
    return rows


def _supplies(sc, charge_wh, stored_bit, delta_v_m_s, propellant_kg) -> list[Row]:
    """The rows of what the spacecraft lives from: each (n,), None for one that it does not have."""
    rows = []
    if charge_wh is not None and sc.power is not None and sc.power.battery_capacity_wh > 0.0:
        rows += [Row("systems", "Battery", "%", 100.0 * charge_wh / sc.power.battery_capacity_wh, 2, 0, 5.0),
                 Row("systems", "Battery energy", "W h", charge_wh, 2)]
    if stored_bit is not None:
        rows.append(Row("systems", "Stored data", "Gbit", stored_bit / 1e9, 3, 1, 6.0))
    if delta_v_m_s is not None:
        rows.append(Row("systems", "Delta-V used", "m/s", delta_v_m_s, 3, 2, 5.5))
    if propellant_kg is not None:
        rows.append(Row("systems", "Propellant left", "kg", propellant_kg, 4, 2, 8.0))
    return rows


def live_rows(sc, readings: dict) -> list[Row]:
    """The same rows while a run goes on, from what its probe reads (``live_readings.of``): each (n,) by its key."""
    charge_ws = readings.get("battery")
    return _supplies(sc, None if charge_ws is None else charge_ws / 3600.0, readings.get("stored_data"),
                     readings.get("delta_v"), readings.get("propellant"))


def has_more_later(sc) -> bool:
    """Whether a finished run of ``sc`` can have more rows than a live one: its wheels, its mode, its navigation."""
    changes = sc.flight_software is not None and bool(sc.flight_software.modes)
    return bool(changes or sc.comms_pointing or sc.attitude_timeline or sc.optical_navigation or sc.landmark_navigation
                or (sc.navigation_error is not None and sc.navigation_error.any_error)
                or any(actuator.kind == "reaction_wheel" for actuator in sc.actuators))


def _supply_rows(read: _Reader, sc) -> list[Row]:
    """The battery, the stored data, the burns and the wheels."""
    impulses, controlled = read.impulses(), read.total(f"{c}.delta_v" for c in DELTA_V_CONTROLLERS)
    parts = [part for part in (impulses, controlled) if part is not None]
    rows = _supplies(sc, read.between("battery_charge"), read.between("data_handling.stored"),
                     np.sum(parts, axis=0) if parts else None, read.total(suffix[1:] for suffix in PROPELLANT_SUFFIXES))
    count = sum(actuator.kind == "reaction_wheel" for actuator in sc.actuators)
    wheels = [found for found in (read.between("rw_speeds", column) for column in range(count)) if found is not None]
    if wheels:
        rows.append(Row("systems", "Fastest wheel", "rpm", np.max(np.abs(wheels), axis=0) * _RPM, 1, 0, 10.0))
    return rows


def rows(result, sc, times_s: np.ndarray, aim: str = "") -> list[Row]:
    """The rows that only the results of a finished run have: see the module's docstring."""
    read = _Reader(result, sc.name, np.asarray(times_s, dtype=float))
    found = _attitude_rows(read, sc, aim) + _mode_row(read, sc) + _navigation_rows(read) + _supply_rows(read, sc)
    distance_m = read.between("libration.distance")
    if distance_m is not None:
        found.append(Row("orbit", f"Distance from {sc.orbit.libration_point or 'the point'}", "km", distance_m / 1000.0,
                         3, 0, 1.0))
    return found
