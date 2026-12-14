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
import math
import sys
import traceback
from datetime import timedelta
from pathlib import Path

from .schema.epochs import parse_epoch_utc
from . import __version__, ccsds_files, dependencies, network, output_provenance
from .logging_setup import configure_logging, get_log_file_path
from .schema import ScenarioValidationError, load_scenario
from .schema.command import runs_sequence, script_blocks
from .schema.migrations import RETIRED_STEP
from .schema.scenario import PHASING_CONTROL_LAWS, ROE_CONTROL_LAWS

# The exit status of a fault in SpaceMissionStudio itself, as opposed to the
# input (1), a missing component or usage (2) or a failed run (3): ICD-02.
EXIT_INTERNAL_ERROR = 4
# The command ran and its check did not pass (a flight-software export no
# longer current, SIL residuals over --max-error, a Monte Carlo requirement
# not shown met): ICD-02. In 1.3.1 and earlier these
# returned 2, the status of a missing component or a usage error (audit 3.2).
EXIT_CHECK_FAILED = 5
# The run ran to its end or stopped early, but a finding makes its results
# invalid or partial (engine.findings.RESULTS_AFFECTED_RULES: a re-entry, a
# small-body impact): ICD-02. In 2.24.0 and earlier such a run exited 0, so
# a script went on with results that are not those of a flown orbit (audit
# 2026-12 HF-01).
EXIT_RESULTS_AFFECTED = 6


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
    return None


def _output_folder_error(out_dir: Path) -> str | None:
    """Why a run's results could not be written to ``out_dir``, found before
    the run: a folder under a file, or one without write access, used to
    fail only after the whole simulation (audit R8)."""
    import tempfile

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=out_dir):
            pass
    except OSError as exc:
        return f"could not write the results to {out_dir}: {exc}"
    return None


# The scenario as run, beside its results (transparency audit, Phase 2a).
SCENARIO_AS_RUN = "scenario_as_run.json"


def _print_run_warnings(warnings, explain: bool) -> None:
    """A result's warnings on stderr; with ``--explain`` each is followed by
    its rule (engine.findings), indented."""
    from .engine.findings import explanation_lines

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
        if explain:
            for line in explanation_lines(warning):
                print(f"  {line}", file=sys.stderr)


def _write_run_outputs(args, scenario, result, command_summary) -> None:
    """The CSV files, OEMs, events and Mission Sequence summary of a run,
    and the scenario as run: after loading and migration, as the app saves
    it, so ``spacemissionstudio run`` on it runs the same scenario
    (its hash is the provenance's ``scenario_sha256``)."""
    from .engine import data_budget, events, pipeline_export, run_summary, trace_export
    from .engine.results import output_path
    from .schema.scenario import scenario_text

    before = {entry.name for entry in Path(args.out_dir).iterdir()} if Path(args.out_dir).is_dir() else set()
    paths = result.export_csv(args.out_dir)
    written = {Path(path).name for path in paths.values()}
    print(f"Wrote {len(paths)} result file(s) to {args.out_dir}:")
    for name, path in sorted(paths.items()):
        print(f"  {name}: {path}")
    as_run = output_path(args.out_dir, SCENARIO_AS_RUN)
    as_run.write_text(scenario_text(scenario), encoding="utf-8")
    written.add(as_run.name)
    print(f"  scenario as run: {as_run}")
    if args.oem:
        for name, text in ccsds_files.oem_messages(result, scenario, stride=args.oem_stride,
                                                   interpolation=args.oem_interpolation).items():
            oem_path = output_path(args.out_dir, f"{name}.oem")
            oem_path.write_text(text, encoding="ascii")
            written.add(oem_path.name)
            print(f"  CCSDS OEM: {oem_path}")

    for line in data_budget.summary_lines(result):
        print(f"  data: {line}")
    found = events.extract_events(result)  # the GUI's Events tab, headless (provenance.json covers it)
    if found:
        events_path = events.write_csv(found, args.out_dir / "events.csv", scenario.epoch_utc)
        written.add(Path(events_path).name)
        print(f"  events ({len(found)}): {events_path}")
    # How each headline number was computed, and what made each series (TR-R1a-23, ICD 5.3.3.11).
    trace_path = trace_export.write(args.out_dir, result, found, scenario)
    written.add(trace_path.name)
    print(f"  traces and lineage: {trace_path}")
    # The modules, tasks and connections of the run (TR-R2-12, ICD 5.3.3.12); none without a connection graph.
    if getattr(result, "pipeline", None):
        pipeline_path = pipeline_export.write(args.out_dir, result.pipeline)
        written.add(pipeline_path.name)
        print(f"  pipeline: {pipeline_path}")

    # Informational only -- never affects the exit code (see
    # ResultSet.warnings's own docstring: a non-empty list here is a
    # numerical-health diagnostic, not a validation failure).
    _print_run_warnings(result.warnings, getattr(args, "explain", False))

    if command_summary is not None:
        print(f"Mission sequence: executed {command_summary.commands_executed} command(s), "
              f"{len(command_summary.reports)} report(s).")
        if command_summary.reports:
            summary_path = command_summary.export_csv(args.out_dir / "command_summary.csv")
            written.add(Path(summary_path).name)
            print(f"  command_summary: {summary_path}")

    if getattr(args, "explain", False):
        from .engine import trace_report

        report_md, report_html = trace_report.write(args.out_dir, result, found, scenario, scenario.name)
        written.update({report_md.name, report_html.name})
        print(f"  calculation report: {report_md}, {report_html}")
        print()
        print("Headline figures, and how each was computed:")
        print("\n".join(run_summary.explain_lines(run_summary.summarize(result, found))))
        for budget in data_budget.budgets(result):
            print()
            print(f"Data handling of {budget.spacecraft}, and how each total was read:")
            for trace in budget.traces.values():
                print("\n".join(f"  {line}" for line in trace.text()))

    # Files an earlier run left: not this run's, though they sit beside it
    # (a stale events.csv and another spacecraft's series, audit R7).
    stale = sorted(before - written)
    if stale:
        shown = ", ".join(stale[:5]) + (f" and {len(stale) - 5} more" if len(stale) > 5 else "")
        print(f"WARNING: {args.out_dir} also holds {len(stale)} file(s) this run did not write: {shown}. They are "
              "not this run's results; use an empty --out-dir to keep runs apart.", file=sys.stderr)


def _load_hashed(path: Path, explain: bool = False) -> tuple | int:
    """(scenario, the file's record: ``output_provenance.scenario_file_record``)
    from ``path``, for the provenance of what is made from it (transparency
    audit, Phase 2b, 2c); or exit status 1, the reason printed, when the
    file is invalid or cannot be read."""
    try:
        return load_scenario(path), output_provenance.scenario_file_record(path)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        if explain:  # the limit it is past (engine.findings), when it names one
            from .engine.findings import explanation_lines
            from .schema.scenario import problem_text

            for line in explanation_lines(problem_text(exc)):
                print(f"  {line}", file=sys.stderr)
        return 1
    except OSError as exc:  # removed or unreadable between the load and the hash
        print(f"INVALID: {path}: could not read file ({exc.strerror or exc})", file=sys.stderr)
        return 1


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
          f"{scenario.sim_settings.duration_days} day(s), {scenario.sim_settings.integrator})...")
    # With the build journal: trace.json's lineage takes configured_by from it (TR-99).
    service = SimulationService(scenario, model_base_dir=str(args.scenario.resolve().parent), journal=True)
    command_summary = None
    try:
        if runs_sequence(scenario.mission_sequence):
            # A non-empty mission_sequence takes over how far/how the sim
            # actually runs (propagate/maneuver/... commands drive
            # ConfigureStopTime()/ExecuteSimulation(), not a single
            # duration_days-long run()) -- see engine/mission_engine.py.
            # An empty mission_sequence (still the default -- see
            # schema/command.py) keeps the exact pre-Phase-6 behavior
            # below, unchanged.
            from .engine.mission_engine import MissionEngine

            print(f"Executing mission_sequence ({len(scenario.mission_sequence)} top-level command(s))...")
            result, command_summary = MissionEngine(scenario, service=service,
                                                    allow_scripts=args.allow_scripts).run()
        else:
            result = service.run()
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


def _saved_runs(root):
    from .engine import run_store

    root = root or run_store.default_root()
    return root, run_store.load_index(root)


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
    """Two saved runs side by side (Results > Compare): the scenario
    differences, the headline figures and the events; --out writes JSON."""
    from .engine import run_comparison, run_store

    root, saved = _saved_runs(args.store)
    by_number = {run.number: run for run in saved}
    missing = [n for n in (args.a, args.b) if n not in by_number]
    if missing:
        print(f"ERROR: no saved run {', '.join(map(str, missing))} in {root} ('spacemissionstudio runs' lists them)",
              file=sys.stderr)
        return 1
    try:
        results = [run_store.load_result(root, by_number[n]) for n in (args.a, args.b)]
    except run_store.RunStoreError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    a, b = by_number[args.a], by_number[args.b]
    found = run_comparison.compare(a.scenario, results[0], b.scenario, results[1], f"run {a.number}",
                                   f"run {b.number}")
    for line in run_comparison.lines(found):
        print(line)
    if args.out is not None:
        try:
            args.out.write_text(run_comparison.json_text(found, a.provenance, b.provenance), encoding="utf-8")
        except OSError as exc:
            print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
            return 1
        print(f"  written: {args.out}")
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


def _monte_carlo_usage_error(args: argparse.Namespace) -> str:
    """Why the ``monte-carlo`` options do not go together ("" when they
    do): exit status 2, a usage error (ICD-02), before anything is read."""
    summarize, case = getattr(args, "summarize", None), args.case
    if summarize is not None:
        if args.scenario is not None:
            return ("--summarize reads the batch in DIR and runs nothing: give no scenario with it (the batch "
                    "records the settings it ran with)")
        named = [flag for flag, value in (("--case", case), ("--out-dir", args.out_dir), ("--runs", args.runs),
                                          ("--processes", args.processes), ("--add-cases", args.add_cases))
                 if value is not None]
        named += [flag for flag, value in (("--overwrite", args.overwrite), ("--allow-scripts", args.allow_scripts))
                  if value]
        if named:
            return f"--summarize runs nothing: {', '.join(named)} cannot go with it"
    elif args.scenario is None:
        return "give the scenario file, or --summarize DIR to show an earlier batch"
    if case is None and args.out_dir is not None:
        return "--out-dir is where --case writes its run: give --case N with it"
    if args.add_cases is not None:
        named = [flag for flag, value in (("--case", case), ("--runs", args.runs)) if value is not None]
        named += ["--overwrite"] if args.overwrite else []
        if named:
            return (f"--add-cases adds cases to the batch in --archive-dir: {', '.join(named)} cannot go with it "
                    "(the batch has its own number of cases)")
    if case is not None:
        if args.overwrite:
            return "--case runs one case of the batch in --archive-dir and changes nothing there; --overwrite is for a new batch"
        named = [flag for flag, value in (("--runs", args.runs), ("--processes", args.processes),
                                          ("--report", args.report), ("--csv", args.csv)) if value is not None]
        if named:
            return f"--case runs one case as a plain run: {', '.join(named)} are for a batch"
    if args.report is not None:
        from .engine.monte_carlo_report import suffix_error

        problem = suffix_error(args.report)
        if problem:
            return problem
    return ""


