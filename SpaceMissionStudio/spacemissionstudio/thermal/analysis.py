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
"""The thermal analysis of one spacecraft after a run (decision T-01):
the same engine behind Run › Thermal, ``spacemissionstudio thermal`` and
``api.thermal``.

:func:`prepare` builds what does not change between cases once: the
geometry from the 3D model and the incident fluxes on every facet from
the run (``thermal.environment``). :func:`solve_case` then builds a case's
network, its absorbed loads and solves it; repeated solves (cases,
sweeps, Monte Carlo) reuse the prepared fluxes and never rerun Basilisk,
except a case flown at its own epoch, beta angle or attitude
(``thermal.case_runs``, R6): its short pass runs once and is cached.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from ..schema import thermal as thermal_schema
from . import cases as cases_module
from . import checks, environment, geometry, library, margins, meshed, network, radiation, results, schedules, solver
from . import tie_ins
from . import progress as monitoring


class ThermalAnalysisError(ValueError):
    """The analysis cannot run, saying why (no thermal section, no model,
    a run without what the fluxes need)."""


@dataclass
class Prepared:
    """What stays the same for every case of one spacecraft and run."""

    scenario: object
    spacecraft: object
    geometry: geometry.Geometry
    environment: environment.Environment
    context: thermal_schema.ThermalContext
    shading: object | None  # the shading warning (a Finding) or None
    warnings: list = field(default_factory=list)
    result: object | None = None  # the run, for a case's own pass (R6)
    flights: dict = field(default_factory=dict)  # (epoch, attitude) -> the Environment of a case's own pass
    beta_year: tuple | None = None  # [deg] (lowest, highest) beta over the year after the run's epoch (Earth)
    beta_year_abs: tuple | None = None  # ((|beta| lowest, its epoch), (|beta| highest, its epoch)) [deg]
    view_factors: dict = field(default_factory=dict)  # rays -> radiation.ViewFactors (ray-traced exchange, R8)
    base_dir: object = None  # the scenario file's folder (an imported mesh's files)

    @property
    def mean_beta_deg(self) -> float:
        return float(np.mean(np.abs(self.environment.beta_deg)))


@dataclass
class ThermalAnalysis:
    """Every case solved for one spacecraft."""

    prepared: Prepared
    cases: list[results.CaseResult]

    @property
    def spacecraft(self) -> str:
        return self.prepared.spacecraft.name

    def case(self, name: str) -> results.CaseResult:
        return next(c for c in self.cases if c.name == name)

    def events(self) -> list:
        return [event for case in self.cases for event in case.events]

    def worst_cases(self) -> list:
        """The worst case per node over every case, with the section's
        margins (``thermal.margins``, R5)."""
        return margins.worst_cases(self.cases, self.prepared.spacecraft.thermal.margins)

    def findings(self) -> list:
        found = [self.prepared.shading] if self.prepared.shading is not None else []
        return (found + list(self.prepared.warnings) + [f for case in self.cases for f in case.findings]
                + margins.findings(self.worst_cases(), self.spacecraft))


def prepare(scenario, result, sc_name: str, base_dir=None) -> Prepared:
    """The geometry and the run's fluxes for spacecraft ``sc_name``."""
    sc = next((s for s in scenario.spacecraft if s.name == sc_name), None)
    if sc is None:
        raise ThermalAnalysisError(f"no spacecraft named {sc_name!r}")
    if sc.thermal is None:
        raise ThermalAnalysisError(f"{sc_name} has no thermal model (Spacecraft › Thermal, or generate one from "
                                   "its 3D model)")
    if sc.model is None:
        raise ThermalAnalysisError(f"{sc_name} has no 3D model: the thermal model is built on it")
    monitoring.report(monitoring.STAGE, "building the geometry and the fluxes on every facet")
    geom, env = _geometry_and_environment(scenario, result, sc, sc.thermal, base_dir)
    monitoring.report(monitoring.STAGE, _geometry_text(geom))
    warnings = [f"{sc_name}: thermal: {w}" for w in env.warnings]
    shading = None if sc.thermal.ray_traced().shading else checks.shading_warning(sc, geom.mesh.lumped if geom.mesh is not None else geom)
    prepared = Prepared(scenario, sc, geom, env, thermal_schema.context_for(sc), shading, warnings, result,
                        base_dir=base_dir)
    _beta_year(prepared)
    return prepared


