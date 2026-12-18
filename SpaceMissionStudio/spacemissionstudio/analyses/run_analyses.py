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
"""The model analyses of a finished run (decision D-07): the series they
add to its results, for each spacecraft that asks
(``model_analyses``). Called by ``engine.service`` at the end of
``_extract_results``, after every recorded series, like the link margin.

Each analysis is its own module (``blinding``, ``shading``, ``exposure``,
``brightness``); what one cannot compute is a note in the run's warnings,
never an error that loses the run.

:func:`report` gives each figure of its tables its trace (``engine.trace``,
:attr:`RunReport.traces`; slice TR-R1b-08, decision TR-82): the disturbance
torques' largest and mean magnitudes, orbit averages and analytical worst
cases, the momentum needed and held per axis and its largest, and each
row's figures of the blinding, obstruction, shading, exposure and
brightness tables. Each names the series of the run it was read from.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field

import numpy as np

from ..config import registry
from ..engine.findings import Finding
from ..engine.trace import Quantity, Ref, Trace, helper
from . import blinding, brightness, common, exposure, shading
from .run_geometry import run_geometry

_log = logging.getLogger(__name__)


def add_to(result, scenario, base_dir=None) -> None:
    """Add every asked-for analysis's series to ``result``."""
    for sc in scenario.spacecraft:
        analyses = sc.model_analyses
        if analyses is None:
            continue
        try:
            _add_spacecraft(result, scenario, sc, base_dir)
        except Exception as exc:  # noqa: BLE001 -- the run's results stand; the analysis says it failed
            _log.debug("model analyses of %s failed", sc.name, exc_info=True)
            result.warnings.append(Finding(f"{sc.name}: model analyses not made ({type(exc).__name__}: {exc})",
                                           "check.not_run"))


def _note(result, sc, text: str) -> None:
    result.warnings.append(Finding(f"{sc.name}: model analyses: {text}", "analyses.note"))


def _add_spacecraft(result, scenario, sc, base_dir) -> None:
    analyses = sc.model_analyses
    geometry = run_geometry(result, sc.name, scenario.gravity.central_body)
    if geometry is None:
        _note(result, sc, "the run recorded no attitude: nothing computed")
        return
    items = common.mounted(sc)
    if analyses.disturbance_torques:  # undersized wheels or magnetorquers: the run's warnings (Problems panel)
        from .disturbances import disturbance_budget

        budget = disturbance_budget(result, sc)
        if budget is not None:
            result.warnings.extend(budget.findings())
    if analyses.sensor_blinding:
        series, notes = blinding.blinding_series(geometry, items)
        for one in series:
            result.add(one)
        for text in notes:
            _note(result, sc, text)
        if not series:
            _note(result, sc, "sensor blinding: no mounted item has exclusion angles")
    if analyses.antenna_obstruction:
        antenna = next((item for item in items if item.kind == "antenna"), None)
        if antenna is None:
            _note(result, sc, "antenna obstruction: no antenna is mounted (rf_link.antenna_mount or an equipment "
                              "item of kind antenna)")
        else:
            scene = common.scene(sc, "deployed", base_dir)
            for one in blinding.obstruction_series(result, geometry, antenna, scene,
                                                   [gs.name for gs in scenario.ground_stations]):
                result.add(one)
    light = None
    if analyses.array_shading or analyses.surface_exposure or analyses.brightness:
        light = shading.facet_light(sc, base_dir, common.samples_for(sc))
    found = []
    if analyses.array_shading:
        efficiency = sc.power.panel_efficiency if sc.power is not None else None
        found.append(shading.shading_series(geometry, light, items, efficiency))
    if analyses.surface_exposure:
        found.append(exposure.exposure_series(result, geometry, light, scenario.gravity.central_body))
    if analyses.brightness:
        sites = [(gs.name, gs.min_elevation_deg) for gs in scenario.ground_stations]
        sites += [(site.name, site.min_elevation_deg) for site in analyses.observers
                  if site.name not in {gs.name for gs in scenario.ground_stations}]
        depression = registry.value("analyses.observer_sun_depression_deg", scenario)  # [deg]
        found.append(brightness.brightness_series(result, geometry, light, sites, depression))
    for series, notes in found:
        for one in series:
            result.add(one)
        for text in notes:
            _note(result, sc, text)