def cmd_monte_carlo(args: argparse.Namespace) -> int:
    usage = _monte_carlo_usage_error(args)
    if usage:
        print(f"ERROR: {usage}", file=sys.stderr)
        return 2
    if args.summarize is not None:
        return _monte_carlo_summarize(args)
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    if args.case is not None:
        return _monte_carlo_case(args, scenario, file_record)

    if args.add_cases is not None:
        return _monte_carlo_add_cases(args, scenario, file_record)
    if not scenario.monte_carlo.enabled:
        print("ERROR: scenario.monte_carlo.enabled is false in this scenario file -- "
              "set it true (and configure dispersions) before running Monte Carlo", file=sys.stderr)
        return 1

    try:
        from .engine.monte_carlo import MonteCarloError, run_monte_carlo
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2

    # --runs and --processes change this batch only: the scenario object and its file stay as they are, so its
    # hash (and Run This Case) is the file's; the provenance records both values (decision MC-33).
    mc_config = dataclasses.replace(
        scenario.monte_carlo, num_runs=args.runs if args.runs is not None else scenario.monte_carlo.num_runs,
        thread_count=args.processes if args.processes is not None else scenario.monte_carlo.thread_count)
    print(f"Running {mc_config.num_runs} Monte Carlo case(s) of {scenario.name!r} "
          f"({len(mc_config.dispersions)} dispersion(s), {mc_config.thread_count} thread(s))...")
    for flag, key in (("--runs", "num_runs"), ("--processes", "thread_count")):
        if getattr(mc_config, key) != getattr(scenario.monte_carlo, key):
            print(f"{flag} {getattr(mc_config, key)}: for this batch only (the scenario file has "
                  f"monte_carlo.{key} {getattr(scenario.monte_carlo, key)} and is not changed)")
    if mc_config.seed is not None:  # without one, Basilisk's own seeding, as before (decision MC-20)
        print(f"Batch seed: {mc_config.seed} (monte_carlo.seed)")
    if mc_config.sampling != "random":  # decision MC-52
        print(f"Sampling: {mc_config.sampling} (monte_carlo.sampling): one run in each stratum of each "
              "one-number uniform or normal dispersion")
    try:
        failures = run_monte_carlo(scenario, mc_config, args.archive_dir,
                                   allow_scripts=args.allow_scripts, overwrite=args.overwrite,
                                   scenario_file=file_record)
    except MonteCarloError as exc:
        print(f"ERROR: Monte Carlo run failed: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ERROR: could not write the Monte Carlo results: {exc}", file=sys.stderr)
        return 3

    print(f"Archived results to {args.archive_dir}")
    from .engine import monte_carlo_results

    not_shown = []
    if monte_carlo_results.has_summary(args.archive_dir):
        batch = monte_carlo_results.load(args.archive_dir)
        not_shown = _print_batch(batch)
        if _write_batch_files(args, batch, args.archive_dir, args.csv):
            return 3
    if failures:
        print(f"FAILED runs: {failures}", file=sys.stderr)
        return 3  # runs failed (ICD-02); 4 in 1.3.1 and earlier, the status of an internal error (audit 3.2)
    print(f"All {mc_config.num_runs} run(s) succeeded.")
    if not_shown:  # the batch ran; its check did not pass (decision MC-10)
        _print_not_shown(not_shown)
        return EXIT_CHECK_FAILED
    return 0


def _monte_carlo_add_cases(args: argparse.Namespace, scenario, file_record: dict) -> int:
    """``monte-carlo SCENARIO --add-cases M``: run M more cases of the batch
    in ``--archive-dir`` (Monte Carlo plan C3, decision MC-49) and print the
    bigger batch as after a batch. 1 when the folder holds no batch of this
    scenario as it is, or no summary that holds its cases (``AddCasesRefused``);
    3 when the cases cannot run, be read or be written, or runs failed; 5 as
    after a batch."""
    try:
        from .engine.monte_carlo import AddCasesRefused, MonteCarloError, add_cases, batch_case_count
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    try:
        first = batch_case_count(args.archive_dir)
    except MonteCarloError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Adding {args.add_cases} case(s) to the batch of {first} in {args.archive_dir}: cases {first} to "
          f"{first + args.add_cases - 1}, each with the draws a batch of {first + args.add_cases} gives it...")
    try:
        failures = add_cases(scenario, args.archive_dir, args.add_cases, allow_scripts=args.allow_scripts,
                             scenario_file=file_record, thread_count=args.processes)
    except MonteCarloError as exc:
        print(f"ERROR: Monte Carlo cases not added: {exc}", file=sys.stderr)
        return 1 if isinstance(exc, AddCasesRefused) else 3
    from .engine import monte_carlo_results

    not_shown = []
    if monte_carlo_results.has_summary(args.archive_dir):
        batch = monte_carlo_results.load(args.archive_dir)
        not_shown = _print_batch(batch)
        if _write_batch_files(args, batch, args.archive_dir, args.csv):
            return 3
    if failures:
        print(f"FAILED runs: {failures}", file=sys.stderr)
        return 3
    print(f"All {first + args.add_cases} run(s) succeeded.")
    if not_shown:
        _print_not_shown(not_shown)
        return EXIT_CHECK_FAILED
    return 0


# Where --summarize writes the Runs table without --csv: the GUI's own default file name (decision MC-33).
DEFAULT_RUNS_CSV = Path("monte_carlo_runs.csv")
# The strongest correlations the command line prints; the report (--report) has every pair.
SENSITIVITY_ROWS = 10


def _monte_carlo_summarize(args: argparse.Namespace) -> int:
    """``monte-carlo --summarize DIR``: an earlier batch's summary, printed
    as after the batch, and its Runs table as CSV (``--csv``, default
    :data:`DEFAULT_RUNS_CSV`), with ``--report`` its report too. Runs
    nothing and changes nothing in DIR. 1 for a folder without a summary
    that can be read; 3 when a file cannot be written; 5 when a
    requirement with an allowed probability is not shown met (the check,
    as after the batch)."""
    from .engine import monte_carlo_results

    folder = args.summarize
    try:
        batch = monte_carlo_results.load(folder)
    except monte_carlo_results.MonteCarloResultsError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    print(f"Monte Carlo batch in {folder} ({batch.scenario_name!r}); nothing is run")
    not_shown = _print_batch(batch)
    if _write_batch_files(args, batch, folder, args.csv if args.csv is not None else DEFAULT_RUNS_CSV):
        return 3
    if not_shown:
        _print_not_shown(not_shown)
        return EXIT_CHECK_FAILED
    return 0


def _print_not_shown(not_shown) -> None:
    print(f"NOT SHOWN MET: {', '.join(result.name for result in not_shown)} (the upper bound is above the "
          "allowed probability)", file=sys.stderr)


def _print_batch(batch) -> list:
    """What ``monte-carlo`` prints of a batch: its summary lines, each
    outcome's range, the requirements, a thermal batch's node limits, the
    outcome statistics and the strongest correlations (Monte Carlo plan
    B7). Returns the requirements not shown met."""
    from .engine import monte_carlo_requirements, monte_carlo_results

    for line in monte_carlo_results.summary_lines(batch) + [monte_carlo_results.statistic_line(batch)]:
        print(f"  {line}")
    _print_outcome_ranges(batch)
    results = monte_carlo_requirements.evaluate(batch)
    _print_requirements(batch, results)
    _print_node_limits(batch)
    _print_insight(batch)
    return monte_carlo_requirements.not_shown_met(results)


def _print_insight(batch) -> None:
    """The outcome statistics and the :data:`SENSITIVITY_ROWS` strongest
    correlations, the Statistics and Sensitivity tabs' text (plan B2, B3)."""
    from .config import models
    from .engine import monte_carlo_statistics as mcs

    if not batch.runs:
        return
    insight = mcs.insight(batch)
    if insight.statistics:
        method = models.model(mcs.PERCENTILE_CHOICE, insight.method)
        print(f"  Outcome statistics ({mcs.PERCENTILE_CHOICE}: {method.name}; N is the runs that recorded it):")
        _print_table(*mcs.statistics_table(insight), left=2)
    if insight.sensitivity:
        shown = min(SENSITIVITY_ROWS, len(insight.sensitivity))
        more = len(insight.sensitivity) - shown
        print(f"  Sensitivity ({mcs.SENSITIVITY_CHOICE}: {insight.measure}; the {shown} strongest of "
              f"{len(insight.sensitivity)} pairs{', --report lists them all' if more else ''}; "
              "a correlation is not a cause):")
        _print_table(*mcs.sensitivity_table(insight, SENSITIVITY_ROWS), left=2)


def _write_batch_files(args: argparse.Namespace, batch, folder, csv_path) -> bool:
    """The Runs table (``csv_path``, when given) and the report
    (``--report``) of a batch; True when one could not be written (said)."""
    from .engine import monte_carlo_report

    if csv_path is not None:
        try:
            monte_carlo_report.write_runs_csv(batch, csv_path, folder=folder)
        except OSError as exc:
            print(f"ERROR: could not write the Runs table to {csv_path}: {exc}", file=sys.stderr)
            return True
        several = batch.items[1:]
        note = (f" (for {batch.items[0]}; the window's Runs table exports {', '.join(several)})"
                if several else "")
        print(f"Wrote the Runs table to {csv_path}{note}")
    if args.report is not None:
        try:
            monte_carlo_report.write(batch, args.report, folder=folder)
        except (OSError, monte_carlo_report.MonteCarloReportError) as exc:
            print(f"ERROR: could not write the report to {args.report}: {exc}", file=sys.stderr)
            return True
        print(f"Wrote the Monte Carlo report to {args.report}")
    return False


