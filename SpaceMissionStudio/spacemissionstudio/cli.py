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

r"""Batch/headless CLI, separate from the interactive GUI -- and built on
exactly the same ``schema``/``engine`` layer the GUI uses, nothing
duplicated. This is also the architectural proof that the "decoupled from
the sim engine via a clean API/service layer" goal actually held: every
command below is a thin wrapper over ``schema.load_scenario()``,
``engine.service.SimulationService``, ``engine.kernels``, and
``engine.spaceweather`` -- the exact same calls
``gui.main_window.MainWindow`` makes.

``run`` dispatches on ``scenario.mission_sequence``: a non-empty one is
executed via ``engine.mission_engine.MissionEngine`` (propagate/maneuver/
.../script_block commands drive the simulation, and a Command Summary CSV
is written alongside the usual per-series ones if any ``report`` commands
ran) instead of a single ``SimulationService.run()`` call. The GUI's run
worker makes the same choice; a scenario with no mission_sequence runs
for ``sim_settings.duration_days``.

Commands that don't need Basilisk (such as ``validate``) work without a
Basilisk build; commands that do (such as ``run``, ``monte-carlo`` and
``kernels-status``) import it lazily and report a clear, specific error
instead of an ``ImportError`` traceback if it's missing -- see each command
function's own lazy import.

Usage::

    spacemissionstudio validate scenario.json
    spacemissionstudio run scenario.json --out-dir results/
    spacemissionstudio pipeline scenario.json --format dot
    spacemissionstudio export-script scenario.json --out scenario.py
    spacemissionstudio import-script scenario.py scenario.json --dry-run
    spacemissionstudio monte-carlo scenario.json --archive-dir mc_results/
    spacemissionstudio monte-carlo scenario.json --archive-dir mc_results/ --case 7 --out-dir case7/
    spacemissionstudio monte-carlo scenario.json --archive-dir mc_results/ --runs 200 --report report.md
    spacemissionstudio monte-carlo --summarize mc_results/ --csv runs.csv --report report.json
    spacemissionstudio kernels-status
    spacemissionstudio spaceweather-resolve scenario.json
    spacemissionstudio generate-constellation template.json --out constellation.json \
        --total-satellites 12 --planes 3 --phasing-factor 1 --altitude-km 780 --inclination-deg 86.4
    spacemissionstudio generate-phasing-formation chief_only.json --out formation.json \
        --chief chief-1 --follower-name follower-1 --along-track-km 50
    spacemissionstudio generate-roe-formation chief_only.json --out helix.json \
        --chief chief-1 --follower-name follower-1 --safe 0,300,300
    spacemissionstudio model scenario.json --spacecraft sat-1 --apply
    spacemissionstudio gui
    spacemissionstudio --version
"""

from __future__ import annotations

import argparse
import dataclasses
import logging
import signal
import sys
import traceback
from datetime import timedelta
from pathlib import Path

from .schema.epochs import parse_epoch_utc
from . import __version__, ccsds_files, dependencies, network
# The scenario as run, beside its results (transparency audit, Phase 2a); tests read it here.
from .engine.run_folder import SCENARIO_AS_RUN  # noqa: F401
from .logging_setup import configure_logging, get_log_file_path
from .schema import ScenarioValidationError, load_scenario
from .schema.command import runs_sequence, script_blocks
from .schema import overrides as overrides_schema
from .schema.migrations import RETIRED_STEP
from .schema.scenario import PHASING_CONTROL_LAWS, ROE_CONTROL_LAWS
# The command groups (audit CQ-08); the parser below names their commands,
# and tests and scripts reach them here.
from .commands.analyses import (cmd_budget, cmd_control_margins, cmd_controller_test, cmd_lifetime, cmd_link_budget,
                                cmd_radiation_belts, cmd_radiation_dose, cmd_reentry)
from .commands.design import cmd_budgets, cmd_check_design, cmd_model, cmd_model_analyses, cmd_thermal, cmd_wheel_jitter
from .commands.firmware import add_fil_command
from .commands.generators import cmd_generate_constellation, cmd_generate_phasing_formation, cmd_generate_roe_formation
from .commands.monte_carlo import _monte_carlo_processes_arg, _monte_carlo_runs_arg, cmd_monte_carlo
from .commands.orbit_design import add_orbit_design_command
from .commands.orbit_knowledge import add_orbit_knowledge_command
from .commands.coverage import add_coverage_command
from .commands.contact import add_contact_command
from .commands.ground_link import add_ground_link_command, add_link_arguments, session_of
from .commands.payloads import add_payloads_command
from .commands.cfs import add_cfs_arguments, add_cfs_command, cfs_session_of
from .commands.sun_outages import add_sun_outages_command
from .commands.tle_from_run import add_make_tle_command
from .commands.planning import cmd_plan
from .commands.sweep import add_sweep_command, cmd_sweep  # noqa: F401 -- cmd_sweep re-exported with the other commands
from .commands.solve import add_solve_command, cmd_solve  # noqa: F401 -- cmd_solve re-exported with the other commands
from .commands.views import _seconds_arg, _size_arg, cmd_snapshot
from .commands.support import (EXIT_CHECK_FAILED, EXIT_INTERNAL_ERROR, EXIT_RESULTS_AFFECTED,  # noqa: F401
                               _bounded_int, _Compared, _compared, _copy_own_files, _finite_float_arg, _load_hashed,
                               _output_folder_error, _print_table, _print_run_warnings, _run_or_file, _save,
                               _saved_runs, _write_run_outputs)


def cmd_validate(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario, explain=getattr(args, "explain", False))
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    # The plausibility checks the GUI shows while editing (perigee below
    # the ground, an unusable TLE, no pass, data that does not cover the
    # run): warnings, the exit status stays 0 (audit L11). An initial state
    # that cannot be flown (inside the Earth, below its surface, escaping:
    # engine.findings.NOT_FLYABLE_RULES) is an error, exit status 5 (audit
    # 2026-12 HF-01; the run itself still runs it).
    from .engine import scenario_checks
    from .engine.findings import explanation_lines, not_flyable

    base_dir = args.scenario.resolve().parent  # resolves a 3D model's relative mesh paths
    warnings = (scenario_checks.plausibility_warnings(scenario, base_dir=base_dir)
                + scenario_checks.scenario_warnings(scenario))
    errors = not_flyable(warnings)
    print(f"{'CHECK FAILED' if errors else 'OK'}: {scenario.name!r} -- {len(scenario.spacecraft)} spacecraft, "
          f"schema version {scenario.schema_version}, epoch {scenario.epoch_utc}")
    configuration = scenario.configuration
    if configuration is not None:
        print(f"CONFIG: {scenario.config_file} changes {len(configuration.overrides)} parameter(s); "
              f"'spacemissionstudio assumptions {args.scenario}' lists them")
    # An older file is brought up to date as it loads; say what that changed
    # (transparency audit, Phase 2c: the migrations were silent).
    # Fields this version no longer has are summed up in one line: they
    # change nothing the file describes.
    retired = 0
    for change in file_record["scenario_file_migrations"]:
        if change["step"] == RETIRED_STEP:
            retired += 1
            continue
        before = repr(change["before"]) if "before" in change else "(not set)"
        after = repr(change["after"]) if "after" in change else "(removed)"
        print(f"MIGRATED: schema {change['step']}: {change['path']} {before} -> {after}")
    if retired:
        print(f"MIGRATED: schema {RETIRED_STEP}: {retired} field(s) this version no longer uses removed")
    blocks = script_blocks(scenario.mission_sequence)
    if blocks:
        print(f"NOTE: {len(blocks)} script_block(s) ({', '.join(path for path, _ in blocks)}) run unrestricted "
              "Python; 'run' and 'monte-carlo' need --allow-scripts to run them")
    plugin_code = overrides_schema.consent_text(getattr(scenario, "overrides", None))
    if plugin_code:  # decision OV-13
        print(f"NOTE: the module override(s) {plugin_code} run an installed plugin's Python; 'run' and "
              "'monte-carlo' need --allow-scripts to run them")
    for warning in warnings:
        print(f"{'ERROR' if any(warning is e for e in errors) else 'WARNING'}: {warning}")
        if getattr(args, "explain", False):  # the rule behind it (engine.findings)
            for line in explanation_lines(warning):
                print(f"  {line}")
    return EXIT_CHECK_FAILED if errors else 0


def _run_argument_error(scenario, args: argparse.Namespace):
    """Why ``run`` cannot start with these arguments, or None. A scenario
    with script blocks needs --allow-scripts: a scenario file must not run
    code without the user knowing (SRS-S-03)."""
    blocks = script_blocks(scenario.mission_sequence)
    if blocks and not args.allow_scripts:
        return (f"{len(blocks)} script_block(s) ({', '.join(path for path, _ in blocks)}) run unrestricted "
                "Python from the scenario file. Read the code first, then pass --allow-scripts to run it.")
    plugin_code = overrides_schema.consent_text(getattr(scenario, "overrides", None))
    if plugin_code and not args.allow_scripts:  # decision OV-13
        return (f"the module override(s) {plugin_code} run an installed plugin's Python in the simulation. "
                "Check the plugin first, then pass --allow-scripts to run it.")
    return None


def _run_service(scenario, service, allow_scripts: bool):
    """The run's results, and the summary of its Mission Sequence (None without one)."""
    if not runs_sequence(scenario.mission_sequence):
        return service.run(), None
    # A non-empty mission_sequence takes over how far/how the sim actually runs (propagate/maneuver/... commands
    # drive ConfigureStopTime()/ExecuteSimulation(), not a single duration_days-long run()): engine/mission_engine.py.
    from .engine.mission_engine import MissionEngine

    print(f"Executing mission_sequence ({len(scenario.mission_sequence)} top-level command(s))...")
    return MissionEngine(scenario, service=service, allow_scripts=allow_scripts).run()


