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

"""Schema 21 (42 review I42-14, decisions JR-1 to JR-7): GMAT's
Jacchia-Roberts atmosphere, ported. The density against GMAT's own
functions compiled unchanged (tests/data/jacchia_roberts_gmat.json), the
space-weather inputs, the three guards, the migration, and, with
Basilisk, a run whose decay is close to NRLMSISE-00's."""

import copy
import json
import math
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import jacchia_roberts as jr

_DATA = Path(__file__).resolve().parent / "data" / "jacchia_roberts_gmat.json"
_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def test_the_density_is_gmats_to_1e_12():
    """The port gives GMAT's own densities, from GMAT's code compiled unchanged, to a relative 1e-12
    in all 36 cases."""
    cases = json.loads(_DATA.read_text(encoding="utf-8"))["cases"]
    assert len(cases) == 36
    for case in cases:
        got = jr.density(case["height_km"], case["sc_xy_km"], case["sun_unit"], case["geodetic_latitude_rad"],
                         case["gmat_mjd_utc"], case["f107"], case["f107a"], case["kp"])
        if case["density_kg_m3"] == 0.0:
            assert got.density_kg_m3 == 0.0
        else:
            assert math.isclose(got.density_kg_m3, case["density_kg_m3"], rel_tol=1e-12), case["height_km"]
        assert math.isclose(got.temperature_k, case["temperature_k"], rel_tol=1e-12, abs_tol=1e-9)


def test_the_density_falls_with_height_and_grows_with_the_sun():
    """The density falls with height and grows with the solar flux and the geomagnetic index."""
    def at(height, f107=150.0, kp=2.0):
        return jr.density(height, (7000.0, 0.0), (1.0, 0.0, 0.0), 0.3, 31000.0, f107, f107, kp).density_kg_m3

    heights = [91.0, 99.0, 101.0, 124.0, 126.0, 200.0, 400.0, 600.0, 1000.0, 2000.0]
    values = [at(h) for h in heights]
    assert all(a > b for a, b in zip(values, values[1:]))
    assert at(400.0, f107=250.0) > 3.0 * at(400.0, f107=70.0)
    assert at(400.0, kp=7.0) > at(400.0, kp=1.0)
    assert at(2600.0) == 0.0 and math.isclose(at(80.0), 3.46e-9 * 1e3 * _cor(80.0), rel_tol=1e-12)


def _cor(height):
    state = jr._State(xtemp=379.0 + 3.24 * 150.0, tkp=2.0)
    return jr.rho_cor(state, height, 31000.0, 0.3)


def test_a_polynomial_without_one_of_its_roots():
    """(z - 2)(z - 3)(z + 5) without its root 3 is (z - 2)(z + 5), lowest
    power first; the input list is not changed (decision GMF-2)."""
    cubic = [30.0, -19.0, 0.0, 1.0]
    assert jr._without_root(cubic, 3.0) == [-10.0, 3.0, 1.0]
    assert cubic == [30.0, -19.0, 0.0, 1.0]


def test_the_guards_where_gmat_throws_or_divides_by_zero():
    """An hour angle of exactly 180 deg (GMAT throws), the Sun on the
    equator (GMAT divides 0 by 0) and a height below 100 km (GMAT
    refuses) give finite densities that join their neighbours."""
    opposite = jr.density(400.0, (7000.0, 0.0), (-1.0, 0.0, 0.0), 0.2, 31000.0, 150.0, 150.0, 2.0).density_kg_m3
    near = jr.density(400.0, (7000.0, 1e-6), (-1.0, 0.0, 0.0), 0.2, 31000.0, 150.0, 150.0, 2.0).density_kg_m3
    assert math.isfinite(opposite) and math.isclose(opposite, near, rel_tol=1e-9)
    equinox = jr.density(800.0, (7000.0, 0.0), (0.0, 1.0, 0.0), 0.2, 31000.0, 150.0, 150.0, 2.0).density_kg_m3
    tilted = jr.density(800.0, (7000.0, 0.0), (0.0, 1.0, 1e-9), 0.2, 31000.0, 150.0, 150.0, 2.0).density_kg_m3
    assert math.isfinite(equinox) and math.isclose(equinox, tilted, rel_tol=1e-6)
    assert math.isfinite(jr.density(95.0, (7000.0, 0.0), (1.0, 0.0, 0.0), 0.2, 31000.0, 150.0, 150.0, 2.0).density_kg_m3)


