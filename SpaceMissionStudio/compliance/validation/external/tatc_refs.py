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
"""References from TAT-C (BSD-3-Clause, Stevens Institute of Technology and
NASA): coverage, link budgets and the energy of a battery; and from ITU-Rpy
(MIT): the loss in the gases of the air.

    python tatc_refs.py [--only coverage energy gases links]"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np
import reference_file

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

PROGRAM, MADE_WITH = f"TAT-C {version('tatc')}", "tatc_refs.py"


def satellite(tle):
    from tatc.schemas import Instrument, Satellite, TwoLineElements

    return Satellite(name="sat-1", orbit=TwoLineElements(tle=list(tle)), instruments=[Instrument(name="eye")])


def start_of(case) -> datetime:
    return datetime.fromisoformat(case["epoch_utc"]).replace(tzinfo=timezone.utc)


def coverage() -> None:
    from shapely.geometry import Point
    from tatc.analysis import compute_access_periods

    case, rows = cases.COVERAGE, []
    craft, start = satellite(case["tle"]), start_of(case)
    end = start + timedelta(days=case["days"])
    for latitude, longitude in case["places"]:
        periods = compute_access_periods(Point(longitude, latitude, 0.0), craft, start, end, case["elevation_deg"])
        spans = [((p.left.to_pydatetime() - start).total_seconds(), (p.right.to_pydatetime() - start).total_seconds())
                 for p in periods]
        rows.append([latitude, longitude, [x for span in spans for x in span]])
    reference_file.write("tatc_coverage", PROGRAM, MADE_WITH, case, {"rows": rows},
                         "latitude, longitude [deg], then the start and end [s] of each access")


def energy() -> None:
    from tatc.analysis import compute_energy_balance
    from tatc.schemas import PowerLoads, PowerSupply
    from skyfield.api import wgs84  # noqa: F401 -- TAT-C's own dependency gives the Sun
    from tatc.constants import de421, timescale

    case = cases.ENERGY
    start = start_of(case)
    sun_au = de421["earth"].at(timescale.from_datetime(start)).observe(de421["sun"]).distance().au
    supply = PowerSupply(array_power=case["area_m2"] * case["efficiency"] * case["flux_w_m2"] / sun_au ** 2,
                         battery_capacity=case["battery_wh"], depth_of_discharge=1.0, daylight_efficiency=1.0,
                         eclipse_efficiency=1.0, discharge_efficiency=1.0, initial_charge=case["initial"])
    found = compute_energy_balance(satellite(case["tle"]), start, start + timedelta(hours=case["hours"]), supply,
                                   PowerLoads(idle=case["load_w"]), step=timedelta(minutes=5))
    states = found.states
    seconds = [(t.to_pydatetime() - start).total_seconds() for t in states["time"]]
    reference_file.write("tatc_energy", PROGRAM, MADE_WITH, {**case, "sun_au": sun_au},
                         {"states": np.column_stack([seconds, states["charge"], states["sunlit"]]),
                          "min_charge": float(found.summary["min_charge"].iloc[0]),
                          "sunlit_fraction": float(found.summary["sunlit_fraction"].iloc[0])},
                         "time [s], charge [-], share of the step in sunlight [-]")


def links() -> None:
    from tatc.utils.link_budget import compute_carrier_to_noise_density, compute_free_space_path_loss

    rows = []
    for case in cases.BUDGETS:
        loss = float(compute_free_space_path_loss(case["range_m"], case["frequency_hz"]))
        eirp = 10.0 * np.log10(case["power_w"]) + case["tx_gain_dbi"]
        ratio = float(compute_carrier_to_noise_density(eirp, loss, case["rx_gain_dbi"] - 10.0 * np.log10(case["noise_k"])))
        rows.append([loss, ratio, ratio - 10.0 * np.log10(case["rate_bps"])])
    reference_file.write("tatc_links", PROGRAM, MADE_WITH, {"budgets": cases.BUDGETS}, {"rows": rows},
                         "free-space loss [dB], C/N0 [dB-Hz], Eb/N0 [dB]")


def gases() -> None:
    from itur.models import itu676

    itu676.change_version(13)
    case, rows = cases.GASES, []
    for pressure, temperature, vapour in case["air"]:
        # ITU-Rpy takes the pressure of the dry air, and the app the pressure that a barometer shows.
        dry = pressure - vapour * temperature / 216.7
        for elevation in case["elevations_deg"]:
            loss = itu676.gaseous_attenuation_slant_path(np.array(case["frequencies_ghz"]), elevation, vapour, dry,
                                                         temperature, mode="approx")
            rows.append([pressure, temperature, vapour, elevation, *np.asarray(loss.value).ravel()])
    reference_file.write("itur_gases", f"ITU-Rpy {version('itur')}, Recommendation ITU-R P.676-13, Annex 2", MADE_WITH, case,
                         {"rows": rows}, "pressure [hPa], temperature [K], water vapour [g/m^3], elevation [deg], loss [dB] at "
                         "each frequency")


JOBS = {"coverage": coverage, "energy": energy, "gases": gases, "links": links}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    for name in parser.parse_args().only:
        JOBS[name]()


if __name__ == "__main__":
    main()