def cmd_run(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded

    argument_error = _run_argument_error(scenario, args)
    if argument_error:
        print(f"ERROR: {argument_error}", file=sys.stderr)
        return 1

    try:
        from .engine.service import SimulationService
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    version_note = dependencies.basilisk_check()
    if version_note:
        print(f"WARNING: {version_note}", file=sys.stderr)

    folder_error = _output_folder_error(args.out_dir)
    if folder_error:
        print(f"ERROR: {folder_error}", file=sys.stderr)
        return 3

    print(f"Running {scenario.name!r} ({len(scenario.spacecraft)} spacecraft, "
          f"{scenario.sim_settings.duration_days:g} day(s), {scenario.run_integrator()})...")
    # With the build journal: trace.json's lineage takes configured_by from it (TR-99).
    service = SimulationService(scenario, model_base_dir=str(args.scenario.resolve().parent), journal=True)
    try:
        with cfs_session_of(args, scenario, args.out_dir) as service.cfs, session_of(args, scenario, args.out_dir) as service.ground_link:
            result, command_summary = _run_service(scenario, service, args.allow_scripts)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message, not a bare traceback
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    if result.provenance is not None:  # the file as read, before migration (transparency audit, Phase 2b)
        result.provenance = dataclasses.replace(result.provenance, **file_record)

    try:
        _write_run_outputs(args, scenario, result, command_summary)
        if args.bundle:
            from . import reproduction

            manifest = reproduction.write_bundle(args.out_dir, scenario, result, args.scenario.resolve().parent)
            print(f"  reproduction bundle: {manifest} (check it with 'spacemissionstudio reproduce "
                  f"{args.out_dir} --out-dir DIR')")
    except (OSError, ValueError) as exc:  # a write that failed, or a path refused by results.output_path
        print(f"ERROR: could not write the results to {args.out_dir}: {exc}", file=sys.stderr)
        return 3

    if any(sc.station_keeping is not None for sc in scenario.spacecraft):
        print("Station-keeping summary:")
        _print_station_keeping_summary(scenario, result)
    if any(sc.constant_thrust is not None for sc in scenario.spacecraft):
        print("Constant-thrust summary:")
        _print_constant_thrust_summary(scenario, result)
    status = _save_to_run_store(args.store, scenario, result, args.scenario) if args.save else 0
    from .engine.findings import results_affected

    affected = results_affected(result.warnings)
    if affected and status == 0:
        print(f"RESULTS AFFECTED: {affected[0]}" + (f" (and {len(affected) - 1} more)" if len(affected) > 1 else "")
              + f"; exit status {EXIT_RESULTS_AFFECTED}", file=sys.stderr)
        return EXIT_RESULTS_AFFECTED
    return status


def cmd_pipeline(args: argparse.Namespace) -> int:
    """Build the scenario's simulation without running it and print its
    pipeline (``engine.pipeline_export``): text, JSON (the record of
    ``pipeline.json``, with the build journal) or DOT. Exit status 1 for an
    invalid file, 2 without Basilisk, 3 when the build fails."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    try:
        from .engine import pipeline_export
        from .engine.service import SimulationService
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    version_note = dependencies.basilisk_check()
    if version_note:
        print(f"WARNING: {version_note}", file=sys.stderr)
    # The journal costs a build only this once (decision TR-88); a build without initialize() runs nothing.
    service = SimulationService(scenario, model_base_dir=str(args.scenario.resolve().parent), journal=True)
    try:
        service.build(initialize=False)
        record = pipeline_export.build(service.pipeline_snapshot(), scenario, service.journal)
    except Exception as exc:  # noqa: BLE001 -- report ANY build failure with a specific message, not a traceback
        print(f"ERROR: could not build the simulation: {exc}", file=sys.stderr)
        return 3
    if not record:
        print("ERROR: the simulation gives no connection graph (Basilisk 2.11 or later is needed)", file=sys.stderr)
        return 3
    sys.stdout.write(pipeline_export.render(record, args.format))
    return 0


def _save_to_run_store(root, scenario, result, path=None) -> int:
    """The run into the run store, as the app keeps its runs (``runs``,
    ``compare``, Results > Compare), with the scenario file it ran from
    (the app lists a file's runs by its ID and file, audit HF-06)."""
    from datetime import UTC, datetime

    from .engine import run_store

    root = root or run_store.default_root()
    number = max((saved.number for saved in run_store.load_index(root)), default=0) + 1
    try:
        saved = run_store.save(root, number, scenario.to_dict(), result, scenario.epoch_utc,
                               datetime.now(UTC).replace(tzinfo=None),
                               scenario_path=str(Path(path).resolve()) if path is not None else "")
    except run_store.RunStoreError as exc:
        print(f"ERROR: could not save the run: {exc}", file=sys.stderr)
        return 3
    print(f"  saved as run {saved.number} ({saved.run_id}) in {root}: 'spacemissionstudio compare' compares it")
    return 0


def cmd_runs(args: argparse.Namespace) -> int:
    """The runs kept in the run store (the app's, and ``run --save``'s)."""
    root, saved = _saved_runs(args.store)
    if not saved:
        print(f"No saved runs in {root}.")
        return 0
    for run in saved:
        state = " (cancelled)" if run.cancelled else ""
        print(f"  {run.number:>4}  {run.finished:%Y-%m-%d %H:%M}  {run.scenario_name}{state}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    """Two saved runs side by side (Results > Compare), or a run and a
    CCSDS OEM file: the scenario differences, the headline figures and the
    events; --out writes JSON."""
    from .engine import run_comparison, run_store
    from .engine.external_run import ExternalRunError

    root, saved = _saved_runs(args.store)
    by_number = {run.number: run for run in saved}
    missing = [n for n in (args.a, args.b) if isinstance(n, int) and n not in by_number]
    if missing:
        print(f"ERROR: no saved run {', '.join(map(str, missing))} in {root} ('spacemissionstudio runs' lists them)",
              file=sys.stderr)
        return 1
    try:
        a, b = (_compared(root, by_number, which) for which in (args.a, args.b))
    except (run_store.RunStoreError, ExternalRunError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    found = run_comparison.compare(a.scenario, a.result, b.scenario, b.result, a.label, b.label)
    for line in run_comparison.lines(found):
        print(line)
    if (args.trajectory or args.csv is not None) and _print_trajectories(args, a, b):
        return 1
    if args.out is not None:
        try:
            args.out.write_text(run_comparison.json_text(found, a.provenance, b.provenance), encoding="utf-8")
        except OSError as exc:
            print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
            return 1
        print(f"  written: {args.out}")
    return 0


def _print_trajectories(args: argparse.Namespace, a: _Compared, b: _Compared) -> int:
    """How far apart each spacecraft is in the two runs; ``--csv`` writes
    it over time, one file per spacecraft. 1 when nothing can be compared
    or a file cannot be written."""
    from .engine import trajectory_difference as trajectories

    pairs = trajectories.pairs(a.result, b.result)
    if not pairs:
        print("ERROR: the runs have no spacecraft in common", file=sys.stderr)
        return 1
    if args.csv is not None and (problem := _output_folder_error(args.csv)):
        print(f"ERROR: {problem}", file=sys.stderr)
        return 1
    for name, other in pairs:
        try:
            found = trajectories.difference(a.scenario, a.result, b.scenario, b.result, name, other)
            print(f"{name}: {b.label} from {a.label}, on the orbit's axes in {a.label}")
            _print_table(trajectories.HEADERS, trajectories.rows(found))
            for note in found.notes:
                print(f"NOTE: {note}")
            if args.csv is not None:
                args.csv.mkdir(parents=True, exist_ok=True)
                path = args.csv / f"{name}.trajectory_difference.csv"
                path.write_text(trajectories.csv_text(found), encoding="utf-8")
                print(f"  written: {path}")
        except (trajectories.TrajectoryDifferenceError, OSError) as exc:
            print(f"ERROR: {name}: {exc}", file=sys.stderr)
            return 1
    return 0


def cmd_spaceweather_download(args: argparse.Namespace) -> int:
    """Download CelesTrak's space-weather file (the app's Reference data >
    Download): running this command is the consent."""
    from .engine import spaceweather

    try:
        path = spaceweather.fetch(args.dataset, force=True)
    except spaceweather.SpaceWeatherError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"{args.dataset}: {path} ({path.stat().st_size} bytes), from {spaceweather.CELESTRAK_URLS[args.dataset]}")
    return 0


def _print_station_keeping_summary(scenario, result) -> None:
    """Prints total delta-V used and propellant used/remaining per
    spacecraft with ``station_keeping`` configured -- the headline numbers
    ``engine.orbit_maintenance`` tracks, surfaced directly rather than
    leaving the user to dig them out of a CSV. Reads the final sample of
    each spacecraft's ``.station_keeping.delta_v``/``.propellant_remaining``
    series (see ``engine.service.SimulationService.run()``); silently
    skips a spacecraft whose series aren't present (station_keeping was
    configured but, e.g., the run failed before the series could be built).

    A spacecraft with ``phasing_keeping`` ALSO configured shares one
    propellant tank between the two controllers (see
    ``schema.scenario.PhasingKeepingConfig``'s docstring), so
    ``propellant_used_kg`` here already covers both; delta-V is tracked
    separately per controller, so the total reported is their sum, with a
    breakdown line underneath.
    """
    for sc in scenario.spacecraft:
        if sc.station_keeping is None:
            continue
        delta_v_series = result.series.get(f"{sc.name}.station_keeping.delta_v")
        propellant_series = result.series.get(f"{sc.name}.station_keeping.propellant_remaining")
        if delta_v_series is None or propellant_series is None or len(delta_v_series.data) == 0:
            continue
        station_keeping_delta_v_m_s = float(delta_v_series.data[-1, 0])
        propellant_remaining_kg = float(propellant_series.data[-1, 0])
        propellant_used_kg = sc.station_keeping.propellant_kg - propellant_remaining_kg

        phasing_delta_v_m_s = 0.0
        if sc.phasing_keeping is not None:
            phasing_delta_v_series = result.series.get(f"{sc.name}.phasing_keeping.delta_v")
            if phasing_delta_v_series is not None and len(phasing_delta_v_series.data) > 0:
                phasing_delta_v_m_s = float(phasing_delta_v_series.data[-1, 0])

        total_delta_v_m_s = station_keeping_delta_v_m_s + phasing_delta_v_m_s
        print(f"  {sc.name}: {total_delta_v_m_s:.3f} m/s delta-V, "
              f"{propellant_used_kg:.3f} kg propellant used ({propellant_remaining_kg:.3f} kg remaining)")
        if sc.phasing_keeping is not None:
            print(f"    (altitude-keeping: {station_keeping_delta_v_m_s:.3f} m/s, "
                  f"phasing vs. {sc.phasing_keeping.chief_spacecraft!r}: {phasing_delta_v_m_s:.3f} m/s)")


def _print_constant_thrust_summary(scenario, result) -> None:
    """Same idea as :func:`_print_station_keeping_summary`, for
    ``constant_thrust`` -- an INDEPENDENT propellant budget/tank from
    station_keeping's (see ``schema.scenario.ConstantThrustConfig``'s
    docstring), so this is always its own separate line, never combined
    with the station-keeping summary above even when both are configured
    on the same spacecraft.
    """
    for sc in scenario.spacecraft:
        if sc.constant_thrust is None:
            continue
        delta_v_series = result.series.get(f"{sc.name}.constant_thrust.delta_v")
        propellant_series = result.series.get(f"{sc.name}.constant_thrust.propellant_remaining")
        if delta_v_series is None or propellant_series is None or len(delta_v_series.data) == 0:
            continue
        delta_v_m_s = float(delta_v_series.data[-1, 0])
        propellant_remaining_kg = float(propellant_series.data[-1, 0])
        propellant_used_kg = sc.constant_thrust.propellant_kg - propellant_remaining_kg
        print(f"  {sc.name}: {delta_v_m_s:.3f} m/s delta-V ({sc.constant_thrust.frame} frame), "
              f"{propellant_used_kg:.3f} kg propellant used ({propellant_remaining_kg:.3f} kg remaining)")


def cmd_assumptions(args: argparse.Namespace) -> int:
    """The named parameters (transparency audit, Phase 3d): each with the
    value in effect, its unit and its source, and for a scenario whose
    project configuration changes it, CHANGED with the default it replaces
    and the file; or, with --yaml, the commented defaults file to start a
    project configuration from."""
    from .config import files, registry

    if args.yaml:
        sys.stdout.write(files.defaults_yaml())
        return 0
    scenario = None
    if args.scenario is not None:
        loaded = _load_hashed(args.scenario)
        if isinstance(loaded, int):
            return loaded
        scenario = loaded[0]
    try:
        chosen = registry.parameters(args.area)
    except registry.ConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if not chosen:
        areas = sorted({p.area for p in registry.parameters()})
        print(f"ERROR: no parameters in area {args.area!r} (areas: {', '.join(areas)})", file=sys.stderr)
        return 2
    configuration = scenario.configuration if scenario is not None else None
    if configuration is not None:
        print(f"Configuration: {scenario.config_file} (SHA-256 {configuration.file['sha256']})")
    elif scenario is not None:
        print("Configuration: none named (config_file): every parameter has its default")
    width = max(len(p.name) for p in chosen)
    area = None
    for parameter in chosen:
        if parameter.area != area:
            area = parameter.area
            print(f"{area}:")
        value = registry.value(parameter.name, scenario)
        changed = configuration is not None and parameter.name in configuration.overrides
        setter = registry.set_by(parameter.name, scenario)  # a value a chosen model (a margin policy) sets
        if args.changed and not changed and setter is None:
            continue
        flag = f"  CHANGED (default {files.format_value(parameter.default)})" if changed else ""
        if setter is not None:
            flag = f"  SET BY {setter.choice}: {setter.name} (default {files.format_value(parameter.default)})"
        print(f"  {parameter.name:<{width}}  {files.format_value(value):>12} {parameter.unit:<16} "
              f"{parameter.source}{flag}")
    return 0


def cmd_reproduce(args: argparse.Namespace) -> int:
    """Run a reproduction bundle again and compare (transparency audit,
    Phase 2h): 0 when every series agrees within --rtol, 5 when one does
    not (the check did not pass, ICD-02), 1 for a folder that is not a
    bundle or does not match itself, 3 when the run fails."""
    from . import reproduction

    try:
        from .engine import service  # noqa: F401 -- Basilisk, before anything is read
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"Reproducing {args.bundle} into {args.out_dir}...")
    try:
        report = reproduction.reproduce(args.bundle, args.out_dir, rtol=args.rtol, allow_scripts=args.allow_scripts)
    except (reproduction.BundleError, ScenarioValidationError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: could not read the bundle or write {args.out_dir}: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message, as run does
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    for line in report.lines():
        print(line)
    return 0 if report.reproduced else EXIT_CHECK_FAILED


def cmd_export_script(args: argparse.Namespace) -> int:
    """Write a scenario as a Python script with its values in a marked
    block (release R3, slice TR-R3-04; engine.script_export)."""
    from .engine import script_export

    warnings: list[str] = []
    try:
        scenario = load_scenario(args.scenario)
        text = script_export.export(scenario, Path(args.scenario).resolve().parent, Path(args.scenario).name,
                                    warnings=warnings)
    except (ScenarioValidationError, ValueError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    for warning in warnings:  # the build failed: the script has its values, not its Basilisk calls (TR-118)
        print(f"WARNING: {warning}", file=sys.stderr)
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"ERROR: could not write {args.out}: {exc.strerror or exc}", file=sys.stderr)
        return 3
    blocks = len(script_export.script_blocks(scenario.to_dict()["mission_sequence"]))
    print(f"wrote {args.out}" + (f" ({blocks} script block{'s' if blocks != 1 else ''})" if blocks else ""))
    return 0


def _print_script_differences(differences: list) -> None:
    from .engine.scenario_diff import short

    for path, old, new in differences:
        print(f"  {path}: {short(old)} -> {short(new)}")


def cmd_import_script(args: argparse.Namespace) -> int:
    """Bring the values of an exported script back into a scenario file:
    only its marked blocks are read, never run (slice TR-R3-04). With
    ``--dry-run`` it prints the differences and writes nothing."""
    from .config import files as config_files
    from .config.registry import ConfigError
    from .engine import script_export

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    try:
        with Path(args.script).open("rb") as stream:
            data = stream.read(script_export.MAX_SCRIPT_BYTES + 1)
        text = data.decode("utf-8")
    except OSError as exc:
        print(f"ERROR: could not read {args.script}: {exc.strerror or exc}", file=sys.stderr)
        return 1
    except UnicodeDecodeError as exc:
        print(f"REFUSED: {args.script}: not a SpaceMissionStudio script (not UTF-8 text: {exc.reason})",
              file=sys.stderr)
        return 1
    try:
        result = script_export.import_values(text, scenario, Path(args.scenario).resolve().parent)
    except script_export.ScriptError as exc:
        print(f"REFUSED: {args.script}: {exc}", file=sys.stderr)
        return 1
    if not result.changes_anything:
        print(f"{args.script}: no difference from {args.scenario}")
        return 0
    count = len(result.differences)
    print(f"{args.script}: {count} difference{'s' if count != 1 else ''} from {args.scenario}:")
    _print_script_differences(result.differences)
    if args.dry_run:
        print("dry run: nothing written")
        return 0
    out = args.out or args.scenario
    config_path = None
    if result.parameter_differences:
        if not result.scenario.config_file:
            print("ERROR: PARAMETERS changes a value, but the scenario names no project configuration file "
                  "(config_file): add one first; nothing written", file=sys.stderr)
            return 1
        config_path = config_files.resolve_path(result.scenario.config_file, Path(out).expanduser().resolve().parent)
    if not _save(result.scenario, out, "import-script", source=args.scenario):
        return 1
    try:
        for name in sorted({path[len("parameters."):] for path, _old, _new in result.parameter_differences}):
            if name in result.parameters:
                config_files.set_value(config_path, name, result.parameters[name])
            else:
                config_files.reset_value(config_path, name)
    except ConfigError as exc:
        print(f"ERROR: {exc} (the scenario was saved to {out})", file=sys.stderr)
        return 1
    print(f"wrote {out}" + (f" and {config_path}" if config_path is not None else ""))
    return 0


def _max_years_arg(text: str) -> float:
    """A lifetime's look-ahead: more than 0 and at most 100 years, the
    GUI's limit (1e6 overflowed the date; -5 exited 3; audit R6)."""
    value = _finite_float_arg(text)
    if not 0.0 < value <= 100.0:  # [year] engine.lifetime.MAX_HORIZON_YEARS, without importing Basilisk here
        raise argparse.ArgumentTypeError(f"{text!r}: more than 0 and at most 100 years")
    return value


def _rtol_arg(text: str) -> float:
    """A comparison tolerance: a finite number of 0 or more."""
    value = _finite_float_arg(text)
    if value < 0.0:
        raise argparse.ArgumentTypeError(f"{text!r}: 0 or more")
    return value


def _pace_arg(text: str) -> float:
    """A SIL pace (sil.pacing): 1 real time, 2 twice as fast."""
    from .sil.pacing import MAX_FACTOR, MIN_FACTOR

    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: a number, such as 1 for real time") from None
    if not MIN_FACTOR <= value <= MAX_FACTOR:
        raise argparse.ArgumentTypeError(f"{text!r}: from {MIN_FACTOR:g} to {MAX_FACTOR:g}")
    return value


def _udp_port_arg(text: str) -> int:
    return _bounded_int(text, 1, 65535)


def _positive_int_arg(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number of 1 or more") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number of 1 or more")  # 0 and -3 were accepted (L7)
    return value


def _non_negative_int_arg(text: str) -> int:
    """A whole number of 0 or more (a Monte Carlo case: Basilisk numbers them from 0)."""
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number of 0 or more") from None
    if value < 0:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number of 0 or more")
    return value


def _altitudes_arg(text: str) -> list:
    if text == "auto":
        return []
    try:
        altitudes = [float(v) for v in text.split(",") if v.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: comma-separated altitudes in km, e.g. 400,450,500") from None
    if not altitudes or any(not 150.0 <= a <= 2000.0 for a in altitudes):
        raise argparse.ArgumentTypeError(f"{text!r}: altitudes between 150 and 2000 km")
    return altitudes


def _drag_coeff_arg(text: str) -> str:
    if text != "own":
        try:
            if not 0.0 < float(text) <= 10.0:
                raise ValueError
        except ValueError:
            raise argparse.ArgumentTypeError(f"{text!r}: a drag coefficient in (0, 10], or 'own'") from None
    return text


def cmd_network(args: argparse.Namespace) -> int:
    """The network policy: online or offline and why, what each download
    may contact, and the log; ``--offline on|off`` sets the user's choice
    (refused while an administrator or the environment fixes it)."""
    if args.offline is not None:
        try:
            network.set_user_offline(args.offline == "on")
        except PermissionError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
    current = network.policy()
    print(current.describe())
    if current.locked:
        print("  (you cannot change this here)")
    print("Downloads, each only when you start it, and the only addresses each may contact:")
    for purpose in network.PURPOSES.values():
        print(f"  {purpose.key:18} {purpose.label}: {', '.join(purpose.hosts)}")
    print(f"Administrator policy file: {network.machine_policy_file()}")
    print(f"Every network use allowed or refused is logged in {network.log_path()}")
    return 0


def cmd_kernels_status(args: argparse.Namespace) -> int:
    try:
        from .engine import kernels
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2

    statuses = kernels.ensure_kernels()
    for status in statuses:
        if status.available:
            cached_note = f" (cached, last modified {status.modified_utc})" if status.modified_utc else ""
            print(f"  OK    {status.filename}: {status.path}{cached_note}")
            if status.warning:
                print(f"  WARN  {status.warning}")
        else:
            print(f"  FAIL  {status.filename}: {status.error}")
    return 0 if all(s.available for s in statuses) else 2  # a missing component (ICD-02); 1 in 1.3.1 and earlier


def cmd_earth_orientation(args: argparse.Namespace) -> int:
    """Status of the Earth orientation files; --fetch downloads them from
    NAIF (network: only when asked), --import installs files from disk,
    --rollback restores the previous set."""
    from .engine import earth_orientation as eo

    try:
        if args.fetch:
            print(f"Downloading from {eo.NAIF_PCK_URL}: {', '.join(eo.available_files())} ...")
            eo.fetch()
        elif args.import_files:
            eo.import_files(args.import_files)
        elif args.rollback:
            eo.rollback()
    except eo.EarthOrientationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    kernels = eo.installed()
    if not kernels:
        print(f"No Earth orientation files installed: runs use {eo.FALLBACK_EARTH_FRAME}. "
              "Run 'spacemissionstudio earth-orientation --fetch' (needs internet) or --import FILE.")
        return 1
    for kernel in kernels:
        print(f"  {kernel.role:15s} {Path(kernel.path).name}  {kernel.size_bytes / 1e6:.1f} MB  "
              f"last datum {kernel.last_datum_utc or 'unknown'}  sha256 {kernel.sha256[:16]}  from {kernel.source}")
    until = eo.high_accuracy_until(kernels)
    print(f"Earth-fixed frame: {eo.EARTH_FIXED_FRAME}; high accuracy until "
          f"{until:%Y-%m-%d}, predicted after." if until else f"Earth-fixed frame: {eo.EARTH_FIXED_FRAME}.")
    return 0


def cmd_plugins(args: argparse.Namespace) -> int:
    """The plugins loaded (``spacemissionstudio.plugins``) and what each
    added; those that could not be loaded, with the reason (exit status 5)."""
    from . import plugins
    from .config import registry

    registry.parameters()  # loads them
    loaded, problems = plugins.loaded(), plugins.problems()
    if not loaded and not problems:
        print(f"No plugins installed (entry-point group {plugins.GROUP!r}; see docs/user-manual/plugins.md).")
        return 0
    for plugin in loaded:
        print(f"{plugin.name}  ({plugin.distribution} {plugin.version})")
        for label, items in (("parameters", plugin.parameters), ("rules", plugin.rules),
                             ("models", [f"{choice}: {name}" for choice, name in plugin.models])):
            if items:
                print(f"  {label}: {', '.join(items)}")
    for problem in problems:
        print(f"ERROR: {problem}", file=sys.stderr)
    return EXIT_CHECK_FAILED if problems else 0


def cmd_history(args: argparse.Namespace) -> int:
    """A scenario's change history (``spacemissionstudio.history``), newest
    first; --spacecraft and --field filter it. Reads the file only."""
    from . import history
    from .engine.scenario_diff import short

    entries, problems = history.read(args.scenario)
    for problem in problems:
        print(f"WARNING: {problem} (skipped)", file=sys.stderr)
    shown = history.newest_first(entries, args.spacecraft, args.field or "")
    if not entries:
        print(f"No change recorded for {args.scenario} ({history.history_path(args.scenario).name} does not exist "
              "or is empty): the history starts with the next save.")
        return 0
    print(f"{len(shown)} of {len(entries)} changes, newest first ({history.history_path(args.scenario).name}):")
    for entry in shown:
        path = entry.get("path") or "(the scenario)"
        old, new = entry.get("old"), entry.get("new")
        change = f"{short(old, 40)} -> {short(new, 40)}" if old is not None else short(new, 40)
        reason = f"  reason: {entry['reason']}" if entry.get("reason") else ""
        print(f"  {entry.get('time_utc', '')}  {entry.get('author', '')}  {entry.get('source', '')}  "
              f"{entry.get('kind', '')}  {path}  {change}{reason}")
    return 0


def cmd_project(args: argparse.Namespace) -> int:
    """``project export FOLDER``: the scenarios of FOLDER, every file they
    name and their histories in a ``.smsproj`` file (``--results``: also
    each one's last saved run). ``project import FILE FOLDER``: read one
    into FOLDER, after every check (``spacemissionstudio.project_file``).
    Exit status 1 when the folder or the file is refused; nothing is
    written then."""
    from . import project_file

    try:
        if args.action == "export":
            report = project_file.export_project(args.folder, args.out, include_results=args.results)
        else:
            report = project_file.import_project(args.project, args.folder)
    except project_file.ProjectFileError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.action == "export":
        for line in report.skipped:
            print(f"WARNING: not a scenario, left out: {line}", file=sys.stderr)
        for line in report.missing:
            print(f"WARNING: not found, left out: {line}", file=sys.stderr)
        results = f", the last run of {len(report.results)}" if args.results else ""
        print(f"Wrote {report.path}: {len(report.scenarios)} scenarios, {report.files} files{results}.")
        return 0
    for line in report.retargeted:
        print(f"  {line}")
    for line in report.notes():
        print(f"NOTE: {line}")
    print(f"Imported {len(report.scenarios)} scenarios ({report.files} files) into {report.folder}.")
    return 0


def cmd_small_bodies(args: argparse.Namespace) -> int:
    """Status of the small-body files (433 Eros: ephemeris and shape);
    --fetch downloads them (network: only when asked), --import installs
    the ephemeris kernel from disk."""
    from .engine import small_bodies as sb

    body = sb.EROS
    try:
        if args.fetch:
            print(f"Downloading {body.spk_name} from {body.spk_url} and the shape {body.shape_data_file}.tab ...")
            sb.fetch(body.name)
            sb.fetch_shape(body)
        elif args.import_file:
            sb.import_file(args.import_file, body.name)
    except sb.SmallBodyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    kernel = sb.installed(body.name)
    shape = sb.shape_path(body)
    print(f"{body.title}:")
    print(f"  ephemeris  {Path(kernel.path).name}  {kernel.size_bytes / 1e6:.1f} MB  sha256 {kernel.sha256[:16]}  "
          f"from {kernel.source}" if kernel else f"  ephemeris  missing ({body.spk_name})")
    print(f"  shape      {shape}" if shape else f"  shape      missing ({body.shape_data_file}.tab)")
    if kernel is None or shape is None:
        print("Run 'spacemissionstudio small-bodies --fetch' (needs internet), or --import the ephemeris file.")
        return 1
    return 0


def cmd_ephemeris(args: argparse.Namespace) -> int:
    """Status of the planetary ephemeris DE440 (sim_settings.ephemeris);
    --fetch downloads it from NAIF (network: only when asked), --import
    installs a copy from disk. DE430 comes with the support data."""
    from .engine import ephemerides as eph

    ephemeris = eph.DE440
    try:
        if args.fetch:
            print(f"Downloading {ephemeris.file_name} ({ephemeris.size_bytes / 2 ** 20:.0f} MiB) from {ephemeris.url} ...")
            eph.fetch(ephemeris.name)
        elif args.import_file:
            eph.import_file(args.import_file, ephemeris.name)
    except eph.EphemerisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    found = eph.installed(ephemeris.name)
    if found is None:
        print(f"{ephemeris.name}: missing ({ephemeris.file_name})")
        print("Run 'spacemissionstudio ephemeris --fetch' (needs internet), or --import the file.")
        return 1
    print(f"{ephemeris.name}: {Path(found.path).name}  {found.size_bytes / 2 ** 20:.0f} MiB  sha256 {found.sha256[:16]}  "
          f"from {found.source}")
    return 0


def cmd_gaseous_attenuation(args: argparse.Namespace) -> int:
    """Status of ITU-R P.676-13's data file Part 1 (link.atmospheric_loss:
    itu_r_p676); --fetch downloads it from the ITU (network: only when
    asked, and at installation), --import installs a copy from disk."""
    from .engine import gaseous_attenuation as gases

    try:
        if args.fetch:
            print(f"Downloading {gases.PART1_NAME} from {gases.PART1_URL} ...")
            gases.fetch()
        elif args.import_file:
            gases.import_file(args.import_file)
    except gases.GaseousAttenuationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    found = gases.installed()
    if found is None:
        print(f"ITU-R P.676-13 Part 1: missing ({gases.PART1_NAME})")
        print("Run 'spacemissionstudio gaseous-attenuation --fetch' (needs internet), or --import the file.")
        return 1
    print(f"ITU-R P.676-13 Part 1: {found.path}  {found.size_bytes} bytes  sha256 {found.sha256[:16]}  "
          f"from {found.source}")
    return 0


def _accept_ae8_licence(accepted: bool) -> bool:
    """Show where AE8 comes from and its licence, and ask, unless ``accepted``."""
    from .engine.reference_data import DOWNLOADS

    download = DOWNLOADS["ae8"]
    print(f"{download.title}\n  From: {download.source}\n  Files: {', '.join(download.files)}, "
          f"{download.approx_size}\n  Licence: {download.licence}")
    if accepted:
        return True
    if not sys.stdin.isatty():
        print("ERROR: not downloaded. Add --accept-licence to accept this licence.", file=sys.stderr)
        return False
    if input("Download the two files under this licence? [y/N] ").strip().lower() in ("y", "yes"):
        return True
    print("Not downloaded.")
    return False


def cmd_radiation_maps(args: argparse.Namespace) -> int:
    """Status of the trapped radiation maps; ``--fetch`` downloads the
    electron maps AE8 after showing their source and licence (network: only
    when asked), ``--import`` installs them from disk."""
    from .engine import radiation_belts as belts
    from .engine.reference_data import belt_files

    try:
        if args.fetch:
            if not _accept_ae8_licence(args.accept_licence):
                return 1
            belts.fetch()
        elif args.import_files:
            belts.import_files(args.import_files)
    except belts.RadiationDataError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for file in belt_files():
        print(f"{file.name}: {file.status}  {file.source}" + (f"  sha256 {file.sha256[:16]}" if file.sha256 else ""))
    if not belts.available("electron"):
        print(belts.MISSING_ELECTRONS)
    return 0


# A CCSDS message is read whole (ccsds_files.MAX_MESSAGE_BYTES; audit R9).
MAX_CCSDS_MESSAGE_BYTES = ccsds_files.MAX_MESSAGE_BYTES  # [byte]


def _read_ccsds_message(path) -> str:
    """``path``'s text (ASCII, other bytes replaced); OSError when it cannot
    be read or is larger than MAX_CCSDS_MESSAGE_BYTES."""
    return ccsds_files.read_message(path, MAX_CCSDS_MESSAGE_BYTES)


def _record_import(scenario, config, path: Path, file_format: str) -> None:
    """The scenario keeps where ``config``'s orbit was read from, the file's
    SHA-256 and the values read (Phase 8c, ``schema.scenario.ImportRecord``)."""
    from . import history
    from .schema.scenario import put_import

    put_import(scenario, ccsds_files.orbit_import_record(config.name, config.orbit, path, file_format,
                                                         history.current_author()))


def cmd_ccsds_validate(args: argparse.Namespace) -> int:
    """Check KVN OPM/OMM/OEM files against CCSDS 502.0-B-3."""
    from .engine import ccsds_odm

    failed = False
    for path in args.files:
        try:
            text = _read_ccsds_message(path)
        except OSError as exc:
            print(f"{path}: cannot be read ({exc.strerror or exc})", file=sys.stderr)
            failed = True
            continue
        issues = ccsds_odm.validate(text)
        errors = [i for i in issues if i.level == "error"]
        failed = failed or bool(errors)
        print(f"{path}: {'conforms' if not errors else f'{len(errors)} error(s)'}"
              + (f", {len(issues) - len(errors)} warning(s)" if len(issues) > len(errors) else ""))
        for issue in issues:
            print(f"  {issue}")
    return 1 if failed else 0


def cmd_ccsds_export(args: argparse.Namespace) -> int:
    """OPM of each spacecraft's initial state, or a TLE spacecraft's OMM."""
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    from .engine.results import output_path

    try:
        args.out.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"ERROR: could not create {args.out}: {exc}", file=sys.stderr)
        return 3
    try:
        messages = ccsds_files.initial_state_messages(scenario)
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc})", file=sys.stderr)
        return 2
    for name, text in messages:
        path = output_path(args.out, name)
        try:
            path.write_text(text, encoding="ascii")
        except OSError as exc:
            print(f"ERROR: could not write {path}: {exc}", file=sys.stderr)
            return 3
        print(f"wrote {path}")
    return 0


