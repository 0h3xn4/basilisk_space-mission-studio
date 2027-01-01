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
"""SpaceMissionStudio's Python API (the transparency plan, Phase 9b).

The functions here are the stable way to script SpaceMissionStudio: load
and check a scenario, run it, and compute what the app computes from it.
They are the same engine the app and the command line use, so a number
from a script is the number the app shows. ``docs/api.md`` is the
reference, with examples the tests run.

Stability: everything named in :data:`__all__` keeps its name, arguments
and meaning within an :data:`API_VERSION`; a change that breaks a script
raises the version and is listed in the changelog. The objects returned
(``Scenario``, ``ResultSet``, ``EndOfLife``, ``Budget``) are the engine's
own; their documented fields are part of the API, their underscored ones
are not.

Records: :func:`record` turns a lifetime, a budget, a sweep or a trade
into the JSON record the command line's ``--out`` writes (inputs, model,
results with their calculation traces, provenance), and :func:`write`
saves one.

Without Basilisk only :func:`load`, :func:`validate`, :func:`assumptions`,
:func:`compare`, :func:`design_checks`, :func:`power_budget` and
:func:`pointing_budget` work; the others raise ``ImportError``.
"""

from __future__ import annotations

from pathlib import Path

API_VERSION = 1

__all__ = ["API_VERSION", "template", "load", "validate", "assumptions", "run", "summary", "ground_link_description",
           "ground_link_files", "cfs_description", "cfs_files", "cfs_status", "cfs_send", "cfs_start_plan", "lifetime", "budget",
           "launch_delays", "altitude_trade", "monte_carlo", "monte_carlo_case", "compare", "design_checks", "power_budget", "pointing_budget",
           "budget_report",
           "model_analyses",
           "reentry",
           "thermal", "thermal_model", "thermal_sweep", "thermal_sensitivity", "thermal_monte_carlo",
           "plan_opportunities", "plan_schedule", "plan_fly", "plan_verify", "plan_export", "plan_load",
           "plan_replan", "plan_robustness", "plan_compare", "record",
           "write"]


def template(name: str) -> Path:
    """The path of a template shipped with SpaceMissionStudio, by its file
    name with or without ``.json`` (``"22_starter_first_leo_satellite"``).

    :raises FileNotFoundError: no such template.
    """
    folder = Path(__file__).resolve().parent / "scenarios" / "templates"
    path = folder / (name if name.endswith(".json") else f"{name}.json")
    if not path.is_file():
        raise FileNotFoundError(f"no template {name!r} in {folder}")
    return path


def load(path) -> object:
    """The scenario in the file at ``path`` (a ``schema.scenario.Scenario``),
    validated, with its project configuration file attached.

    :param path: a scenario JSON file.
    :raises ScenarioValidationError: the file cannot be read or is not a
        valid scenario; the message names the field.
    """
    from .schema import load_scenario

    return load_scenario(Path(path))


def validate(scenario) -> list[str]:
    """Check ``scenario`` and return the pre-run warnings (the app's "to
    check": each a ``engine.findings.Finding`` with its rule id).

    :raises ScenarioValidationError: the scenario cannot run as it is.
    """
    from .engine.scenario_checks import scenario_warnings

    scenario.validate()
    return scenario_warnings(scenario)


def assumptions(scenario=None) -> dict:
    """Every named parameter (the rules, margins and models the analyses
    use) with the value in effect for ``scenario``: ``{name: value}``.
    ``config.registry`` gives each one's unit, source and rationale."""
    from .config import registry

    return {parameter.name: registry.value(parameter.name, scenario) for parameter in registry.parameters()}


