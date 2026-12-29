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
"""A trace for any plot point (``docs/developer/transparency-design.md``
section 5.3 item 4, slices TR-R1a-08 to TR-R1a-10, decisions TR-18 to
TR-20).

:func:`at` gives the trace of one value of a series of a run: the value a
plot or the readout shows at a sample or at a time between two samples.

- A sample of an osculating element (kind D) is computed again from the
  recorded position and velocity at that index, with the run's own
  function (``engine.service._osculating_elements``, so Basilisk's
  ``rv2elem``) and the run's gravitational parameter. The trace shows
  r, v, the energy, the angular momentum and the eccentricity vector.
- A sample of a mean element is computed again the same way, through the
  run's own map (``engine.service._mean_elements``).
- Any other sample (kinds C and E) is the recorded value, with its time,
  its index and the series' lineage (``engine.lineage``).
- Between two samples, the value is the readout's linear interpolation;
  the trace names both samples as its inputs.

Each trace is of kind ``sample`` and names an entry of the equation
catalogue. Computing one takes microseconds; nothing is stored.
"""

from __future__ import annotations

import math

import numpy as np

from .results import QUATERNION_COLUMNS, QUATERNION_LABELS
from .trace import Quantity, Ref, Trace

_ELEMENTS = {"semi_major_axis": ("a", "a", "[m]"), "eccentricity": ("e", "e", "[-]"),
             "inclination": ("i", "i", "[rad]"), "raan": ("raan", "RAAN", "[rad]"),
             "arg_periapsis": ("argp", "omega", "[rad]"), "true_anomaly": ("true_anomaly", "f", "[rad]")}
_TIME_TOLERANCE_S = 1e-9  # [s] a time closer than this to a sample is that sample


class PointTraceError(ValueError):
    """A point that has no trace: no such series, column or sample."""


def _series(result, name: str):
    series = result.series.get(name)
    if series is None:
        raise PointTraceError(f"the run has no series {name!r}")
    return series


def _column(series, column: int) -> np.ndarray:
    if not 0 <= column < series.data.reshape(len(series.time_s), -1).shape[1]:
        raise PointTraceError(f"{series.name} has no column {column}")
    return np.asarray(series.data, dtype=float).reshape(len(series.time_s), -1)[:, column]


def _sample_input(series, column: int, index: int, name: str, symbol: str, unit: str) -> Quantity:
    value = float(_column(series, column)[index])
    return Quantity(name, symbol, value, unit,
                    f"last run: {series.name}, column {column}, sample {index} at t = {float(series.time_s[index]):.9g} s",
                    Ref("series", series.name, column, index))


def _state_inputs(result, spacecraft: str, index: int) -> tuple[np.ndarray, np.ndarray, tuple[Quantity, ...]]:
    position, velocity = _series(result, f"{spacecraft}.position_N"), _series(result, f"{spacecraft}.velocity_N")
    if not 0 <= index < len(position.time_s):
        raise PointTraceError(f"{position.name} has no sample {index}")
    r = np.asarray(position.data, dtype=float)[index].reshape(3)  # [m]
    v = np.asarray(velocity.data, dtype=float)[index].reshape(3)  # [m/s]
    inputs = tuple(_sample_input(position, k, index, f"position, {axis}", f"r_{axis}", "[m]")
                   for k, axis in enumerate("xyz")) + \
        tuple(_sample_input(velocity, k, index, f"velocity, {axis}", f"v_{axis}", "[m/s]")
              for k, axis in enumerate("xyz"))
    return r, v, inputs


def _mu(result) -> float:
    mu = float(getattr(result.provenance, "central_body_mu_m3_s2", 0.0) or 0.0)  # [m^3/s^2]
    if mu <= 0.0:
        raise PointTraceError("the run does not record its central body's gravitational parameter")
    return mu


def _kepler_intermediates(mu: float, r: np.ndarray, v: np.ndarray) -> tuple[Quantity, ...]:
    """r, v, the energy, the angular momentum and the eccentricity vector:
    what ``rv2elem`` works from, shown, not used for the value."""
    r_norm, v_norm = float(np.linalg.norm(r)), float(np.linalg.norm(v))  # [m], [m/s]
    h = np.cross(r, v)  # [m^2/s]
    e_vec = ((v_norm ** 2 - mu / r_norm) * r - float(np.dot(r, v)) * v) / mu  # [-]
    energy = v_norm ** 2 / 2.0 - mu / r_norm  # [m^2/s^2]
    return (Quantity("distance from the centre", "|r|", r_norm, "[m]", "computed: |r|"),
            Quantity("speed", "|v|", v_norm, "[m/s]", "computed: |v|"),
            Quantity("specific orbital energy", "eps", energy, "[m^2/s^2]", "computed: |v|^2 / 2 - mu / |r|"),
            Quantity("specific angular momentum", "|h|", float(np.linalg.norm(h)), "[m^2/s]",
                     "computed: |r x v|"),
            Quantity("eccentricity vector, magnitude", "|e_vec|", float(np.linalg.norm(e_vec)), "[-]",
                     "computed: ((|v|^2 - mu/|r|) r - (r.v) v) / mu"))