def cmd_ccsds_import(args: argparse.Namespace) -> int:
    """Set a spacecraft's initial orbit from an OPM or TLE-based OMM."""
    from .engine import ccsds_odm

    try:
        scenario = load_scenario(args.scenario)
        message = _read_ccsds_message(args.message)
        orbit, epoch, notes = ccsds_odm.orbit_ic_from_odm(message, central_body=scenario.gravity.central_body)
    except OSError as exc:  # a missing message, or a folder (audit M12)
        print(f"ERROR: could not read {args.message}: {exc}", file=sys.stderr)
        return 1
    except (ScenarioValidationError, ccsds_odm.OdmError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        for issue in getattr(exc, "issues", []):
            print(f"  {issue}", file=sys.stderr)
        return 1
    matches = [sc for sc in scenario.spacecraft if sc.name == args.spacecraft]
    if not matches:
        print(f"ERROR: no spacecraft {args.spacecraft!r} in {args.scenario}", file=sys.stderr)
        return 1
    if epoch is not None:
        scenario_epoch = parse_epoch_utc(scenario.epoch_utc)
        if abs((epoch - scenario_epoch.replace(tzinfo=None)).total_seconds()) > 1e-3 and not args.set_epoch:
            print(f"ERROR: the OPM state is at {epoch.isoformat()} UTC, the scenario epoch is {scenario.epoch_utc}; "
                  "pass --set-epoch to move the scenario epoch to the OPM's", file=sys.stderr)
            return 1
        scenario.epoch_utc = epoch.isoformat()
    matches[0].orbit = orbit
    _record_import(scenario, matches[0], Path(args.message), ccsds_files.orbit_format(message))
    scenario.validate()
    if not _save(scenario, args.out or args.scenario, "ccsds-import", source=args.scenario):
        return 1
    for note in notes:
        print(f"  {note}")
    print(f"{args.spacecraft}: orbit set from {args.message} -> {args.out or args.scenario}")
    return 0


def cmd_idm_info(args: argparse.Namespace) -> int:
    """List an IDM-CIC model's elements, configurations and what an import
    would approximate, without writing anything."""
    from . import idm, idm_import

    try:
        model = idm.load(args.model)
        placement = model.place(args.configuration)
        the_plan = idm_import.plan(model, args.configuration, None, args.body_element)
    except idm.IdmError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    masses = idm_import.element_masses(model, placement)
    print(f"{args.model}: IDM-CIC model version {model.version or 'not given'}"
          + (f", project {model.project}" if model.project else "")
          + (f", last modified {model.last_modification}" if model.last_modification else ""))
    print(f"  SHA-256 {model.sha256}")
    print("  configurations: " + (", ".join(f"{c.id} ({c.name})" for c in model.configurations) or
                                  "none saved (the default values are used)"))
    names = {e.full_id: e.name for e in model.elements}
    for element in model.elements:
        mounted = f", mounted on {names.get(element.mounted_on, element.mounted_on)}" if element.mounted_on else ""
        enabled = "" if element.full_id in placement.enabled_elements else ", not enabled"
        print(f"  element {element.id}: {element.name}{mounted}{enabled}, {masses.get(element.full_id, 0.0):.6g} kg")
    for line in the_plan.summary.lines()[1:]:
        if not line.startswith("  re-import"):
            print(line)
    from . import idm_properties

    if the_plan.summary.properties:
        print("  values a property can give (idm-import --property-map 'NAME=KIND.PARAM[UNIT]'): "
              + "; ".join(f"{t.key} [{', '.join(u for u, _ in t.units)}]" for t in idm_properties.TARGETS.values()))
    return 0


def _property_mappings(args: argparse.Namespace, scenario) -> list:
    """The ``--property-map`` mappings, or those the spacecraft's last
    IDM-CIC import used (``--property-map none`` for none)."""
    from . import idm_import, idm_properties

    if args.property_map:
        if [m.strip().lower() for m in args.property_map] == ["none"]:
            return []
        return [idm_properties.parse_mapping(text) for text in args.property_map]
    previous = next((r for r in scenario.imports if (r.spacecraft, r.target) == (args.spacecraft, "model")), None)
    return idm_import.recorded_mappings(previous)


def cmd_idm_import(args: argparse.Namespace) -> int:
    """Build a spacecraft's 3D model from an IDM-CIC model, or update an
    earlier import (docs/user-manual/idm-cic.md)."""
    from . import history, idm, idm_import

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    if not any(sc.name == args.spacecraft for sc in scenario.spacecraft):
        print(f"ERROR: no spacecraft {args.spacecraft!r} in {args.scenario}", file=sys.stderr)
        return 1
    out = args.out or args.scenario
    try:
        model = idm.load(args.model)
        the_plan = idm_import.plan(model, args.configuration, args.stowed_configuration, args.body_element,
                                   apply_facets=args.apply_facets)
        mappings = _property_mappings(args, scenario)
        idm_import.set_mappings(the_plan, mappings)
        power_choice = idm_import.PowerChoice(args.bus_load or "", args.solar_panels is not None,
                                              -1 if args.solar_panels == "-" else 1, args.battery, args.budgets)
        idm_import.power_values(the_plan, power_choice)  # what the file does not give stops here, before the merge
        # Into another folder: the scenario's own files go first; the meshes the import writes there are new.
        if not _copy_own_files(scenario, args.scenario, out):
            return 1
        summary = idm_import.merge(scenario, args.spacecraft, the_plan, out, author=history.current_author(),
                                   origin=args.origin)
        if args.devices and scenario.simulation_mode == "orbit_only":
            summary.notes.append("--devices: this scenario runs orbit only, which simulates no sensors or "
                                 "actuators: none added")
        elif args.devices:
            from . import idm_devices

            idm_import.add_devices(scenario, args.spacecraft, the_plan,
                                   idm_devices.default_choices(the_plan.devices, the_plan.mappings),
                                   history.current_author(), summary)
        if power_choice.power and scenario.simulation_mode == "orbit_only":
            summary.notes.append("--bus-load/--solar-panels/--battery: this scenario runs orbit only, which simulates "
                                 "no power budget: nothing set")
            power_choice = idm_import.PowerChoice(budgets=power_choice.budgets)  # no run uses the budgets section
        if power_choice.any:
            idm_import.apply_power(scenario, args.spacecraft, the_plan, power_choice, history.current_author(),
                                   summary)
        scenario.validate()
    except (idm.IdmError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ScenarioValidationError as exc:
        print(f"INVALID after the import, not saved: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: could not write the model's meshes: {exc}", file=sys.stderr)
        return 1
    _save(scenario, out, "idm-import")
    for line in summary.lines():
        print(line)
    print(f"{args.spacecraft}: 3D model imported from {args.model} -> {out}")
    return 0


def cmd_export_fsw(args: argparse.Namespace) -> int:
    """Export a spacecraft's flight software as a standalone C project."""
    from .fsw_export.capture import CaptureError
    from .fsw_export.generate import ExportError
    from .fsw_export.records import export_flight_software, with_record

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    try:
        result, record = export_flight_software(scenario, args.spacecraft, args.out, steps=args.steps,
                                                overwrite=args.overwrite)
    except (CaptureError, ExportError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    manifest = result.manifest
    print(f"{args.spacecraft}: {len(manifest['modules'])} modules, {len(manifest['ports']['inputs'])} inputs, "
          f"{len(manifest['ports']['outputs'])} outputs, {manifest['recorded_steps']} recorded steps -> {result.directory}")
    print(f"  configuration digest {record.config_digest}")
    print(f"  build: cmake -S {result.directory} -B {result.directory}/build && cmake --build {result.directory}/build "
          f"&& ctest --test-dir {result.directory}/build")
    if args.record:
        scenario.fsw_exports = with_record(scenario, record)
        scenario.validate()
        _save(scenario, args.scenario, "export-fsw")
        print(f"  recorded in {args.scenario}")
    return 0


def cmd_fsw_status(args: argparse.Namespace) -> int:
    """Whether each recorded flight-software export still matches the scenario."""
    from .fsw_export.records import CURRENT, export_status

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    if not scenario.fsw_exports:
        print("no flight-software exports recorded in this scenario")
        return 0
    worst = 0
    for record in scenario.fsw_exports:
        status = export_status(scenario, record, base_dir=args.scenario.resolve().parent)
        print(f"{record.spacecraft}: {status.state.upper()} -- {status.message} ({record.path})")
        if status.state != CURRENT:
            worst = EXIT_CHECK_FAILED
    return worst


def cmd_sil(args: argparse.Namespace) -> int:
    """Run a spacecraft's flight software as an external program, in the loop."""
    import shlex

    from .cfs.errors import CfsError
    from .ground_link.session import GroundLinkError
    from .sil.contract import SilError
    from .sil.runner import OtherProgram, SilOptions, SilRunError, run_sil
    from .sil.session import Timeouts
    from .sil.telemetry_link import TelemetryLink

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    wrapper = shlex.split(args.wrapper, posix=sys.platform != "win32") if args.wrapper else []
    debug = args.debug or bool(wrapper)
    if debug and args.deadline_ms:
        print("ERROR: --deadline-ms cannot be used in debug mode (--debug or --wrapper): a step held at a "
              "breakpoint would count as dropped", file=sys.stderr)
        return 2  # a usage error (ICD-02), as argparse's own
    timeouts = Timeouts(handshake_s=args.handshake_timeout, step_s=args.step_timeout,
                        deadline_s=args.deadline_ms * 1e-3 if args.deadline_ms else None)
    telemetry = TelemetryLink(args.telemetry_port, args.telemetry_interval) if args.telemetry_port else None
    options = SilOptions(str(args.binary), timeouts, args.transport, debug=debug, wrapper=wrapper,
                         trace_dir=str(args.trace_dir) if args.trace_dir else None, pace=args.pace,
                         telemetry=telemetry,
                         others=tuple(OtherProgram(name, program) for name, program in args.also))

    def started(pid: int, text: str) -> None:
        if not text:
            return
        print(text, flush=True)
        if not wrapper and sys.stdin is not None and sys.stdin.isatty():
            # The program is waiting for its HELLO answer: attach first, so the first step is not missed.
            input("Attach the debugger now, then press Enter to start the run... ")

    previous_sigint = None
    if wrapper:
        # Ctrl+C in the terminal is the debugger's (stop the program): it must not end this run too. A Python
        # handler, not SIG_IGN, so the wrapper itself starts with the default action.
        previous_sigint = signal.signal(signal.SIGINT, lambda signum, frame: None)
    try:
        with cfs_session_of(args, scenario, args.trace_dir, args.spacecraft) as options.cfs, \
                session_of(args, scenario, args.trace_dir) as options.ground_link:
            result, report = _sil_runner(args, scenario, run_sil)(scenario, args.spacecraft, options,
                                                                  on_started=started)
    except SilRunError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        _print_sil_failure(exc.failure)
        if exc.report is not None and exc.report.log_tail.strip():
            print("--- the program's last output ---", file=sys.stderr)
            print(exc.report.log_tail.rstrip(), file=sys.stderr)
        if exc.failure is not None and exc.failure.log_path:
            print(f"the program's whole output: {exc.failure.log_path}", file=sys.stderr)
        if exc.report is not None:
            # What the run measured before it failed, for the CI log and its artifacts (FSW-UX-08).
            print("\n".join(exc.report.summary_lines()))
            _write_sil_outputs(args, exc.report, partial=True)  # the reason is the JSON's first warning
            _sil_failed_run(args, exc.report, str(exc))
        return 1
    except (SilError, GroundLinkError, CfsError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if args.report or args.residuals_csv:
            print("  no report written: the run did not start", file=sys.stderr)
        return 1
    finally:
        if previous_sigint is not None:
            signal.signal(signal.SIGINT, previous_sigint)
    return _sil_verdict(args, scenario, result, report)


def _spacecraft_program_arg(text: str) -> tuple[str, str]:
    """``SPACECRAFT=PROGRAM`` (``sil --also``, ``monte-carlo --sil``): the spacecraft and the program."""
    name, separator, program = text.partition("=")
    if not (separator and name.strip() and program.strip()):
        raise argparse.ArgumentTypeError(f"{text!r} is not SPACECRAFT=PROGRAM")
    return name.strip(), program.strip()


def _sil_verdict(args: argparse.Namespace, scenario, result, report) -> int:
    """A completed SIL run: its requirement criteria judged (FSW review
    slice SW-11), the summary printed, the outputs written, the test files
    run (slice SW-13); exit status 5 when a check did not pass."""
    from .commands import sil_tests
    from .fil.sil_checks import apply as judge_sil

    for flown in (report, *report.others):
        judge_sil(flown, scenario, result)
    print("\n".join(report.summary_lines()))
    _write_sil_outputs(args, report, partial=False)
    cases = sil_tests.checks(args, scenario, result, report)
    sil_tests.write_outputs(args, report, cases)
    failed = sil_tests.failures(cases)
    sil_tests.print_failures(failed)
    return EXIT_CHECK_FAILED if failed else 0


def _sil_failed_run(args: argparse.Namespace, report, message: str) -> None:
    from .commands.sil_tests import failed_run

    failed_run(args, report, message)


def _sil_runner(args: argparse.Namespace, scenario, run_sil):
    """``run_sil``, or with ``--wheel-firmware`` the run that also flies that
    firmware on the wheels (slice FIL-19)."""
    if not args.wheel_firmware:
        return run_sil
    from .commands.firmware import wheel_sil_runner

    return wheel_sil_runner(args, scenario)


def _print_sil_failure(failure) -> None:
    """The inputs of the step a SIL run failed at (FSW-UX-08); the error
    line above already names the exit and the step."""
    from .sil.report import fold_repeats

    if failure is not None and failure.last_inputs:
        what = "the RESET" if failure.phase == "reset" else f"step {failure.step}"
        print(f"  inputs sent at {what}:", file=sys.stderr)
        for name, value, unit in fold_repeats(failure.last_inputs):
            shown = "(not written)" if value is None else f"{value:.9g}" + (f" [{unit}]" if unit else "")
            print(f"    {name:<56} {shown}", file=sys.stderr)


def _write_sil_outputs(args: argparse.Namespace, report, partial: bool) -> None:
    """The report and the residual CSV where the options ask for them, also
    of a run that failed (then marked as partial), and the folder the run
    was recorded in (``--trace-dir``)."""
    note = " (partial: the run did not complete)" if partial else ""
    if args.report:
        args.report.write_text(report.to_json() + "\n")
        print(f"  report: {args.report}{note}")
    if args.residuals_csv:
        report.write_residuals_csv(args.residuals_csv)
        print(f"  residuals: {args.residuals_csv}{note}")
    if report.trace_dir:
        print(f"  recorded in: {report.trace_dir}{note}")


def cmd_spaceweather_resolve(args: argparse.Namespace) -> int:
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    from .engine import spaceweather as sw

    start = parse_epoch_utc(scenario.epoch_utc)
    end = start + timedelta(days=scenario.sim_settings.duration_days)
    try:
        resolved = sw.resolve_for(scenario.space_weather, start, end, scenario=scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY resolve failure with a specific message, not a bare traceback
        print(f"ERROR: space weather resolve failed: {exc}", file=sys.stderr)
        return 3
    print(f"Resolved to: {resolved.path}")
    print(f"From real data: {resolved.data_file}")
    for warning in resolved.warnings:
        print(f"  warning: {warning}")
    return 0


def cmd_gui(args: argparse.Namespace) -> int:
    try:
        from .gui.app import main as gui_main
    except ImportError as exc:
        print(f"ERROR: the GUI needs PySide6 and plotly installed "
              f"(pip install -e '.[gui]') -- {exc}", file=sys.stderr)
        return 2
    scenario = getattr(args, "scenario", None)
    if scenario is not None and not Path(scenario).is_file():
        # Worded and numbered as every command that reads a scenario file.
        print(f"INVALID: {scenario}: could not read file (no such file)", file=sys.stderr)
        return 1
    return gui_main([], scenario=Path(scenario) if scenario else None)


# What ``spacemissionstudio --help`` shows: for users, unlike the module
# docstring above, which is for developers.
_HELP_DESCRIPTION = """\
Check, run and analyse SpaceMissionStudio scenarios without the GUI.

examples:
  spacemissionstudio validate scenario.json
  spacemissionstudio run scenario.json --out-dir out
  spacemissionstudio lifetime scenario.json
  spacemissionstudio gui

Each command has its own help: spacemissionstudio <command> --help.
Guide: SpaceMissionStudio/docs/user-manual/command-line.md
"""


def version_text() -> str:
    """What ``spacemissionstudio --version`` prints: this tool's version,
    the Basilisk it runs with (and whether that is the qualified one) and
    Python. Read from package metadata, so Basilisk is not imported unless
    it was installed without any (a source build)."""
    versions = dependencies.dependency_versions()
    basilisk = versions.get("bsk") or dependencies.basilisk_version()
    qualified = dependencies.QUALIFIED_BASILISK_VERSION
    if basilisk is None:
        basilisk_line = "Basilisk not installed (simulations cannot run)"
    elif basilisk == qualified:
        basilisk_line = f"Basilisk {basilisk}"
    else:
        basilisk_line = f"Basilisk {basilisk} (not qualified; SpaceMissionStudio is qualified with {qualified})"
    return "\n".join([f"SpaceMissionStudio {__version__}", basilisk_line,
                      f"Python {versions['python']} on {versions['platform']}"])


class _VersionAction(argparse.Action):
    """``--version``: print :func:`version_text` to stdout and exit 0.
    Unlike argparse's own version action, the text is built only when the
    option is given, not each time the parser is."""

    def __init__(self, option_strings, dest=argparse.SUPPRESS, default=argparse.SUPPRESS, help=None):
        super().__init__(option_strings, dest=dest, default=default, nargs=0, help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        print(version_text())
        parser.exit()


def _add_run_commands(subparsers) -> None:
    """``validate``, ``run``, ``pipeline``, ``runs``, ``compare``, ``assumptions``, ``reproduce``."""
    p_validate = subparsers.add_parser("validate", help="validate a scenario file (no Basilisk needed)")
    p_validate.add_argument("scenario", type=Path)
    p_validate.add_argument("--explain", action="store_true",
                            help="after each warning, the rule behind it: what it is, what it found against its "
                                 "limit, why it matters, how to fix it and how to override it; and the rule of a "
                                 "scenario file limit an invalid file is past")
    p_validate.set_defaults(func=cmd_validate)

    p_run = subparsers.add_parser("run", help="run a scenario headlessly and export results to CSV")
    p_run.add_argument("scenario", type=Path)
    p_run.add_argument("--out-dir", type=Path, default=Path("results"), help="directory to write CSV results to")
    p_run.add_argument("--oem", action="store_true",
                       help="also write each spacecraft's ephemeris as a CCSDS OEM (KVN, EME2000, UTC)")
    p_run.add_argument("--oem-stride", type=_positive_int_arg, default=1, metavar="N",
                       help="write every Nth recorded state to the OEM (default 1: all)")
    p_run.add_argument("--oem-interpolation", choices=("hermite", "lagrange"), default="hermite",
                       help="interpolation the OEM suggests, degree 7 (GMAT reads only lagrange)")
    p_run.add_argument("--allow-scripts", action="store_true",
                       help="run the scenario's script_block commands (unrestricted Python: only for files you "
                            "trust and have read)")
    p_run.add_argument("--bundle", action="store_true",
                       help="also make --out-dir a reproduction bundle: copies of the files the scenario refers to "
                            "and the space-weather files read, listed in bundle.json")
    p_run.add_argument("--explain", action="store_true",
                       help="after the run, its headline figures (Results > Overview) and its data-handling "
                            "totals, and how each was computed: the series, parameters and constants it came from; "
                            "each warning is followed by its rule. With --out-dir, also the calculation report "
                            "(calculation_report.md and .html) in that folder")
    p_run.add_argument("--save", action="store_true",
                       help="also keep the run in the run store, as the app does, for 'runs' and 'compare'")
    p_run.add_argument("--store", type=Path, default=None,
                       help="the run store's folder (default: ~/.spacemissionstudio/runs, the app's)")
    add_link_arguments(p_run, "the folder of --out-dir")
    add_cfs_arguments(p_run, "the folder of --out-dir")
    p_run.set_defaults(func=cmd_run)

    p_pipeline = subparsers.add_parser(
        "pipeline", help="build a scenario without running it and print its pipeline: the modules in execution "
                         "order, with spacecraft, task, rate and priority, and their connections")
    p_pipeline.add_argument("scenario", type=Path)
    p_pipeline.add_argument("--format", choices=("text", "json", "dot"), default="text",
                            help="text (a table, the default), json (the record of the run folder's "
                                 "pipeline.json, with the build journal) or dot (a Graphviz digraph)")
    p_pipeline.set_defaults(func=cmd_pipeline)

    p_runs = subparsers.add_parser("runs", help="list the runs kept in the run store (the app's, and run --save's)")
    p_runs.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    p_runs.set_defaults(func=cmd_runs)

    p_compare = subparsers.add_parser("compare", help="two saved runs side by side: scenario differences, headline "
                                                      "figures, events (Results > Compare)")
    p_compare.add_argument("a", type=_run_or_file,
                           help="a saved run's number ('runs' lists them), or a CCSDS OEM file")
    p_compare.add_argument("b", type=_run_or_file, help="the other run's number or OEM file")
    p_compare.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    p_compare.add_argument("--trajectory", action="store_true",
                           help="how far apart each spacecraft is: radial, along-track, cross-track and distance")
    p_compare.add_argument("--csv", type=Path, metavar="DIR", default=None,
                           help="also write that difference over time, a CSV per spacecraft in DIR")
    p_compare.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                           help="also write the comparison as JSON, with both runs' provenance")
    p_compare.set_defaults(func=cmd_compare)

    p_assumptions = subparsers.add_parser("assumptions", help="list the named parameters: value, unit, source, "
                                                              "and which a scenario's configuration changes")
    p_assumptions.add_argument("scenario", type=Path, nargs="?", default=None,
                               help="a scenario: show the values its configuration file sets")
    p_assumptions.add_argument("--area", default=None, help="only one area's parameters, e.g. propellant_budget")
    p_assumptions.add_argument("--changed", action="store_true", help="only the parameters the configuration changes")
    p_assumptions.add_argument("--yaml", action="store_true",
                               help="print the defaults as a commented YAML file, to start a project configuration")
    p_assumptions.set_defaults(func=cmd_assumptions)

    p_reproduce = subparsers.add_parser("reproduce", help="run a reproduction bundle again and compare its results")
    p_reproduce.add_argument("bundle", type=Path, help="a folder written by 'run --bundle'")
    p_reproduce.add_argument("--out-dir", type=Path, required=True, help="where the new run's results go")
    p_reproduce.add_argument("--rtol", type=_rtol_arg, default=1e-6,
                             help="largest difference allowed, as a fraction of each series' largest value "
                                  "(default 1e-6)")
    p_reproduce.add_argument("--allow-scripts", action="store_true",
                             help="run the scenario's script_block commands (unrestricted Python: only for "
                                  "bundles you trust and have read)")
    p_reproduce.set_defaults(func=cmd_reproduce)


def _add_monte_carlo_command(subparsers) -> None:
    """``monte-carlo``."""
    p_mc = subparsers.add_parser(
        "monte-carlo", help="run a Monte Carlo batch and archive retained results",
        description="Run a Monte Carlo batch, archive its retained results and print each outcome's range over "
                    "the runs, the scenario's requirements, the outcome statistics and the strongest "
                    "correlations. Exit status 3 when a run failed; else 5 when a requirement with an allowed "
                    "probability is not shown met. With --case N, run case N of the batch in --archive-dir again "
                    "as a plain run and write what 'run --out-dir' writes; exit status 1 when the scenario or a "
                    "reference data file changed since the batch. With --summarize DIR (and no scenario), show the "
                    "batch an earlier run saved in DIR and write its Runs table, running nothing; exit status 5 "
                    "as after the batch.")
    p_mc.add_argument("scenario", type=Path, nargs="?", default=None,
                      help="the scenario file (not with --summarize)")
    p_mc.add_argument("--archive-dir", type=Path, default=Path("monte_carlo_results"),
                       help="directory to archive per-run parameters and retained data to (empty, or an earlier "
                            "batch with --overwrite)")
    p_mc.add_argument("--overwrite", action="store_true",
                      help="replace an earlier Monte Carlo batch in --archive-dir")
    p_mc.add_argument("--allow-scripts", action="store_true",
                      help="run the Mission Sequence's script_block commands in every run (unrestricted Python: "
                           "only for files you trust and have read)")
    p_mc.add_argument("--case", type=_non_negative_int_arg, default=None, metavar="N",
                      help="run case N of the batch in --archive-dir again, as a plain run with the same draws and "
                           "seeds (refused when the scenario or a reference data file changed since the batch)")
    p_mc.add_argument("--out-dir", type=Path, default=None,
                      help="with --case: the directory to write the case's results to, as 'run --out-dir' "
                           "(default: results)")
    p_mc.add_argument("--runs", type=_monte_carlo_runs_arg, default=None, metavar="N",
                      help="run N cases instead of the scenario's monte_carlo.num_runs, for this batch only (the "
                           "file is not changed; the batch's provenance records both)")
    p_mc.add_argument("--processes", type=_monte_carlo_processes_arg, default=None, metavar="N",
                      help="use N processes instead of the scenario's monte_carlo.thread_count, for this batch only "
                           "(at most one per CPU is used; the batch's provenance records both)")
    p_mc.add_argument("--add-cases", type=_monte_carlo_runs_arg, default=None, metavar="M",
                      help="add M cases to the batch in --archive-dir, which must be of this scenario unchanged: "
                           "each draws what a batch of the bigger size draws for it (not with --runs, --case or "
                           "--overwrite)")
    p_mc.add_argument("--sil", type=_spacecraft_program_arg, action="append", default=[],
                      metavar="SPACECRAFT=PROGRAM",
                      help="fly every case with PROGRAM as SPACECRAFT's flight software in the loop, as 'sil' does; "
                           "repeat for more spacecraft. With --case, fly that case with it")
    p_mc.add_argument("--sil-step-timeout", type=_finite_float_arg, default=10.0, metavar="SECONDS",
                      help="with --sil: seconds without any answer before a case fails (default: 10)")
    p_mc.add_argument("--summarize", type=Path, default=None, metavar="DIR",
                      help="run nothing: print the batch an earlier run saved in DIR and write its Runs table "
                           "(--csv; default monte_carlo_runs.csv); give no scenario")
    p_mc.add_argument("--csv", type=Path, default=None, metavar="FILE",
                      help="write the batch's Runs table (its first spacecraft's) as CSV to FILE, with "
                           "FILE.provenance.json beside it")
    p_mc.add_argument("--report", type=Path, default=None, metavar="FILE",
                      help="write the batch report to FILE: JSON for a .json file, Markdown for a .md file (the "
                           "settings, dispersions, requirements, outcome statistics, sensitivity, crashed runs and "
                           "provenance)")
    p_mc.set_defaults(func=cmd_monte_carlo)


def _add_lifetime_command(subparsers) -> None:
    """``lifetime``."""
    p_life = subparsers.add_parser("lifetime", help="estimate when a spacecraft re-enters (orbit-averaged drag)")
    p_life.add_argument("scenario", type=Path)
    p_life.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_life.add_argument("--deorbit-perigee-km", type=_finite_float_arg, default=None,
                        help="first lower the perigee to this altitude [km] with the orbit thruster")
    p_life.add_argument("--max-years", type=_max_years_arg, default=None,
                        help="how far ahead to look [years], more than 0 and at most 100 (default: "
                             "lifetime.default_horizon_years, 30)")
    p_life.add_argument("--forecast-percentile", type=_finite_float_arg, choices=(95.0, 50.0, 5.0), default=None,
                        help="MSFC solar-activity percentile (default: lifetime.default_forecast_percentile, 50: "
                             "ESA AD10 end of life)")
    p_life.add_argument("--drag-coeff", default=None, type=_drag_coeff_arg,
                        help="drag coefficient, or 'own' for the spacecraft's (default: lifetime.default_drag_coeff, "
                             "2.2: ESA AD10 end of life)")
    p_life.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                        help="also write the lifetime as JSON: inputs, the drag used, the decay, the traces, the "
                             "provenance")
    p_life.add_argument("--explain", action="store_true",
                        help="after the result, how each figure was computed: the equation, the inputs with their "
                             "units and sources; each warning is followed by its rule")
    p_life.set_defaults(func=cmd_lifetime)


def _add_design_commands(subparsers) -> None:
    """``model``, ``check-design``, ``budgets``, ``model-analyses``, ``thermal``."""
    p_model = subparsers.add_parser("model", help="report a spacecraft's 3D model: mass properties and facets")
    p_model.add_argument("scenario", type=Path)
    p_model.add_argument("--spacecraft", help="spacecraft name (default: every one with a model)")
    p_model.add_argument("--apply", action="store_true",
                         help="write the model's mass properties and facets into the scenario file")
    p_model.add_argument("--export-obj", type=Path, metavar="PATH",
                         help="write the model as a Wavefront .obj (and .mtl) in the body frame")
    p_model.add_argument("--export-gltf", type=Path, metavar="PATH",
                         help="write the model as glTF 2.0 (.glb, or .gltf with its buffer inside), +y up")
    p_model.add_argument("--export-stk-gltf", type=Path, metavar="PATH",
                         help="write the model as glTF 2.0 for STK: joints as articulations, mounted equipment as "
                              "attach points, solar arrays as solar panel groups")
    p_model.set_defaults(func=cmd_model)

    p_design = subparsers.add_parser("check-design", help="design checks of a spacecraft's 3D model: fields of view, "
                                     "thrusters and plumes, mass budget, launcher envelope (no Basilisk needed)")
    p_design.add_argument("scenario", type=Path)
    p_design.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_design.add_argument("--samples", type=_positive_int_arg, help="rays per field of view or plume cone (default: the "
                          "spacecraft's model_analyses.samples, else 256)")
    p_design.add_argument("--explain", action="store_true", help="each finding's rule, why, fix and override")
    p_design.add_argument("--out", type=Path, metavar="JSON", help="write the record (inputs, tables, findings, "
                          "provenance)")
    p_design.add_argument("--tables", type=Path, metavar="DIR", help="write each table as CSV, with its provenance")
    p_design.set_defaults(func=cmd_check_design)

    p_budgets = subparsers.add_parser("budgets", help="the static power budget of a spacecraft's budgets section per "
                                      "system mode: loads, margins, source power, per bus; with --pointing, its "
                                      "pointing error budget (no Basilisk needed)")
    p_budgets.add_argument("scenario", type=Path)
    p_budgets.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_budgets.add_argument("--csv", action="store_true", help="print the totals of each system mode as CSV")
    p_budgets.add_argument("--explain", action="store_true", help="each finding's rule, why, fix and override")
    p_budgets.add_argument("--pointing", action="store_true",
                           help="print the pointing error budget instead (budgets.pointing): per requirement the "
                                "value at its probability, the limit and the margin in arcsec, its status, and the "
                                "contributors that enter it with their share; with --csv, as CSV")
    p_budgets.add_argument("--run", type=int, metavar="N", default=None,
                           help="with --pointing: also the absolute, mean and relative performance errors measured "
                                "from saved run N ('runs' lists them), beside the budget's values")
    p_budgets.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    p_budgets.add_argument("--batch", type=Path, metavar="DIR", default=None,
                           help="with --pointing: also the absolute, mean and relative performance errors over the "
                                "Monte Carlo batch in DIR (its summary), by each requirement's interpretation")
    p_budgets.add_argument("--report", type=Path, metavar="FILE", action="append", default=None,
                           help="write the mass, power, pointing and link budgets of every spacecraft (or of "
                                "--spacecraft) to FILE instead: .csv, .md or .pdf; give it again for another format")
    p_budgets.set_defaults(func=cmd_budgets)

    p_jitter = subparsers.add_parser("wheel-jitter", help="the pointing jitter of a spacecraft's reaction wheel "
                                     "imbalance: per wheel its speed, imbalance, torque and swing about each body "
                                     "axis (no Basilisk needed); with --run, measured in a short Basilisk run too")
    p_jitter.add_argument("scenario", type=Path)
    p_jitter.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_jitter.add_argument("--run", action="store_true", help="also measure the jitter in a short Basilisk run of the "
                          "hub and its JitterSimple wheels, beside the estimate")
    p_jitter.add_argument("--speed", action="append", metavar="WHEEL=RPM",
                          help="with --run: turn this wheel at this speed [rpm] (repeatable; default: its bias speed, "
                               "else its starting speed)")
    p_jitter.add_argument("--spectrum", type=Path, metavar="CSV", help="with --run: write the attitude's amplitude "
                          "spectrum per body axis [arcsec]")
    p_jitter.set_defaults(func=cmd_wheel_jitter)

    p_analyses = subparsers.add_parser("model-analyses", help="run the scenario and report its model analyses: "
                                       "disturbance torques, blinding, obstruction, shading, exposure, brightness")
    p_analyses.add_argument("scenario", type=Path)
    p_analyses.add_argument("--spacecraft", help="spacecraft name (default: every one with model_analyses)")
    p_analyses.add_argument("--out", type=Path, metavar="JSON", help="write the record (one spacecraft)")
    p_analyses.add_argument("--tables", type=Path, metavar="DIR", help="write each table as CSV, with its provenance")
    p_analyses.add_argument("--wheel-margin", type=float, default=0.0, metavar="PERCENT",
                            help="margin on the cyclic momentum in the wheel sizing [%%] (default 0)")
    p_analyses.set_defaults(func=cmd_model_analyses)

    p_thermal = subparsers.add_parser("thermal", help="run the scenario and solve each spacecraft's thermal model "
                                      "(nominal, hot and cold, or its own cases); or --generate one from the 3D model")
    p_thermal.add_argument("scenario", type=Path)
    p_thermal.add_argument("--spacecraft", help="spacecraft name (default: every one with a thermal model)")
    p_thermal.add_argument("--case", action="append", metavar="NAME", help="solve this case only (repeatable)")
    p_thermal.add_argument("--no-sizing", action="store_true", help="do not size the heaters (faster)")
    p_thermal.add_argument("--out", type=Path, metavar="JSON", help="write the record (one spacecraft)")
    p_thermal.add_argument("--tables", type=Path, metavar="DIR",
                           help="write the tables and the temperature and heat-flow series as CSV and their plots "
                           "as SVG, with provenance")
    p_thermal.add_argument("--network", type=Path, metavar="DIR",
                           help="write each case's thermal network for other tools: nodes, conductors and loads as "
                           "CSV, an ESATAN-style deck (.d) and a SINDA-style deck (.sinda)")
    p_thermal.add_argument("--generate", type=Path, metavar="OUT_JSON",
                           help="write the scenario with a thermal model generated from each 3D model; no run")
    p_thermal.add_argument("--replace", action="store_true", help="with --generate: replace an existing thermal model")
    p_thermal.add_argument("--element-size", type=float, metavar="M",
                           help="with --generate: cut each part into elements of about M metres (default: suggested "
                                "from the model's size)")
    p_thermal.add_argument("--sweep", action="append", metavar="PATH=V1,V2,...",
                           help="solve the first --case (default: nominal, else the "
                           "first of the model) at each value of a parameter "
                           "(e.g. faces[radiator].absorptance=0.1,0.2,0.3); repeatable")
    p_thermal.add_argument("--sensitivity", nargs="?", const="", metavar="PATHS",
                           help="one-at-a-time sensitivity of the first --case: each parameter (comma-separated "
                           "paths; default: every face's optics, conductances, dissipation, heaters, sunlight and "
                           "infrared) up and down by --relative")
    p_thermal.add_argument("--relative", type=float, default=0.1, help="the sensitivity's step, a fraction of each "
                           "value (default 0.1)")
    p_thermal.add_argument("--seek", metavar="PATH=LOW,HIGH",
                           help="goal seek in the first --case: the value of a parameter between LOW and HIGH at "
                           "which --goal is met (e.g. faces[radiator].emissivity=0.2,0.9)")
    p_thermal.add_argument("--goal", metavar="NODE:max|min|mean=DEGC",
                           help="with --seek: a node's highest, lowest or mean temperature to reach (e.g. "
                           "battery:max=30)")
    p_thermal.add_argument("--measured", type=Path, metavar="CSV",
                           help="compare the first --case with temperatures measured in a test or in flight: a "
                           "time_s or time_utc column, then a column per node or thermal sensor in degC")
    p_thermal.add_argument("--fit", action="append", metavar="PATH=LOW,HIGH",
                           help="with --measured: fit a parameter between LOW and HIGH so the case comes closest "
                           "to the measurements (repeatable; proposes values, changes no file)")
    p_thermal.add_argument("--monte-carlo", type=Path, metavar="DIR",
                           help="run the thermal model's monte_carlo section and save the batch in DIR (the Monte "
                           "Carlo view opens it)")
    p_thermal.set_defaults(func=cmd_thermal)


def _add_plan_command(subparsers) -> None:
    """``plan`` and its actions."""
    p_plan = subparsers.add_parser("plan", help="mission operations planning: opportunities, a plan, the plan flown "
                                   "and verified, operations products")
    plan_actions = p_plan.add_subparsers(dest="action", required=True)
    for action, text in (("opportunities", "target windows and station passes of the operations section"),
                         ("schedule", "make a plan (and write it, and its products)"),
                         ("verify", "fly a plan in the simulation and compare it with the planner"),
                         ("export", "write a plan's operations products"),
                         ("replan", "replan from a time, with the scenario's what-if events"),
                         ("robustness", "a seeded batch of lost passes, link, slew time and battery draws"),
                         ("compare", "compare two plans")):
        sub = plan_actions.add_parser(action, help=text)
        sub.add_argument("scenario", type=Path)
        if action in ("verify", "export", "replan", "robustness", "compare"):
            sub.add_argument("plan", type=Path, help="the plan file (JSON)")
        if action == "compare":
            sub.add_argument("other", type=Path, help="the second plan file (JSON)")
        if action == "replan":
            sub.add_argument("--from", dest="from_utc", required=True, metavar="UTC",
                             help="replan from this time (ISO 8601 UTC); earlier activities are kept")
            sub.add_argument("--plan-out", type=Path, metavar="JSON", help="write the new plan file")
        if action == "robustness":
            sub.add_argument("--runs", type=int, default=20, help="draws (default 20)")
            sub.add_argument("--seed", type=int, default=0, help="the batch's seed (default 0)")
            sub.add_argument("--lost-pass-probability", type=float, default=0.0, metavar="P",
                             help="each planned contact's pass is lost with this probability")
            sub.add_argument("--margin-sigma-db", type=float, default=0.0, metavar="DB",
                             help="sigma of an offset added to every predicted link margin")
            sub.add_argument("--slew-spread", type=float, default=0.0, metavar="F",
                             help="every slew takes 1 +- F times as long (uniform)")
            sub.add_argument("--soc-range", type=float, nargs=2, metavar=("LOW", "HIGH"),
                             help="initial state of charge drawn uniformly in [LOW, HIGH]")
            sub.add_argument("--replan", action="store_true", help="replan each draw instead of re-checking the plan")
            sub.add_argument("--out", type=Path, metavar="DIR", help="save the batch for the Monte Carlo view")
            sub.set_defaults(func=cmd_plan)
            continue
        if action == "compare":
            sub.add_argument("--out", type=Path, metavar="JSON", help="write the comparison")
            sub.set_defaults(func=cmd_plan)
            continue
        sub.add_argument("--geometry", choices=("propagation", "run", "analytic"),
                         help="where the trajectory comes from (default: the section's)")
        sub.add_argument("--from-run", action="store_true",
                         help="run the scenario first and take the geometry from the run")
        if action == "opportunities":
            sub.add_argument("--csv", type=Path, metavar="DIR", help="write the windows and passes as CSV")
            sub.set_defaults(func=cmd_plan)
            continue
        if action == "schedule":
            sub.add_argument("--seed", type=int, help="the scheduler's seed (default: the section's)")
            sub.add_argument("--iterations", type=int, help="improvement iterations (default: the section's)")
            sub.add_argument("--plan-out", type=Path, metavar="JSON", help="write the plan file")
        if action == "verify":
            sub.add_argument("--strict", action="store_true", help="exit 1 when anything is flagged")
        sub.add_argument("--out", type=Path, metavar="DIR", required=action == "export",
                         help="write the operations products (and the verification) to DIR")
        sub.set_defaults(func=cmd_plan)


def _add_analysis_commands(subparsers) -> None:
    """``reentry``, ``budget``, ``link-budget``, ``control-margins``, ``radiation-belts``,
    ``radiation-dose``."""
    p_reentry = subparsers.add_parser("reentry", help="a preliminary re-entry casualty estimate from the 3D model "
                                      "(DAS-like, simplified)")
    p_reentry.add_argument("scenario", type=Path)
    p_reentry.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_reentry.add_argument("--population-density", type=float, metavar="PER_KM2",
                           help="people per km^2 under the re-entry (no default): gives the casualty risk")
    p_reentry.add_argument("--out", type=Path, metavar="JSON", help="write the record")
    p_reentry.set_defaults(func=cmd_reentry)

    p_budget = subparsers.add_parser("budget", help="delta-V and propellant budget (ESA AD10 style)")
    p_budget.add_argument("scenario", type=Path)
    p_budget.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_budget.add_argument("--run", action="store_true",
                          help="run the scenario first, for orbit control and formation keeping")
    # --altitudes already sweeps the launch delays at each altitude, and
    # silently overrode --launch-delays (audit L8): one or the other.
    budget_sweep = p_budget.add_mutually_exclusive_group()
    budget_sweep.add_argument("--launch-delays", action="store_true",
                              help="repeat the budget for launches 1-5 years late (ESA AD10 Sec. 5.5)")
    budget_sweep.add_argument("--altitudes", nargs="?", const="auto", type=_altitudes_arg, default=None,
                              metavar="KM,KM,...",
                              help="launch-delay sweep at each altitude [km] (default: five around the "
                                   "spacecraft's own), against the tank")
    p_budget.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                          help="also write the budget as JSON: inputs, rules, rows with their traces, notes, the "
                               "provenance (with --launch-delays or --altitudes: every case of the sweep or trade)")
    p_budget.add_argument("--explain", action="store_true",
                          help="after the table, how each number was computed: the equation, the inputs with their "
                               "units and sources, and the AD10 section")
    p_budget.set_defaults(func=cmd_budget)

    p_link = subparsers.add_parser("link-budget", help="the downlink's Eb/N0 budget at a slant range (no Basilisk "
                                                       "needed)")
    p_link.add_argument("scenario", type=Path)
    p_link.add_argument("--spacecraft", help="spacecraft name (default: the first with an rf_link)")
    p_link.add_argument("--station", help="ground station name (default: the first)")
    p_link.add_argument("--range-km", type=_finite_float_arg, default=None,
                        help="slant range [km] (default: the longest of a pass, at the station's minimum elevation, "
                             "for a circular orbit at the semi-major axis)")
    p_link.add_argument("--elevation-deg", type=_finite_float_arg, default=None,
                        help="elevation [deg] for the default range (default: the station's min_elevation_deg)")
    p_link.add_argument("--pointing-deg", type=_finite_float_arg, default=0.0,
                        help="angle between the antenna's boresight and the station [deg] (default: 0)")
    p_link.add_argument("--explain", action="store_true",
                        help="how each figure was computed: the equation, the inputs with their units and sources")
    p_link.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                        help="also write the budget as JSON: inputs, figures, traces, the provenance")
    p_link.set_defaults(func=cmd_link_budget)

    p_margins = subparsers.add_parser("control-margins", help="the attitude loop of a spacecraft: natural frequency, "
                                      "damping and settling time of its gains, then its gain and delay margins, "
                                      "found by running the scenario again with a gain and a delay in the loop")
    p_margins.add_argument("scenario", type=Path)
    p_margins.add_argument("--spacecraft", help="spacecraft name (default: the first with an attitude controller)")
    p_margins.add_argument("--gains-only", action="store_true",
                           help="only what the gains give and the predicted margins, with no runs (no Basilisk "
                                "needed)")
    p_margins.add_argument("--max-gain", type=_finite_float_arg, default=10.0,
                           help="the largest loop gain to try, above 1 (default: 10, that is 20 dB)")
    p_margins.add_argument("--min-gain", type=_finite_float_arg, default=0.25,
                           help="the smallest loop gain to try, between 0 and 1 (default: 0.25, that is -12 dB)")
    p_margins.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                           help="also write the record: the read-out, every run, the margins, the provenance")
    p_margins.set_defaults(func=cmd_control_margins)

    p_test = subparsers.add_parser("controller-test", help="a turn that settles, flown with a spacecraft's own "
                                   "attitude controller and with others: settling time, overshoot, final error, peak "
                                   "torque and wheel speed of each")
    p_test.add_argument("scenario", type=Path)
    p_test.add_argument("--spacecraft", help="spacecraft name (default: the first with an attitude controller)")
    p_test.add_argument("--turn", type=_finite_float_arg, default=30.0,
                        help="how far from its target the spacecraft starts [deg] (default: 30)")
    p_test.add_argument("--axis", choices=("all", "x", "y", "z"), default="all",
                        help="the body axis of the turn (default: all three)")
    p_test.add_argument("--band", type=_finite_float_arg, default=1.0,
                        help="settled when the error stays below this [deg] (default: 1)")
    p_test.add_argument("--duration", type=_finite_float_arg, default=None,
                        help="the length of each run [s] (default: long enough for the slowest to settle)")
    p_test.add_argument("--controllers", metavar="LIST", default=None,
                        help="the others to compare with, comma separated: mrpFeedback, mrpPD, mrpSteering, "
                             "prvSteering, or none (default: all)")
    p_test.add_argument("--programs", metavar="LIST", default=None,
                        help="your own programs to test too, comma separated: the ids of firmware projects that are the "
                             "spacecraft's control law in C or its attitude flight software. Each is built and run on "
                             "your computer with your rights")
    p_test.add_argument("--run-build-commands", action="store_true",
                        help="run the build commands that a program's project has of its own")
    p_test.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                        help="also write the record: every figure, the error over time, the provenance")
    p_test.set_defaults(func=cmd_controller_test)

    p_belts = subparsers.add_parser("radiation-belts", help="the trapped protons and electrons (NASA AP8 and AE8) "
                                    "along a spacecraft's orbit: mean and peak flux and fluence per energy")
    _add_belts_options(p_belts)
    p_belts.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                         help="also write the record: choices, maps, spectra, notes, provenance")
    p_belts.set_defaults(func=cmd_radiation_belts)

    p_dose = subparsers.add_parser("radiation-dose", help="the dose of the trapped protons and electrons behind an "
                                   "aluminium shield, per thickness (NIST SHIELDOSE-2 tables)")
    _add_belts_options(p_dose)
    p_dose.add_argument("--material", default="silicon", metavar="NAME",
                        choices=("silicon", "silicon-dioxide", "gallium-arsenide", "aluminium", "graphite",
                                 "lithium-fluoride", "calcium-fluoride", "water", "tissue", "bone", "air"),
                        help="what the dose is in: silicon (default), silicon-dioxide, gallium-arsenide, aluminium, "
                             "graphite, lithium-fluoride, calcium-fluoride, water, tissue, bone or air")
    p_dose.add_argument("--shape", choices=("sphere", "slab", "medium"), default="sphere",
                        help="the shield: the centre of a solid sphere, from all sides (default), behind a slab, or "
                             "inside a thick slab, both from one side")
    p_dose.add_argument("--shield", type=_finite_float_arg, nargs="+", metavar="MM", default=None,
                        help="thicknesses of aluminium [mm], 0.05 to 100 (default: 18 of them)")
    p_dose.add_argument("--years", type=_finite_float_arg, default=1.0,
                        help="length of the mission [yr], at the run's mean flux (default: 1)")
    p_dose.add_argument("--out", type=Path, metavar="FILE.json", default=None,
                        help="also write the record: choices, dose per thickness, notes, provenance")
    p_dose.set_defaults(func=cmd_radiation_dose)


