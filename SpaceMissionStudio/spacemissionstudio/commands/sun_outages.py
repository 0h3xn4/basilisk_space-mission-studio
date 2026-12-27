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
"""``sun-outages``: when the Sun stands behind a spacecraft, as a ground
station sees it (``analyses.sun_outage``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..schema import ScenarioValidationError, load_scenario
from .support import _finite_float_arg, _print_table

_STEP_S = 10.0  # [s] of the orbit flown for the scenario's own spacecraft
_DAYS = 365.0  # [d] how far ahead a geostationary satellite is looked at


def _look(args: argparse.Namespace, scenario):
    """The outages the options ask for."""
    from ..analyses import sun_outage
    from ..operations import geometry

    frequency_hz = args.frequency_ghz * 1e9  # [GHz] -> [Hz]
    if args.longitude_deg is not None:
        return sun_outage.of_geostationary(scenario.ground_stations, args.longitude_deg,
                                           args.start or scenario.epoch_utc,
                                           args.days if args.days is not None else _DAYS, args.loss_db, args.angle_deg,
                                           frequency_hz)
    if args.start is not None:
        raise sun_outage.SunOutageError("--from goes with --longitude-deg: a scenario starts at its epoch")
    if not scenario.ground_stations:
        raise sun_outage.SunOutageError("the scenario has no ground station")
    days = args.days if args.days is not None else scenario.sim_settings.duration_days
    result = geometry.propagate(scenario, days * 86400.0, _STEP_S)
    return sun_outage.of_run(result, scenario, args.loss_db, args.angle_deg, frequency_hz)


def cmd_sun_outages(args: argparse.Namespace) -> int:
    """List the Sun outages at the scenario's ground stations: of its
    spacecraft, or with ``--longitude-deg`` of a geostationary satellite."""
    from ..analyses import sun_outage

    try:
        found = _look(args, load_scenario(args.scenario))
        for line in sun_outage.limit_lines(found):
            print(line)
        for note in [*found.notes, sun_outage.LIMITS]:
            print(f"NOTE: {note}")
        if found.outages:
            _print_table(sun_outage.HEADERS, sun_outage.rows(found), left=2)
        else:
            print("No Sun outage in this time.")
        if args.csv is not None:
            args.csv.write_text(sun_outage.csv_text(found), encoding="utf-8")
            print(f"Wrote {args.csv}")
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    except (sun_outage.SunOutageError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


def add_sun_outages_command(subparsers) -> None:
    """``sun-outages``."""
    from ..analyses import sun_outage

    p_sun = subparsers.add_parser("sun-outages", help="when the Sun stands behind a spacecraft, as a ground station "
                                  "sees it, and its noise takes the downlink")
    p_sun.add_argument("scenario", type=Path, help="scenario file: its ground stations, and its spacecraft without "
                       "--longitude-deg")
    p_sun.add_argument("--longitude-deg", type=_finite_float_arg, default=None,
                       help="look at a geostationary satellite over this east longitude [deg] instead")
    p_sun.add_argument("--from", dest="start", metavar="UTC", default=None,
                       help="with --longitude-deg: the first day (default: the scenario's epoch)")
    p_sun.add_argument("--days", type=_finite_float_arg, default=None,
                       help="how long to look [d] (default: 365 with --longitude-deg, else the scenario's length)")
    p_sun.add_argument("--frequency-ghz", type=_finite_float_arg, default=sun_outage.DEFAULT_FREQUENCY_HZ * 1e-9,
                       help="the downlink [GHz] of a geostationary satellite or of a spacecraft without a radio "
                            "(default: 12)")
    p_sun.add_argument("--loss-db", type=_finite_float_arg, default=sun_outage.DEFAULT_LOSS_DB,
                       help="an outage takes at least this much of C/N [dB] (default: 1)")
    p_sun.add_argument("--angle-deg", type=_finite_float_arg, default=None,
                       help="an outage is below this angle [deg] between the spacecraft and the Sun instead")
    p_sun.add_argument("--csv", type=Path, metavar="FILE.csv", default=None, help="also write the outages as CSV")
    p_sun.set_defaults(func=cmd_sun_outages)