def _monte_carlo_case(args: argparse.Namespace, scenario, file_record) -> int:
    """``monte-carlo --case N``: case N of the batch in --archive-dir, run
    again as a plain run (Monte Carlo plan A3), and what ``run --out-dir``
    writes. 1 when the case is refused (the scenario or a reference data
    file changed since the batch, or the batch has no such case), 3 when
    the run fails. The data files are known only once the case is built,
    so that refusal comes after --out-dir is checked (decision MC-19)."""
    try:
        from .engine.monte_carlo import MonteCarloCaseRefused, MonteCarloError, case_parameters, replay_case
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    version_note = dependencies.basilisk_check()
    if version_note:
        print(f"WARNING: {version_note}", file=sys.stderr)
    try:  # refused before --out-dir is made: nothing is written for a case that does not run
        case_parameters(scenario, args.archive_dir, args.case)
    except MonteCarloCaseRefused as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    out_dir = args.out_dir if args.out_dir is not None else Path("results")
    folder_error = _output_folder_error(out_dir)
    if folder_error:
        print(f"ERROR: {folder_error}", file=sys.stderr)
        return 3
    print(f"Running case {args.case} of the Monte Carlo batch in {args.archive_dir} again ({scenario.name!r})...")
    try:
        result, command_summary = replay_case(scenario, args.archive_dir, args.case, allow_scripts=args.allow_scripts)
    except MonteCarloCaseRefused as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    except MonteCarloError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 -- the case's own error, as run reports a run's (a crashed case)
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    if result.provenance is not None:  # the file as read, before migration (transparency audit, Phase 2b)
        result.provenance = dataclasses.replace(result.provenance, **file_record)
    outputs = argparse.Namespace(out_dir=out_dir, oem=False, explain=False)
    try:
        _write_run_outputs(outputs, scenario, result, command_summary)
    except (OSError, ValueError) as exc:  # a write that failed, or a path refused by results.output_path
        print(f"ERROR: could not write the results to {out_dir}: {exc}", file=sys.stderr)
        return 3
    print(f"Case {args.case} ran again: the same draws and seeds as in the batch.")
    return 0


def _print_table(header: tuple, rows: list, left: int = 1) -> None:
    """A text table: the first ``left`` columns left-aligned, the others
    right-aligned (numbers), two spaces apart."""
    table = [tuple(header)] + [tuple(row) for row in rows]
    widths = [max(len(row[k]) for row in table) for k in range(len(header))]
    for row in table:
        print("  " + "  ".join(cell.ljust(w) if k < left else cell.rjust(w)
                               for k, (cell, w) in enumerate(zip(row, widths))).rstrip())


def _print_outcome_ranges(batch) -> None:
    """Each outcome's lowest and highest value over the runs (Monte Carlo
    plan A1): a short table, not a sentence."""
    from .engine import monte_carlo_results

    ranges = monte_carlo_results.outcome_ranges(batch)
    if not ranges:
        return
    print("  Outcomes over the runs:")
    _print_table(("Outcome", "Lowest", "Highest", "Unit"),
                 [(label, f"{low:.6g}", f"{high:.6g}", unit) for label, low, high, unit in ranges])


def _print_requirements(batch, results) -> None:
    """The requirements table (Monte Carlo plan A2)."""
    from .engine import monte_carlo_requirements

    if not results:
        return
    model = batch.probability_bound
    print(f"  Requirements ({monte_carlo_requirements.BOUND_CHOICE}: {model}; a crashed run counts as not meeting "
          "every requirement):")
    _print_table(monte_carlo_requirements.TABLE_HEADER,
                 monte_carlo_requirements.table_rows(results, len(batch.spacecraft) > 1), left=3)
    from .engine import monte_carlo_statistics

    headers, rows = monte_carlo_statistics.convergence_table(batch)
    if rows:  # how the estimate and the bound settle as cases are added (plan C3, decision MC-49)
        print("  Convergence (the estimate and the bound after part of the cases, in case order; the runs to "
              "show met assume that no more runs fail):")
        _print_table(headers, rows, left=1)


def _print_node_limits(batch) -> None:
    """A thermal batch's nodes against their limits (Monte Carlo plan B4)."""
    from .engine import monte_carlo_requirements

    results = [monte_carlo_requirements.NodeLimitResult.from_dict(row) for row in batch.node_limits]
    if not results:
        return
    print(f"  Node limits ({monte_carlo_requirements.BOUND_CHOICE}: {batch.probability_bound}; a failed run counts "
          "as leaving every range):")
    _print_table(monte_carlo_requirements.NODE_LIMITS_HEADER, monte_carlo_requirements.node_limit_rows(results),
                 left=2)


def _copy_own_files(scenario, source, path) -> bool:
    """When ``path`` is in another folder than ``source`` (the scenario file
    read), copy the files the scenario names relative to its folder into
    the new folder (decision SAF-1). A different file in the way stops it:
    an error, and False. A file not found, or outside the folder, is a
    warning."""
    from . import scenario_files

    try:
        plan, copied = scenario_files.copy_for_save(scenario, Path(source).expanduser().parent,
                                                    Path(path).expanduser().parent)
    except scenario_files.FileCopyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return False
    except OSError as exc:
        print(f"ERROR: could not copy the scenario's files: {exc}; the scenario was not saved", file=sys.stderr)
        return False
    for item in copied:
        print(f"copied {item.source} -> {item.target}")
    for problem in plan.problems():
        print(f"WARNING: {problem}", file=sys.stderr)
    return True


def _save(scenario, path, command: str, source=None) -> bool:
    """Save ``scenario`` to ``path`` and record what changed in its change
    history (transparency plan, Phase 7: ``spacemissionstudio.history``);
    a history that cannot be written is a warning, the scenario saved all
    the same. With ``source``, the scenario file read, the scenario's own
    files go with it into another folder first (:func:`_copy_own_files`);
    False, and nothing saved, when they cannot."""
    from . import history

    if source is not None and not _copy_own_files(scenario, source, path):
        return False
    _entries, problem = history.save(scenario, path, author=history.current_author(),
                                     source=f"spacemissionstudio {command}")
    if problem:
        print(f"WARNING: {problem}", file=sys.stderr)
    return True


def cmd_model(args: argparse.Namespace) -> int:
    """Report a spacecraft's 3D model: its parts, the mass properties and
    facets it gives, and whether the spacecraft's stored values match;
    optionally apply them to the file, or export the model as .obj."""
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    from .model3d import model as model3d
    from .model3d.obj_io import write_obj

    with_model = [sc for sc in scenario.spacecraft if sc.model is not None]
    if args.spacecraft:
        with_model = [sc for sc in with_model if sc.name == args.spacecraft]
        if not with_model:
            print(f"ERROR: no spacecraft {args.spacecraft!r} with a 3D model", file=sys.stderr)
            return 1
    if not with_model:
        print("No spacecraft in this scenario has a 3D model.")
        return 0
    if args.export_obj and len(with_model) > 1:
        print("ERROR: --export-obj writes one model; name it with --spacecraft", file=sys.stderr)
        return 1
    base_dir = args.scenario.resolve().parent
    orbit_only = scenario.simulation_mode == "orbit_only"
    failed = False
    for sc in with_model:
        derived = model3d.derive(sc.model, base_dir)
        parts = ", ".join(f"{p.name} ({p.shape}, {p.mass_kg:g} kg{'' if p.counts_toward_mass else ', not counted'})"
                          for p in sc.model.parts)
        print(f"{sc.name}: 3D model, {len(sc.model.parts)} part(s): {parts}")
        props = derived.mass_properties
        if props is not None:
            print(f"  mass properties ({sc.model.mass_properties_source}):")
            for line in model3d.principal_summary(props):
                print(f"    {line}")
        if derived.faces:
            areas = derived.projected_areas_m2()
            seen = ", ".join(f"{axis} {area:.3g}" for axis, area in areas.items())
            print(f"  facets: {len(derived.faces)}, {sum(f.area_m2 for f in derived.faces):.3g} m^2 in all; "
                  f"seen from {seen} m^2")
        for message in derived.errors:
            print(f"  ERROR: {message}")
            failed = True
        for message in derived.warnings:
            print(f"  WARNING: {message}")
        if args.apply:
            written = model3d.apply(sc, derived, orbit_only=orbit_only)
            print(f"  applied: {', '.join(written) if written else 'nothing (applying is switched off)'}")
        else:
            stale = model3d.stale_fields(sc, derived, orbit_only=orbit_only)
            print(f"  stored values: {'differ in ' + ', '.join(stale) if stale else 'match the model'}")
        if args.export_obj:
            groups = model3d.obj_groups(derived)
            if not groups:
                print("ERROR: the model has no part that can be drawn", file=sys.stderr)
                return 1
            path = write_obj(args.export_obj, groups)
            print(f"  wrote {path} and {path.with_suffix('.mtl').name} (body frame, metres, +z up)")
    if args.apply:
        try:
            scenario.validate()
        except ScenarioValidationError as exc:
            print(f"INVALID after applying, not saved: {exc}", file=sys.stderr)
            return 1
        _save(scenario, args.scenario, "model --apply")
        print(f"Saved {args.scenario}")
    return 1 if failed else 0