def run(scenario, out_dir=None, allow_scripts: bool = False, ground_link=None, cfs=None):
    """Run ``scenario`` (its Mission Sequence when it has one) and return the
    results (``engine.results.ResultSet``, with ``provenance`` and
    ``warnings``). With ``out_dir``, also write one CSV per series and
    ``provenance.json`` there, as ``spacemissionstudio run`` does.

    :param allow_scripts: run the scenario's script blocks (they are Python
        code from the scenario file: only for files you trust).
    :param ground_link: a ``ground_link.session.LinkSettings``: the run sends
        its telemetry to a ground tool on this computer
        (:func:`ground_link_files` writes the files the tool needs).
        ``result.ground_link`` then tells what each link did.
    :param cfs: a ``cfs.session.CfsLink``: the run is on the Software Bus of
        a NASA cFS on this computer, and goes at real time. With ``out_dir``
        it writes its messages there. ``CfsLink(repeat=...)`` takes this
        file: the run then needs no cFS, and gives the same results.
        ``result.cfs`` then tells what the link did.
    :raises CfsError: the run cannot have cFS; the text says why.
    :raises GroundLinkError: the ground link cannot start: its part in C++ is
        not in this installation, the port is in use, or no ground tool
        connected in time.
    """
    from contextlib import nullcontext
    from dataclasses import replace

    link_session, cfs_session = nullcontext(), nullcontext()
    if cfs is not None:
        from .cfs.session import CfsSession

        if out_dir is not None and cfs.record_dir is None:
            cfs = replace(cfs, record_dir=str(out_dir))
        cfs_session = CfsSession(cfs, scenario)
    if ground_link is not None:
        from .ground_link.session import GroundLinkSession

        link_session = GroundLinkSession(ground_link)
    with cfs_session as on_bus, link_session as session:
        return _run(scenario, out_dir, allow_scripts, session, on_bus)


def _run(scenario, out_dir, allow_scripts: bool, session, on_bus):
    from .engine.service import SimulationService
    from .schema.command import runs_sequence

    service = SimulationService(scenario, journal=True)  # the lineage's configured_by (TR-99)
    service.ground_link, service.cfs = session, on_bus
    if runs_sequence(scenario.mission_sequence):
        from .engine.mission_engine import MissionEngine

        result, _summary = MissionEngine(scenario, service=service, allow_scripts=allow_scripts).run()
    else:
        result = service.run()
    if out_dir is not None:
        result.export_csv(out_dir)
    return result


def ground_link_description(scenario, base_dir=None, programs=None) -> list:
    """The packets that a run of ``scenario`` sends over the ground link: a
    ``ground_link.model.Description`` for each spacecraft, with ``packets``,
    their ``values``, units and limits, and ``commands``.

    :param base_dir: the folder of the scenario file, for files it names.
    :param programs: ``{spacecraft: program}`` for a SIL run: each program is
        started, asked which commands it takes, and ended.
    """
    from .ground_link.description import descriptions_of

    return descriptions_of(scenario, str(base_dir) if base_dir is not None else None, programs)


def ground_link_files(scenario, folder, ground_link=None, base_dir=None, programs=None, tool=None) -> list[Path]:
    """Write the files a ground tool needs into ``folder``: for each
    spacecraft a folder with ``ground_link.xtce.xml`` (XTCE 1.2) and a page of
    text. Returns their paths.

    :param ground_link: the ``ground_link.session.LinkSettings`` of the run,
        for the page of text.
    :param base_dir: the folder of the scenario file, for files it names.
    :param programs: ``{spacecraft: program}`` for a SIL run: each program is
        started, asked which commands it takes, and ended.
    :param tool: also write the files of this ground tool, into a folder with
        its name: ``"yamcs"``, ``"ait"`` or that of a plugin.
    """
    from .ground_link.files import write_files

    return write_files(scenario, folder, ground_link, str(base_dir) if base_dir is not None else None, programs, tool)


def cfs_description(scenario, spacecraft=None, base_dir=None, program=None):
    """What a run of ``scenario`` has for NASA cFS: its messages with their
    IDs, the parameters, the modes and the commands
    (``cfs.flight_software.FlightSoftware``). ``program``: for a SIL run, the
    flight software program; it is started and asked which commands it takes."""
    from .cfs.describe import describe

    return describe(scenario, spacecraft, str(base_dir) if base_dir is not None else None, program)