def _geometry_text(geom) -> str:
    """What the geometry holds, for the solve's log: facets, and elements when meshed."""
    text = f"geometry: {len(geom.facets)} facets"
    if geom.mesh is not None:
        text += f", {len(geom.mesh.elements)} thermal elements"
    return text


def _geometry_and_environment(scenario, result, sc, thermal, base_dir=None) -> tuple:
    """The geometry of ``sc``'s model for ``thermal`` (cut into elements
    when a node is meshed, TM-01) and the run's fluxes on its facets."""
    try:
        if meshed.is_meshed(thermal):
            geom = meshed.build_geometry(sc, thermal, base_dir)
        else:
            geom = geometry.build(sc.model, base_dir, arrays=sc.solar_arrays)
    except network.ThermalModelError as exc:
        raise ThermalAnalysisError(str(exc)) from exc
    try:
        env = environment.build(result, sc.name, scenario.gravity.central_body, geom.facets, arrays=geom.arrays)
    except environment.ThermalEnvironmentError as exc:
        raise ThermalAnalysisError(str(exc)) from exc
    return geom, env


def _remesh(prepared: Prepared, thermal) -> None:
    """Cut the model again when ``thermal`` meshes other parts, or to
    other sizes, than the prepared geometry (an edited section, a sweep)."""
    wanted = meshed.sizes_of(thermal) if meshed.is_meshed(thermal) else None
    have = prepared.geometry.mesh_sizes if prepared.geometry.mesh is not None else None
    if wanted == have:
        return
    monitoring.report(monitoring.STAGE, "cutting the model into elements again (the mesh sizes changed)")
    prepared.geometry, prepared.environment = _geometry_and_environment(
        prepared.scenario, prepared.result, prepared.spacecraft, thermal, prepared.base_dir)
    prepared.view_factors.clear()
    prepared.flights.clear()


def _beta_year(prepared: Prepared) -> None:
    """The beta angle over the year after the run's epoch (R6, TH-04): its
    range and the epochs of the lowest and highest |beta| (Earth only)."""
    scenario = prepared.scenario
    if getattr(getattr(scenario, "gravity", None), "central_body", None) != "earth":
        return
    from datetime import timedelta

    from ..schema.epochs import parse_epoch_utc
    from . import case_runs

    try:
        epoch = parse_epoch_utc(scenario.epoch_utc)
        elements = case_runs.initial_elements(prepared.spacecraft, prepared.result)
    except (case_runs.CaseRunError, ValueError, AttributeError, TypeError):
        return
    seconds, beta = case_runs.beta_over_year(elements, epoch)
    prepared.beta_year = (float(beta.min()), float(beta.max()))
    low, high = int(np.argmin(np.abs(beta))), int(np.argmax(np.abs(beta)))
    prepared.beta_year_abs = ((float(abs(beta[low])), epoch + timedelta(seconds=float(seconds[low]))),
                              (float(abs(beta[high])), epoch + timedelta(seconds=float(seconds[high]))))


def _iso(epoch) -> str:
    """An epoch (a datetime or ISO 8601 text) as ``YYYY-MM-DDThh:mm:ssZ``."""
    from datetime import datetime

    from ..schema.epochs import parse_epoch_utc

    try:
        moment = epoch if isinstance(epoch, datetime) else parse_epoch_utc(str(epoch))
    except ValueError:
        return str(epoch)
    return moment.isoformat(timespec="seconds") + "Z"


_BETA_NOTE_K = 10.0  # [deg] a hot or cold case's |beta| this far from the year's extreme gets a note


def _age_note(sc, age_years: float | None) -> str | None:
    """What the mission age of the optics does in a case (R10): which
    materials it moves toward their end-of-life optics, or that none has
    any (the optics stay at beginning of life)."""
    if not age_years:
        return None
    materials = list(sc.model.materials) if sc.model is not None else []
    names = library.degrading(materials)
    if not names:
        return (f"mission age {age_years:g} years: no material of the model has end-of-life optics, so the optics "
                "are those at beginning of life")
    shares = ", ".join(f"{m.name} {library.age_fraction(m, age_years):.0%}" for m in materials if m.degrades())
    return f"mission age {age_years:g} years: optics moved toward end of life ({shares} of the way)"