def test_kp_from_ap_and_the_inputs_of_a_day(tmp_path):
    """Kp comes from ap on the standard table, and a space weather file gives the day before's
    F10.7, the 81-day centred mean and Kp from 6.7 hours earlier."""
    assert jr.kp_from_ap(0.0) == 0.0 and jr.kp_from_ap(400.0) == 9.0
    assert math.isclose(jr.kp_from_ap(15.0), 3.0) and math.isclose(jr.kp_from_ap(13.5), 2.0 + 5.0 / 6.0)
    csv_path = tmp_path / "sw.csv"
    csv_path.write_text("DATE,AP1,AP2,AP3,AP4,AP5,AP6,AP7,AP8,AP_AVG,F10.7_OBS,F10.7_OBS_CENTER81\n"
                        "2030-01-01,0,2,3,4,5,6,7,9,4.5,100,120\n"
                        "2030-01-02,12,15,18,22,27,32,39,48,26.6,140,121\n", encoding="utf-8")
    weather = jr.SpaceWeather.load(csv_path)
    f107, f107a, kp = weather.inputs(datetime(2030, 1, 2, 10, 0))  # Kp at 03:18, the second 3-hour block
    assert (f107, f107a) == (100.0, 121.0) and math.isclose(kp, 3.0)
    _f, _a, kp = weather.inputs(datetime(2030, 1, 2, 3, 0))  # 6.7 h earlier is 20:18 the day before
    assert math.isclose(kp, 2.0)  # ap 7 in the seventh block
    with pytest.raises(ValueError, match="2029-12-31"):
        weather.inputs(datetime(2030, 1, 1, 12))  # no day before


def test_the_gmat_date_and_the_sun():
    """GMAT's modified Julian date starts on 1941-01-05 12:00, and the Sun's declination at the
    June solstice is the obliquity, 23.44 deg."""
    assert jr.gmat_mjd(datetime(1941, 1, 5, 12)) == 0.0
    assert math.isclose(jr.gmat_mjd(datetime(2000, 1, 1, 12)), 21545.0)
    sun = jr.sun_direction_eci(datetime(2030, 6, 21, 12))
    assert math.isclose(math.degrees(math.asin(sun[2])), 23.44, abs_tol=0.05)


def test_the_step_to_20_only_sets_the_version():
    """The migration to schema 21 changes only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 20
    assert migrations.MIGRATIONS[20](copy.deepcopy(data)) == {**data, "schema_version": 21}


def test_a_run_decays_close_to_nrlmsise_00():
    """A one-day run with Jacchia-Roberts decays close to the same run with NRLMSISE-00."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario

    decay = {}
    for model in ("nrlmsise00", "jacchia_roberts"):
        scenario = load_scenario(next(_TEMPLATES.glob("18_*.json")))
        scenario.space_weather.atmosphere_model = model
        scenario.sim_settings.duration_days = 0.25
        for sc in scenario.spacecraft:
            sc.station_keeping = None
        scenario.validate()
        result = SimulationService(scenario).run()
        name = scenario.spacecraft[0].name
        p, v = result.series[f"{name}.position_N"].data, result.series[f"{name}.velocity_N"].data
        a = 1.0 / (2.0 / np.linalg.norm(p, axis=1) - np.sum(v * v, axis=1) / 3.986004418e14)
        decay[model] = a[-1] - a[0]
    assert decay["jacchia_roberts"] < 0.0
    assert math.isclose(decay["jacchia_roberts"], decay["nrlmsise00"], rel_tol=0.25)