def expected_names(scenario, sc) -> list[str]:
    """The series :func:`add_to` and the recorders behind it give ``sc``
    (``engine.series_names``), as far as the scenario says."""
    analyses = sc.model_analyses
    if analyses is None:
        return []
    from ..model3d.equipment import mounted_items

    names: list[str] = []
    stations = [gs.name for gs in scenario.ground_stations]
    try:
        items = mounted_items(sc)
    except Exception:  # noqa: BLE001 -- a half-edited model: no item names to offer
        items = []
    if analyses.sensor_blinding:
        blinded = [item for item in items if item.has_exclusions and item.boresight_b is not None]
        names += [f"{sc.name}.blinding.{item.name}" for item in blinded]
        if any(item.kind == "star_tracker" for item in blinded):
            names.append(f"{sc.name}.blinding.all_star_trackers")
    if analyses.antenna_obstruction:
        names += [f"{gs}.access_to_{sc.name}.antenna_obstructed" for gs in stations]
    if analyses.array_shading:
        cells = [item for item in items if item.kind == "solar_cell"]
        names += [f"{sc.name}.shading.{item.name}" for item in cells]
        if cells and sc.power is not None:
            names.append(f"{sc.name}.shading.power")
    if analyses.surface_exposure:
        if sc.enable_drag:
            names += [f"{sc.name}.atmosphere.density", f"{sc.name}.exposure.ao_flux"]
        names.append(f"{sc.name}.exposure.sun_factor")
    if analyses.brightness:
        sites = stations + [site.name for site in analyses.observers if site.name not in stations]
        names += [f"{site}.brightness_of_{sc.name}.visual_magnitude" for site in sites]
    return names


@dataclass
class RunReport:
    """What a finished run's model analyses give for one spacecraft, in
    tables (the Results tab, the command line, the record)."""

    spacecraft: str
    disturbances: object | None = None  # disturbances.DisturbanceBudget
    blinding: list = field(default_factory=list)  # rows
    obstruction: list = field(default_factory=list)
    shading: list = field(default_factory=list)
    exposure: list = field(default_factory=list)
    brightness: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    #: How each figure was computed (module docstring), by key; each trace's id is
    #: ``analyses/<spacecraft>/<key>``. The keys: ``disturbance/<source>/max|mean|orbit_average|analytic_worst``,
    #: ``momentum/needed/<axis>``, ``momentum/wheels/<axis>``, ``momentum/max``,
    #: ``blinding/<item>/percent|minutes``, ``obstruction/<station>/pass_minutes|obstructed_minutes``,
    #: ``shading/<cells>/mean|max``, ``exposure/<face>/ao_fluence|sun_hours|erosion`` and
    #: ``brightness/<site>/visible_minutes|brightest``; the actuator sizing's
    #: ``sizing/secular|cyclic|needed|dumps/<axis>`` and ``sizing/dipole``.
    traces: dict = field(default_factory=dict, compare=False, repr=False)

    def findings(self) -> list:
        return self.disturbances.findings() if self.disturbances is not None else []

    def tables(self) -> dict:
        tables = {"blinding": self.blinding, "antenna_obstruction": self.obstruction, "array_shading": self.shading,
                  "surface_exposure": self.exposure, "brightness": self.brightness}
        if self.disturbances is not None:
            tables["disturbance_torques"] = self.disturbances.rows()
        return {name: rows for name, rows in tables.items() if rows}


def _on_time(series, column: int = -1) -> tuple[float, float]:
    """``(fraction of samples on, time on [s])`` of a 0/1 column."""
    t = np.asarray(series.time_s, dtype=float)
    on = np.asarray(series.data, dtype=float)[:, column] > 0.5
    dt = np.diff(t, append=t[-1]) if len(t) else t
    return (float(on.mean()) if len(on) else 0.0), float(dt[on].sum())