def cmd_check_design(args: argparse.Namespace) -> int:
    """The static design checks of a spacecraft's 3D model (fields of view,
    thrusters and plumes, mass budget, launcher envelope), their findings,
    and optionally the record and the tables (analyses.design_checks)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from .analyses import common, design_checks, records

    base_dir = args.scenario.resolve().parent
    try:
        sc = common.spacecraft(scenario, args.spacecraft)
        report = design_checks.design_checks(sc, samples=args.samples, base_dir=base_dir)
    except common.AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"{sc.name}: design checks{'' if sc.model is not None else ' (no 3D model: the mass budget only)'}")
    for row in report.fov.rows() if report.fov is not None else []:
        print(f"  field of view: {row['item']} ({row['configuration']}, {row['field_of_view_deg']:g} deg): "
              f"{row['blocked_percent']:.1f} % blocked +- {row['standard_error_percent']:.1f} %"
              + (f" by {row['blocking_parts']}" if row["blocking_parts"] else ""))
    if report.authority is not None:
        authority = report.authority
        print(f"  thrusters: {len(authority.columns)}, authority rank {authority.rank('bol')} of 6 "
              f"(beginning of life), {authority.rank('eol')} (end)")
        for row in authority.rows():
            torque = ", ".join(f"{v:.4g}" for v in row["torque_bol_n_m"])
            print(f"    {row['thruster']}: {row['thrust_n']:g} N, torque [{torque}] N*m, arm moves "
                  f"{1000.0 * row['arm_change_m']:.1f} mm to the end of life")
    for p in report.plumes:
        print(f"  plume: {p.thruster} ({p.half_angle_deg:g} deg): {100.0 * p.blocked_fraction:.1f} % of the cone "
              "meets " + (", ".join(p.by_part) if p.by_part else "nothing"))
    mass = report.mass
    print(f"  mass budget ({mass.policy}): basic dry {mass.basic_dry_kg:.2f} kg, growth {mass.growth_kg:.2f} kg, "
          f"system margin {mass.system_margin_kg:.2f} kg, propellant {mass.propellant_kg:.2f} kg, launch "
          f"{mass.launch_mass_kg:.2f} kg"
          + ("" if mass.mass_limit_kg is None else f" against {mass.mass_limit_kg:g} kg ({mass.limit_source})")
          + (f"; incomplete: {len(mass.unknown)} line(s) of unknown mass" if mass.unknown else ""))
    if report.launcher is not None:
        check = report.launcher
        print(f"  launcher ({check.envelope}, {check.configuration}): "
              + ("fits" if check.fits else f"{len(check.protrusions)} part(s) outside")
              + f"; faceting error up to {1000.0 * check.largest_faceting_error_m:.2f} mm. {check.out_of_scope}")
    findings = report.findings()
    for finding in findings:
        print(f"FINDING: {finding}")
    if args.explain:
        from .engine.findings import explanation_lines

        for finding in findings:
            print(f"{finding}:")
            for line in explanation_lines(finding):
                print(f"  {line}")
    if not findings:
        print("No design finding.")
    record = None
    if args.out is not None or args.tables is not None:
        record = records.design_record(scenario, report)
        record["provenance"].update(file_record)
    if args.tables is not None:
        try:
            paths = records.write_tables(records.design_tables(report), args.tables, record)
        except OSError as exc:
            print(f"ERROR: could not write {args.tables}: {exc}", file=sys.stderr)
            return 3
        print(f"wrote {len(paths)} table(s) to {args.tables}")
    if args.out is not None:
        return _write_record(args, record, {})
    return 0


def _watts(value, unit: str = "") -> str:
    """A power of the budgets command [W] (with ``unit`` after it), or
    "unknown"."""
    return "unknown" if value is None else f"{value:.6g}{unit}"


def cmd_budgets(args: argparse.Namespace) -> int:
    """The static power budget of a spacecraft's ``budgets`` section per
    system mode (analyses.power_budget): the totals, each bus, the
    duty-cycle average and the findings; ``--csv`` prints the totals as CSV."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    from .analyses import common, power_budget

    try:
        sc = common.spacecraft(scenario, args.spacecraft)
    except common.AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if sc.budgets is None:
        print(f"ERROR: {sc.name} has no budgets section (idm-import --budgets makes one from an IDM-CIC model)",
              file=sys.stderr)
        return 1
    if args.run is not None and not args.pointing:
        print("ERROR: --run needs --pointing: it measures the pointing errors of a saved run", file=sys.stderr)
        return 1
    if args.pointing:
        return _print_pointing_budget(sc, args.csv, args.run, args.store)
    budget = power_budget.power_budget(sc)
    if args.csv:
        import csv

        rows = budget.mode_rows()
        names = list(rows[0]) if rows else ["mode", "duty_cycle"]
        writer = csv.DictWriter(sys.stdout, fieldnames=names, lineterminator="\n")
        writer.writeheader()
        writer.writerows({k: ("" if v is None else v) for k, v in row.items()} for row in rows)
        return 0
    items = sum(1 for m in budget.modes[:1] for _ in m.rows)
    print(f"{sc.name}: power budget, {len(budget.modes)} system mode(s), {items} item(s) with power modes"
          + ("" if budget.complete else "; incomplete (unknown values below)"))
    header = ("Mode", "Duty [-]", "Load [W]", "With unit margins [W]", "With system margin [W]", "Source [W]",
              "Source with margins [W]", "Peak [W]", "Peak source with margins [W]")
    table = [header] + [(m.mode, "" if m.duty_cycle is None else f"{m.duty_cycle:g}", _watts(m.average.load_w),
                         _watts(m.average.unit_margined_w), _watts(m.average.system_margined_w),
                         _watts(m.average.source_w), _watts(m.average.source_margined_w), _watts(m.peak.load_w),
                         _watts(m.peak.source_margined_w)) for m in budget.modes]
    widths = [max(len(row[k]) for row in table) for k in range(len(header))]
    for row in table:
        print("  " + "  ".join(cell.ljust(w) if k == 0 else cell.rjust(w) for k, (cell, w) in
                               enumerate(zip(row, widths))))
    for m in budget.modes:
        for bus in m.buses:
            efficiency = "unknown" if bus.converter_efficiency is None else f"{bus.converter_efficiency:g}"
            print(f"  {m.mode}, bus {bus.bus} (efficiency {efficiency}): load {_watts(bus.average.load_w, ' W')}, "
                  f"with margins {_watts(bus.average.system_margined_w, ' W')}, at the source with margins "
                  f"{_watts(bus.average.source_margined_w, ' W')}")
    average = budget.duty_cycle_average()
    if average is not None:
        print(f"  duty-cycle average: load {_watts(average.load_w, ' W')}, at the source with margins "
              f"{_watts(average.source_margined_w, ' W')}")
    for finding in budget.findings:
        print(f"FINDING: {finding}")
    if args.explain:
        from .engine.findings import explanation_lines

        for finding in budget.findings:
            print(f"{finding}:")
            for line in explanation_lines(finding):
                print(f"  {line}")
    return 0


def _print_pointing_budget(sc, as_csv: bool, run: int | None = None, store=None) -> int:
    """The pointing error budget of ``sc``'s ``budgets.pointing`` section
    (engine.pointing_budget): per requirement the value at its probability,
    the margin and its status, then the contributors that enter it; with
    ``as_csv``, the same as CSV. Angles in arcsec. With ``run`` (a saved
    run's number in the run store ``store``), the indices measured from
    that run follow, beside the budget's values (PE-33)."""
    from .engine import pointing_budget

    if sc.budgets.pointing is None:
        print(f"ERROR: {sc.name} has no pointing budget (budgets.pointing; the Budgets area's Pointing tab makes one)",
              file=sys.stderr)
        return 1
    measured = None
    if run is not None:
        from .engine import run_store

        root, saved = _saved_runs(store)
        by_number = {entry.number: entry for entry in saved}
        if run not in by_number:
            print(f"ERROR: no saved run {run} in {root} ('spacemissionstudio runs' lists them)", file=sys.stderr)
            return 1
        try:
            result = run_store.load_result(root, by_number[run])
        except run_store.RunStoreError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        measured = pointing_budget.measured_indices(sc, result)
    budget = pointing_budget.pointing_budget(sc)
    if as_csv:
        import csv

        rows = pointing_budget.csv_rows(budget)
        if measured is not None:
            rows += [()] + pointing_budget.measured_csv_rows(measured)
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerows(["" if value is None else value for value in row] for row in rows)
        return 0
    for line in pointing_budget.report_lines(budget):
        print(line)
    if measured is not None:
        for line in pointing_budget.measured_lines(measured, f"run {run}"):
            print(line)
    return 0


def _print_rows(title: str, rows: list) -> None:
    if not rows:
        return
    print(f"  {title}:")
    for row in rows:
        print("    " + ", ".join(f"{k} {v:.4g}" if isinstance(v, float) else f"{k} {v}" for k, v in row.items()
                                if v is not None and v != ""))