def _mu_input(mu: float) -> Quantity:
    return Quantity("central body's gravitational parameter", "mu", mu, "[m^3/s^2]",
                    "computed: the run's provenance, central_body_mu_m3_s2")


def osculating_element_at(result, spacecraft: str, element: str, index: int) -> Trace:
    """The osculating ``element`` of ``spacecraft`` at sample ``index``,
    computed again from the recorded state."""
    from .service import _osculating_elements

    key, symbol, unit = _ELEMENTS[element]
    mu = _mu(result)
    r, v, inputs = _state_inputs(result, spacecraft, index)
    value = float(_osculating_elements(mu, r[None, :], v[None, :], first_sample_index=index)[key][0])
    time_s = float(result.series[f"{spacecraft}.position_N"].time_s[index])  # [s]
    return Trace(f"Osculating {element.replace('_', ' ')} ({spacecraft})", symbol, value, unit,
                 f"(a, e, i, RAAN, omega, f) = rv2elem(mu, r, v); {symbol} at sample {index}, t = {time_s:.9g} s",
                 "Basilisk orbitalMotion.rv2elem (Schaub & Junkins); engine.service._osculating_elements",
                 inputs=inputs + (_mu_input(mu),), intermediates=_kepler_intermediates(mu, r, v),
                 notes=("Near-circular and near-equatorial orbits fold RAAN and the argument of periapsis "
                        "into the true anomaly (a property of the classical elements).",),
                 equation_id="point.osculating_elements", kind="sample",
                 id=f"sample/{spacecraft}.orbit_elements.{element}/{index}")


def mean_element_at(result, spacecraft: str, element: str, index: int) -> Trace:
    """The first-order J2 mean ``element`` of ``spacecraft`` at sample
    ``index``, computed again through the run's own map."""
    from .. import constants
    from .service import _mean_elements, _osculating_elements

    key, symbol, unit = _ELEMENTS[element]
    mu = _mu(result)
    r, v, inputs = _state_inputs(result, spacecraft, index)
    osculating = _osculating_elements(mu, r[None, :], v[None, :], first_sample_index=index)
    req, j2 = constants.EARTH_EQUATORIAL_RADIUS_M, constants.EARTH_J2  # [m], [-] the run's map (service.build)
    value = float(_mean_elements(osculating, req, j2)[key][0])
    time_s = float(result.series[f"{spacecraft}.position_N"].time_s[index])  # [s]
    return Trace(f"Mean {element.replace('_', ' ')} ({spacecraft})", symbol, value, unit,
                 f"mean = clMeanOscMap(R_eq, J2, rv2elem(mu, r, v), -1); {symbol} at sample {index}, "
                 f"t = {time_s:.9g} s",
                 "Basilisk orbitalMotion.clMeanOscMap, first-order J2 (Schaub & Junkins); engine.mean_elements",
                 inputs=inputs + (_mu_input(mu),
                                  Quantity("the Earth's equatorial radius", "R_eq", req, "[m]",
                                           "constant: EARTH_EQUATORIAL_RADIUS_M"),
                                  Quantity("the Earth's J2", "J2", j2, "[-]", "constant: EARTH_J2")),
                 intermediates=tuple(Quantity(f"osculating {name.replace('_', ' ')}", f"{sym}_osc",
                                              float(osculating[k][0]), u, "computed: rv2elem")
                                     for name, (k, sym, u) in _ELEMENTS.items()),
                 equation_id="point.mean_elements", kind="sample",
                 id=f"sample/{spacecraft}.orbit_elements_mean.{element}/{index}")


def sample_at(result, name: str, column: int, index: int, scenario=None) -> Trace:
    """The recorded (or logged, or computed) value of series ``name`` at
    sample ``index``: its value, time and index, and what made it."""
    from . import lineage

    series = _series(result, name)
    if not 0 <= index < len(series.time_s):
        raise PointTraceError(f"{name} has no sample {index}")
    values = _column(series, column)
    unit = f"[{series.units}]" if getattr(series, "units", "") else "[-]"
    columns = tuple(getattr(series, "columns", ()) or ())
    label = columns[column] if column < len(columns) else str(column)
    made = result.lineage.get(name) if getattr(result, "lineage", None) else None
    made = made or lineage.lineage_of(name, scenario, getattr(series, "units", ""))
    how = "the recorded sample" if made is None or made.producer == "basilisk_message" else (
        "the logged sample" if made.producer == "sms_module" else "the computed sample")
    notes = [] if made is None else [f"{made.producer}: " + ", ".join(
        part for part in (made.module_class, made.model_tag and f"tag {made.model_tag}",
                          made.message and f"{made.message}.{made.field}", made.function) if part)]
    if made is not None and made.note:
        notes.append(made.note)
    if columns == QUATERNION_COLUMNS:
        notes.append(f"Column {label} is shown as {QUATERNION_LABELS[label]}: plots have the scalar part last, as "
                     "Markley and Crassidis, and files have it first, as Basilisk.")
    decisions, intermediates = _decisions(result, name, float(series.time_s[index]))
    notes.extend(decisions)
    return Trace(f"{name} [{label}]", "y", float(values[index]), unit,
                 f"y = {how} {index} of {name}, column {label}, at t = {float(series.time_s[index]):.9g} s",
                 "the run", inputs=(_sample_input(series, column, index, f"{label} at sample {index}", "y_k", unit),),
                 intermediates=intermediates,
                 notes=tuple(notes), equation_id="point.recorded_sample", kind="sample",
                 id=f"sample/{name}/{column}/{index}")