def report(result, scenario, sc, base_dir=None) -> RunReport:
    """The :class:`RunReport` of ``sc`` from ``result`` (series the run
    recorded; nothing is computed again but the budgets). ``base_dir``
    resolves the model's relative mesh paths (default: the scenario file's
    folder)."""
    from . import disturbances, exposure

    out = RunReport(sc.name, notes=[str(w) for w in result.warnings if f"{sc.name}: model analyses" in str(w)])
    out.disturbances = disturbances.disturbance_budget(result, sc)
    for name, series in result.series.items():
        if name.startswith(f"{sc.name}.blinding."):
            fraction, seconds = _on_time(series)
            out.blinding.append({"item": name.split(".blinding.", 1)[1], "blinded_percent": 100.0 * fraction,
                                 "blinded_minutes": seconds / 60.0})
        elif name.endswith(f".access_to_{sc.name}.antenna_obstructed"):
            access = result.series.get(name.replace(".antenna_obstructed", ".has_access"))
            _fraction, blocked = _on_time(series, 0)
            pass_s = _on_time(access, 0)[1] if access is not None else 0.0
            out.obstruction.append({"station": name.split(".access_to_", 1)[0], "pass_minutes": pass_s / 60.0,
                                    "obstructed_minutes": blocked / 60.0})
        elif name.startswith(f"{sc.name}.shading.") and name != f"{sc.name}.shading.power":
            shaded = np.asarray(series.data, dtype=float)[:, 0]
            out.shading.append({"cells": name.split(".shading.", 1)[1], "mean_shaded_percent": 100.0 * shaded.mean(),
                                "max_shaded_percent": 100.0 * shaded.max()})
        elif name.endswith(f".brightness_of_{sc.name}.visual_magnitude"):
            magnitude = np.asarray(series.data, dtype=float)[:, 0]
            seen = np.isfinite(magnitude)
            t = np.asarray(series.time_s, dtype=float)
            dt = np.diff(t, append=t[-1]) if len(t) else t
            out.brightness.append({"site": name.split(".brightness_of_", 1)[0],
                                   "visible_minutes": float(dt[seen].sum()) / 60.0,
                                   "brightest_mag": float(np.nanmin(magnitude)) if seen.any() else None})
    power = result.series.get(f"{sc.name}.shading.power")
    if power is not None:
        data = np.asarray(power.data, dtype=float)
        lost = np.trapezoid(data[:, -2] - data[:, -1], power.time_s) / 3600.0  # [W*h]
        out.notes.append(f"array shading: {lost:.3g} W*h lost over the run "
                         f"({100.0 * lost / max(np.trapezoid(data[:, -2], power.time_s) / 3600.0, 1e-12):.2g} %)")
    materials = {}
    if f"{sc.name}.exposure.sun_factor" in result.series:
        materials = _face_materials(sc, base_dir if base_dir is not None else getattr(scenario, "_base_dir", None))
        out.exposure = exposure.totals(result, sc, materials)
    out.traces = _traces(out, result, sc, materials)
    return out


def _face_materials(sc, base_dir=None) -> dict:
    """``{facet name: (material, erosion yield [cm^3/atom] or None)}``: a
    face property's material, else its part's."""
    from ..config import materials as library

    if sc.model is None:
        return {}

    def erosion(name):
        own = next((m for m in sc.model.materials if m.name == name), None)
        if own is not None:
            return own.ao_erosion_yield_cm3_atom
        entry = library.MATERIALS.get(name)
        return entry.ao_erosion_yield_cm3_atom.value if entry and entry.ao_erosion_yield_cm3_atom else None

    found = {}
    by_part = {p.name: p.material for p in sc.model.parts if p.material}
    try:
        derived, _scene = common.derived_and_scene(sc, "deployed", base_dir)
        names = [f.name for f in derived.facets]
    except Exception:  # noqa: BLE001 -- no facets: no materials to give
        names = []
    for name in names:
        part, face = name.split(": ", 1)
        override = next((fp.material for fp in sc.model.face_properties
                         if fp.part == part and fp.material and fp.face in (face, _group(face))), "")
        material = override or by_part.get(part, "")
        if material:
            found[name] = (material, erosion(material))
    return found


def _group(face: str) -> str:
    from ..model3d.model import face_group

    return face_group(face)


# -- the traces (TR-R1b-08) -------------------------------------------------------------------------------------

_OWN = "SpaceMissionStudio's own"
_AXES = ("x", "y", "z")
_TRAPEZOID = "the trapezoidal rule over the samples"


def _series_input(name: str, symbol: str, value, unit: str, series: str, column: int | None = None,
                  index: int | None = None) -> Quantity:
    """An input read from the run's series ``series`` (at a sample, or a
    count or sum over it)."""
    where = f", column {column}" if column is not None else ""
    at = f", sample {index}" if index is not None else ""
    return Quantity(name, symbol, value, unit, f"last run: {series}{where}{at}", Ref("series", series, column, index))


def _vector_text(vector) -> str:
    return " ".join(f"{float(v):.6g}" for v in vector)


