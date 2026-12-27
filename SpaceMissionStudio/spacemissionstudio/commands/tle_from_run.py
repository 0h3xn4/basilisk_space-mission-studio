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
"""``make-tle``: a TLE from a saved run or an ephemeris file (``engine.tle_fit``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from types import SimpleNamespace

from .support import _compared, _finite_float_arg, _print_table, _run_or_file, _saved_runs

_DAY_S = 86400.0  # [s]


def _scenario_of(data: dict) -> SimpleNamespace:
    """What the fit reads of a saved run's scenario."""
    return SimpleNamespace(epoch_utc=data["epoch_utc"],
                           gravity=SimpleNamespace(central_body=data.get("gravity", {}).get("central_body", "earth")),
                           names=[sc["name"] for sc in data.get("spacecraft", [])])


def cmd_make_tle(args: argparse.Namespace) -> int:
    """Fit a TLE to a run, print it and how far it is from the run."""
    from ..engine import run_store, tle_fit
    from ..engine.external_run import ExternalRunError

    root, saved = _saved_runs(args.store)
    by_number = {run.number: run for run in saved}
    if isinstance(args.run, int) and args.run not in by_number:
        print(f"ERROR: no saved run {args.run} in {root} ('spacemissionstudio runs' lists them)", file=sys.stderr)
        return 1
    try:
        run = _compared(root, by_number, args.run)
        scenario = _scenario_of(run.scenario)
        name = args.spacecraft or (scenario.names[0] if scenario.names else "")
        found = tle_fit.fit(run.result, scenario, name, args.from_day * _DAY_S,
                            args.to_day * _DAY_S if args.to_day is not None else None, args.epoch, args.number,
                            args.designator)
        print(found.text, end="")
        print()
        _print_table(tle_fit.HEADERS, tle_fit.rows(found), left=0)
        for note in [*found.notes, tle_fit.LIMITS]:
            print(f"NOTE: {note}")
        if args.out is not None:
            args.out.write_text(found.text, encoding="ascii", errors="replace")
            print(f"Wrote {args.out}")
    except (tle_fit.TLEFitError, run_store.RunStoreError, ExternalRunError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


def add_make_tle_command(subparsers) -> None:
    """``make-tle``."""
    p_tle = subparsers.add_parser("make-tle", help="fit a TLE to a saved run or to a CCSDS OEM file, and show how far "
                                  "it is from it")
    p_tle.add_argument("run", type=_run_or_file, help="a saved run's number ('runs' lists them), or a CCSDS OEM file")
    p_tle.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_tle.add_argument("--from-day", type=_finite_float_arg, default=0.0,
                       help="start of the part to fit, days after the run's epoch (default: 0)")
    p_tle.add_argument("--to-day", type=_finite_float_arg, default=None,
                       help="end of the part to fit (default: 3 days after its start, or the end of the run)")
    p_tle.add_argument("--epoch", choices=("start", "end"), default="start",
                       help="put the TLE's epoch at the start or the end of the part (default: start)")
    p_tle.add_argument("--number", type=int, default=99999, help="catalogue number (default: 99999)")
    p_tle.add_argument("--designator", default="", help="international designator, for example 98067A")
    p_tle.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    p_tle.add_argument("--out", type=Path, metavar="FILE.tle", default=None, help="also write the TLE to a file")
    p_tle.set_defaults(func=cmd_make_tle)