def _add_belts_options(parser: argparse.ArgumentParser) -> None:
    """What ``radiation-belts`` and ``radiation-dose`` share: the scenario, the run and how the belt maps are read."""
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    parser.add_argument("--run", type=int, metavar="N", default=None,
                        help="use saved run N of this scenario ('runs' lists them; default: run the scenario now)")
    parser.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    parser.add_argument("--solar", choices=("worst", "minimum", "maximum"), default="worst",
                        help="solar activity: worst takes AP8 MIN and AE8 MAX, the maps with more flux (default)")
    parser.add_argument("--field", choices=("map", "date"), default="map",
                        help="the magnetic field the maps are read in: their own, of 1960 or 1970 (default), or the "
                             "run date's (too much flux in low orbits)")


def _add_data_commands(subparsers) -> None:
    """The data and set-up commands: ``network``, ``kernels-status``, ``earth-orientation``,
    ``plugins``, ``history``, ``project``, ``small-bodies``, ``gaseous-attenuation``,
    ``radiation-maps``."""
    p_network = subparsers.add_parser("network", help="the network policy: offline or online, what each download "
                                                       "may contact, the log; --offline on|off")
    p_network.add_argument("--offline", choices=("on", "off"), default=None,
                           help="work offline (no downloads) or not; refused while your administrator sets it")
    p_network.set_defaults(func=cmd_network)

    p_kernels = subparsers.add_parser("kernels-status", help="fetch/check SPICE kernel cache status")
    p_kernels.set_defaults(func=cmd_kernels_status)

    p_eop = subparsers.add_parser("earth-orientation",
                                  help="IERS-based Earth orientation files: status, --fetch, --import, --rollback")
    eop_action = p_eop.add_mutually_exclusive_group()
    eop_action.add_argument("--fetch", action="store_true", help="download the current NAIF Earth PCKs (internet)")
    eop_action.add_argument("--import", dest="import_files", nargs="+", type=Path, metavar="FILE",
                            help="install Earth PCK .bpc files from disk (a .cmt next to each is read too)")
    eop_action.add_argument("--rollback", action="store_true", help="restore the previously installed files")
    p_eop.set_defaults(func=cmd_earth_orientation)

    p_plugins = subparsers.add_parser("plugins", help="the plugins loaded: their parameters, rules and models")
    p_plugins.set_defaults(func=cmd_plugins)

    p_history = subparsers.add_parser("history", help="a scenario's change history, newest first (reads only)")
    p_history.add_argument("scenario", type=Path)
    p_history.add_argument("--spacecraft", help="only this spacecraft's changes (and the scenario's own)")
    p_history.add_argument("--field", help="only changes whose path contains this, e.g. dry_mass_kg")
    p_history.set_defaults(func=cmd_history)

    p_project = subparsers.add_parser("project", help="a project file (.smsproj): export the scenarios of a folder, "
                                                      "or import one")
    project_actions = p_project.add_subparsers(dest="action", required=True)
    p_project_export = project_actions.add_parser(
        "export", help="write the scenarios of FOLDER, every file they name and their histories to a .smsproj file")
    p_project_export.add_argument("folder", type=Path, help="the folder whose *.json scenarios go in")
    p_project_export.add_argument("--out", type=Path, help="the project file (default: FOLDER/<folder name>.smsproj)")
    p_project_export.add_argument("--results", action="store_true",
                                  help="also the last saved run of each scenario (off by default)")
    p_project_import = project_actions.add_parser(
        "import", help="check a .smsproj file and read it into FOLDER; nothing runs")
    p_project_import.add_argument("project", type=Path, help="the .smsproj file")
    p_project_import.add_argument("folder", type=Path,
                                  help="the folder to read it into (made when needed; a different file of the "
                                       "project already there stops the import)")
    p_project.set_defaults(func=cmd_project)

    p_small = subparsers.add_parser("small-bodies",
                                    help="small-body files (433 Eros ephemeris and shape): status, --fetch, --import")
    small_action = p_small.add_mutually_exclusive_group()
    small_action.add_argument("--fetch", action="store_true",
                              help="download the Eros ephemeris (NAIF) and shape (Basilisk support data) (internet)")
    small_action.add_argument("--import", dest="import_file", type=Path, metavar="FILE",
                              help="install the Eros ephemeris kernel eros_1900_2100.bsp from disk")
    p_small.set_defaults(func=cmd_small_bodies)

    p_ephemeris = subparsers.add_parser("ephemeris",
                                        help="the planetary ephemeris DE440 (sim_settings.ephemeris): status, --fetch, "
                                             "--import")
    ephemeris_action = p_ephemeris.add_mutually_exclusive_group()
    ephemeris_action.add_argument("--fetch", action="store_true",
                                  help="download de440.bsp (114 MiB) from NAIF (internet)")
    ephemeris_action.add_argument("--import", dest="import_file", type=Path, metavar="FILE",
                                  help="install de440.bsp from disk")
    p_ephemeris.set_defaults(func=cmd_ephemeris)

    p_gases = subparsers.add_parser("gaseous-attenuation",
                                    help="ITU-R P.676-13's data file Part 1 (link.atmospheric_loss): status, --fetch, "
                                         "--import")
    gases_action = p_gases.add_mutually_exclusive_group()
    gases_action.add_argument("--fetch", action="store_true", help="download Part 1 from the ITU (internet)")
    gases_action.add_argument("--import", dest="import_file", type=Path, metavar="FILE",
                              help="install Part 1 (R11010000020001TXTM.txt, the ITU's file) from disk")
    p_gases.set_defaults(func=cmd_gaseous_attenuation)

    p_maps = subparsers.add_parser("radiation-maps", help="the trapped radiation maps (AP8 in the package, AE8 on "
                                   "request): status, --fetch, --import")
    maps_action = p_maps.add_mutually_exclusive_group()
    maps_action.add_argument("--fetch", action="store_true", help="download the electron maps AE8 from NASA's package "
                             "on PyPI (internet); shows their licence and asks first")
    maps_action.add_argument("--import", dest="import_files", type=Path, nargs=2, metavar="FILE",
                             help="install ae8min.asc and ae8max.asc from disk")
    p_maps.add_argument("--accept-licence", action="store_true",
                        help="with --fetch: accept the licence of the electron maps (NOSA-1.3) without being asked")
    p_maps.set_defaults(func=cmd_radiation_maps)


