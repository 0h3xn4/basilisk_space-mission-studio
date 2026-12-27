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
"""``orbit-design``: find an Earth orbit by what it has to do
(``engine.orbit_finder``), and give it to a spacecraft of a scenario."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..schema import ScenarioValidationError, load_scenario
from .support import _finite_float_arg, _print_table, _save

KINDS = ("repeat", "sun-synchronous", "frozen", "molniya", "tundra", "geostationary")
_NEEDS = {"repeat": ("altitude_km",), "sun-synchronous": ("altitude_km",),
          "frozen": ("altitude_km", "inclination_deg"), "molniya": (), "tundra": (), "geostationary": ()}
_PERIGEE_KM = {"molniya": 600.0, "tundra": 24000.0}  # [km] when --perigee-km is not given


def _search(args: argparse.Namespace) -> list:
    """The orbits the options ask for."""
    from ..engine import orbit_finder as finder

    for name in _NEEDS[args.kind]:
        if getattr(args, name) is None:
            raise finder.OrbitDesignError(f"{args.kind} needs --{name.replace('_', '-')}")
    if args.kind == "repeat":
        low, high = args.altitude_km[0], args.altitude_km[-1]
        first, last = args.cycle_days[0], args.cycle_days[-1]
        return finder.repeat_orbits(first, last, low, high, args.inclination_deg, args.frozen)
    if args.kind == "sun-synchronous":
        return [finder.sun_synchronous(args.altitude_km[0], args.frozen)]
    if args.kind == "frozen":
        return [finder.frozen(args.altitude_km[0], args.inclination_deg)]
    if args.kind == "geostationary":
        return [finder.geostationary()]
    perigee = args.perigee_km if args.perigee_km is not None else _PERIGEE_KM[args.kind]
    return [finder.dwell(2 if args.kind == "molniya" else 1, perigee, args.south)]


def _place(args: argparse.Namespace, design) -> int:
    """Write the scenario ``--scenario`` with ``design`` as the initial orbit of ``--spacecraft`` to ``--out``."""
    from ..engine import orbit_finder as finder

    scenario = load_scenario(args.scenario)
    name = args.spacecraft or scenario.spacecraft[0].name
    spacecraft = next((sc for sc in scenario.spacecraft if sc.name == name), None)
    if spacecraft is None:
        raise finder.OrbitDesignError(f"no spacecraft named {name!r} in {args.scenario}: it has "
                                      f"{', '.join(sc.name for sc in scenario.spacecraft)}")
    if scenario.gravity.central_body != "earth":
        raise finder.OrbitDesignError("these are orbits around the Earth, and the scenario has another central body")
    if design.sun_synchronous:
        placement = finder.Placement(ltan_hour=args.ltan if args.ltan is not None else 10.5)  # [h]
        where = f"the ascending node at {placement.ltan_hour:g} h local time"
    else:
        placement = finder.Placement(longitude_deg=args.longitude_deg if args.longitude_deg is not None else 0.0)
        where = {finder.DWELL: "the apogee", finder.GEOSTATIONARY: "the spacecraft"}.get(
            design.kind, "the ascending node") + f" at {placement.longitude_deg:g} deg east"
    spacecraft.orbit = finder.place(design, scenario.epoch_utc, placement)
    if not _save(scenario, args.out, "orbit-design", source=args.scenario):
        return 1
    print(f"{name} starts in this orbit at {scenario.epoch_utc}, {where}: wrote {args.out}")
    return 0


def cmd_orbit_design(args: argparse.Namespace) -> int:
    """List the orbits that do what was asked for; with ``--scenario`` and
    ``--out``, give one (``--pick``) to a spacecraft."""
    from ..engine import orbit_finder as finder

    if (args.scenario is None) != (args.out is None):
        print("ERROR: --scenario and --out go together: the scenario to read and the file to write", file=sys.stderr)
        return 1
    try:
        designs = _search(args)
        if not designs:
            raise finder.OrbitDesignError("no ground track closes in these cycles and altitudes: widen one of them")
        rows = [(str(k + 1), *finder.table_row(design)) for k, design in enumerate(designs)]
        _print_table(("No.", *finder.HEADERS), rows, left=0)
        print(f"NOTE: {finder.LIMITS}")
        if args.out is None:
            return 0
        if not 1 <= args.pick <= len(designs):
            raise finder.OrbitDesignError(f"--pick must be from 1 to {len(designs)}")
        return _place(args, designs[args.pick - 1])
    except (finder.OrbitDesignError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1


def add_orbit_design_command(subparsers) -> None:
    """``orbit-design``."""
    p_orbit = subparsers.add_parser("orbit-design", help="find an Earth orbit by what it has to do: a repeating ground "
                                    "track, Sun-synchronous, frozen, Molniya, Tundra or geostationary")
    p_orbit.add_argument("kind", choices=KINDS, help="what the orbit has to do")
    p_orbit.add_argument("--cycle-days", type=int, nargs="+", metavar="DAYS", default=[1, 5],
                         help="repeat: the length of the cycle, or the shortest and the longest (default: 1 5)")
    p_orbit.add_argument("--altitude-km", type=_finite_float_arg, nargs="+", metavar="KM", default=None,
                         help="the mean altitude [km]; repeat: the lowest and the highest")
    p_orbit.add_argument("--inclination-deg", type=_finite_float_arg, default=None,
                         help="the mean inclination [deg]; repeat: Sun-synchronous without it")
    p_orbit.add_argument("--frozen", action="store_true", help="repeat, sun-synchronous: hold the perigee too")
    p_orbit.add_argument("--perigee-km", type=_finite_float_arg, default=None,
                         help="molniya, tundra: the perigee altitude [km] (default: 600 and 24000)")
    p_orbit.add_argument("--south", action="store_true", help="molniya, tundra: dwell over the southern hemisphere")
    p_orbit.add_argument("--scenario", type=Path, default=None, help="give an orbit to a spacecraft of this scenario")
    p_orbit.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_orbit.add_argument("--pick", type=int, metavar="NO", default=1, help="which orbit of the list (default: 1)")
    p_orbit.add_argument("--ltan", type=_finite_float_arg, metavar="HOURS", default=None,
                         help="Sun-synchronous: the local time of the ascending node [h] (default: 10.5)")
    p_orbit.add_argument("--longitude-deg", type=_finite_float_arg, default=None,
                         help="the others: the east longitude [deg] of the ascending node, of the apogee (molniya, "
                              "tundra) or of the spacecraft (geostationary) (default: 0)")
    p_orbit.add_argument("--out", type=Path, default=None, help="scenario file to write the result to")
    p_orbit.set_defaults(func=cmd_orbit_design)