@helper
def _on_traces(prefix: str, key: str, what: str, series_name: str, series, column: int,
               minutes: str = "minutes") -> dict:
    """The share of samples on (``<key>percent``) and the time on
    (``<key><minutes>``) of a 0/1 column: ``100 n_on / n`` and
    ``T_on / 60``."""
    t = np.asarray(series.time_s, dtype=float)
    on = np.asarray(series.data, dtype=float)[:, column] > 0.5
    dt = np.diff(t, append=t[-1]) if len(t) else t
    count = _series_input("samples of the run", "n", len(t), "[-]", series_name, column)
    return {
        f"{key}percent": Trace(f"{what}, share of the samples", "p", 100.0 * float(on.mean()) if len(on) else 0.0,
                               "[%]", "p = 100 n_on / n", _OWN,
                               inputs=(_series_input("samples on (value over 0.5)", "n_on", int(on.sum()), "[-]",
                                                     series_name, column), count),
                               equation_id="analyses.share_on", id=f"{prefix}{key}percent"),
        f"{key}{minutes}": Trace(f"{what}, time", "T", float(dt[on].sum()) / 60.0, "[min]", "T = T_on / 60", _OWN,
                               inputs=(_series_input("time on: the sum of t_(k+1) - t_k over the samples k on",
                                                     "T_on", float(dt[on].sum()), "[s]", series_name, column),
                                       count),
                               notes=("the last sample counts no time",), equation_id="analyses.time_on",
                               id=f"{prefix}{key}{minutes}")}


def _disturbance_traces(prefix: str, budget, result, sc) -> dict:
    from .disturbances import LABELS

    traces = {}
    t = budget.time_s
    for source, summary in budget.sources.items():
        name = f"{sc.name}.disturbance.{source}_torque"
        torque = np.asarray(result.series[name].data, dtype=float)
        magnitude = np.linalg.norm(torque, axis=1)
        label = LABELS[source]
        key = f"disturbance/{source}/"
        k = int(np.argmax(magnitude))
        traces[key + "max"] = Trace(
            f"Largest {label} torque", "T_max", summary.max_n_m, "[N*m]", "T_max = |tau_k|, the largest sample", _OWN,
            inputs=tuple(_series_input(f"torque at sample {k}, {axis}", f"tau_{axis}", float(torque[k, i]), "[N*m]",
                                       name, i, k) for i, axis in enumerate(_AXES)),
            equation_id="analyses.largest_magnitude", id=prefix + key + "max")
        if budget.duration_s > 0:
            integral = float(np.trapezoid(magnitude, t))
            traces[key + "mean"] = Trace(
                f"Mean {label} torque", "T_mean", summary.mean_n_m, "[N*m]", "T_mean = J / T", _OWN,
                inputs=(_series_input("integral of |tau| over the run (" + _TRAPEZOID + ")", "J", integral, "[N*m*s]",
                                      name),
                        Quantity("run length", "T", budget.duration_s, "[s]", f"last run: {name}")),
                equation_id="analyses.time_average", id=prefix + key + "mean")
        else:
            traces[key + "mean"] = Trace(
                f"Mean {label} torque", "T_mean", summary.mean_n_m, "[N*m]", "T_mean = S / n", _OWN,
                inputs=(_series_input("sum of |tau| over the samples", "S", float(magnitude.sum()), "[N*m]", name),
                        _series_input("samples", "n", len(magnitude), "[-]", name)),
                notes=("the run has no length: the mean of the samples",), equation_id="analyses.sample_mean",
                id=prefix + key + "mean")
        whole = budget.momentum_per_orbit_n_m_s is not None
        if len(t) and whole:
            from .disturbances import _PERIOD_TOLERANCE

            last = t >= t[-1] - budget.period_s * (1.0 + _PERIOD_TOLERANCE)
        else:
            last = np.ones(len(t), bool)
        window = t[last]
        span = "the last whole orbit" if whole else "the run"
        if len(window) > 1 and window[-1] > window[0]:
            integral = np.trapezoid(torque[last], window, axis=0)
            traces[key + "orbit_average"] = Trace(
                f"Orbit average of the {label} torque", "tau_avg", _vector_text(summary.orbit_average_n_m), "[N*m]",
                "tau_avg = J / (t_1 - t_0)", _OWN,
                inputs=(*(_series_input(f"integral of tau over {span}, {axis}", f"J_{axis}", float(integral[i]),
                                        "[N*m*s]", name, i) for i, axis in enumerate(_AXES)),
                        Quantity("window start", "t_0", float(window[0]), "[s]", f"last run: {name}"),
                        Quantity("window end", "t_1", float(window[-1]), "[s]", f"last run: {name}")),
                intermediates=tuple(Quantity(f"orbit average, {axis}", f"tau_avg_{axis}", float(v), "[N*m]",
                                             "computed") for axis, v in zip(_AXES, summary.orbit_average_n_m)),
                equation_id="analyses.window_average", id=prefix + key + "orbit_average")
        if summary.analytic_worst_n_m is not None and summary.analytic_inputs:
            equation, equation_id = {
                "gravity_gradient": ("T_gg = 3 mu / (2 r^3) (I_max - I_min)", "analyses.gravity_gradient_worst"),
                "srp": ("T_srp = P A (1 + q) L", "analyses.srp_worst"),
                "aero": ("T_aero = F L", "analyses.aero_worst"),
                "magnetic": ("T_m = m B", "analyses.dipole_worst")}[source]
            traces[key + "analytic_worst"] = Trace(
                f"Analytical worst case of the {label} torque", "T_w", summary.analytic_worst_n_m, "[N*m]", equation,
                {"gravity_gradient": "NASA SP-8024", "srp": "NASA TP-3289"}.get(source, _OWN),
                inputs=tuple(Quantity(*entry) for entry in summary.analytic_inputs),
                equation_id=equation_id, id=prefix + key + "analytic_worst")
    return traces