def _beta_note(prepared: Prepared, case, env) -> str | None:
    """A note for a hot or cold preset flown at the run's beta when the
    year's extreme |beta| is far from it (TH-04)."""
    if prepared.beta_year_abs is None or case.flown() or case.preset not in ("hot", "cold"):
        return None
    run = np.abs(env.beta_deg)
    (low, low_epoch), (high, high_epoch) = prepared.beta_year_abs
    if case.preset == "hot" and high - float(run.max()) > _BETA_NOTE_K:
        return (f"the run's |beta| reaches {float(run.max()):.0f} deg; the year's highest is {high:.0f} deg about "
                f"{high_epoch:%Y-%m-%d}: set the case's Beta to 'highest' to fly it there")
    if case.preset == "cold" and float(run.min()) - low > _BETA_NOTE_K:
        return (f"the run's |beta| is at least {float(run.min()):.0f} deg; the year's lowest is {low:.0f} deg about "
                f"{low_epoch:%Y-%m-%d}: set the case's Beta to 'lowest' to fly it there")
    return None


def _poses(prepared: Prepared, env, options) -> radiation.Poses | None:
    """The driven arrays' recorded poses on ``env``'s times, with
    ``driven_arrays`` (MA-01): the drive angle the run recorded, else the
    initial one; the hinge angle likewise. None without a driven array."""
    if not (options.arrays and getattr(options, "driven_arrays", False)):
        return None
    driven = [a for a in (getattr(prepared.geometry, "arrays", None) or {}).values()
              if not radiation.traced_array(a)]
    if not driven:
        return None
    n = len(env.time_s)
    drive = {a.name: env.drive_rad.get(a.name, np.full(n, math.radians(float(getattr(
        a, "drive_initial_angle_deg", 0.0))))) for a in driven}
    hinge = {a.name: env.hinge_rad.get(a.name, np.full(n, math.radians(geometry.hinge_angle_deg(a))))
             for a in driven}
    return radiation.Poses(drive, hinge)


def _shading(prepared: Prepared, env, options, progress) -> radiation.Shading:
    """The ray-traced lit fractions of ``env`` (R8), cast once per
    environment and ray count."""
    poses = _poses(prepared, env, options)
    key = options.shading_samples if not options.arrays else (options.shading_samples, "arrays", poses is not None)
    if key not in env._shading:
        if env.sun_b is None:
            raise radiation.RadiationError("the run's Sun direction in the body frame is not available")
        if progress is not None:
            progress("ray tracing the shadows on the faces")
        monitoring.report(monitoring.STAGE, "ray tracing the shadows on the faces")
        env._shading[key] = radiation.lit_fractions(prepared.spacecraft.model, prepared.geometry, env.sun_b,
                                                    env.illumination, options.shading_samples, options.arrays,
                                                    poses)
    return env._shading[key]


def _planet_shading(prepared: Prepared, env, options, progress) -> radiation.Shading:
    """The ray-traced share of the planet each face sees (R8 RT-01), cast
    once per environment, ray count and scene."""
    poses = _poses(prepared, env, options)
    key = ("planet", options.shading_samples, options.arrays, poses is not None)
    if key not in env._shading:
        if env.nadir_b is None or env.planet_half_angle_rad is None:
            raise radiation.RadiationError("the run's direction to the planet in the body frame is not available")
        if progress is not None:
            progress("ray tracing what hides the planet from the faces")
        monitoring.report(monitoring.STAGE, "ray tracing what hides the planet from the faces")
        env._shading[key] = radiation.planet_fractions(prepared.spacecraft.model, prepared.geometry, env.nadir_b,
                                                       env.planet_half_angle_rad, options.shading_samples,
                                                       options.arrays, poses)
    return env._shading[key]


def _view_factors(prepared: Prepared, options, progress, env=None) -> radiation.ViewFactors:
    """The ray-traced view factors between the faces (R8), once per
    prepared model and ray count; with driven arrays, once per
    environment too, averaged over their recorded poses (MA-03)."""
    poses = _poses(prepared, env, options) if env is not None else None
    key = options.view_factor_rays if not options.arrays else (options.view_factor_rays, "arrays")
    store = prepared.view_factors if poses is None else env._shading
    if poses is not None:
        key = ("view factors", options.view_factor_rays)
    if key not in store:
        if progress is not None:
            progress("ray tracing the view factors between the faces")
        monitoring.report(monitoring.STAGE, "ray tracing the view factors between the faces")
        store[key] = radiation.view_factors(prepared.spacecraft.model, prepared.geometry, options.view_factor_rays,
                                            arrays=options.arrays, poses=poses)
    return store[key]