def cfs_files(scenario, folder, spacecraft=None, base_dir=None, program=None, plan=None) -> list[Path]:
    """Write what a NASA cFS needs for a run of ``scenario`` into
    ``folder``: the change of its schedule table, C headers, the XTCE file,
    the lists of commands and parameters, and the steps. Returns the paths
    (``cfs.files.write_files``). ``program``: as in
    :func:`cfs_description`. ``plan``: a plan of :func:`plan_schedule` or
    :func:`plan_load`, whose command schedule becomes stored commands of the
    app SC. The mode changes of the scenario become limits of the app LC."""
    from .cfs.files import write_files

    return write_files(scenario, folder, spacecraft, str(base_dir) if base_dir is not None else None, program, plan)


def cfs_status(cfs=None):
    """Whether a cFS answers on this computer, its version and how quick it
    is (``cfs.control.CfsStatus``). ``cfs``: a ``cfs.session.CfsLink`` with
    other ports."""
    from .cfs.describe import status

    return status(cfs)


def cfs_send(command: str, *arguments: float, cfs=None) -> None:
    """Send a command of the adapter through cFS to the run that is
    connected, for example ``cfs_send("SET_WHEEL_AVAILABLE", 1, 0)``. The run
    tells its result as an event."""
    from .cfs.describe import send

    send(command, list(arguments), cfs)


def cfs_start_plan(cfs=None) -> None:
    """The app SC of cFS loads the stored commands of the plan and starts
    them, during a run. With ``start_plan`` of a ``cfs.session.CfsLink`` this
    is done with the start of the run."""
    from .cfs.describe import start_plan

    start_plan(cfs)


def summary(result) -> list:
    """The run's headline figures (Results > Overview): a list of
    ``engine.run_summary.Figure`` with ``label``, ``value``, ``unit`` and
    ``trace``, how it was computed."""
    from .engine import events, run_summary

    return run_summary.summarize(result, events.extract_events(result))


def _spacecraft(scenario, name):
    return name or scenario.spacecraft[0].name


def lifetime(scenario, spacecraft: str | None = None, result=None, **options):
    """The orbital lifetime (End of Life): ``engine.lifetime.EndOfLife``,
    with ``lifetime.reentry_utc``, the disposal rules and ``traces``.

    :param spacecraft: its name (default: the first).
    :param result: a run's results: start from its end, with the
        propellant left; None: from the scenario's start.
    :param options: ``engine.lifetime.end_of_life``'s: ``deorbit_perigee_km``,
        ``max_years``, ``forecast_percentile``, ``drag_coeff``,
        ``propellant_kg``.
    """
    from .engine import lifetime as engine_lifetime

    return engine_lifetime.end_of_life(scenario, _spacecraft(scenario, spacecraft), result, **options)


def budget(scenario, spacecraft: str | None = None, result=None):
    """The delta-V and propellant budget (ESA AD10): ``engine.propellant_budget.Budget``,
    its ``rows``, totals, notes and ``traces``. ``result``: the run whose
    orbit control and formation keeping it takes."""
    from .engine import propellant_budget

    return propellant_budget.compute_budget(scenario, _spacecraft(scenario, spacecraft), result)


def launch_delays(scenario, spacecraft: str | None = None, result=None):
    """The budget for the planned launch and up to five years late (AD10
    Sec. 5.5): ``engine.propellant_budget.LaunchDelaySweep``, its ``cases``
    and the ``worst``."""
    from .engine import propellant_budget

    return propellant_budget.launch_delay_sweep(scenario, _spacecraft(scenario, spacecraft), result)


def altitude_trade(scenario, spacecraft: str | None = None, altitudes_km=None, result=None):
    """The launch-delay sweep at each altitude [km] (default: five around
    the spacecraft's own), against the tank:
    ``engine.propellant_budget.AltitudeTrade``."""
    from .engine import propellant_budget

    return propellant_budget.altitude_trade(scenario, _spacecraft(scenario, spacecraft), altitudes_km, result)