def _momentum_traces(prefix: str, budget, sc) -> dict:
    traces = {}
    name = f"{sc.name}.disturbance.total_torque"
    momentum, t = budget.momentum_n_m_s, budget.time_s
    source = f"computed: the running integral of last run: {name} ({_TRAPEZOID})"
    needed = budget.required_momentum_n_m_s()
    for i, axis in enumerate(_AXES):
        key = f"momentum/needed/{axis}"
        if budget.momentum_per_orbit_n_m_s is not None:
            from .disturbances import _PERIOD_TOLERANCE

            start = float(budget.worst_orbit_start_s[i])
            inside = np.flatnonzero((t >= start - 1e-9) & (t <= start + budget.period_s * (1.0 + _PERIOD_TOLERANCE)))
            first = int(inside[0])
            k = int(inside[np.argmax(np.abs(momentum[inside, i] - momentum[first, i]))])
            traces[key] = Trace(
                f"Momentum needed per orbit about body {axis}", "H_req", float(needed[i]), "[N*m*s]",
                "H_req = |H(t_k) - H(t_0)|, the largest over any whole orbit", _OWN,
                inputs=(Quantity(f"momentum about {axis} at the orbit's start, t_0 = {t[first]:g} s", "H_0",
                                 float(momentum[first, i]), "[N*m*s]", source),
                        Quantity(f"momentum about {axis} at its farthest, t_k = {t[k]:g} s", "H_k",
                                 float(momentum[k, i]), "[N*m*s]", source),
                        Quantity("orbit period", "P", budget.period_s, "[s]",
                                 f"computed: the first state of last run: {sc.name}.position_N"),
                        Quantity("whole orbits", "N", budget.whole_orbits, "[-]", "computed: run length / P")),
                equation_id="analyses.momentum_per_orbit", id=prefix + key)
        else:
            k = int(np.argmax(np.abs(momentum[:, i])))
            traces[key] = Trace(
                f"Momentum needed about body {axis} (over the run)", "H_req", float(needed[i]), "[N*m*s]",
                "H_req = |H(t_k)|, the largest over the run", _OWN,
                inputs=(Quantity(f"momentum about {axis} at its largest, t_k = {t[k]:g} s", "H_k",
                                 float(momentum[k, i]), "[N*m*s]", source),),
                notes=("the run is shorter than an orbit",), equation_id="analyses.momentum_over_run",
                id=prefix + key)
        if budget.wheel_capacity_n_m_s is not None:
            terms = budget.wheel_terms
            traces[f"momentum/wheels/{axis}"] = Trace(
                f"Momentum the wheels hold about body {axis}", "H_w", float(budget.wheel_capacity_n_m_s[i]),
                "[N*m*s]", "H_w = sum h_j |g_j . e|", _OWN,
                inputs=tuple(q for j, (wheel, h_max, spin, where) in enumerate(terms) for q in (
                    Quantity(f"capacity of {wheel}", f"h_{j + 1}", h_max, "[N*m*s]", where),
                    Quantity(f"spin axis of {wheel}, {axis}", f"g_{j + 1}", float(spin[i]), "[-]",
                             f"scenario: actuators[{wheel}].params"))),
                equation_id="analyses.wheel_capacity", id=f"{prefix}momentum/wheels/{axis}")
    norms = np.linalg.norm(momentum, axis=1)
    k = int(np.argmax(norms)) if len(norms) else 0
    traces["momentum/max"] = Trace(
        "Largest momentum over the run", "H_max", budget.momentum_max_n_m_s, "[N*m*s]", "H_max = |H(t_k)|", _OWN,
        inputs=tuple(Quantity(f"momentum at t_k = {t[k]:g} s, {axis}", f"H_{axis}", float(momentum[k, i]),
                              "[N*m*s]", source) for i, axis in enumerate(_AXES)) if len(norms) else (),
        equation_id="analyses.largest_magnitude", id=prefix + "momentum/max")
    traces.update(_sizing_traces(prefix, budget, sc, source))
    return traces