def _add_exchange_commands(subparsers) -> None:
    """The exchange commands: CCSDS messages, IDM-CIC models, the flight-software export, SIL."""
    p_export_script = subparsers.add_parser(
        "export-script", help="write a scenario as a Python script; its values are in a marked block that "
                              "import-script reads back")
    p_export_script.add_argument("scenario", type=Path)
    p_export_script.add_argument("--out", type=Path, required=True, help="the script file to write (.py)")
    p_export_script.set_defaults(func=cmd_export_script)
    p_import_script = subparsers.add_parser(
        "import-script", help="bring the values of an exported script back into a scenario file (the script is "
                              "read, never run)")
    p_import_script.add_argument("script", type=Path, help="a script written by export-script")
    p_import_script.add_argument("scenario", type=Path, help="the scenario file that the values go into")
    p_import_script.add_argument("--out", type=Path, help="write the updated scenario here (default: overwrite)")
    p_import_script.add_argument("--dry-run", action="store_true", help="print the differences, write nothing")
    p_import_script.set_defaults(func=cmd_import_script)
    p_ccsds = subparsers.add_parser("ccsds-validate", help="check CCSDS OPM/OMM/OEM (KVN) files (no Basilisk needed)")
    p_ccsds.add_argument("files", nargs="+", type=Path)
    p_ccsds.set_defaults(func=cmd_ccsds_validate)
    p_ccsds_out = subparsers.add_parser("ccsds-export",
                                        help="write each spacecraft's initial state as a CCSDS OPM (or OMM for a TLE)")
    p_ccsds_out.add_argument("scenario", type=Path)
    p_ccsds_out.add_argument("--out", type=Path, required=True, help="output directory")
    p_ccsds_out.set_defaults(func=cmd_ccsds_export)
    p_ccsds_in = subparsers.add_parser("ccsds-import", help="set a spacecraft's orbit from a CCSDS OPM or TLE-based OMM")
    p_ccsds_in.add_argument("message", type=Path)
    p_ccsds_in.add_argument("scenario", type=Path)
    p_ccsds_in.add_argument("--spacecraft", required=True)
    p_ccsds_in.add_argument("--set-epoch", action="store_true", help="move the scenario epoch to the OPM's epoch")
    p_ccsds_in.add_argument("--out", type=Path, help="write the updated scenario here (default: overwrite)")
    p_ccsds_in.set_defaults(func=cmd_ccsds_import)

    p_idm_info = subparsers.add_parser("idm-info", help="list an IDM-CIC model's elements, configurations and "
                                                        "approximations (IDM-CIC is (c) CNES); writes nothing")
    p_idm_info.add_argument("model", type=Path, help="the .idm file")
    p_idm_info.add_argument("--configuration", help="a saved configuration's id or name (default: the default values)")
    p_idm_info.add_argument("--body-element", help="the element whose frame is the body frame (default: chosen)")
    p_idm_info.set_defaults(func=cmd_idm_info)
    p_idm_in = subparsers.add_parser("idm-import", help="build or update a spacecraft's 3D model from an IDM-CIC model "
                                                        "(IDM-CIC is (c) CNES)")
    p_idm_in.add_argument("model", type=Path, help="the .idm file")
    p_idm_in.add_argument("scenario", type=Path)
    p_idm_in.add_argument("--spacecraft", required=True)
    p_idm_in.add_argument("--configuration", help="a saved configuration's id or name (default: the default values)")
    p_idm_in.add_argument("--stowed-configuration",
                          help="a configuration whose poses become the stowed configuration (e.g. the launch one)")
    p_idm_in.add_argument("--body-element", help="the element whose frame is the body frame (default: chosen)")
    p_idm_in.add_argument("--apply-facets", action="store_true",
                          help="also build drag and solar pressure facets from the imported boxes, cylinders, cones "
                               "and spheres (off by default: the file gives no surface coefficients)")
    p_idm_in.add_argument("--origin", choices=("element", "cog"),  # idm_import.ORIGINS
                          help="where the origin of the spacecraft's body frame goes: 'element', the body "
                               "element's frame as in IDM-CIC, or 'cog', the centre of gravity of the model (every "
                               "position of the spacecraft is moved with it); default: where the last import put "
                               "it, else 'element'")
    p_idm_in.add_argument("--devices", action="store_true",
                          help="also add the sensors and actuators found by name (star trackers, gyros, sun "
                               "sensors, magnetometers, reaction wheels, magnetorquers), each along the axis its shapes show "
                               "(a field-of-view cone, or a wheel's or rod's cylinder; else its +z axis), with the catalog product its name names and the values of its mapped properties "
                               "(--property-map); without either it runs with Basilisk's defaults until its values "
                               "are set. Thrusters whose plume cone shows their direction go to the 3D model's "
                               "equipment, for the design checks (plume impingement, thrust authority), with the "
                               "thrust of their product or mapped property")
    p_idm_in.add_argument("--bus-load", metavar="MODE",
                          help="set the power budget's bus load to the power of the imported equipment in this "
                               "system mode of the model (its name; idm-info lists them), or 'average' for the "
                               "duty-cycle average when the model's duty cycles add up to one")
    p_idm_in.add_argument("--solar-panels", choices=("+", "-"),
                          help="set the power budget's panel area and normal from the solar array panels found by "
                               "name (the largest group along one normal line); + or - says which side of that "
                               "line carries the cells, which the file does not say. Without a power budget, one is "
                               "made with the editor's panel efficiency and battery until they are set")
    p_idm_in.add_argument("--property-map", action="append", metavar="'NAME=KIND.PARAM[UNIT]'",
                          help="read a property the model's equipment carry as a device or battery value, in the "
                               "unit given, e.g. 'Torque=reaction_wheel.u_max[mN*m]' (repeat for each; 'none' for "
                               "none). Without it, the mapping of the spacecraft's last IDM-CIC import is used. "
                               "idm-info lists the properties and the values they can give")
    p_idm_in.add_argument("--battery", action="store_true",
                          help="set the power budget's battery capacity from the batteries' mapped capacity "
                               "property (battery.capacity_wh), added up")
    p_idm_in.add_argument("--budgets", action="store_true",
                          help="also write the spacecraft's budgets section: one equipment item per imported unit "
                               "that draws power, with the power modes its system modes use, and one system mode per "
                               "system mode of the model with its duty cycle (the budgets command prints the power "
                               "budget). The converter efficiency, the distribution loss and the margins are "
                               "placeholders (TBD): the file does not give them")
    p_idm_in.add_argument("--out", type=Path, help="write the updated scenario here (default: overwrite)")
    p_idm_in.set_defaults(func=cmd_idm_import)

    p_fsw = subparsers.add_parser("export-fsw",
                                  help="export a spacecraft's flight software as a standalone C project (needs Basilisk)")
    p_fsw.add_argument("scenario", type=Path)
    p_fsw.add_argument("--spacecraft", required=True)
    p_fsw.add_argument("--out", type=Path, required=True, help="the export folder (empty, or an earlier export)")
    p_fsw.add_argument("--steps", type=int, default=None, help="flight-software steps to record for the tests (200)")
    p_fsw.add_argument("--overwrite", action="store_true", help="replace an earlier export in --out")
    p_fsw.add_argument("--record", action="store_true", help="record the export in the scenario file")
    p_fsw.set_defaults(func=cmd_export_fsw)
    p_fsw_status = subparsers.add_parser("fsw-status",
                                         help="check the scenario's recorded flight-software exports (stale or not)")
    p_fsw_status.add_argument("scenario", type=Path)
    p_fsw_status.set_defaults(func=cmd_fsw_status)

    p_sil = subparsers.add_parser("sil", help="run a spacecraft's flight software as an external program in the "
                                              "loop and compare it with the simulation's own (needs Basilisk)")
    p_sil.add_argument("scenario", type=Path)
    p_sil.add_argument("--spacecraft", required=True)
    p_sil.add_argument("--binary", type=Path, required=True,
                       help="the program: an export's fsw_host or fsw_adapter_host, its python/fsw_starter.py (run with "
                            "this Python), or any program following SIL_CONTRACT.md; it is run as <binary> sil "
                            "<address>")
    p_sil.add_argument("--also", type=_spacecraft_program_arg, action="append", default=[], metavar="SPACECRAFT=PROGRAM",
                       help="also fly PROGRAM as SPACECRAFT's flight software in the same run; repeat for more "
                            "spacecraft")
    p_sil.add_argument("--transport", choices=("auto", "unix", "tcp", "pipe"), default="auto",
                       help="the link: auto (a Unix socket, TCP on Windows), unix, tcp, or pipe (two inherited "
                            "pipes, no socket; programs exported or built by this version and later)")
    p_sil.add_argument("--deadline-ms", type=_finite_float_arg, default=None,
                       help="an answer later than this counts as a dropped step (default: none, pure lock-step)")
    p_sil.add_argument("--step-timeout", type=_finite_float_arg, default=10.0, help="seconds without any answer before failing")
    p_sil.add_argument("--handshake-timeout", type=_finite_float_arg, default=30.0, help="seconds to connect and say HELLO")
    p_sil.add_argument("--report", type=Path, help="write the full report (JSON) here, also when the run fails")
    p_sil.add_argument("--residuals-csv", type=Path,
                       help="write the sampled residuals (CSV) here, also when the run fails")
    p_sil.add_argument("--max-error", type=_finite_float_arg, default=None,
                       help="exit with status 5 if any residual is larger, or an output was never written")
    p_sil.add_argument("--debug", action="store_true",
                       help="debug mode: no handshake or step time limit and no deadline; prints the program's "
                            "process id and a command to attach a debugger, and waits for Enter before the run")
    p_sil.add_argument("--wrapper", metavar="COMMAND",
                       help="start the program through this command, such as \"gdb --args\", \"lldb --\" or "
                            "\"valgrind\"; implies --debug; the command gets this terminal")
    p_sil.add_argument("--wheel-firmware", metavar="PROJECT", default=None,
                       help="also fly this firmware project on the spacecraft's wheels: the app builds it for each "
                            "wheel, and the run steps at its rate (firmware in the loop, slice FIL-19)")
    p_sil.add_argument("--run-build-commands", action="store_true",
                       help="with --wheel-firmware: run the project's own build commands, if it has any, with your "
                            "rights")
    p_sil.add_argument("--trace-dir", type=Path, default=None, metavar="DIR",
                       help="record the run in DIR, also when it fails: inputs.trace, outputs.trace and "
                            "reference.trace (the export's trace format), report.json and fsw.log; replay it with "
                            "<binary> replay DIR/inputs.trace DIR/replayed.trace --expect DIR/outputs.trace")
    p_sil.add_argument("--pace", type=_pace_arg, default=None, metavar="FACTOR",
                       help="hold each step to the host's clock: 1 is real time, 2 twice as fast; without it the "
                            "run goes as fast as the program answers")
    p_sil.add_argument("--telemetry-port", type=_udp_port_arg, default=None, metavar="PORT",
                       help="send the run's messages live as CCSDS space packets to this UDP port of this computer "
                            "(127.0.0.1), for ground software that reads the export's icd.xtce.xml; each other "
                            "spacecraft of --also has the next port")
    p_sil.add_argument("--telemetry-interval", type=_rtol_arg, default=1.0, metavar="SECONDS",
                       help="with --telemetry-port: the simulated time between two sets of packets (default 1; 0: "
                            "each step)")
    p_sil.add_argument("--tests", type=Path, nargs="+", default=None, metavar="FILE",
                       help="Python test files: each test_<name>(sil) function gets the run (SilRun) and checks it; "
                            "running them runs their code")
    p_sil.add_argument("--junit", type=Path, default=None, metavar="PATH",
                       help="write the checks (criteria, --max-error, --tests) as JUnit XML, also when the run fails")
    p_sil.add_argument("--summary-md", type=Path, default=None, metavar="PATH",
                       help="write the checks as a Markdown table (for a CI job summary)")
    add_link_arguments(p_sil, "the folder of --trace-dir")
    add_cfs_arguments(p_sil, "the folder of --trace-dir")
    p_sil.set_defaults(func=cmd_sil)