def cmd_model_analyses(args: argparse.Namespace) -> int:
    """Run the scenario and report each spacecraft's model analyses
    (disturbance torques, blinding, antenna obstruction, array shading,
    exposure, brightness: analyses.run_analyses)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    chosen = [sc for sc in scenario.spacecraft if sc.model_analyses is not None
              and (args.spacecraft is None or sc.name == args.spacecraft)]
    if not chosen:
        print("ERROR: no spacecraft " + (f"{args.spacecraft!r} " if args.spacecraft else "")
              + "with model_analyses set", file=sys.stderr)
        return 1
    if args.out is not None and len(chosen) > 1:
        print("ERROR: --out writes one spacecraft's record; name it with --spacecraft", file=sys.stderr)
        return 2
    try:
        from . import api
        from .analyses import records, run_analyses
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"Running {scenario.name!r}...")
    try:
        result = api.run(scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    for sc in chosen:
        report = run_analyses.report(result, scenario, sc, args.scenario.resolve().parent)
        print(f"{sc.name}: model analyses")
        budget = report.disturbances
        if budget is not None:
            _print_rows("disturbance torques [N*m]", budget.rows())
            per_orbit = budget.required_momentum_n_m_s()
            print(f"    momentum: {budget.momentum_max_n_m_s:.4g} N*m*s largest over the run, per body axis "
                  f"{', '.join(f'{v:.4g}' for v in per_orbit)} N*m*s "
                  + ("per orbit" if budget.momentum_per_orbit_n_m_s is not None else "over the run"))
        for title, rows in (("blinding", report.blinding), ("antenna obstruction", report.obstruction),
                            ("array shading", report.shading), ("surface exposure", report.exposure),
                            ("brightness", report.brightness)):
            _print_rows(title, rows)
        for note in report.notes + (budget.notes if budget is not None else []):
            print(f"NOTE: {note}")
        for finding in report.findings():
            print(f"FINDING: {finding}")
        if args.tables is not None or args.out is not None:
            record = records.run_record(scenario, report, result)
            record["provenance"].update(file_record)
            if args.tables is not None:
                folder = args.tables / sc.name if len(chosen) > 1 else args.tables
                try:
                    paths = records.write_tables(report.tables(), folder, record)
                except OSError as exc:
                    print(f"ERROR: could not write {folder}: {exc}", file=sys.stderr)
                    return 3
                print(f"wrote {len(paths)} table(s) to {folder}")
            if args.out is not None:
                code = _write_record(args, record, {})
                if code:
                    return code
    return 0


def cmd_thermal(args: argparse.Namespace) -> int:
    """The thermal analysis (thermal.analysis): with ``--generate``, write
    the scenario with a starting thermal model built from each chosen
    spacecraft's 3D model; otherwise run the scenario and solve each
    spacecraft's thermal cases on the run."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    base_dir = args.scenario.resolve().parent
    if args.generate is not None:
        from .schema.scenario import scenario_text
        from .thermal import generate

        chosen = [sc for sc in scenario.spacecraft if args.spacecraft is None or sc.name == args.spacecraft]
        made = 0
        for sc in chosen:
            if sc.model is None or (sc.thermal is not None and not args.replace):
                print(f"{sc.name}: " + ("has no 3D model" if sc.model is None else
                                         "has a thermal model already (--replace to overwrite)"))
                continue
            built = generate.generate(sc, base_dir)
            sc.thermal = built.thermal
            made += 1
            print(f"{sc.name}: {len(built.thermal.nodes)} nodes, {len(built.thermal.conductors)} conductors")
            for note in built.notes:
                print(f"    {note}")
        if not made:
            print("ERROR: no thermal model was generated", file=sys.stderr)
            return 1
        try:
            scenario.validate()
            args.generate.write_text(scenario_text(scenario), encoding="utf-8")
        except (OSError, ValueError) as exc:
            print(f"ERROR: could not write {args.generate}: {exc}", file=sys.stderr)
            return 3
        print(f"wrote {args.generate}")
        return 0
    chosen = [sc for sc in scenario.spacecraft if sc.thermal is not None
              and (args.spacecraft is None or sc.name == args.spacecraft)]
    if not chosen:
        print("ERROR: no spacecraft " + (f"{args.spacecraft!r} " if args.spacecraft else "")
              + "with a thermal model (make one with --generate OUT.json)", file=sys.stderr)
        return 1
    if args.out is not None and len(chosen) > 1:
        print("ERROR: --out writes one spacecraft's record; name it with --spacecraft", file=sys.stderr)
        return 2
    try:
        from . import api
        from .thermal import analysis as thermal_analysis
        from .thermal import records
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"Running {scenario.name!r}...")
    try:
        result = api.run(scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    for sc in chosen:
        try:
            done = thermal_analysis.analyse(scenario, result, sc.name, base_dir, args.case or None,
                                            size_heaters=not args.no_sizing,
                                            progress=lambda text: print(f"  {text}..."))
        except thermal_analysis.ThermalAnalysisError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        env = done.prepared.environment
        print(f"{sc.name}: thermal analysis, {env.central_body}, inclination {env.inclination_deg:.1f} deg "
              f"({env.band}), beta {env.beta_deg.min():.1f} to {env.beta_deg.max():.1f} deg, "
              f"period {env.period_s / 60:.1f} min")
        for case in done.cases:
            sol = case.solution
            start = (f"periodic after {sol.periodic.orbits} orbits ({sol.periodic.residual_k:.2g} K)"
                     if sol.periodic is not None else sol.start)
            print(f"  case {case.name}: {start}; energy balance {sol.energy_residual_j:.3g} J of "
                  f"{sol.energy_throughput_j:.3g} J; step check {sol.step_check_k or 0.0:.3g} K")
            for node in case.summary:
                limits = "" if node.operating_c is None else \
                    f"  operating {node.operating_c[0]:g} to {node.operating_c[1]:g} degC"
                print(f"    {node.name}: {node.min_c:.1f} to {node.max_c:.1f} degC{limits}")
            for heater in case.heaters:
                sized = "" if heater.sized_w is None else f", sized {heater.sized_w:.1f} W"
                print(f"    heater {heater.name}: duty {heater.duty:.0%}, {heater.energy_wh:.1f} W*h, "
                      f"orbit average {heater.orbit_average_w:.1f} W{sized}")
            for radiator in case.radiators:
                print(f"    radiator {radiator.node}: {radiator.area_m2:.3f} m^2 rejects {radiator.rejected_w:.1f} W "
                      "(orbit average)")
        for finding in done.findings():
            print(f"FINDING: {finding}")
        code = _thermal_studies(args, done, sc.name)
        if code:
            return code
        if args.tables is not None or args.out is not None:
            record = records.record(scenario, done, result)
            record["provenance"].update(file_record)
            if args.tables is not None:
                folder = args.tables / sc.name if len(chosen) > 1 else args.tables
                try:
                    paths = records.write_tables(done, folder, record)
                    paths += records.write_plots(done, folder, record)
                except OSError as exc:
                    print(f"ERROR: could not write {folder}: {exc}", file=sys.stderr)
                    return 3
                print(f"wrote {len(paths)} file(s) to {folder}")
            if args.out is not None:
                code = _write_record(args, record, {})
                if code:
                    return code
    return 0


def _plan_scenario(args: argparse.Namespace):
    """The scenario of a ``plan`` command, with its overrides; or an exit
    status."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    if scenario.operations is None:
        print("ERROR: the scenario has no 'operations' section to plan from", file=sys.stderr)
        return 1
    if getattr(args, "geometry", None):
        scenario.operations.geometry.source = args.geometry
    if getattr(args, "seed", None) is not None:
        scenario.operations.scheduler.seed = args.seed
    if getattr(args, "iterations", None) is not None:
        scenario.operations.scheduler.improvement_iterations = args.iterations
    return scenario, file_record


def _plan_result(args, scenario):
    """A full run first when ``--from-run`` asks for it (the geometry then
    comes from it), else None; or an exit status."""
    if not getattr(args, "from_run", False):
        return None
    from . import api

    print(f"Running {scenario.name!r} for its geometry...")
    try:
        return api.run(scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3


def cmd_plan(args: argparse.Namespace) -> int:
    """Mission operations planning (operations/): opportunities, a plan,
    the plan flown and verified, its products."""
    loaded = _plan_scenario(args)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    try:
        from .operations import analysis, exports
        from .operations.plan import Plan
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    result = _plan_result(args, scenario)
    if isinstance(result, int):
        return result
    try:
        planning = analysis.prepare(scenario, result)
    except analysis.PlanningError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 -- the planning propagation is a run
        print(f"ERROR: the planning geometry could not be built: {exc}", file=sys.stderr)
        return 3
    base = planning.timebase
    found = planning.opportunities
    if args.action == "opportunities":
        print(f"{scenario.name}: geometry {planning.geometry.source}, {len(planning.geometry.time_s)} samples every "
              f"{planning.geometry.step_s:g} s ({planning.seconds['geometry']:.2f} s)")
        for target in scenario.operations.targets:
            windows = found.windows_of(target.name)
            best = min((w.min_off_nadir_deg for w in windows), default=None)
            print(f"  target {target.name}: {len(windows)} window(s)"
                  + (f", best off-nadir {best:.1f} deg" if best is not None else ""))
        for item in found.passes:
            print(f"  pass {item.station} {item.spacecraft}: AOS {base.text(item.aos_s)}, {item.duration_s / 60:.1f} "
                  f"min, max elevation {item.max_elevation_deg:.1f} deg")
        if args.csv is not None:
            plan = Plan(scenario.epoch_utc, float(planning.geometry.time_s[0]), float(planning.geometry.time_s[-1]))
            plan.provenance = analysis.provenance(planning)
            try:
                path = exports.write_passes_csv(args.csv / "passes.csv", plan, found, base)
                rows = [[w.target, w.spacecraft, base.text(w.start_s), base.text(w.end_s),
                         f"{w.end_s - w.start_s:.1f}", f"{w.min_off_nadir_deg:.3f}",
                         f"{w.at(w.best_s, 'sun_elevation_deg'):.3f}"] for w in found.windows]
                exports._write_csv(args.csv / "windows.csv", ["target", "spacecraft", "start_utc", "end_utc",
                                                               "duration_s", "min_off_nadir_deg",
                                                               "sun_elevation_deg"], rows,
                                   exports.record(plan, "target windows") | file_record)
            except OSError as exc:
                print(f"ERROR: could not write {args.csv}: {exc}", file=sys.stderr)
                return 3
            print(f"wrote {path.parent}")
        return 0
    if args.action == "schedule":
        plan = analysis.schedule(planning)
        plan.provenance.update(file_record)
        _print_plan(plan)
        return _write_plan_outputs(args, planning, plan, None)
    try:
        plan = Plan.load(args.plan)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot read the plan {args.plan}: {exc}", file=sys.stderr)
        return 1
    planning.plan = plan
    if args.action == "export":
        return _write_plan_outputs(args, planning, plan, None)
    if args.action == "replan":
        from .operations import whatif

        try:
            moment = args.from_utc
            replanned = whatif.replan(scenario, plan, moment, planning=planning)
        except (ValueError, KeyError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        new = replanned.plan
        new.provenance.update(file_record)
        print(f"replanned from {new.provenance['replanned_from_utc']} with "
              f"{len(scenario.operations.what_if)} what-if event(s); kept {len(new.provenance['kept'])} activities")
        _print_plan(new)
        return _write_plan_outputs(args, replanned, new, None)
    if args.action == "robustness":
        from .engine import monte_carlo_results
        from .operations import robustness

        settings = {"lost_pass_probability": args.lost_pass_probability, "margin_sigma_db": args.margin_sigma_db,
                    "slew_spread": args.slew_spread, "replan": args.replan}
        if args.soc_range:
            settings["soc_range"] = tuple(args.soc_range)
        draws = robustness.run(planning, plan, args.runs, args.seed, **settings)
        batch = robustness.to_batch(planning, plan, draws, args.seed, settings)
        for line in monte_carlo_results.summary_lines(batch):
            print(line)
        acquisitions = [d.acquisitions for d in draws]
        print(f"acquisitions per draw: {min(acquisitions)} to {max(acquisitions)}, mean "
              f"{sum(acquisitions) / len(acquisitions):.2f}; lowest state of charge "
              f"{100 * min(d.min_soc for d in draws):.1f} %")
        if args.out is not None:
            try:
                monte_carlo_results.save(batch, args.out)
            except OSError as exc:
                print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
                return 3
            print(f"wrote the batch to {args.out} (the Monte Carlo view opens it)")
        return 0
    if args.action == "compare":
        from .operations import robustness

        try:
            other = Plan.load(args.other)
        except (OSError, ValueError, TypeError) as exc:
            print(f"ERROR: cannot read the plan {args.other}: {exc}", file=sys.stderr)
            return 1
        compared = robustness.compare(plan, other)
        print(f"score: {compared['score']['a']} against {compared['score']['b']}")
        for row in compared["spacecraft"]:
            a, b = row["a"], row["b"]
            print(f"{row['spacecraft']}: activities {a['activities']} / {b['activities']}, acquisitions "
                  f"{a['acquisitions']} / {b['acquisitions']}, contact {a['contact_s'] / 60:.1f} / "
                  f"{b['contact_s'] / 60:.1f} min")
        for row in compared["only_in_a"]:
            print(f"only in the first: {row['request']} ({row['spacecraft']})")
        for row in compared["only_in_b"]:
            print(f"only in the second: {row['request']} ({row['spacecraft']})")
        if args.out is not None:
            import json as _json

            try:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(_json.dumps(compared, indent=1, default=str) + "\n", encoding="utf-8")
            except OSError as exc:
                print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
                return 3
            print(f"wrote {args.out}")
        return 0
    if args.action == "verify":
        from .operations import verify

        print(f"Flying the plan ({len(plan.activities)} activities)...")
        try:
            flown = analysis.fly(scenario, plan)
        except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
            print(f"ERROR: run failed: {exc}", file=sys.stderr)
            return 3
        checked = verify.check(scenario, plan, flown)
        for line in checked.markdown():
            print(line)
        for flag in checked.flags:
            print(f"FLAG: {flag}")
        code = _write_plan_outputs(args, planning, plan, checked)
        if code:
            return code
        if args.out is not None:
            try:
                verify.write_csv(args.out / "verification.csv", checked, plan.provenance | file_record)
            except OSError as exc:
                print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
                return 3
        return 1 if checked.flags and args.strict else 0
    return 2  # pragma: no cover - argparse limits the actions


def _print_plan(plan) -> None:
    for name, resources in plan.resources.items():
        mine = plan.of(name)
        print(f"{name}: {len(mine)} activities, lowest state of charge {100 * resources['min_soc']:.1f} %, most "
              f"memory {resources['max_memory_bit'] / 1e9:.3f} Gbit, lost {resources['lost_bit'] / 1e9:.3f} Gbit")
    for activity in plan.activities:
        print(f"  {activity.id} {activity.spacecraft} {activity.type} {activity.start_utc} "
              f"{activity.duration_s:.0f} s {activity.target or activity.station}")
    for item in plan.unscheduled:
        print(f"NOT SCHEDULED: {item.request} ({item.spacecraft}, priority {item.priority}): {item.text}")
    print(f"score ({plan.score.get('objective')}): {plan.score.get('value')}")


def _write_plan_outputs(args, planning, plan, verification) -> int:
    from .operations import exports

    try:
        if getattr(args, "plan_out", None) is not None:
            plan.save(args.plan_out)
            print(f"wrote {args.plan_out}")
        if args.out is not None:
            paths = exports.write_all(args.out, planning, plan, verification)
            print(f"wrote {len(paths)} file(s) to {args.out}")
    except OSError as exc:
        print(f"ERROR: could not write: {exc}", file=sys.stderr)
        return 3
    return 0


def _thermal_studies(args: argparse.Namespace, done, sc_name: str) -> int:
    """``thermal --sweep / --sensitivity / --monte-carlo`` on the prepared
    fluxes of ``done`` (thermal.sweeps): nothing is rerun in Basilisk."""
    if not (args.sweep or args.sensitivity is not None or args.monte_carlo is not None):
        return 0
    from .engine import monte_carlo_results
    from .thermal import cases as thermal_cases
    from .thermal import sweeps

    prepared = done.prepared
    case_name = (args.case or ["nominal"])[0]
    case = next((c for c in thermal_cases.cases_of(prepared.spacecraft.thermal) if c.name == case_name), None)
    if case is None:
        print(f"ERROR: {sc_name}: no thermal case named {case_name!r}", file=sys.stderr)
        return 1
    try:
        for item in args.sweep or []:
            path, _sep, text = item.partition("=")
            values = [float(v) for v in text.split(",") if v.strip()]
            print(f"  sweep of {path} in case {case.name}:")
            for point in sweeps.sweep(prepared, case, path, values):
                extremes = ", ".join(f"{n.name} {n.min_c:.1f} to {n.max_c:.1f}" for n in point.summary)
                print(f"    {point.value:g}: {extremes} degC")
        if args.sensitivity is not None:
            paths = [p for p in args.sensitivity.split(",") if p.strip()] or None
            rows, notes = sweeps.sensitivity(prepared, case, paths, args.relative)
            print(f"  sensitivity in case {case.name} (each parameter +-{args.relative:.0%}), largest first:")
            for row in rows:
                worst = max(row.changes, key=lambda n: max(abs(v) for v in row.changes[n]))
                d_min, d_max, _d_mean = row.changes[worst]
                print(f"    {row.path} = {row.value:g} +- {row.step:.3g}: up to {row.largest_k:.2f} K "
                      f"({worst}: min {d_min:+.2f} K, max {d_max:+.2f} K)")
            for note in notes:
                print(f"    left out: {note}")
        if args.monte_carlo is not None:
            config = prepared.spacecraft.thermal.monte_carlo
            if config is None:
                print(f"ERROR: {sc_name}: the thermal model has no monte_carlo section", file=sys.stderr)
                return 1
            batch = sweeps.monte_carlo(prepared, config, progress=lambda text: None)
            monte_carlo_results.save(batch, args.monte_carlo)
            for line in monte_carlo_results.summary_lines(batch):
                print(f"  {line}")
            _print_node_limits(batch)
            print(f"wrote the thermal Monte Carlo to {args.monte_carlo}")
    except (sweeps.SweepError, ValueError) as exc:
        print(f"ERROR: {sc_name}: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: could not write {args.monte_carlo}: {exc}", file=sys.stderr)
        return 3
    return 0


def cmd_reentry(args: argparse.Namespace) -> int:
    """The preliminary re-entry casualty estimate of a spacecraft's 3D
    model (analyses.reentry)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from .analyses import common, records, reentry

    try:
        sc = common.spacecraft(scenario, args.spacecraft)
        estimate = reentry.reentry_estimate(sc, args.scenario.resolve().parent, args.population_density, scenario)
    except common.AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"{sc.name}: {estimate.label}")
    print(f"  break-up at {estimate.breakup_altitude_km:g} km; survival-prone (eps = 1), demise-prone (eps = 0) "
          "beside it")
    for row in estimate.rows():
        fate = (f"demises at {row['demise_altitude_km']:.1f} km" if row["demise_altitude_km"] is not None
                else f"lands, {row['surviving_mass_kg']:.2f} kg, {row['impact_energy_j']:.3g} J")
        print(f"    {row['part']} ({row['material'] or 'no material'}, {row['mass_kg']:g} kg): {fate}; casualty area "
              f"{row['casualty_area_m2']:.3f} m^2 (demise-prone {row['demise_prone_casualty_area_m2']:.3f})"
              + (f" -- {row['note']}" if row["note"] else ""))
    print(f"  casualty area {estimate.casualty_area_m2:.3f} m^2 (demise-prone {estimate.casualty_area_demise_prone_m2:.3f})")
    if estimate.risk is not None:
        print(f"  casualty risk {estimate.risk:.3g} at {estimate.population_density_per_km2:g} people/km^2, limit "
              f"{estimate.risk_limit:g}: {'within' if estimate.compliant else 'OVER'}")
    for note in estimate.notes:
        print(f"NOTE: {note}")
    if args.out is not None:
        record = records.reentry_record(scenario, estimate)
        return _write_record(args, record, file_record)
    return 0