def monte_carlo(scenario, archive_dir, allow_scripts: bool = False, overwrite: bool = False):
    """Run the scenario's Monte Carlo batch into ``archive_dir`` and return
    its results (``engine.monte_carlo_results.MonteCarloBatch``: each run's
    end state, the spread with its statistic); the folder also holds the
    batch's provenance, ``archive.provenance.json``.

    :raises MonteCarloError: the scenario has no batch, or it cannot run.
    """
    from .engine import monte_carlo_results
    from .engine.monte_carlo import MonteCarloError, run_monte_carlo

    if scenario.monte_carlo is None:
        raise MonteCarloError("the scenario has no Monte Carlo batch (monte_carlo)")
    run_monte_carlo(scenario, scenario.monte_carlo, archive_dir, allow_scripts=allow_scripts, overwrite=overwrite)
    return monte_carlo_results.load(archive_dir)


def monte_carlo_case(scenario, archive_dir, case: int, out_dir=None, allow_scripts: bool = False):
    """Run case ``case`` of the batch in ``archive_dir`` again, as a plain
    run with the same draws and seeds, and return its results
    (``engine.results.ResultSet``, every series, its ``provenance`` naming
    the batch in ``monte_carlo_case``). With ``out_dir``, also write one CSV
    per series and ``provenance.json`` there, as :func:`run` does.

    :raises MonteCarloCaseRefused: the scenario changed since the batch
        (the message names both SHA-256 hashes), or the batch has no such
        case.
    """
    from .engine.monte_carlo import replay_case

    result, _summary = replay_case(scenario, archive_dir, case, allow_scripts=allow_scripts)
    if out_dir is not None:
        result.export_csv(out_dir)
    return result


def compare(a_scenario, a_result, b_scenario, b_result):
    """Two runs side by side (Results > Compare):
    ``engine.run_comparison.Comparison`` with the scenario differences,
    the headline figures and the events; ``.to_dict()`` for JSON. Each
    scenario is a ``Scenario`` or its ``to_dict()``."""
    from .engine import run_comparison

    def as_dict(scenario):
        return scenario if isinstance(scenario, dict) else scenario.to_dict()

    return run_comparison.compare(as_dict(a_scenario), a_result, as_dict(b_scenario), b_result)


def design_checks(scenario, spacecraft: str | None = None, samples: int | None = None, base_dir=None):
    """The static design checks of a spacecraft's 3D model:
    ``analyses.design_checks.DesignReport`` with ``fov`` (field-of-view
    obstruction), ``authority`` (thruster torque arms and authority),
    ``plumes``, ``mass`` (the mass budget with maturity margins) and
    ``launcher`` (the stowed configuration against the envelope), and
    ``findings()``. Needs no Basilisk.

    :param samples: rays per cone (default: the spacecraft's
        ``model_analyses.samples``, else 256).
    :param base_dir: the folder relative mesh paths are read from (the
        scenario file's).
    """
    from .analyses import common, design_checks as checks

    return checks.design_checks(common.spacecraft(scenario, spacecraft), samples=samples, base_dir=base_dir)


def power_budget(scenario, spacecraft: str | None = None):
    """The static power budget of a spacecraft's ``budgets`` section per
    system mode: ``analyses.power_budget.PowerBudget`` with ``modes`` (each
    with its rows, subsystems, buses, ``average`` and ``peak`` flows; None
    for unknown, never 0), ``inputs`` (the numbers used, with their
    sources), ``findings``, ``duty_cycle_average()`` and the export rows.
    Empty for a spacecraft without the section. Needs no Basilisk.
    """
    from .analyses import common, power_budget as budget

    return budget.power_budget(common.spacecraft(scenario, spacecraft))


