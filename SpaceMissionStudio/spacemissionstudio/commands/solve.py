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
"""``solve``: find the values of a scenario's solve section that meet its
goals (UXR-S6, decisions TG-1 to TG-8)."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from .. import __version__, dependencies
from .support import EXIT_CHECK_FAILED, _load_hashed, _print_table


def _number(value: float) -> str:
    return f"{value:.10g}" if math.isfinite(value) else "-"


def cmd_solve(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    if scenario.solve is None:
        print("ERROR: the scenario has no solve section -- add solve.variables (the values to change) and "
              "solve.goals (what the state must be after labelled commands) first", file=sys.stderr)
        return 1
    try:
        from ..engine import command_outcomes, solve
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    version_note = dependencies.basilisk_check()
    if version_note:
        print(f"WARNING: {version_note}", file=sys.stderr)

    config = scenario.solve
    processes = args.processes if args.processes is not None else config.thread_count
    print(f"Solving {scenario.name!r}: {len(config.variables)} variable(s), {len(config.goals)} goal(s), "
          f"at most {config.max_iterations} step(s), {processes} process(es)...")

    def progress(attempt) -> None:
        values = ", ".join(f"{key} {value:.10g}" for key, value in attempt.values.items())
        outcome = f"failed: {attempt.error}" if attempt.error else f"largest miss {attempt.worst:.4g} tolerance(s)"
        print(f"  run {attempt.number} ({attempt.kind}): {values}: {outcome}", flush=True)

    try:
        result = solve.solve(scenario, allow_scripts=args.allow_scripts, thread_count=args.processes,
                             model_base_dir=str(args.scenario.resolve().parent), on_try=progress)
    except solve.SolveError as exc:
        print(f"ERROR: solve not run: {exc}", file=sys.stderr)
        return 1
    _print_table(("Variable", "Start", "Solved", "Unit"),
                 [(key, _number(result.start[key]), _number(result.values[key]), solve.value_unit(key))
                  for key in result.values])
    rows = []
    for goal in config.goals:
        achieved = result.achieved.get(goal.key(), math.nan)
        miss = abs(command_outcomes.difference(goal.quantity, achieved, goal.target)) \
            if math.isfinite(achieved) else math.inf
        rows.append((goal.key(), _number(goal.target), _number(achieved), _number(goal.tolerance),
                     solve.goal_unit(goal.key()), "yes" if miss <= goal.tolerance else "no"))
    _print_table(("Goal", "Target", "Achieved", "Tolerance", "Unit", "Met"), rows)
    print(f"{result.status.capitalize()}: {result.reason} ({len(result.tries)} run(s), {result.seconds:.0f} s)")
    if args.json is not None:
        try:
            _write_json(args.json, result, file_record)
        except OSError as exc:
            print(f"ERROR: could not write {args.json}: {exc}", file=sys.stderr)
            return 3
        print(f"Wrote the solve to {args.json}")
    if result.status != solve.MET:
        if args.apply is not None:
            print(f"Not applied: {args.apply} is not written, as the goals are not met.", file=sys.stderr)
        return 3 if result.status == solve.CANCELLED else EXIT_CHECK_FAILED
    if args.apply is not None:
        try:
            solve.applied(scenario, result.values).save(args.apply)
        except (OSError, ValueError) as exc:
            print(f"ERROR: could not write {args.apply}: {exc}", file=sys.stderr)
            return 3
        print(f"Wrote the scenario with the solved values to {args.apply}")
    return 0


def _write_json(path: Path, result, file_record: dict) -> None:
    """The solve as JSON (ICD_cli.md): what was asked, every run and what was found."""
    def finite(value: float) -> float | None:
        return value if math.isfinite(value) else None

    record = {
        "format": "spacemissionstudio-solve", "format_version": 1, "spacemissionstudio_version": __version__,
        **file_record, "status": result.status, "reason": result.reason,
        "iterations": result.iterations, "seconds": round(result.seconds, 3),
        "start": result.start, "values": result.values, "achieved": result.achieved,
        "largest_miss_tolerances": finite(result.worst),
        "runs": [{"number": t.number, "kind": t.kind, "values": t.values, "achieved": t.achieved,
                  "largest_miss_tolerances": finite(t.worst), "error": t.error} for t in result.tries],
    }
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def add_solve_command(subparsers, positive_int) -> None:
    """``solve``."""
    p_solve = subparsers.add_parser(
        "solve", help="find the values of a scenario's solve section that meet its goals",
        description="Find the values of the scenario's solve section (burns, orbit elements, times) that put "
                    "the state right after labelled Mission Sequence commands within the tolerance of each "
                    "goal. Every try flies the whole scenario; the scenario file is not changed unless "
                    "--apply names a file to write it to. Exit status 0 when every goal is met, 5 when the "
                    "solve stops without meeting them.")
    p_solve.add_argument("scenario", type=Path, help="the scenario file, with a solve section")
    p_solve.add_argument("--processes", type=positive_int, default=None, metavar="N",
                         help="fly N runs at once when measuring, instead of the scenario's solve.thread_count, "
                              "for this solve only (at most one per CPU is used)")
    p_solve.add_argument("--allow-scripts", action="store_true",
                         help="run the Mission Sequence's script_block commands in every try (unrestricted "
                              "Python: only for files you trust and have read)")
    p_solve.add_argument("--apply", type=Path, default=None, metavar="FILE",
                         help="when every goal is met, write the scenario with the solved values to FILE (it may "
                              "be the scenario file itself)")
    p_solve.add_argument("--json", type=Path, default=None, metavar="FILE",
                         help="write the solve (every run, the values found and the goals achieved) as JSON to FILE")
    p_solve.set_defaults(func=cmd_solve)