def _sizing_traces(prefix: str, budget, sc, source: str) -> dict:
    """The traces of the actuator sizing (42 review I42-04): the secular
    torque and the cyclic momentum per axis, and the torque rods' dipole."""
    traces = {}
    sizing = budget.sizing()
    inside = budget.sizing_window()
    t, momentum = budget.time_s[inside], budget.momentum_n_m_s[inside]
    if len(t) < 2:
        return traces
    span = "the whole orbits" if sizing.whole_orbits else "the run"
    cyclic = momentum - momentum[0] - np.outer(t - t[0], sizing.secular_torque_n_m)
    for i, axis in enumerate(_AXES):
        traces[f"sizing/secular/{axis}"] = Trace(
            f"Secular torque about body {axis}", "T_sec", float(sizing.secular_torque_n_m[i]), "[N*m]",
            "T_sec = (H(t_1) - H(t_0)) / (t_1 - t_0)", _OWN,
            inputs=(Quantity(f"momentum about {axis} at t_0 = {t[0]:g} s", "H_0", float(momentum[0, i]), "[N*m*s]",
                             source),
                    Quantity(f"momentum about {axis} at t_1 = {t[-1]:g} s, the end of {span}", "H_1",
                             float(momentum[-1, i]), "[N*m*s]", source),
                    Quantity("start of the window", "t_0", float(t[0]), "[s]", source),
                    Quantity(f"end of {span}", "t_1", float(t[-1]), "[s]", source)),
            equation_id="analyses.secular_torque", id=f"{prefix}sizing/secular/{axis}")
        high, low = int(np.argmax(cyclic[:, i])), int(np.argmin(cyclic[:, i]))
        traces[f"sizing/cyclic/{axis}"] = Trace(
            f"Cyclic momentum about body {axis}", "H_cyc", float(sizing.cyclic_amplitude_n_m_s[i]), "[N*m*s]",
            "H_cyc = (max - min) / 2 of H(t) - H(t_0) - T_sec (t - t_0)", _OWN,
            inputs=(Quantity(f"cyclic momentum at its largest, t = {t[high]:g} s", "H_hi", float(cyclic[high, i]),
                             "[N*m*s]", f"computed: {source}, less the secular part"),
                    Quantity(f"cyclic momentum at its smallest, t = {t[low]:g} s", "H_lo", float(cyclic[low, i]),
                             "[N*m*s]", f"computed: {source}, less the secular part"),
                    Quantity(f"secular torque about {axis}", "T_sec", float(sizing.secular_torque_n_m[i]), "[N*m]",
                             "computed: sizing/secular")),
            equation_id="analyses.cyclic_momentum", id=f"{prefix}sizing/cyclic/{axis}")
    needed = sizing.dipole_needed_a_m2()
    if needed is not None:
        traces["sizing/dipole"] = Trace(
            "Torque-rod dipole to cancel the secular torque", "m_sec", needed, "[A*m^2]", "m_sec = |T_sec| / B_min",
            _OWN, inputs=(Quantity("secular torque, magnitude", "|T_sec|", sizing.secular_magnitude_n_m, "[N*m]",
                                   "computed: sizing/secular"),
                          Quantity("weakest field of the run", "B_min", sizing.field_min_t, "[T]",
                                   f"last run: {sc.name}.disturbance.magnetic_field_body")),
            notes=("a lower bound: the field taken perpendicular to the dipole",),
            equation_id="analyses.secular_dipole", id=f"{prefix}sizing/dipole")
    traces.update(sizing_margin_traces(prefix, sizing))
    return traces