def _ray_traced(prepared: Prepared, net, env, options, progress, thermal=None):
    """``(network, lit fractions or None, planet fractions or None,
    record, notes)`` with the section's ray-traced radiation applied (R8)."""
    record, notes, lit, planet = {}, [], None, None
    if options.arrays:  # which flexible arrays the scene holds (RT-02)
        arrays = list((getattr(prepared.geometry, "arrays", None) or {}).values())
        left = [a.name for a in arrays if not radiation.traced_array(a)]
        if arrays:
            notes.append(_arrays_note(len(arrays) - len(left), left, getattr(options, "driven_arrays", False)))
    if options.planet_shading:
        found = _planet_shading(prepared, env, options, progress)
        planet = found.lit
        facets = prepared.geometry.facets
        hidden: dict = {}
        for k, v in found.worst.items():
            hidden[facets[k].key] = max(hidden.get(facets[k].key, 0.0), v)
        worst_planet = sorted(hidden.items(), key=lambda kv: -kv[1])
        record["planet_shading"] = {"directions": found.directions, "samples": found.samples,
                                    "faces": {key: round(v, 4) for key, v in worst_planet}}
        if worst_planet:
            shown = ", ".join(f"{key} up to {v:.0%}" for key, v in worst_planet[:4])
            notes.append(f"ray-traced planet shading: {len(worst_planet)} faces see less of the planet past other "
                         f"parts ({shown}{', ...' if len(worst_planet) > 4 else ''}); albedo and infrared lowered")
        else:
            notes.append("ray-traced planet shading: no part hides the planet from another's faces on this pass")
    if options.shading:
        shading = _shading(prepared, env, options, progress)
        lit = shading.lit
        facets = prepared.geometry.facets
        by_face: dict = {}
        for k, v in shading.worst.items():  # a meshed model's elements: the face's most shaded one (TM-07)
            by_face[facets[k].key] = max(by_face.get(facets[k].key, 0.0), v)
        worst = sorted(by_face.items(), key=lambda kv: -kv[1])
        record["shading"] = {"directions": shading.directions, "samples": shading.samples,
                             "faces": {key: round(v, 4) for key, v in worst}}
        if worst:
            shown = ", ".join(f"{key} up to {v:.0%}" for key, v in worst[:4])
            notes.append(f"ray-traced shading: {len(worst)} faces lose sunlight to other parts ({shown}"
                         f"{', ...' if len(worst) > 4 else ''})")
        else:
            notes.append("ray-traced shading: no face is shaded by another part on this pass")
    if options.exchange:
        factors = _view_factors(prepared, options, progress, env)
        net, exchange = radiation.apply_exchange(net, factors)
        record["exchange"] = {"rays": factors.rays, "standard_error": round(factors.standard_error, 5),
                              "space_share": {k: round(v, 4) for k, v in exchange.space_share.items()},
                              "links": [{"a": a, "b": b, "ea_m2": v} for a, b, v in exchange.links]}
        typed = {frozenset((r.i, r.j)) for r in net.links if r.how != "ray-traced view factors"}
        both = sorted({f"{a}-{b}" for a, b, _ in exchange.links
                       if frozenset((net.index(a), net.index(b))) in typed})
        notes.append(f"ray-traced exchange: {len(exchange.links)} links between nodes whose faces see one another; "
                     f"emission to space cut where faces see other parts")
        if both:
            notes.append(f"nodes with a typed radiative link and ray-traced exchange: {', '.join(both)} -- check the "
                         "typed link does not count the outer faces twice")
    if options.inner_emissivity is not None and thermal is not None:
        net, inner, inner_notes = _inner(prepared, net, thermal, options.inner_emissivity)
        record["inner"], notes = inner, notes + inner_notes
    return net, lit, planet, record, notes


def _arrays_note(fixed: int, driven: list, traced: bool) -> str:
    """What the traced scene holds of the flexible arrays (RT-02, MA-01)."""
    text = f"ray tracing: {fixed} flexible array(s) traced at their initial deflection"
    if driven and traced:
        return text + f"; driven arrays traced at their recorded drive angle: {', '.join(driven)}"
    return text + (f"; driven arrays left out: {', '.join(driven)}" if driven else "")