def _add_space_weather_commands(subparsers) -> None:
    """``spaceweather-resolve``, ``spaceweather-download``."""
    p_sw = subparsers.add_parser("spaceweather-resolve",
                                  help="resolve space weather for a scenario without running it (no Basilisk needed)")
    p_sw.add_argument("scenario", type=Path)
    p_sw.set_defaults(func=cmd_spaceweather_resolve)

    p_swd = subparsers.add_parser("spaceweather-download",
                                  help="download CelesTrak's space-weather file (needs internet; running it is "
                                       "the consent)")
    p_swd.add_argument("--dataset", default="SW-All", choices=("SW-All", "SW-Last5Years"),
                       help="the CelesTrak file (default: SW-All)")
    p_swd.set_defaults(func=cmd_spaceweather_download)


def _add_generator_commands(subparsers) -> None:
    """The scenario generators."""
    p_const = subparsers.add_parser(
        "generate-constellation",
        help="generate a Walker-pattern constellation from a template scenario (no Basilisk needed)",
    )
    p_const.add_argument("scenario", type=Path, help="scenario file to load the template spacecraft/gravity from")
    p_const.add_argument("--out", type=Path, required=True, help="scenario file to write the result to")
    p_const.add_argument("--template-spacecraft", type=str, default=None,
                          help="name of the spacecraft to clone into the constellation (required if the input "
                               "scenario has more than one spacecraft)")
    p_const.add_argument("--total-satellites", type=int, required=True, help="T -- total satellite count")
    p_const.add_argument("--planes", type=int, required=True, help="P -- number of orbital planes")
    p_const.add_argument("--phasing-factor", type=int, required=True, help="F -- Walker phasing factor, 0 <= F < P")
    p_const.add_argument("--altitude-km", type=_finite_float_arg, required=True, help="circular-orbit altitude [km]")
    p_const.add_argument("--inclination-deg", type=_finite_float_arg, required=True, help="orbit inclination [deg]")
    p_const.add_argument("--pattern", choices=["delta", "star"], default="delta",
                          help="Walker-Delta (RAAN spread over 360deg) or Walker-Star (180deg); default delta")
    p_const.add_argument("--eccentricity", type=_finite_float_arg, default=0.0)
    p_const.add_argument("--arg-periapsis-deg", type=_finite_float_arg, default=0.0)
    p_const.add_argument("--raan-offset-deg", type=_finite_float_arg, default=0.0,
                          help="rotates the whole constellation's RAAN reference")
    p_const.add_argument("--name-prefix", type=str, default="sat",
                          help="generated spacecraft are named '{prefix}-{plane:02d}-{slot:02d}'")
    p_const.add_argument("--phasing-keeping", action="store_true",
                          help="hold each plane's spacing: the plane's first satellite is the chief, every other "
                               "one keeps its slot's along-track separation from it (the template needs "
                               "station-keeping)")
    p_const.add_argument("--phasing-control-law", choices=PHASING_CONTROL_LAWS,
                          default="drift_orbit", help="the law that holds the spacing; default drift_orbit")
    p_const.add_argument("--append", action="store_true",
                          help="add the generated satellites to the template scenario's existing spacecraft "
                               "instead of replacing them")
    p_const.set_defaults(func=cmd_generate_constellation)

    p_phasing = subparsers.add_parser(
        "generate-phasing-formation",
        help="generate a follower spacecraft holding a phasing formation with an existing chief "
             "(needs a Basilisk build -- computes the follower's orbit via a real Hill-frame transform)",
    )
    p_phasing.add_argument("scenario", type=Path, help="scenario file to load the chief/template spacecraft from")
    p_phasing.add_argument("--out", type=Path, required=True, help="scenario file to write the result to")
    p_phasing.add_argument("--chief", type=str, required=True, help="name of the existing chief spacecraft")
    p_phasing.add_argument("--follower-name", type=str, required=True, help="name for the new follower spacecraft")
    p_phasing.add_argument("--template-spacecraft", type=str, default=None,
                            help="name of the spacecraft to clone the follower's non-orbit fields from "
                                 "(default: the chief itself)")
    p_phasing.add_argument("--radial-km", type=_finite_float_arg, default=0.0,
                            help="Hill-frame radial (R) offset at epoch [km] -- starting geometry only, not "
                                 "actively held (see PhasingKeepingController's own docstring)")
    p_phasing.add_argument("--along-track-km", type=_finite_float_arg, required=True,
                            help="Hill-frame along-track (T) offset at epoch [km] -- becomes "
                                 "phasing_keeping.target_separation_km, the ACTIVELY HELD separation")
    p_phasing.add_argument("--cross-track-km", type=_finite_float_arg, default=0.0,
                            help="Hill-frame cross-track (N) offset at epoch [km] -- starting geometry only, "
                                 "not actively held")
    p_phasing.add_argument("--reconfiguration-interval-days", type=_finite_float_arg, default=90.0)
    p_phasing.add_argument("--tolerance-fraction", type=_finite_float_arg, default=0.10)
    p_phasing.add_argument("--restore-tolerance-fraction", type=_finite_float_arg, default=0.02)
    p_phasing.add_argument("--correction-window-days", type=_finite_float_arg, default=3.0)
    p_phasing.add_argument("--max-drift-days", type=_finite_float_arg, default=90.0)
    p_phasing.add_argument("--max-delta-semi-major-axis-km", type=_finite_float_arg, default=3.0)
    p_phasing.add_argument("--station-keeping-target-altitude-km", type=_finite_float_arg, default=None,
                            help="default: derived from the chief's own altitude at generation time")
    p_phasing.add_argument("--station-keeping-deadband-km", type=_finite_float_arg, default=2.0)
    p_phasing.add_argument("--thrust-n", type=_finite_float_arg, default=0.05, help="shared thruster thrust [N]")
    p_phasing.add_argument("--isp-s", type=_finite_float_arg, default=1500.0, help="shared thruster specific impulse [s]")
    p_phasing.add_argument("--propellant-kg", type=_finite_float_arg, default=5.0, help="shared tank propellant [kg]")
    p_phasing.add_argument("--eclipse-sunlit-threshold", type=_finite_float_arg, default=0.99,
                            help="minimum shadow factor [-] (1.0 = full sunlight) before a station-keeping "
                                 "reboost burn may fire")
    p_phasing.add_argument("--min-on-time-s", type=_finite_float_arg, default=0.0,
                            help="shared thruster's minimum firing duration [s] (minimum impulse bit = "
                                 "thrust x this); 0 = ideal")
    p_phasing.add_argument("--eccentricity-neutral-burns", action="store_true",
                            help="gate firings so long eclipse-interrupted burns don't change eccentricity")
    p_phasing.add_argument("--control-law", choices=PHASING_CONTROL_LAWS, default="drift_orbit",
                            help="drift_orbit (occasional burns), mean_oe (Basilisk meanOEFeedback) or "
                                 "hill_pd (Basilisk hillFrameRelativeControl, close formations); see "
                                 "the User Manual's 'Formation control laws'")
    p_phasing.set_defaults(func=cmd_generate_phasing_formation)

    p_roe = subparsers.add_parser(
        "generate-roe-formation",
        help="generate a follower in a formation of relative orbital elements (ROE) with an existing chief "
             "(needs a Basilisk build -- places it with the mean/osculating element mapping)",
    )
    p_roe.add_argument("scenario", type=Path, help="scenario file to load the chief/template spacecraft from")
    p_roe.add_argument("--out", type=Path, required=True, help="scenario file to write the result to")
    p_roe.add_argument("--chief", type=str, required=True, help="name of the existing chief spacecraft")
    p_roe.add_argument("--follower-name", type=str, required=True, help="name for the new follower spacecraft")
    p_roe.add_argument("--template-spacecraft", type=str, default=None,
                       help="spacecraft to clone the follower from, with its station keeping (default: the chief)")
    where = p_roe.add_mutually_exclusive_group(required=True)
    where.add_argument("--roe", type=str, help="six ROE times the chief's semi-major axis [m]: "
                                               "a_da,a_dlambda,a_dex,a_dey,a_dix,a_diy")
    where.add_argument("--safe", type=str, help="a passively safe formation [m, deg]: along,radial,cross[,phase] "
                                                "(parallel e/i vectors; phase 90 deg by default)")
    p_roe.add_argument("--control-law", choices=ROE_CONTROL_LAWS, default="impulsive",
                       help="impulsive (the tool's burns, planned with the J2 model) or continuous (Basilisk "
                            "meanOEFeedback)")
    p_roe.set_defaults(func=cmd_generate_roe_formation)


