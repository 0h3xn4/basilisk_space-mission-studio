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
"""``sweep``: fly a scenario's parameter sweep, show a kept one, or fly
one of its points again (UXR-S4, decisions PS-1 to PS-8)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .. import dependencies
from .support import EXIT_CHECK_FAILED, _load_hashed, _output_folder_error, _print_table, _write_run_outputs

#: Where a sweep is kept without --out.
DEFAULT_SWEEP_FOLDER = Path("sweep_results")


def _usage_error(args: argparse.Namespace) -> str:
    """Why the options do not go together ("" when they do): exit status
    2, before anything is read."""
    if args.summarize is not None:
        if args.scenario is not None:
            return "--summarize reads the sweep in DIR: give no scenario with it (the sweep keeps the scenario it flew)"
        named = [flag for flag, value in (("--out", args.out), ("--processes", args.processes)) if value is not None]
        named += ["--overwrite"] if args.overwrite else []
        if named:
            return f"--summarize flies no sweep: {', '.join(named)} cannot go with it"
        if args.point is None and (args.out_dir is not None or args.allow_scripts):
            return "--out-dir and --allow-scripts go with --point N (fly point N again)"
        if args.point is not None and args.csv is not None:
            return "--point N flies one point as a plain run: --csv is for the points table"
        return ""
    if args.scenario is None:
        return "give the scenario file, or --summarize DIR to show an earlier sweep"
    if args.point is not None or args.out_dir is not None:
        return "--point N and --out-dir fly a point of a kept sweep again: give --summarize DIR with them"
    return ""


def cmd_sweep(args: argparse.Namespace) -> int:
    usage = _usage_error(args)
    if usage:
        print(f"ERROR: {usage}", file=sys.stderr)
        return 2
    if args.summarize is not None:
        return _summarize(args) if args.point is None else _point_again(args)
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    if scenario.sweep is None:
        print("ERROR: the scenario has no sweep section -- add sweep.variables (the values to change and what they "
              "take) before running a sweep", file=sys.stderr)
        return 1
    try:
        from ..engine import sweep
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    version_note = dependencies.basilisk_check()
    if version_note:
        print(f"WARNING: {version_note}", file=sys.stderr)

    config = scenario.sweep
    folder = args.out if args.out is not None else DEFAULT_SWEEP_FOLDER
    processes = args.processes if args.processes is not None else config.thread_count
    names = ", ".join(variable.key() for variable in config.variables)
    print(f"Sweeping {scenario.name!r}: {config.point_count()} point(s) of {names} ({config.design}), "
          f"{processes} process(es)...")
    if args.processes is not None and args.processes != config.thread_count:
        print(f"--processes {args.processes}: for this sweep only (the scenario file has sweep.thread_count "
              f"{config.thread_count} and is not changed)")

    def progress(point, done, total):
        values = ", ".join(f"{key} {value:g}" for key, value in point.values.items())
        note = f": {point.reason}" if point.reason else ""
        print(f"  [{done}/{total}] point {point.index} ({values}): {point.status}{note}", flush=True)

    try:
        run = sweep.run_sweep(scenario, folder, allow_scripts=args.allow_scripts, overwrite=args.overwrite,
                              thread_count=args.processes, scenario_file=file_record,
                              model_base_dir=str(args.scenario.resolve().parent), on_point=progress)
    except sweep.SweepError as exc:
        print(f"ERROR: sweep not run: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: could not write the sweep: {exc}", file=sys.stderr)
        return 3
    print(f"Kept the sweep in {folder}")
    kept = sweep.load(folder)
    return _report(kept, args.csv, cancelled=run.cancelled)


def _report(kept, csv_path, cancelled: bool = False) -> int:
    """Print the points table and the counts; write --csv. The exit status:
    3 when a point was invalid, failed or did not fly; else 5 when a point
    does not meet a requirement; else 0."""
    from ..engine import sweep

    columns = sweep.table_columns(kept.variables, kept.requirements, kept.outcome_units)
    shown = [(key, header) for key, header in columns if key != "reason"]
    _print_table(tuple(header for _key, header in shown), [sweep.table_row(point, shown) for point in kept.points])
    if csv_path is not None:
        try:
            written = sweep.write_csv(csv_path, kept.variables, kept.requirements, kept.outcome_units, kept.points,
                                      kept.provenance)
        except OSError as exc:
            print(f"ERROR: could not write {csv_path}: {exc}", file=sys.stderr)
            return 3
        print(f"Wrote the points table to {written}")
    counts = {status: sum(1 for point in kept.points if point.status == status)
              for status in (sweep.OK, sweep.INVALID, sweep.FAILED, sweep.CANCELLED, sweep.PENDING)}
    print("Points: " + ", ".join(f"{count} {status}" for status, count in counts.items() if count))
    for point in kept.points:
        if point.status in (sweep.INVALID, sweep.FAILED):
            print(f"  point {point.index} {point.status}: {point.reason}", file=sys.stderr)
    if cancelled or counts[sweep.INVALID] or counts[sweep.FAILED] or counts[sweep.CANCELLED] or counts[sweep.PENDING]:
        return 3
    not_meeting = [point.index for point in kept.points if point.verdict == sweep.NO]
    if not_meeting:
        print(f"{len(not_meeting)} point(s) do not meet every requirement: {not_meeting}", file=sys.stderr)
        return EXIT_CHECK_FAILED
    return 0


def _summarize(args: argparse.Namespace) -> int:
    """``sweep --summarize DIR``: the sweep kept in DIR, flying nothing."""
    from ..engine import sweep

    try:
        kept = sweep.load(args.summarize)
    except sweep.SweepError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    provenance = kept.provenance
    print(f"Sweep of {kept.scenario.name!r} in {args.summarize} (started {provenance.get('sweep_started_utc', '?')}, "
          f"SpaceMissionStudio {provenance.get('spacemissionstudio_version', '?')})")
    return _report(kept, args.csv)


def _point_again(args: argparse.Namespace) -> int:
    """``sweep --summarize DIR --point N``: point N flown again as a plain
    run, and what ``run --out-dir`` writes (Open point, decision PS-5)."""
    try:
        from ..engine import sweep
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    try:
        kept = sweep.load(args.summarize)
        scenario, settings = sweep.point_from_file(kept, args.point)
    except sweep.SweepError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 -- the scenario of this version cannot take the point any more
        print(f"INVALID: point {args.point}: {exc}", file=sys.stderr)
        return 1
    out_dir = args.out_dir if args.out_dir is not None else Path("results")
    folder_error = _output_folder_error(out_dir)
    if folder_error:
        print(f"ERROR: {folder_error}", file=sys.stderr)
        return 3
    print(f"Flying point {args.point} of the sweep in {args.summarize} again ({scenario.name!r})...")
    try:
        result, summary, _values, _units = sweep.fly(scenario, settings, allow_scripts=args.allow_scripts)
    except Exception as exc:  # noqa: BLE001 -- the point's own error, as run reports a run's
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    outputs = argparse.Namespace(out_dir=out_dir, oem=False, explain=False)
    try:
        _write_run_outputs(outputs, scenario, result, summary)
    except (OSError, ValueError) as exc:
        print(f"ERROR: could not write the results to {out_dir}: {exc}", file=sys.stderr)
        return 3
    print(f"Point {args.point} flew again with the sweep's scenario and values.")
    return 0


def add_sweep_command(subparsers, positive_int) -> None:
    """``sweep``."""
    p_sweep = subparsers.add_parser(
        "sweep", help="fly a scenario once per point of its sweep section and keep each point's outcomes",
        description="Fly the scenario once per point of its sweep section (the values to change and what they "
                    "take) and keep each point's outcomes and requirement results in OUT/sweep.json. Each point "
                    "is a plain run of the scenario with its values written in. Exit status 3 when a point is "
                    "invalid, fails or does not fly; else 5 when a point does not meet one of the scenario's "
                    "monte_carlo.requirements. With --summarize DIR (and no scenario), show the sweep kept in "
                    "DIR; with --point N as well, fly point N again as a plain run and write what "
                    "'run --out-dir' writes.")
    p_sweep.add_argument("scenario", type=Path, nargs="?", default=None,
                         help="the scenario file, with a sweep section (not with --summarize)")
    p_sweep.add_argument("--out", type=Path, default=None, metavar="DIR",
                         help=f"the folder to keep the sweep in (empty or new, or an earlier sweep with --overwrite; "
                              f"default {DEFAULT_SWEEP_FOLDER})")
    p_sweep.add_argument("--overwrite", action="store_true", help="replace an earlier sweep in --out")
    p_sweep.add_argument("--processes", type=positive_int, default=None, metavar="N",
                         help="fly N points at once instead of the scenario's sweep.thread_count, for this sweep "
                              "only (at most one per CPU is used)")
    p_sweep.add_argument("--allow-scripts", action="store_true",
                         help="run the Mission Sequence's script_block commands in every point (unrestricted "
                              "Python: only for files you trust and have read)")
    p_sweep.add_argument("--csv", type=Path, default=None, metavar="FILE",
                         help="write the points table as CSV to FILE, with FILE.provenance.json beside it")
    p_sweep.add_argument("--summarize", type=Path, default=None, metavar="DIR",
                         help="fly nothing: show the sweep kept in DIR (give no scenario)")
    p_sweep.add_argument("--point", type=_non_negative_int, default=None, metavar="N",
                         help="with --summarize: fly point N of the sweep again as a plain run")
    p_sweep.add_argument("--out-dir", type=Path, default=None,
                         help="with --point: the folder to write the point's results to, as 'run --out-dir' "
                              "(default: results)")
    p_sweep.set_defaults(func=cmd_sweep)


def _non_negative_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"must be a whole number, got {text!r}") from exc
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be 0 or more, got {value}")
    return value