def _inner(prepared: Prepared, net, thermal, emissivity: float):
    """``(network, record, notes)`` with the inner exchange (RT-04)."""
    from . import library

    model = prepared.spacecraft.model
    materials = library.aged(list(model.materials) if model is not None else [], thermal.environment.age_years)
    net, inner = radiation.inner_exchange(net, prepared.spacecraft, thermal, prepared.geometry, emissivity, materials)
    record = {"inner_emissivity": emissivity, "holders": inner.holders,
              "links": [{"a": a, "b": b, "ea_m2": v} for a, b, v in inner.links],
              "left_out": [{"part": p, "why": why} for p, why in inner.left_out]}
    count = sum(len(v) for v in inner.holders.values())
    notes = [f"inner exchange: {count} part(s) inside {len(inner.holders)} holder(s), {len(inner.links)} links"]
    if inner.assumed:
        notes.append(f"inner exchange: no material emissivity for {', '.join(inner.assumed)}; the wall's "
                     f"{emissivity:g} used")
    if inner.left_out:
        notes.append("inner exchange left out: " + "; ".join(f"{p} ({why})" for p, why in inner.left_out))
    typed = {frozenset((r.i, r.j)) for r in net.links if r.how not in ("inner exchange", "ray-traced view factors")}
    both = sorted({f"{a}-{b}" for a, b, _ in inner.links if frozenset((net.index(a), net.index(b))) in typed})
    if both:
        notes.append(f"nodes with a typed radiative link and inner exchange: {', '.join(both)} -- check the typed "
                     "link does not count the inner radiation twice")
    return net, record, notes


def solve_case(prepared: Prepared, case: thermal_schema.ThermalCaseConfig, size_heaters: bool = True,
               step_check: bool = True, thermal=None, progress: Callable[[str], None] | None = None,
               stored=None) -> results.CaseResult:
    """Solve ``case`` on ``prepared`` (``thermal``: the section to start
    from, the spacecraft's by default). A case flown at its own epoch,
    beta angle or attitude is solved on its own pass (R6). ``stored``
    (``(solver.Solution, sized heater powers)`` of an earlier solve of the
    same case, S6) replaces the solve and the sizing: everything else is
    built again from them, as the solve built it."""
    sc = prepared.spacecraft
    _remesh(prepared, thermal if thermal is not None else sc.thermal)
    env, flown = prepared.environment, None
    if case.flown():
        from . import case_runs

        env, flown = case_runs.fly(prepared, case, progress)
    mean_beta = float(np.mean(np.abs(env.beta_deg)))
    resolved = cases_module.resolve(thermal if thermal is not None else sc.thermal, case, env.central_body, env.band,
                                    mean_beta, prepared.context, f"{sc.name}: case {case.name!r}")
    groups = None
    monitoring.report(monitoring.STAGE, "building the network")
    if prepared.geometry.mesh is not None:
        net, groups = meshed.build_network(sc, resolved.thermal, prepared.geometry)
    else:
        net = network.build(sc, resolved.thermal, prepared.geometry)
    monitoring.report(monitoring.STAGE, f"network: {len(net.names)} nodes")
    options = resolved.thermal.ray_traced()
    lit, planet, ray_record, ray_notes = None, None, {}, []
    if not options.is_default():
        net, lit, planet, ray_record, ray_notes = _ray_traced(prepared, net, env, options, progress,
                                                              resolved.thermal)
    environment_config = resolved.thermal.environment
    solar, albedo, infrared = env.fluxes(environment_config.solar_flux_w_m2, environment_config.albedo,
                                         environment_config.planet_ir_w_m2, environment_config.albedo_model,
                                         shading=lit, planet_shading=planet)
    loads = solver.loads(net, env.time_s, solar, albedo, infrared)
    loads.internal_w, tie_notes = tie_ins.internal_loads(net, sc, prepared.result, env.time_s,
                                                         own_pass=flown is not None)
    profiled, loads.mode, schedule_notes = schedules.scheduled_loads(
        net, sc.name, prepared.result, env.time_s, env.illumination, own_pass=flown is not None,
        run_time_s=prepared.environment.time_s)
    if profiled is not None:  # the profiled dissipations (R7) beside the wheel motors (R14)
        loads.internal_w = profiled if loads.internal_w is None else loads.internal_w + profiled
    tie_notes += schedule_notes
    config = resolved.thermal.solver
    if stored is not None:  # a stored solve shown again (S6): its temperatures, not a new solve
        solution, sized = stored
        size_heaters = False
    else:
        solution, sized = solver.solve(net, loads, config, env.period_s, step_check=step_check), {}
    if size_heaters:
        for heater in net.heaters:
            monitoring.report(monitoring.STAGE, f"sizing heater {heater.name}")
            sized[heater.name] = solver.size_heater(net, loads, config, env.period_s, heater.name)
    notes = list(resolved.notes)
    if flown is not None:
        notes.insert(0, f"flown on its own orbit and attitude pass: {flown.how}; beta {float(np.mean(env.beta_deg)):.1f} "
                        "deg on the pass")
    beta_note = _beta_note(prepared, case, env)
    if beta_note is not None:
        notes.append(beta_note)
    notes.extend(ray_notes)
    notes.extend(tie_notes)
    age_note = _age_note(sc, resolved.thermal.environment.age_years)
    if age_note is not None:
        notes.append(age_note)
    if net.unassigned:
        notes.append(f"faces in no node, left out: {', '.join(net.unassigned[:8])}")
    if groups is not None:
        notes.append(f"meshed: {len(net.names)} nodes, {sum(groups.meshed)} of {len(groups.names)} nodes cut into "
                     "elements")
        solved = results.summarise_meshed(case.name, notes, net, groups, loads, solution, env.period_s, sc.name, sized,
                                          uncertainty_k=resolved.thermal.uncertainty_k(),
                                          mesh=prepared.geometry.mesh)
        solved.solved = solution  # per element: solution is per named node (S6 stores this one)
    else:
        solved = results.summarise(case.name, notes, net, loads, solution, env.period_s, sc.name, sized,
                                   uncertainty_k=resolved.thermal.uncertainty_k())
    solved.flight = {"epoch_utc": _iso(flown.epoch if flown is not None else prepared.scenario.epoch_utc),
                     "own_pass": flown is not None,
                     "attitude": (flown.attitude if flown is not None and flown.attitude else sc.fsw_mode) or "",
                     "beta_min_deg": float(np.min(env.beta_deg)), "beta_max_deg": float(np.max(env.beta_deg))}
    solved.radiation = ray_record
    budget_note, budget_finding = schedules.heater_budget(solved, sc.name, prepared.result, env.period_s)
    if budget_note is not None:
        solved.notes.append(budget_note)
    if budget_finding is not None:
        solved.findings.append(budget_finding)
    solved.sunlight, solved.period_s = (env.time_s, env.illumination), float(env.period_s)
    solved.sensors = tie_ins.sensor_readings(solved, resolved.thermal, sc, prepared.result,
                                             results.orbit_window(solved.time_s, env.period_s),
                                             own_pass=flown is not None)
    return solved