def sizing_margin_traces(prefix: str, sizing) -> dict:
    """The traces of the sizing figures that depend on the wheels' margin
    (``sizing``, an :class:`~.disturbances.ActuatorSizing`): the momentum
    needed and the time between dumps per axis (``sizing/needed/<axis>``,
    ``sizing/dumps/<axis>``). The run's report holds them at margin 0;
    Results › Model analyses makes them again at the margin it shows."""
    traces = {}
    dumps = sizing.time_between_dumps_s()
    for i, axis in enumerate(_AXES):
        traces[f"sizing/needed/{axis}"] = Trace(
            f"Wheel momentum needed about body {axis}", "H_need", float(sizing.wheel_needed_n_m_s[i]), "[N*m*s]",
            "H_need = (1 + m) H_cyc", _OWN,
            inputs=(Quantity(f"cyclic momentum about {axis}", "H_cyc", float(sizing.cyclic_amplitude_n_m_s[i]),
                             "[N*m*s]", "computed: sizing/cyclic"),
                    Quantity("margin on the cyclic momentum", "m", sizing.margin, "[-]",
                             "input: the margin of Results › Model analyses (model-analyses --wheel-margin)")),
            equation_id="analyses.wheel_momentum_needed", id=f"{prefix}sizing/needed/{axis}")
        if dumps is None or not math.isfinite(float(dumps[i])):
            continue
        traces[f"sizing/dumps/{axis}"] = Trace(
            f"Time between momentum dumps about body {axis}", "t_d", float(dumps[i]) / 3600.0, "[h]",
            "t_d = max(H_w - H_need, 0) / |T_sec| / 3600", _OWN,
            inputs=(Quantity(f"momentum the wheels hold about {axis}", "H_w", float(sizing.wheel_capacity_n_m_s[i]),
                             "[N*m*s]", "computed: momentum/wheels"),
                    Quantity(f"wheel momentum needed about {axis}", "H_need", float(sizing.wheel_needed_n_m_s[i]),
                             "[N*m*s]", "computed: sizing/needed"),
                    Quantity(f"secular torque about {axis}, magnitude", "|T_sec|",
                             abs(float(sizing.secular_torque_n_m[i])), "[N*m]", "computed: sizing/secular")),
            equation_id="analyses.time_between_dumps", id=f"{prefix}sizing/dumps/{axis}")
    return traces