def _add_gui_command(subparsers) -> None:
    """``gui``."""
    p_gui = subparsers.add_parser("gui", help="launch the PySide6 GUI shell")
    p_gui.add_argument("scenario", nargs="?", default=None,
                       help="a scenario file to open (what a file manager's Open with passes)")
    p_gui.set_defaults(func=cmd_gui)

    p_snapshot = subparsers.add_parser("snapshot", help="run a scenario and write its 3D view at given times as "
                                                        "PNG files, for reports (needs the GUI installed)")
    p_snapshot.add_argument("scenario", type=Path, help="the scenario file to run")
    p_snapshot.add_argument("--at", type=_seconds_arg, nargs="+", required=True, metavar="SECONDS",
                            help="the times of the stills, in seconds from the run's start")
    p_snapshot.add_argument("--out-dir", type=Path, default=Path("stills"), help="the folder the PNG files go to")
    p_snapshot.add_argument("--camera", default="",
                            help="a camera of the 3D view as its list names it, e.g. \"Follow ...\" (default: "
                                 "Whole orbit)")
    p_snapshot.add_argument("--size", type=_size_arg, default=(1280, 720), metavar="WIDTHxHEIGHT",
                            help="the picture's size in pixels (default 1280x720)")
    p_snapshot.add_argument("--allow-scripts", action="store_true",
                            help="run the scenario's script_block commands (only for files you trust)")
    p_snapshot.set_defaults(func=cmd_snapshot)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spacemissionstudio", description=_HELP_DESCRIPTION,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-V", "--version", action=_VersionAction,
                        help="show the SpaceMissionStudio, Basilisk and Python versions and exit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    _add_run_commands(subparsers)
    _add_monte_carlo_command(subparsers)
    add_sweep_command(subparsers, _positive_int_arg)
    add_solve_command(subparsers, _positive_int_arg)
    _add_lifetime_command(subparsers)
    _add_design_commands(subparsers)
    _add_plan_command(subparsers)
    _add_analysis_commands(subparsers)
    _add_data_commands(subparsers)
    _add_exchange_commands(subparsers)
    add_fil_command(subparsers)
    _add_space_weather_commands(subparsers)
    add_orbit_design_command(subparsers)
    add_sun_outages_command(subparsers)
    add_contact_command(subparsers)
    add_ground_link_command(subparsers, _spacecraft_program_arg)
    add_cfs_command(subparsers)
    add_make_tle_command(subparsers)
    add_coverage_command(subparsers)
    add_payloads_command(subparsers)
    add_orbit_knowledge_command(subparsers)
    _add_generator_commands(subparsers)
    _add_gui_command(subparsers)
    return parser