def analyse(scenario, result, sc_name: str, base_dir=None, case_names: list[str] | None = None,
            size_heaters: bool = True, step_check: bool = True,
            progress: Callable[[str], None] | None = None,
            on_case: Callable[[ThermalAnalysis], None] | None = None,
            on_failure: Callable[[str, str], None] | None = None) -> ThermalAnalysis:
    """Solve every case of ``sc_name`` (its section's cases, or nominal,
    hot and cold; ``case_names`` picks some).

    ``on_case`` gets the analysis of the cases solved so far after each
    case (the GUI shows each case as soon as it is done, S1). Without
    ``on_failure``, a case that cannot be solved stops the analysis with
    a :class:`ThermalAnalysisError`; with it, ``on_failure(case, why)`` is
    told and the other cases are still solved (the error is raised only
    when no case could be solved)."""
    prepared = prepare(scenario, result, sc_name, base_dir)
    chosen = cases_module.cases_of(prepared.spacecraft.thermal)
    if case_names:
        unknown = [n for n in case_names if n not in {c.name for c in chosen}]
        if unknown:
            raise ThermalAnalysisError(f"{sc_name}: no case named {', '.join(unknown)} "
                                       f"(cases: {', '.join(c.name for c in chosen)})")
        chosen = [c for c in chosen if c.name in case_names]
    solved, first_error = [], None
    for index, case in enumerate(chosen):
        monitoring.begin_case(case.name, index, len(chosen))
        if progress is not None:
            progress(f"solving the {case.name} case")
        try:
            solved.append(solve_case(prepared, case, size_heaters, step_check, progress=progress))
        except (network.ThermalModelError, cases_module.CaseError, solver.ThermalSolveError, radiation.RadiationError,
                ValueError) as exc:
            error = ThermalAnalysisError(f"{sc_name}: case {case.name!r}: {exc}")
            monitoring.end_case(str(exc), failed=True)
            if on_failure is None:
                raise error from exc
            first_error = first_error or error
            on_failure(case.name, str(exc))
            continue
        monitoring.end_case(f"{case.name} solved")
        if on_case is not None:
            on_case(ThermalAnalysis(prepared, list(solved)))
    if not solved and first_error is not None:
        raise first_error
    return ThermalAnalysis(prepared, solved)