def pointing_budget(scenario, spacecraft: str | None = None):
    """The pointing error budget of a spacecraft's ``budgets.pointing``
    section: ``engine.pointing_budget.PointingBudget`` with ``results``
    (per requirement its value at the requirement's probability, its limit
    and margin in radians, its status, the contributors that enter it with
    their share; None for "TBD", never 0) and ``rows()`` / ``term_rows()``
    in arcsec. Empty for a spacecraft without the section. Needs no
    Basilisk.
    """
    from .analyses import common
    from .engine import pointing_budget as budget

    return budget.pointing_budget(common.spacecraft(scenario, spacecraft))


def budget_report(scenario, path, spacecraft: str | None = None):
    """Write the mass, power, pointing and link budgets of every spacecraft
    (or of ``spacecraft``) to ``path``, as CSV, Markdown or PDF by its
    ending (``.csv``, ``.md``, ``.pdf``); returns the path. The figures are
    those of :func:`power_budget`, :func:`pointing_budget`, the mass budget
    of :func:`design_checks` and the link budget at each station's minimum
    elevation. Needs no Basilisk; a PDF needs PySide6.
    """
    from .analyses import budget_report as report

    return report.write(report.build(scenario, spacecraft), path)


def model_analyses(scenario, result, spacecraft: str | None = None, base_dir=None):
    """A run's model analyses for a spacecraft with ``model_analyses`` set:
    ``analyses.run_analyses.RunReport`` with the ``disturbances`` budget
    (``findings()`` for undersized wheels or magnetorquers) and the blinding,
    obstruction, shading, exposure and brightness tables; ``result`` is the
    run (:func:`run`), whose series hold the analyses; ``base_dir`` resolves
    the model's relative mesh paths (default: the scenario file's folder)."""
    from .analyses import common, run_analyses

    return run_analyses.report(result, scenario, common.spacecraft(scenario, spacecraft), base_dir)


def thermal(scenario, result, spacecraft: str | None = None, cases: list[str] | None = None, base_dir=None,
            size_heaters: bool = True):
    """The thermal analysis of a spacecraft with a ``thermal`` section,
    after a run: ``thermal.analysis.ThermalAnalysis`` with one
    ``CaseResult`` per case (temperatures, heat flows, the summary against
    the limits, heaters with their sized power, radiators, limit events,
    energy balance), solved on ``result``'s recorded states. ``cases``
    picks cases by name (default: the section's, or nominal, hot and cold).
    """
    from .thermal import analysis

    return analysis.analyse(scenario, result, _spacecraft(scenario, spacecraft), base_dir, cases,
                            size_heaters=size_heaters)


def thermal_model(scenario, spacecraft: str | None = None, base_dir=None, element_size_m: float | str = "auto"):
    """A starting thermal model built from a spacecraft's 3D model (one
    node per part, contact conductors): ``thermal.generate.Generated``
    with ``thermal`` (a ``ThermalConfig`` to set as ``spacecraft.thermal``)
    and ``notes``. Every node is meshed into elements of ``element_size_m``
    [m] (``"auto"``: suggested from the model's size; decision TM-09). In a
    model of more than 40 parts, each group of the parts outside the surface
    model is one node without a mesh (decision SM-6)."""
    if element_size_m is None:
        raise ValueError("a generated thermal model is always meshed: give an element size or \"auto\"")
    from .thermal import generate

    sc = next(s for s in scenario.spacecraft if s.name == _spacecraft(scenario, spacecraft))
    return generate.generate(sc, base_dir, element_size_m=element_size_m)


def _thermal_case(scenario, result, spacecraft, case, base_dir):
    from .thermal import analysis, cases as thermal_cases

    prepared = analysis.prepare(scenario, result, _spacecraft(scenario, spacecraft), base_dir)
    cases = {c.name: c for c in thermal_cases.cases_of(prepared.spacecraft.thermal)}
    chosen = cases.get(case)
    if chosen is None:
        raise ValueError(f"no thermal case named {case!r} (cases: {', '.join(cases)})")
    return prepared, chosen