def _decisions(result, name: str, time_s: float) -> tuple[list[str], tuple[Quantity, ...]]:
    """The decisions of a debug run's controller that made a sample of a
    series it logs (``engine.decision_log``, slice TR-R5-18): one note
    each (the rule and the outcome), and the values it compared. None in
    a run that is not a debug run."""
    from . import decision_log

    found = decision_log.for_series(getattr(result, "decisions", None) or [], name, time_s)
    notes = [f"Decision of {d['controller']} at t = {d['t_s']:.9g} s: {d['outcome']}, because {d['rule']}."
             for d in found]
    values = tuple(Quantity(f"{v['name']} (decision: {d['outcome']})", v["name"].replace(" ", "_"), v["value"],
                            f"[{v['unit'] or '-'}]",
                            f"last run: decision log of {d['controller']}, t = {d['t_s']:.9g} s")
                   for d in found for v in d["values"])
    return notes, values


def _at_index(result, name: str, column: int, index: int, scenario=None) -> Trace:
    head, _, element = name.rpartition(".")
    if head.endswith(".orbit_elements") and element in _ELEMENTS and column == 0:
        return osculating_element_at(result, head[:-len(".orbit_elements")], element, index)
    if head.endswith(".orbit_elements_mean") and element in _ELEMENTS and column == 0:
        return mean_element_at(result, head[:-len(".orbit_elements_mean")], element, index)
    return sample_at(result, name, column, index, scenario)


def at(result, name: str, column: int = 0, time_s: float | None = None, index: int | None = None,
       scenario=None) -> Trace:
    """The trace of series ``name``'s ``column`` at sample ``index``, or at
    ``time_s``: the sample at that time, else the linear interpolation
    between the two samples around it (as the readout reads it)."""
    series = _series(result, name)
    time = np.asarray(series.time_s, dtype=float)
    if index is not None:
        return _at_index(result, name, column, int(index), scenario)
    if time_s is None or not time.size:
        raise PointTraceError("a point needs a sample index or a time")
    if time_s < time[0] - _TIME_TOLERANCE_S or time_s > time[-1] + _TIME_TOLERANCE_S:
        raise PointTraceError(f"t = {time_s:g} s is outside {name}'s samples")
    after = int(np.searchsorted(time, time_s))
    for k in (after - 1, after):
        if 0 <= k < time.size and abs(time[k] - time_s) <= _TIME_TOLERANCE_S:
            return _at_index(result, name, column, k, scenario)
    before = after - 1
    first, second = (_at_index(result, name, column, k, scenario) for k in (before, after))
    fraction = (time_s - time[before]) / (time[after] - time[before])  # [-]
    value = float(first.value) + fraction * (float(second.value) - float(first.value))
    if not math.isfinite(value):
        raise PointTraceError(f"{name} is not finite at t = {time_s:g} s")
    return Trace(first.quantity.rsplit(" [", 1)[0] if first.kind == "sample" else first.quantity, first.symbol, value,
                 first.unit, "y = y_0 + (t - t_0) / (t_1 - t_0) * (y_1 - y_0)   (the readout's linear interpolation)",
                 "the readout (gui.readout_panel)",
                 inputs=(Quantity("time", "t", float(time_s), "[s]", "option: the time cursor"),
                         Quantity("time of the sample before", "t_0", float(time[before]), "[s]",
                                  f"last run: {name}, sample {before}", Ref("series", name, column, before)),
                         Quantity("value of the sample before", "y_0", first.value, first.unit,
                                  f"trace: {first.quantity}", Ref("trace", first.id)),
                         Quantity("time of the sample after", "t_1", float(time[after]), "[s]",
                                  f"last run: {name}, sample {after}", Ref("series", name, column, after)),
                         Quantity("value of the sample after", "y_1", second.value, second.unit,
                                  f"trace: {second.quantity}", Ref("trace", second.id))),
                 intermediates=(Quantity("fraction of the step", "(t - t_0) / (t_1 - t_0)", float(fraction), "[-]",
                                         "computed"),),
                 equation_id="point.interpolated", kind="sample", id=f"sample/{name}/{column}/t={time_s:.9g}")