def main(argv: list | None = None) -> int:
    # First thing, before anything else can fail -- see logging_setup's
    # own module docstring for why. Also covers `spacemissionstudio gui`
    # (cmd_gui() dispatches into gui.app.main(), which calls this same,
    # idempotent function itself too -- see its own docstring -- so
    # direct-launching the GUI via `python3 -m spacemissionstudio.gui.app`
    # gets it either way).
    if (sys.argv[1:] if argv is None else list(argv)) in (["--version"], ["-V"]):
        print(version_text())  # nothing to log: no log file and no "Logging to" line for a version query
        return 0
    configure_logging()
    network.install_guard()  # no other computer is reached but for a download the user asks for
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:  # Ctrl-C: a message and the usual status, not a traceback (audit L10)
        print("Interrupted.", file=sys.stderr)
        return 130
    except OSError as exc:
        # A file a command could not write or read that the command itself
        # does not report (saves, the SIL report, the Monte Carlo sidecar;
        # audit L9): one line and status 3, not a traceback.
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001 -- a fault, not the input: its own status, the traceback in the log
        # Status 1 said "invalid input" (ICD-02), so scripts could not tell a
        # bug from a bad file (audit R13).
        log = get_log_file_path()
        if log is None:  # no log file to hold the traceback: it is the only record left
            traceback.print_exc()
        else:  # DEBUG: the log file's level, below the terminal's
            logging.getLogger(__name__).debug("Internal error in %r", args.command, exc_info=True)
        where = f"; the details are in {log}" if log else ""
        print(f"INTERNAL ERROR: {type(exc).__name__}: {exc}{where}. Please report it.", file=sys.stderr)
        return EXIT_INTERNAL_ERROR


if __name__ == "__main__":
    sys.exit(main())