def thermal_sweep(scenario, result, path: str, values: list[float], spacecraft: str | None = None,
                  case: str = "nominal", base_dir=None):
    """A thermal case solved at each of ``values`` of the parameter
    ``path`` (``faces[radiator].absorptance``...), on ``result``'s run:
    a list of ``thermal.sweeps.SweepPoint`` (the value and every node's
    summary). Nothing is rerun in Basilisk."""
    from .thermal import sweeps

    prepared, chosen = _thermal_case(scenario, result, spacecraft, case, base_dir)
    return sweeps.sweep(prepared, chosen, path, list(values))


def thermal_sensitivity(scenario, result, paths: list[str] | None = None, relative: float = 0.1,
                        spacecraft: str | None = None, case: str = "nominal", base_dir=None):
    """One-at-a-time sensitivity of a thermal case: each parameter of
    ``paths`` (default: every face's optics, conductances, dissipation and
    heater power, sunlight and infrared) moved up and down by ``relative``
    of its value. Returns ``(rows, notes)``: ``thermal.sweeps.Sensitivity``
    rows ranked by their largest effect, and the parameters left out."""
    from .thermal import sweeps

    prepared, chosen = _thermal_case(scenario, result, spacecraft, case, base_dir)
    return sweeps.sensitivity(prepared, chosen, paths, relative)


def thermal_monte_carlo(scenario, result, spacecraft: str | None = None, folder=None, base_dir=None):
    """The thermal Monte Carlo the spacecraft's ``thermal.monte_carlo``
    sets, on ``result``'s run: an ``engine.monte_carlo_results.MonteCarloBatch``
    of kind ``thermal``; saved in ``folder`` when given, where the Monte
    Carlo view opens it. The same seed gives the same draws."""
    from .engine import monte_carlo_results
    from .thermal import analysis, sweeps

    prepared = analysis.prepare(scenario, result, _spacecraft(scenario, spacecraft), base_dir)
    config = prepared.spacecraft.thermal.monte_carlo
    if config is None:
        raise ValueError(f"{prepared.spacecraft.name}'s thermal model has no monte_carlo section")
    batch = sweeps.monte_carlo(prepared, config)
    if folder is not None:
        monte_carlo_results.save(batch, folder)
    return batch


def plan_opportunities(scenario, result=None):
    """The geometry and the opportunities of the scenario's ``operations``
    section: ``operations.analysis.Planning`` with ``geometry`` and
    ``opportunities`` (target windows with their geometry, station passes
    with AOS/LOS and predicted margin, eclipses). From ``result`` when a
    run is given, else as the section's ``geometry.source`` says."""
    from .operations import analysis

    return analysis.prepare(scenario, result)


def plan_schedule(scenario, result=None):
    """A plan for the scenario's ``operations`` section: the
    ``operations.analysis.Planning`` with its ``plan``
    (``operations.plan.Plan``: activities, unscheduled requests with their
    reasons, resource profiles, score, provenance). The same inputs and
    seed give the same plan."""
    from .operations import analysis

    return analysis.plan(scenario, result)


def plan_fly(scenario, plan):
    """Fly ``plan`` in the simulation (the plan executor in place of each
    planned spacecraft's guidance): the run's ``ResultSet``, with the
    ``<spacecraft>.plan.*`` series."""
    from .operations import analysis

    return analysis.fly(scenario, plan)


def plan_verify(scenario, plan, result=None):
    """The plan against the simulation: ``(operations.verify.Verification,
    result)``; flies the plan first unless ``result`` is a run that flew
    it."""
    from .operations import analysis, verify

    result = analysis.fly(scenario, plan) if result is None else result
    return verify.check(scenario, plan, result), result


def plan_export(planning, folder, verification=None) -> list:
    """Every operations product of ``planning``'s plan into ``folder``:
    passes (CSV, iCalendar), activities (CSV, JSON), the command schedule
    (JSON, CSV), station pointing predictions (CSV), OEM and AEM per
    spacecraft, the report. Returns the paths."""
    from .operations import exports

    return exports.write_all(folder, planning, verification=verification)


