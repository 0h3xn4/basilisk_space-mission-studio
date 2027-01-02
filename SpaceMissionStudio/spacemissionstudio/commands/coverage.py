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
"""``coverage``: how often the spacecraft of a run see each place on the Earth (``analyses.coverage``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyses import _run_or_saved
from .support import _finite_float_arg, _load_hashed, _print_table


def cmd_coverage(args: argparse.Namespace) -> int:
    """Run the scenario, or read saved run ``--run``, and print the
    coverage of the region: as a whole, and by latitude."""
    from ..analyses import coverage

    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    look = coverage.Look(args.elevation_deg, args.cone_deg, args.item, args.at_least, args.sun_elevation_deg,
                         tuple(args.spacecraft or ()), args.payload)
    region = coverage.Region(*args.latitude_deg, *args.longitude_deg, args.cell_deg)
    try:
        coverage.check(look, region, scenario)  # before a run that would be for nothing
        result = _run_or_saved(args, scenario)
        if isinstance(result, int):
            return result
        found = coverage.of_run(result, scenario, look, region)
        print(f"{len(found.spacecraft)} spacecraft, {found.length_s / 86400.0:.2f} days, {len(found.accesses)} places")
        _print_table(("The whole region", "", ""), coverage.summary(found), left=1)
        print()
        _print_table(coverage.HEADERS, coverage.rows(found), left=1)
        for note in [*found.notes, coverage.LIMITS]:
            print(f"NOTE: {note}")
        if args.csv is not None:
            args.csv.write_text(coverage.csv_text(found), encoding="utf-8")
            print(f"Wrote {args.csv}")
    except (coverage.CoverageError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


def add_coverage_command(subparsers) -> None:
    """``coverage``."""
    from ..analyses import coverage

    whole = coverage.Region()
    p_cov = subparsers.add_parser("coverage", help="how often the spacecraft of a run see each place on the Earth, and "
                                  "how long the place waits in between")
    p_cov.add_argument("scenario", type=Path, help="scenario file")
    p_cov.add_argument("--run", type=int, default=None, help="read saved run N instead of running the scenario")
    p_cov.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    p_cov.add_argument("--spacecraft", nargs="+", default=None, help="the spacecraft that look (default: all)")
    p_cov.add_argument("--elevation-deg", type=_finite_float_arg, default=coverage.DEFAULT_ELEVATION_DEG,
                       help="the spacecraft is at least this high above the place's horizon (default: 10)")
    p_cov.add_argument("--cone-deg", type=_finite_float_arg, default=None,
                       help="and the place is inside a cone straight down of this full angle")
    seen_by = p_cov.add_mutually_exclusive_group()
    seen_by.add_argument("--payload", default="", help="and the place is in reach of this payload of the scenario, as it "
                         "points in the run, with the sunlight, the elevation and the range that it needs")
    seen_by.add_argument("--item", default="", help="and the place is in the field of view of this camera or antenna, as "
                       "it points in the run")
    p_cov.add_argument("--at-least", type=int, default=1, help="spacecraft that see the place at once (default: 1)")
    p_cov.add_argument("--sun-elevation-deg", type=_finite_float_arg, default=None,
                       help="count a place only while the Sun is this high there (default: day and night)")
    p_cov.add_argument("--latitude-deg", type=_finite_float_arg, nargs=2, metavar=("SOUTH", "NORTH"),
                       default=(whole.south_deg, whole.north_deg), help="the region (default: -90 90)")
    p_cov.add_argument("--longitude-deg", type=_finite_float_arg, nargs=2, metavar=("WEST", "EAST"),
                       default=(whole.west_deg, whole.east_deg), help="the region (default: -180 180)")
    p_cov.add_argument("--cell-deg", type=_finite_float_arg, default=whole.cell_deg,
                       help="the distance between two places (default: 2)")
    p_cov.add_argument("--csv", type=Path, metavar="FILE.csv", default=None,
                       help="also write the numbers of each place")
    p_cov.set_defaults(func=cmd_coverage)
