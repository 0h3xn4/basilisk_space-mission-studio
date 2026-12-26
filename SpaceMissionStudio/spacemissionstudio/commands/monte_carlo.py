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

"""``monte-carlo``: run a batch, add cases, summarise one, re-run one case.

Moved from ``cli.py``, which imports every command from here (audit CQ-08).
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

from .. import dependencies
from ..sil.contract import SilError
from .support import (EXIT_CHECK_FAILED, _bounded_int, _load_hashed, _output_folder_error, _print_table,
                      _write_run_outputs)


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
        named += [flag for flag, value in (("--overwrite", args.overwrite), ("--allow-scripts", args.allow_scripts),
                                           ("--sil", args.sil)) if value]
        if named:
            return f"--summarize runs nothing: {', '.join(named)} cannot go with it"
    elif args.scenario is None:
        return "give the scenario file, or --summarize DIR to show an earlier batch"
    if case is None and args.out_dir is not None:
        return "--out-dir is where --case writes its run: give --case N with it"
    if args.add_cases is not None:
        named = [flag for flag, value in (("--case", case), ("--runs", args.runs)) if value is not None]
        named += [flag for flag, value in (("--overwrite", args.overwrite), ("--sil", args.sil)) if value]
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
        from ..engine.monte_carlo_report import suffix_error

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
    return _monte_carlo_batch(args, scenario, file_record)


def _monte_carlo_batch(args: argparse.Namespace, scenario, file_record: dict) -> int:
    """A new batch: runs it, prints it and writes its files."""
    try:
        from ..engine.monte_carlo import MonteCarloError, run_monte_carlo
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2

    # --runs and --processes change this batch only: the scenario object and its file stay as they are, so its
    # hash (and Run this case) is the file's; the provenance records both values (decision MC-33).
    mc_config = dataclasses.replace(
        scenario.monte_carlo, num_runs=args.runs if args.runs is not None else scenario.monte_carlo.num_runs,
        thread_count=args.processes if args.processes is not None else scenario.monte_carlo.thread_count)
    _print_batch_start(scenario, mc_config)
    try:
        flight_software = _flight_software(args)
        failures = run_monte_carlo(scenario, mc_config, args.archive_dir,
                                   allow_scripts=args.allow_scripts, overwrite=args.overwrite,
                                   scenario_file=file_record, flight_software=flight_software)
    except SilError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except MonteCarloError as exc:
        print(f"ERROR: Monte Carlo run failed: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ERROR: could not write the Monte Carlo results: {exc}", file=sys.stderr)
        return 3

    print(f"Archived results to {args.archive_dir}")
    from ..engine import monte_carlo_results

    not_shown, sil_failed = [], 0
    if monte_carlo_results.has_summary(args.archive_dir):
        batch = monte_carlo_results.load(args.archive_dir)
        not_shown = _print_batch(batch)
        sil_failed = _print_flight_software(batch)
        if _write_batch_files(args, batch, args.archive_dir, args.csv):
            return 3
    if failures:
        print(f"FAILED runs: {failures}", file=sys.stderr)
        _print_program_failures(args.archive_dir, failures)
        return 3  # runs failed (ICD-02); 4 in 1.3.1 and earlier, the status of an internal error (audit 3.2)
    print(f"All {mc_config.num_runs} run(s) succeeded.")
    if not_shown:  # the batch ran; its check did not pass (decision MC-10)
        _print_not_shown(not_shown)
    if sil_failed:
        print(f"FAIL: a flight-software criterion failed in {sil_failed} run(s)", file=sys.stderr)
    return EXIT_CHECK_FAILED if not_shown or sil_failed else 0


def _print_batch_start(scenario, mc_config) -> None:
    """What the batch runs with, and what differs from the scenario file."""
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


def _flight_software(args: argparse.Namespace):
    """The programs of ``--sil`` for the batch (slice SW-24); None without."""
    if not args.sil:
        return None
    from ..sil.batch import for_batch

    return for_batch(args.sil[0][0], _sil_options(args), args.archive_dir)


def _sil_options(args: argparse.Namespace):
    from ..sil.runner import OtherProgram, SilOptions
    from ..sil.session import Timeouts

    return SilOptions(args.sil[0][1], Timeouts(step_s=args.sil_step_timeout),
                      others=tuple(OtherProgram(name, program) for name, program in args.sil[1:]))


def _print_flight_software(batch) -> int:
    """The cases that passed the flight software's requirement criteria; how many did not."""
    from ..sil.batch import criteria_line

    line, failed = criteria_line(batch)
    if line:
        print(f"  {line}")
    return failed