def plan_replan(scenario, plan, from_utc: str, events=None, result=None):
    """Replan from ``from_utc``: activities starting before it are kept,
    the scenario's ``what_if`` events (or ``events``) applied; returns the
    ``Planning`` with the new ``plan``."""
    from .operations import whatif

    return whatif.replan(scenario, plan, from_utc, events, result)


def plan_robustness(scenario, plan, runs: int = 20, seed: int = 0, result=None, **settings):
    """A seeded robustness batch of ``plan`` (lost passes, link margin
    offset, slew time, initial battery; ``settings`` as
    ``operations.robustness.run``): ``(draws, batch)``, the batch an
    ``engine.monte_carlo_results.MonteCarloBatch`` of kind ``operations``."""
    from .operations import robustness

    return robustness.robustness(scenario, plan, runs, seed, result, **settings)


def plan_compare(a, b) -> dict:
    """Two plans side by side (requests held by each, per spacecraft
    activity counts, contact time, lowest state of charge, data lost)."""
    from .operations import robustness

    return robustness.compare(a, b)


def plan_load(path):
    """A plan file (``operations.plan.Plan``)."""
    from .operations.plan import Plan

    return Plan.load(path)


def reentry(scenario, spacecraft: str | None = None, population_density_per_km2: float | None = None,
            base_dir=None):
    """The preliminary re-entry casualty estimate of a spacecraft's 3D
    model: ``analyses.reentry.ReentryEstimate`` (each part's fate, the
    casualty area, and with a population density the risk against
    1:10,000). A preliminary estimate, not a substitute for DAS."""
    from .analyses import common, reentry as estimate

    return estimate.reentry_estimate(common.spacecraft(scenario, spacecraft), base_dir, population_density_per_km2,
                                     scenario)


def record(scenario, analysis, spacecraft: str | None = None, result=None) -> dict:
    """The JSON record of ``analysis`` (an ``EndOfLife``, a ``Budget``, a
    ``LaunchDelaySweep``, an ``AltitudeTrade``, a ``DesignReport``, a ``RunReport`` or a
    ``ReentryEstimate`` computed for ``scenario``),
    as ``--out`` writes it: inputs, model, results with their traces,
    notes and provenance. ``result``: the run it took its inputs from."""
    from .engine import analysis_records, lifetime as engine_lifetime, propellant_budget

    name = _spacecraft(scenario, spacecraft)
    if isinstance(analysis, engine_lifetime.EndOfLife):
        options = analysis.options
        return analysis_records.lifetime_record(scenario, name, analysis, options["max_years"],
                                                options["forecast_percentile"], options["drag_coeff"],
                                                options["deorbit_perigee_km"], options.get("propellant_kg"))
    if isinstance(analysis, propellant_budget.Budget):
        return analysis_records.budget_record(scenario, name, analysis, result)
    if isinstance(analysis, propellant_budget.LaunchDelaySweep):
        return analysis_records.sweep_record(scenario, name, analysis, result)
    if isinstance(analysis, propellant_budget.AltitudeTrade):
        return analysis_records.trade_record(scenario, name, analysis, result)
    from .analyses import design_checks as checks, records as analysis_tables

    if isinstance(analysis, checks.DesignReport):
        return analysis_tables.design_record(scenario, analysis)
    from .analyses import reentry as reentry_module, run_analyses

    if isinstance(analysis, run_analyses.RunReport):
        return analysis_tables.run_record(scenario, analysis, result)
    if isinstance(analysis, reentry_module.ReentryEstimate):
        return analysis_tables.reentry_record(scenario, analysis)
    raise TypeError(f"no record for a {type(analysis).__name__}")


def write(path, data: dict) -> Path:
    """Write a :func:`record` (or a :func:`compare`'s ``to_dict()``) as JSON
    to ``path``; returns the path."""
    from .engine import analysis_records

    return analysis_records.write(Path(path), data)