def cmd_lifetime(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    name = args.spacecraft or scenario.spacecraft[0].name
    try:
        from .engine import lifetime
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    # Unset options take the scenario's defaults (lifetime.default_*: config.parameters).
    max_years = lifetime.rule("default_horizon_years", scenario) if args.max_years is None else args.max_years
    percentile = (lifetime.rule("default_forecast_percentile", scenario) if args.forecast_percentile is None
                  else args.forecast_percentile)
    drag_coeff = (lifetime.rule("default_drag_coeff", scenario) if args.drag_coeff is None
                  else None if args.drag_coeff == "own" else float(args.drag_coeff))
    try:
        end = lifetime.end_of_life(scenario, name, deorbit_perigee_km=args.deorbit_perigee_km,
                                   max_years=max_years, forecast_percentile=percentile, drag_coeff=drag_coeff)
    except lifetime.LifetimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    result = end.lifetime
    if end.deorbit is not None:
        plan = end.deorbit
        print(f"Deorbit burn: {plan.delta_v_m_s:.1f} m/s, {plan.propellant_kg:.2f} kg of "
              f"{plan.propellant_available_kg:.2f} kg -> perigee {plan.perigee_km:.0f} km")
    if result.reentered:
        print(f"{name}: re-entry {result.reentry_utc:%Y-%m-%d}, {result.lifetime_years:.2f} years from "
              f"{result.start_utc:%Y-%m-%d}")
    else:
        print(f"{name}: still in orbit after {result.horizon_years:.1f} years")
    for years, label, _key in lifetime.disposal_rules(scenario):
        verdict = ("met" if result.meets(years) else "not met") if result.known(years) else "not known"
        print(f"  {label}: {verdict}")
    _print_run_warnings(result.warnings, args.explain)
    if args.explain:
        print()
        print("How each figure was computed:")
        for trace in end.traces.values():
            print()
            print("\n".join(trace.text()))
    if args.out is not None:
        from .engine import analysis_records

        record = analysis_records.lifetime_record(scenario, name, end, max_years, percentile, drag_coeff,
                                                  args.deorbit_perigee_km)
        return _write_record(args, record, file_record)
    return 0


def _write_record(args: argparse.Namespace, record: dict, file_record: dict) -> int:
    """A lifetime's or a budget's ``--out`` file (engine.analysis_records),
    naming the scenario file as ``run`` does (``file_record``)."""
    from .engine import analysis_records

    record["provenance"].update(file_record)
    try:
        analysis_records.write(args.out, record)
    except OSError as exc:
        print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
        return 3
    print(f"wrote {args.out}")
    return 0


def _print_altitude_trade(pb, scenario, name, result, altitudes):
    """(exit status, the trade or None)."""
    print(f"{name}: launch-delay sweep per altitude (several minutes; altitudes run in parallel)...")
    try:
        trade = pb.altitude_trade(scenario, name, altitudes or None, result)
    except pb.BudgetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3, None
    print(f"{'Altitude':>8} {'Incl.':>6} {'Worst launch':<12} {'In-plane dV':>12} {'Disposal dV':>12} "
          f"{'Prop. [kg]':>10}  Fits tank")
    for case in trade.altitudes:
        worst = case.worst
        fits = {True: "yes", False: "no", None: "-"}[trade.fits(case)]
        print(f"{case.altitude_km:>6g}km {case.inclination_deg:>6.2f} {worst.launch_utc:%Y-%m-%d}   "
              f"{worst.delta_v_of('Operations', 'In-plane'):>12.2f} {worst.delta_v_of('End of life', ''):>12.2f} "
              f"{worst.budget.total_propellant_kg:>10.3f}  {fits}")
    for note in trade.notes:
        print(f"NOTE: {note}")
    return 0, trade


def _finite_float_arg(text: str) -> float:
    """A number argument: ``nan`` and ``inf``, which ``float()`` accepts,
    are refused here, before they reach Basilisk's element conversions
    as a traceback."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: not a number") from None
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"{text!r}: a finite number")
    return value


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


def _positive_int_arg(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number of 1 or more") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number of 1 or more")  # 0 and -3 were accepted (L7)
    return value


def _bounded_int(text: str, low: int, high: int) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number from {low} to {high}") from None
    if not low <= value <= high:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number from {low} to {high}")
    return value


def _monte_carlo_runs_arg(text: str) -> int:
    """``--runs``: the scenario file's limits on ``monte_carlo.num_runs``."""
    from .schema.scenario import MAX_MONTE_CARLO_RUNS

    return _bounded_int(text, 1, MAX_MONTE_CARLO_RUNS)


def _monte_carlo_processes_arg(text: str) -> int:
    """``--processes``: the scenario file's limits on ``monte_carlo.thread_count``."""
    from .schema.scenario import MAX_MONTE_CARLO_THREADS

    return _bounded_int(text, 1, MAX_MONTE_CARLO_THREADS)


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


def cmd_budget(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    name = args.spacecraft or scenario.spacecraft[0].name
    if args.explain and (args.launch_delays or args.altitudes is not None):
        print("ERROR: --explain explains the budget itself; it does not go with --launch-delays or --altitudes",
              file=sys.stderr)
        return 2
    try:
        from .engine import propellant_budget as pb
        from .engine.service import SimulationService
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    result = None
    if args.run:
        print(f"Running {scenario.name!r} for the simulated contributors...")
        try:
            result = SimulationService(scenario).run()
        except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
            print(f"ERROR: run failed: {exc}", file=sys.stderr)
            return 3
    if args.altitudes is not None or args.launch_delays:  # --out writes the sweep or the trade (Phase 9a)
        from .engine import analysis_records

        if args.altitudes is not None:
            code, trade = _print_altitude_trade(pb, scenario, name, result, args.altitudes)
            record = analysis_records.trade_record(scenario, name, trade, result) if trade is not None else None
        else:
            code, sweep = _print_launch_delays(pb, scenario, name, result)
            record = analysis_records.sweep_record(scenario, name, sweep, result) if sweep is not None else None
        if code or args.out is None:
            return code
        return _write_record(args, record, file_record)
    try:
        budget = pb.compute_budget(scenario, name, result)
    except pb.BudgetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    print(f"{name}: dry mass {budget.dry_mass_kg:.1f} kg, Isp {budget.isp_s:g} s, efficiency {budget.efficiency:.3f}")
    print(f"{'Phase':<18} {'Contributor':<52} {'dV [m/s]':>9} {'Prop. [kg]':>10}  Margin")
    for row in budget.rows:
        dv = "" if row.delta_v_m_s is None else f"{row.delta_v_m_s:.2f}"
        print(f"{row.phase:<18} {row.contributor:<52} {dv:>9} {row.propellant_kg:>10.3f}  {row.margin} ({row.source})")
    print(f"{'Total':<71} {budget.total_delta_v_m_s:>9.2f} {budget.total_propellant_kg:>10.3f}")
    for note in budget.notes:
        print(f"NOTE: {note}")
    if args.explain:
        _print_budget_traces(budget)
    if args.out is not None:
        from .engine import analysis_records

        return _write_record(args, analysis_records.budget_record(scenario, name, budget, result), file_record)
    return 0


def cmd_link_budget(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from .engine import link_budget

    try:  # the app's Link Budget at a Geometry computes it the same way (decision FA-13)
        found = link_budget.budget_at_geometry(scenario, args.spacecraft, args.station, args.range_km,
                                               args.elevation_deg, args.pointing_deg)
    except link_budget.GeometryError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return exc.status
    traces = found.traces
    print(f"{found.spacecraft.name} to {found.station.name}, {found.where}:")
    for key in link_budget.FIGURES:
        if key not in traces:
            continue
        trace = traces[key]
        print(f"  {trace.quantity:<36} {trace.value:>10.2f} {trace.unit}")
    required = traces["closes"].input("M_req")
    verdict = "closes" if traces["closes"].value == "yes" else "does not close"
    print(f"The link {verdict} (required margin {required:g} dB, link.required_margin_db)")
    if args.explain:
        print()
        print("How each figure was computed:")
        for trace in traces.values():
            print()
            print("\n".join(trace.text()))
    if args.out is not None:
        from .engine import analysis_records

        record = analysis_records.link_budget_record(scenario, found.spacecraft.name, found.station.name,
                                                     found.range_m, found.range_source, args.pointing_deg, traces,
                                                     found.elevation_deg)
        return _write_record(args, record, file_record)
    return 0


def _print_budget_traces(budget) -> None:
    """How each number of ``budget`` was computed (``engine.trace``): the
    budget-wide values, then each row's delta-V and propellant."""
    print()
    print("How each number was computed:")
    for key in ("efficiency", "exhaust_speed", "dry_mass"):
        print()
        print("\n".join(budget.traces[key].text()))
    for row in budget.rows:
        for trace in (row.delta_v_trace, row.propellant_trace):
            if trace is not None:
                print()
                print("\n".join(trace.text()))
    print()
    print("\n".join(budget.traces["total_propellant"].text()))


def _print_launch_delays(pb, scenario, name, result):
    """(exit status, the sweep or None)."""
    print(f"{name}: budget for the planned launch and up to 5 years late (ESA AD10 Sec. 5.5)...")
    try:
        sweep = pb.launch_delay_sweep(scenario, name, result)
    except pb.BudgetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3, None
    print(f"{'Launch':<11} {'Delay':>6} {'In-plane dV':>12} {'Disposal dV':>12} {'Total dV':>9} {'Prop. [kg]':>10}")
    worst = sweep.worst
    for case in sweep.cases:
        in_plane = case.delta_v_of("Operations", "In-plane")
        disposal = case.delta_v_of("End of life", "")
        mark = "  <- worst" if case is worst else ""
        print(f"{case.launch_utc:%Y-%m-%d} {case.delay_years:>5g}y {in_plane:>12.2f} {disposal:>12.2f} "
              f"{case.budget.total_delta_v_m_s:>9.2f} {case.budget.total_propellant_kg:>10.3f}{mark}")
    for note in sweep.notes:
        print(f"NOTE: {note}")
    return 0, sweep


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
    from .sil.contract import SilError
    from .sil.runner import SilOptions, SilRunError, run_sil
    from .sil.session import Timeouts

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    timeouts = Timeouts(handshake_s=args.handshake_timeout, step_s=args.step_timeout,
                        deadline_s=args.deadline_ms * 1e-3 if args.deadline_ms else None)
    try:
        _, report = run_sil(scenario, args.spacecraft, SilOptions(str(args.binary), timeouts, args.transport))
    except SilRunError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if exc.report is not None and exc.report.log_tail.strip():
            print("--- the program's last output ---", file=sys.stderr)
            print(exc.report.log_tail.rstrip(), file=sys.stderr)
        return 1
    except SilError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print("\n".join(report.summary_lines()))
    if args.report:
        args.report.write_text(report.to_json() + "\n")
        print(f"  report: {args.report}")
    if args.residuals_csv:
        report.write_residuals_csv(args.residuals_csv)
        print(f"  residuals: {args.residuals_csv}")
    if args.max_error is not None and (report.max_abs_error > args.max_error or report.signals_missing):
        print(f"FAIL: largest residual {report.max_abs_error:.6g} is over {args.max_error:g}"
              if report.max_abs_error > args.max_error else "FAIL: some outputs were never written", file=sys.stderr)
        return EXIT_CHECK_FAILED
    return 0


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


def cmd_generate_constellation(args: argparse.Namespace) -> int:
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    if args.template_spacecraft is not None:
        template = next((sc for sc in scenario.spacecraft if sc.name == args.template_spacecraft), None)
        if template is None:
            print(f"ERROR: no spacecraft named {args.template_spacecraft!r} in {args.scenario} -- "
                  f"this scenario has: {[sc.name for sc in scenario.spacecraft]}", file=sys.stderr)
            return 1
    elif len(scenario.spacecraft) == 1:
        template = scenario.spacecraft[0]
    else:
        print(f"ERROR: {args.scenario} has {len(scenario.spacecraft)} spacecraft -- pass "
              "--template-spacecraft NAME to say which one to clone into the constellation", file=sys.stderr)
        return 1

    from .engine.constellation import WalkerConstellationRequest, generate_walker_constellation, simulated_j2

    # central_body always comes from the scenario itself, never an
    # independent flag -- see gui.constellation_dialog's docstring for why
    # a mismatch there would silently produce satellites at the wrong
    # altitude relative to whatever body actually gets simulated.
    request = WalkerConstellationRequest(
        total_satellites=args.total_satellites, num_planes=args.planes, phasing_factor=args.phasing_factor,
        altitude_km=args.altitude_km, inclination_deg=args.inclination_deg,
        central_body=scenario.gravity.central_body, eccentricity=args.eccentricity,
        arg_periapsis_deg=args.arg_periapsis_deg, pattern=args.pattern,
        raan_offset_deg=args.raan_offset_deg, name_prefix=args.name_prefix,
        phasing_keeping=args.phasing_keeping, phasing_control_law=args.phasing_control_law,
    )
    try:
        generated = generate_walker_constellation(
            request, template, j2=simulated_j2(scenario.gravity.central_body, scenario.gravity.central_body_degree))
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    scenario.spacecraft = (scenario.spacecraft + generated) if args.append else generated
    try:
        if not _save(scenario, args.out, "generate-constellation", source=args.scenario):
            return 1
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    print(f"Generated {len(generated)} spacecraft ({args.planes} plane(s), {request.pattern} pattern) "
          f"from template {template.name!r}, wrote {len(scenario.spacecraft)}-spacecraft scenario to {args.out}")
    if request.phasing_keeping:
        held = sum(1 for sc in generated if sc.phasing_keeping is not None)
        print(f"{held} of them hold their separation from their plane's first satellite "
              f"({request.phasing_control_law})")
    return 0


def cmd_generate_phasing_formation(args: argparse.Namespace) -> int:
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    chief = next((sc for sc in scenario.spacecraft if sc.name == args.chief), None)
    if chief is None:
        print(f"ERROR: no spacecraft named {args.chief!r} in {args.scenario} -- "
              f"this scenario has: {[sc.name for sc in scenario.spacecraft]}", file=sys.stderr)
        return 1
    if args.template_spacecraft is not None:
        template = next((sc for sc in scenario.spacecraft if sc.name == args.template_spacecraft), None)
        if template is None:
            print(f"ERROR: no spacecraft named {args.template_spacecraft!r} in {args.scenario} -- "
                  f"this scenario has: {[sc.name for sc in scenario.spacecraft]}", file=sys.stderr)
            return 1
    else:
        template = chief

    # engine.formation itself has no Basilisk import at module level (see
    # its own docstring) -- the real Basilisk import is lazy, INSIDE
    # generate_phasing_follower() below, so the ImportError this needs to
    # catch can only happen around that call, not this one.
    from .engine.constellation import simulated_j2
    from .engine.formation import PhasingFormationRequest, generate_phasing_follower

    request = PhasingFormationRequest(
        chief_name=chief.name, follower_name=args.follower_name,
        radial_km=args.radial_km, along_track_km=args.along_track_km, cross_track_km=args.cross_track_km,
        reconfiguration_interval_days=args.reconfiguration_interval_days,
        tolerance_fraction=args.tolerance_fraction, restore_tolerance_fraction=args.restore_tolerance_fraction,
        correction_window_days=args.correction_window_days, max_drift_days=args.max_drift_days,
        max_delta_semi_major_axis_km=args.max_delta_semi_major_axis_km,
        station_keeping_target_altitude_km=args.station_keeping_target_altitude_km,
        station_keeping_deadband_km=args.station_keeping_deadband_km,
        thrust_n=args.thrust_n, isp_s=args.isp_s, propellant_kg=args.propellant_kg,
        eclipse_sunlit_threshold=args.eclipse_sunlit_threshold,
        min_on_time_s=args.min_on_time_s,
        eccentricity_neutral_burns=args.eccentricity_neutral_burns,
        control_law=args.control_law,
    )
    try:
        follower = generate_phasing_follower(
            request, chief, template, scenario.gravity.central_body,
            j2=simulated_j2(scenario.gravity.central_body, scenario.gravity.central_body_degree))
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- generating a phasing formation needs a real "
              f"Basilisk build (it computes the follower's orbit via a real Hill-frame state-vector transform) "
              f"-- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    if follower.name in {sc.name for sc in scenario.spacecraft}:
        print(f"ERROR: a spacecraft named {follower.name!r} already exists in {args.scenario}", file=sys.stderr)
        return 1
    scenario.spacecraft = scenario.spacecraft + [follower]
    try:
        if not _save(scenario, args.out, "generate-phasing-formation", source=args.scenario):
            return 1
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    print(f"Generated follower {follower.name!r} (target along-track separation "
          f"{follower.phasing_keeping.target_separation_km[0]:.3f} km from chief {chief.name!r}), wrote "
          f"{len(scenario.spacecraft)}-spacecraft scenario to {args.out}")
    return 0


def _numbers(text: str, counts, what: str):
    try:
        values = [float(x) for x in text.split(",")]
    except ValueError:
        raise ValueError(f"{what} must be comma-separated numbers, got {text!r}") from None
    if len(values) not in counts:
        raise ValueError(f"{what} takes {' or '.join(str(c) for c in counts)} numbers, got {len(values)}")
    if not all(math.isfinite(x) for x in values):
        raise ValueError(f"{what} must be finite numbers, got {text!r}")
    return values


def cmd_generate_roe_formation(args: argparse.Namespace) -> int:
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    names = [sc.name for sc in scenario.spacecraft]
    chief = next((sc for sc in scenario.spacecraft if sc.name == args.chief), None)
    template = next((sc for sc in scenario.spacecraft if sc.name == (args.template_spacecraft or args.chief)), None)
    if chief is None or template is None:
        missing = args.chief if chief is None else args.template_spacecraft
        print(f"ERROR: no spacecraft named {missing!r} in {args.scenario} -- this scenario has: {names}",
              file=sys.stderr)
        return 1
    if args.follower_name in names:
        print(f"ERROR: a spacecraft named {args.follower_name!r} already exists in {args.scenario}", file=sys.stderr)
        return 1
    from .engine.roe import min_radial_normal_separation, safe_formation  # numpy only
    try:
        if args.roe is not None:
            roe_m = _numbers(args.roe, (6,), "--roe")
        else:
            along, radial, cross, *phase = _numbers(args.safe, (3, 4), "--safe")
            if radial < 0.0 or cross < 0.0:
                raise ValueError(f"--safe: the radial and cross-track sizes are half-sizes of the ellipse and "
                                 f"cannot be negative, got {radial:g} and {cross:g} m (the phase sets the direction)")
            roe_m = [round(float(x), 9) + 0.0  # cos(90 deg) as 0, not 6e-17; + 0.0 drops -0.0
                     for x in safe_formation(along, radial, cross, phase[0] if phase else 90.0, 1.0)]
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    try:
        from .engine.roe_formation import generate_roe_follower
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- placing an ROE follower needs its mean/osculating "
              f"element mapping -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    try:
        follower = generate_roe_follower(chief, template, args.follower_name, roe_m, args.control_law)
        scenario.spacecraft = scenario.spacecraft + [follower]
        if not _save(scenario, args.out, "generate-roe-formation", source=args.scenario):
            return 1
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    margin = min_radial_normal_separation(roe_m, 1.0)  # [m] the ROE are in metres
    print(f"Generated follower {follower.name!r} at ROE {', '.join(f'{x:g}' for x in roe_m)} m from chief "
          f"{chief.name!r} ({args.control_law} law; closest radial/cross-track approach {margin:.1f} m), wrote "
          f"{len(scenario.spacecraft)}-spacecraft scenario to {args.out}")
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spacemissionstudio", description=_HELP_DESCRIPTION,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-V", "--version", action=_VersionAction,
                        help="show the SpaceMissionStudio, Basilisk and Python versions and exit")
    subparsers = parser.add_subparsers(dest="command", required=True)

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
    p_compare.add_argument("a", type=int, help="a saved run's number ('runs' lists them)")
    p_compare.add_argument("b", type=int, help="the other run's number")
    p_compare.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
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

    p_model = subparsers.add_parser("model", help="report a spacecraft's 3D model: mass properties and facets")
    p_model.add_argument("scenario", type=Path)
    p_model.add_argument("--spacecraft", help="spacecraft name (default: every one with a model)")
    p_model.add_argument("--apply", action="store_true",
                         help="write the model's mass properties and facets into the scenario file")
    p_model.add_argument("--export-obj", type=Path, metavar="PATH",
                         help="write the model as a Wavefront .obj (and .mtl) in the body frame")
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
    p_budgets.set_defaults(func=cmd_budgets)

    p_analyses = subparsers.add_parser("model-analyses", help="run the scenario and report its model analyses: "
                                       "disturbance torques, blinding, obstruction, shading, exposure, brightness")
    p_analyses.add_argument("scenario", type=Path)
    p_analyses.add_argument("--spacecraft", help="spacecraft name (default: every one with model_analyses)")
    p_analyses.add_argument("--out", type=Path, metavar="JSON", help="write the record (one spacecraft)")
    p_analyses.add_argument("--tables", type=Path, metavar="DIR", help="write each table as CSV, with its provenance")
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
    p_thermal.add_argument("--generate", type=Path, metavar="OUT_JSON",
                           help="write the scenario with a thermal model generated from each 3D model; no run")
    p_thermal.add_argument("--replace", action="store_true", help="with --generate: replace an existing thermal model")
    p_thermal.add_argument("--sweep", action="append", metavar="PATH=V1,V2,...",
                           help="solve the first --case (default nominal) at each value of a parameter "
                           "(e.g. faces[radiator].absorptance=0.1,0.2,0.3); repeatable")
    p_thermal.add_argument("--sensitivity", nargs="?", const="", metavar="PATHS",
                           help="one-at-a-time sensitivity of the first --case: each parameter (comma-separated "
                           "paths; default: every face's optics, conductances, dissipation, heaters, sunlight and "
                           "infrared) up and down by --relative")
    p_thermal.add_argument("--relative", type=float, default=0.1, help="the sensitivity's step, a fraction of each "
                           "value (default 0.1)")
    p_thermal.add_argument("--monte-carlo", type=Path, metavar="DIR",
                           help="run the thermal model's monte_carlo section and save the batch in DIR (the Monte "
                           "Carlo view opens it)")
    p_thermal.set_defaults(func=cmd_thermal)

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

    p_gases = subparsers.add_parser("gaseous-attenuation",
                                    help="ITU-R P.676-13's data file Part 1 (link.atmospheric_loss): status, --fetch, "
                                         "--import")
    gases_action = p_gases.add_mutually_exclusive_group()
    gases_action.add_argument("--fetch", action="store_true", help="download Part 1 from the ITU (internet)")
    gases_action.add_argument("--import", dest="import_file", type=Path, metavar="FILE",
                              help="install Part 1 (R11010000020001TXTM.txt, the ITU's file) from disk")
    p_gases.set_defaults(func=cmd_gaseous_attenuation)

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
                       help="the program: an export's fsw_host or fsw_adapter_host, or any program following "
                            "SIL_CONTRACT.md; it is run as <binary> sil <address>")
    p_sil.add_argument("--transport", choices=("auto", "unix", "tcp"), default="auto")
    p_sil.add_argument("--deadline-ms", type=_finite_float_arg, default=None,
                       help="an answer later than this counts as a dropped step (default: none, pure lock-step)")
    p_sil.add_argument("--step-timeout", type=_finite_float_arg, default=10.0, help="seconds without any answer before failing")
    p_sil.add_argument("--handshake-timeout", type=_finite_float_arg, default=30.0, help="seconds to connect and say HELLO")
    p_sil.add_argument("--report", type=Path, help="write the full report (JSON) here")
    p_sil.add_argument("--residuals-csv", type=Path, help="write the sampled residuals (CSV) here")
    p_sil.add_argument("--max-error", type=_finite_float_arg, default=None,
                       help="exit with status 5 if any residual is larger, or an output was never written")
    p_sil.set_defaults(func=cmd_sil)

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

    p_gui = subparsers.add_parser("gui", help="launch the PySide6 GUI shell")
    p_gui.add_argument("scenario", nargs="?", default=None,
                       help="a scenario file to open (what a file manager's Open with passes)")
    p_gui.set_defaults(func=cmd_gui)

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
