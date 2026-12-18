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

"""A parameter sweep: orbital lifetime against altitude (needs Basilisk).

Takes template 22's satellite, moves it to each altitude (keeping the
orbit Sun-synchronous) and asks the End of Life tab's estimator when drag
brings it down, from the scenario's own atmosphere and the real solar
activity record and forecast shipped with the app.

The app does the same sweep: **End of Life › Lifetime against altitude**
(the same ``engine.lifetime_sweep`` this script calls, so the two give
the same numbers). The pattern -- load a scenario, change one field in a
loop, compute something -- works for any setting: ``lifetime_years``
below does it by hand for one altitude.

Run it from the SpaceMissionStudio folder::

    python3 examples/altitude_lifetime_sweep.py --altitudes 400,450,500,550
"""

from __future__ import annotations

import argparse
from pathlib import Path

from spacemissionstudio.engine.lifetime_sweep import altitude_sweep, at_altitude
from spacemissionstudio.schema import load_scenario

TEMPLATE = (Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
            / "22_starter_first_leo_satellite.json")
DISPOSAL_RULE_YEARS = 5.0  # [year] ESA's Zero Debris approach and the FCC
END_OF_LIFE_DRAG_COEFF = 2.2  # [-] ESA AD10, as the End of Life tab uses by default


def lifetime_years(altitude_km: float, max_years: float) -> tuple:
    """(years to re-entry, re-entered within ``max_years``) at ``altitude_km`` [km], by hand."""
    from spacemissionstudio.engine.lifetime import spacecraft_lifetime  # imports Basilisk

    scenario = load_scenario(TEMPLATE)
    name = scenario.spacecraft[0].name
    moved, _inclination_deg = at_altitude(scenario, name, altitude_km, sun_synchronous=True)
    result = spacecraft_lifetime(moved, name, max_years=max_years, drag_coeff=END_OF_LIFE_DRAG_COEFF)
    return result.lifetime_years, result.reentered


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser(description="Orbital lifetime against altitude.")
    parser.add_argument("--altitudes", default="400,450,500,550",
                        help="comma-separated altitudes [km] (default: 400,450,500,550)")
    parser.add_argument("--max-years", type=float, default=30.0, help="how far ahead to look [year]")
    args = parser.parse_args(argv)

    scenario = load_scenario(TEMPLATE)
    sweep = altitude_sweep(scenario, scenario.spacecraft[0].name, [float(a) for a in args.altitudes.split(",")],
                           sun_synchronous=True, max_years=args.max_years, drag_coeff=END_OF_LIFE_DRAG_COEFF)
    lifetimes = {}
    print(f"{'altitude':>9}  {'lifetime':>12}  within {DISPOSAL_RULE_YEARS:g} years?")
    for point in sweep.points:
        result = point.lifetime
        if result is None:
            print(f"{point.altitude_km:6.0f} km  {'-':>12}  {point.error}")
            lifetimes[point.altitude_km] = None
            continue
        lifetimes[point.altitude_km] = result.lifetime_years if result.reentered else None
        shown = f"{result.lifetime_years:8.2f} yr" if result.reentered else f"> {args.max_years:g} yr"
        verdict = "yes" if result.meets(DISPOSAL_RULE_YEARS) else "no"
        print(f"{point.altitude_km:6.0f} km  {shown:>12}  {verdict}")
    return lifetimes


if __name__ == "__main__":
    main()