def _table_traces(prefix: str, out: RunReport, result, sc, materials: dict) -> dict:
    traces = {}
    for row in out.blinding:
        name = f"{sc.name}.blinding.{row['item']}"
        series = result.series[name]
        traces.update(_on_traces(prefix, f"blinding/{row['item']}/", f"Blinding of {row['item']}", name, series,
                                 np.asarray(series.data).shape[1] - 1))
    for row in out.obstruction:
        station = row["station"]
        name = f"{station}.access_to_{sc.name}.antenna_obstructed"
        key = f"obstruction/{station}/"
        traces[key + "obstructed_minutes"] = _on_traces(
            prefix, key, f"Antenna obstruction toward {station}", name, result.series[name], 0,
            "obstructed_minutes")[key + "obstructed_minutes"]
        access = name.replace(".antenna_obstructed", ".has_access")
        if access in result.series:
            traces[key + "pass_minutes"] = _on_traces(prefix, key, f"Passes over {station}", access,
                                                      result.series[access], 0, "pass_minutes")[key + "pass_minutes"]
    for row in out.shading:
        cells = row["cells"]
        name = f"{sc.name}.shading.{cells}"
        shaded = np.asarray(result.series[name].data, dtype=float)[:, 0]
        k = int(np.argmax(shaded))
        traces[f"shading/{cells}/mean"] = Trace(
            f"Mean shaded share of {cells}", "s_mean", 100.0 * float(shaded.mean()), "[%]", "s_mean = 100 S / n", _OWN,
            inputs=(_series_input("sum of the shaded fraction over the samples", "S", float(shaded.sum()), "[-]",
                                  name, 0),
                    _series_input("samples", "n", len(shaded), "[-]", name, 0)),
            equation_id="analyses.mean_percent", id=f"{prefix}shading/{cells}/mean")
        traces[f"shading/{cells}/max"] = Trace(
            f"Largest shaded share of {cells}", "s_max", 100.0 * float(shaded.max()), "[%]", "s_max = 100 s_k", _OWN,
            inputs=(_series_input(f"shaded fraction at sample {k}, the largest", "s_k", float(shaded[k]), "[-]", name,
                                  0, k),),
            equation_id="analyses.largest_percent", id=f"{prefix}shading/{cells}/max")
    for row in out.exposure:
        face = row["face"]
        for key, series_key, unit, symbol, scale in (("ao_fluence", "ao_flux", "[1/cm^2]", "F", 1.0),
                                                     ("sun_hours", "sun_factor", "[h]", "ESH", 3600.0)):
            column_key = "ao_fluence_cm2" if key == "ao_fluence" else "sun_hours"
            if column_key not in row:
                continue
            name = f"{sc.name}.exposure.{series_key}"
            series = result.series[name]
            column = list(series.columns).index(face)
            integral = float(np.trapezoid(np.asarray(series.data, float)[:, column], series.time_s))
            unit_in = "[1/cm^2]" if key == "ao_fluence" else "[s]"
            what = "Atomic-oxygen fluence" if key == "ao_fluence" else "Equivalent sun hours"
            traces[f"exposure/{face}/{key}"] = Trace(
                f"{what} of {face}", symbol, row[column_key], unit, f"{symbol} = J / {scale:g}", _OWN,
                inputs=(_series_input(f"integral over the run ({_TRAPEZOID})", "J", integral, unit_in, name, column),
                        Quantity("unit factor", "k", scale, "[-]",
                                 "computed: seconds per hour" if scale != 1.0 else "computed: none")),
                equation_id="analyses.integral", id=f"{prefix}exposure/{face}/{key}")
        if "erosion_um" in row:
            material, erosion_yield = materials[face]
            traces[f"exposure/{face}/erosion"] = Trace(
                f"Erosion depth of {face}", "d", row["erosion_um"], "[um]", "d = F Y 1e4", _OWN,
                inputs=(Quantity("atomic-oxygen fluence", "F", row["ao_fluence_cm2"], "[1/cm^2]",
                                 f"trace: {prefix}exposure/{face}/ao_fluence"),
                        Quantity(f"erosion yield of {material}", "Y", erosion_yield, "[cm^3/atom]",
                                 f"constant: the material {material} (config/materials.py or the model's own)")),
                notes=("1e4: centimetres to micrometres",), equation_id="analyses.erosion",
                id=f"{prefix}exposure/{face}/erosion")
    for row in out.brightness:
        site = row["site"]
        name = f"{site}.brightness_of_{sc.name}.visual_magnitude"
        series = result.series[name]
        magnitude = np.asarray(series.data, dtype=float)[:, 0]
        seen = np.isfinite(magnitude)
        t = np.asarray(series.time_s, dtype=float)
        dt = np.diff(t, append=t[-1]) if len(t) else t
        traces[f"brightness/{site}/visible_minutes"] = Trace(
            f"Time {sc.name} is visible from {site}", "T", float(dt[seen].sum()) / 60.0, "[min]", "T = T_seen / 60",
            _OWN, inputs=(_series_input("time seen: the sum of t_(k+1) - t_k over the samples with a magnitude",
                                        "T_seen", float(dt[seen].sum()), "[s]", name, 0),),
            notes=("the last sample counts no time",), equation_id="analyses.time_on",
            id=f"{prefix}brightness/{site}/visible_minutes")
        if seen.any():
            k = int(np.nanargmin(magnitude))
            traces[f"brightness/{site}/brightest"] = Trace(
                f"Brightest visual magnitude of {sc.name} from {site}", "m_min", row["brightest_mag"], "[mag]",
                "m_min = m_k, the smallest (brightest) sample", _OWN,
                inputs=(_series_input(f"visual magnitude at sample {k}", "m_k", float(magnitude[k]), "[mag]", name,
                                      0, k),),
                equation_id="analyses.smallest_sample", id=f"{prefix}brightness/{site}/brightest")
    return traces


def _traces(out: RunReport, result, sc, materials: dict) -> dict:
    """Every figure's trace (:attr:`RunReport.traces`)."""
    prefix = f"analyses/{sc.name}/"
    traces = {}
    if out.disturbances is not None:
        traces.update(_disturbance_traces(prefix, out.disturbances, result, sc))
        traces.update(_momentum_traces(prefix, out.disturbances, sc))
    traces.update(_table_traces(prefix, out, result, sc, materials))
    return traces
