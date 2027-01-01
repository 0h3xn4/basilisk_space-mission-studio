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

"""What the command groups share: the exit statuses (ICD-02), reading a scenario with its hash,
writing a run's folder and a record, saving a scenario, printing a table.

Moved from ``cli.py``, which imports every command from here (audit CQ-08).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import NamedTuple

from .. import ccsds_files, output_provenance
from ..schema import ScenarioValidationError, load_scenario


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


def _print_run_warnings(warnings, explain: bool) -> None:
    """A result's warnings on stderr; with ``--explain`` each is followed by
    its rule (engine.findings), indented."""
    from ..engine.findings import explanation_lines

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
        if explain:
            for line in explanation_lines(warning):
                print(f"  {line}", file=sys.stderr)


def _warn_of_other_files(args, before: set, written: set, result) -> None:
    """Files of an earlier run in the same folder, ``before`` this run, get a warning."""
    if getattr(args, "ground_commands", False):  # the run itself writes these while it goes on
        from ..ground_link.session import record_name

        written.update(record_name(report.spacecraft) for report in result.ground_link)
    if result.cfs is not None:
        from ..cfs.record import COMMANDS_NAME, MESSAGES_NAME

        written.update({COMMANDS_NAME, MESSAGES_NAME})
    # Files an earlier run left: not this run's, though they sit beside it
    # (a stale events.csv and another spacecraft's series, audit R7).
    stale = sorted(before - written)
    if stale:
        shown = ", ".join(stale[:5]) + (f" and {len(stale) - 5} more" if len(stale) > 5 else "")
        print(f"WARNING: {args.out_dir} also holds {len(stale)} file(s) this run did not write: {shown}. They are "
              "not this run's results; use an empty --out-dir to keep runs apart.", file=sys.stderr)


def _write_run_outputs(args, scenario, result, command_summary) -> None:
    """The CSV files, OEMs, events and Mission Sequence summary of a run,
    and the scenario as run: after loading and migration, as the app saves
    it, so ``spacemissionstudio run`` on it runs the same scenario
    (its hash is the provenance's ``scenario_sha256``)."""
    from ..engine import data_budget, finite_burn, run_summary
    from ..engine.results import output_path
    from ..engine.run_folder import write_run_folder

    before = {entry.name for entry in Path(args.out_dir).iterdir()} if Path(args.out_dir).is_dir() else set()
    # The files every run folder holds, as the app's reproduction bundle writes them (audit 2026-12 CQ-05).
    folder = write_run_folder(args.out_dir, scenario, result, command_summary)
    paths = folder.series
    written = folder.written
    print(f"Wrote {len(paths)} result file(s) to {args.out_dir}:")
    for name, path in sorted(paths.items()):
        print(f"  {name}: {path}")
    print(f"  scenario as run: {folder.scenario_as_run}")
    if args.oem:
        for name, text in ccsds_files.oem_messages(result, scenario, stride=args.oem_stride,
                                                   interpolation=args.oem_interpolation).items():
            oem_path = output_path(args.out_dir, f"{name}.oem")
            oem_path.write_text(text, encoding="ascii")
            written.add(oem_path.name)
            print(f"  CCSDS OEM: {oem_path}")

    for line in data_budget.summary_lines(result):
        print(f"  data: {line}")
    found = folder.events  # the GUI's Events tab, headless (provenance.json covers it)
    if folder.events_csv is not None:
        print(f"  events ({len(found)}): {folder.events_csv}")
    # How each headline number was computed, and what made each series (TR-R1a-23, ICD 5.3.3.11).
    print(f"  traces and lineage: {folder.trace}")
    # The modules, tasks and connections of the run (TR-R2-12, ICD 5.3.3.12); none without a connection graph.
    if folder.pipeline is not None:
        print(f"  pipeline: {folder.pipeline}")

    # Informational only -- never affects the exit code (see
    # ResultSet.warnings's own docstring: a non-empty list here is a
    # numerical-health diagnostic, not a validation failure).
    _print_run_warnings(result.warnings, getattr(args, "explain", False))

    if command_summary is not None:
        print(f"Mission sequence: executed {command_summary.commands_executed} command(s), "
              f"{len(command_summary.reports)} report(s).")
        for burn in command_summary.burns:
            print(f"  {burn.text()}")
        if command_summary.burns:
            print(f"  NOTE: {finite_burn.LIMITS}")
        if folder.command_summary is not None:
            print(f"  command_summary: {folder.command_summary}")

    if getattr(args, "explain", False):
        from ..engine import trace_report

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

    _warn_of_other_files(args, before, written, result)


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
            from ..engine.findings import explanation_lines
            from ..schema.scenario import problem_text

            for line in explanation_lines(problem_text(exc)):
                print(f"  {line}", file=sys.stderr)
        return 1
    except OSError as exc:  # removed or unreadable between the load and the hash
        print(f"INVALID: {path}: could not read file ({exc.strerror or exc})", file=sys.stderr)
        return 1


def _saved_runs(root):
    from ..engine import run_store

    root = root or run_store.default_root()
    return root, run_store.load_index(root)


class _Compared(NamedTuple):
    """One side of ``compare``, or what ``make-tle`` reads: a saved run or an ephemeris file."""

    label: str
    scenario: dict
    result: object
    provenance: dict | None


def _run_or_file(text: str) -> int | Path:
    """``compare``'s and ``make-tle``'s argument: a saved run's number, else a file."""
    return int(text) if text.isdecimal() else Path(text)


def _compared(root: Path, by_number: dict, which: int | Path) -> _Compared:
    """The saved run number ``which``, or the OEM at that path as a run."""
    from ..engine import external_run, run_store

    if isinstance(which, int):
        run = by_number[which]
        return _Compared(f"run {run.number}", run.scenario, run_store.load_result(root, run), run.provenance)
    if which.is_dir() or which.suffix.lower() in (".json", ".csv"):
        raise external_run.ExternalRunError(
            f"{which} is {'a folder' if which.is_dir() else 'not a run'}. Give the number of a saved run ('spacemissionstudio "
            "runs' lists them, 'run --save' saves one) or a CCSDS OEM file ('run --oem' writes one)")
    scenario, result = external_run.open_as_run(which)
    return _Compared(which.name, scenario.to_dict(), result, None)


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


def _print_table(header: tuple, rows: list, left: int = 1) -> None:
    """A text table: the first ``left`` columns left-aligned, the others
    right-aligned (numbers), two spaces apart."""
    table = [tuple(header)] + [tuple(row) for row in rows]
    widths = [max(len(row[k]) for row in table) for k in range(len(header))]
    for row in table:
        print("  " + "  ".join(cell.ljust(w) if k < left else cell.rjust(w)
                               for k, (cell, w) in enumerate(zip(row, widths))).rstrip())


def _copy_own_files(scenario, source, path) -> bool:
    """When ``path`` is in another folder than ``source`` (the scenario file
    read), copy the files the scenario names relative to its folder into
    the new folder (decision SAF-1). A different file in the way stops it:
    an error, and False. A file not found, or outside the folder, is a
    warning."""
    from .. import scenario_files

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
    from .. import history

    if source is not None and not _copy_own_files(scenario, source, path):
        return False
    _entries, problem = history.save(scenario, path, author=history.current_author(),
                                     source=f"spacemissionstudio {command}")
    if problem:
        print(f"WARNING: {problem}", file=sys.stderr)
    return True


def _write_record(args: argparse.Namespace, record: dict, file_record: dict) -> int:
    """A lifetime's or a budget's ``--out`` file (engine.analysis_records),
    naming the scenario file as ``run`` does (``file_record``)."""
    from ..engine import analysis_records

    record["provenance"].update(file_record)
    try:
        analysis_records.write(args.out, record)
    except OSError as exc:
        print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
        return 3
    print(f"wrote {args.out}")
    return 0


def _bounded_int(text: str, low: int, high: int) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number from {low} to {high}") from None
    if not low <= value <= high:
        raise argparse.ArgumentTypeError(f"{text!r}: a whole number from {low} to {high}")
    return value