def _print_program_failures(archive_dir, failures) -> None:
    """Why a case's external flight software failed, one line per case."""
    from ..sil.batch import failure_file

    for case in failures:
        path = failure_file(archive_dir, case)
        if path.is_file():
            first = (path.read_text(encoding="utf-8", errors="replace").splitlines() or [""])[0]
            print(f"  run {case}: {first} (see {path.name})", file=sys.stderr)


def _monte_carlo_add_cases(args: argparse.Namespace, scenario, file_record: dict) -> int:
    """``monte-carlo SCENARIO --add-cases M``: run M more cases of the batch
    in ``--archive-dir`` (Monte Carlo plan C3, decision MC-49) and print the
    bigger batch as after a batch. 1 when the folder holds no batch of this
    scenario as it is, or no summary that holds its cases (``AddCasesRefused``);
    3 when the cases cannot run, be read or be written, or runs failed; 5 as
    after a batch."""
    try:
        from ..engine.monte_carlo import AddCasesRefused, MonteCarloError, add_cases, batch_case_count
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
    from ..engine import monte_carlo_results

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
    from ..engine import monte_carlo_results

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
    from ..engine import monte_carlo_requirements, monte_carlo_results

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
    from ..config import models
    from ..engine import monte_carlo_statistics as mcs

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
    from ..engine import monte_carlo_report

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
        from ..engine.monte_carlo import MonteCarloCaseRefused, MonteCarloError, case_parameters, replay_case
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
        if args.sil:
            result, command_summary = _fly_case(args, scenario), None
        else:
            result, command_summary = replay_case(scenario, args.archive_dir, args.case,
                                                  allow_scripts=args.allow_scripts)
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


def _fly_case(args: argparse.Namespace, scenario):
    """``--case N --sil``: the case with external flight software in the
    loop (slice SW-24), and the loop's summary printed."""
    from ..fil.sil_checks import apply
    from ..sil.runner import run_sil

    result, report = run_sil(scenario, args.sil[0][0], _sil_options(args), case=(args.archive_dir, args.case))
    for flown in (report, *report.others):
        apply(flown, scenario, result)
    print("\n".join(report.summary_lines()))
    return result


def _print_outcome_ranges(batch) -> None:
    """Each outcome's lowest and highest value over the runs (Monte Carlo
    plan A1): a short table, not a sentence."""
    from ..engine import monte_carlo_results

    ranges = monte_carlo_results.outcome_ranges(batch)
    if not ranges:
        return
    print("  Outcomes over the runs:")
    _print_table(("Outcome", "Lowest", "Highest", "Unit"),
                 [(label, f"{low:.6g}", f"{high:.6g}", unit) for label, low, high, unit in ranges])


def _print_requirements(batch, results) -> None:
    """The requirements table (Monte Carlo plan A2)."""
    from ..engine import monte_carlo_requirements

    if not results:
        return
    model = batch.probability_bound
    print(f"  Requirements ({monte_carlo_requirements.BOUND_CHOICE}: {model}; a crashed run counts as not meeting "
          "every requirement):")
    _print_table(monte_carlo_requirements.TABLE_HEADER,
                 monte_carlo_requirements.table_rows(results, len(batch.spacecraft) > 1), left=3)
    from ..engine import monte_carlo_statistics

    headers, rows = monte_carlo_statistics.convergence_table(batch)
    if rows:  # how the estimate and the bound settle as cases are added (plan C3, decision MC-49)
        print("  Convergence (the estimate and the bound after part of the cases, in case order; the runs to "
              "show met assume that no more runs fail):")
        _print_table(headers, rows, left=1)


def _print_node_limits(batch) -> None:
    """A thermal batch's nodes against their limits (Monte Carlo plan B4)."""
    from ..engine import monte_carlo_requirements

    results = [monte_carlo_requirements.NodeLimitResult.from_dict(row) for row in batch.node_limits]
    if not results:
        return
    print(f"  Node limits ({monte_carlo_requirements.BOUND_CHOICE}: {batch.probability_bound}; a failed run counts "
          "as leaving every range):")
    _print_table(monte_carlo_requirements.NODE_LIMITS_HEADER, monte_carlo_requirements.node_limit_rows(results),
                 left=2)


def _monte_carlo_runs_arg(text: str) -> int:
    """``--runs``: the scenario file's limits on ``monte_carlo.num_runs``."""
    from ..schema.scenario import MAX_MONTE_CARLO_RUNS

    return _bounded_int(text, 1, MAX_MONTE_CARLO_RUNS)


def _monte_carlo_processes_arg(text: str) -> int:
    """``--processes``: the scenario file's limits on ``monte_carlo.thread_count``."""
    from ..schema.scenario import MAX_MONTE_CARLO_THREADS

    return _bounded_int(text, 1, MAX_MONTE_CARLO_THREADS)
