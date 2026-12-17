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
"""The case matrix (thermal review R6, TH-04, decisions TW-06 to TW-09): a
case of thermal section version 3 can be flown at its own epoch, at the
epoch of the year's highest or lowest |beta| or of a beta target, and in
its own attitude mode, on a short pass of its own. The beta search, the
J2 drift and the pass's scenario are checked on their own; on a real run
of template 33 the flown case gets the beta it asked for, two cases with
the same epoch and attitude fly once, and the cases without the new fields
solve as before."""

import copy
import json
import math
from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import Scenario, scenario_text
from spacemissionstudio.schema.thermal import ThermalCaseConfig, compact, required_version
from spacemissionstudio.thermal import case_runs

from test_scenario_hashes import _TEMPLATES

_TEMPLATE_33 = _TEMPLATES / "33_microsat_thermal.json"


def _raw() -> dict:
    """Template 33 as it was before its bus, arrays and radiator were
    meshed (TM-07): a version 1, lumped section."""
    raw = json.loads(_TEMPLATE_33.read_text(encoding="utf-8"))
    section = next(sc for sc in raw["spacecraft"] if sc.get("thermal"))["thermal"]
    section["version"] = 1
    for node in section["nodes"]:
        node.pop("mesh", None)
    return raw


def _thermal_of(raw: dict) -> dict:
    return next(sc for sc in raw["spacecraft"] if sc.get("thermal"))["thermal"]


# -- the format (TW-06) -------------------------------------------------------------------------------------

def test_a_flown_case_saves_as_version_3_and_reads_back():
    """A flown case'saves as version 3 and reads back."""
    raw = _raw()
    _thermal_of(raw)["cases"].append({"name": "hot, highest beta", "preset": "hot", "beta_extreme": "highest",
                                      "attitude": "hillPoint"})
    scenario = Scenario.from_dict(copy.deepcopy(raw))
    scenario.validate()
    section = _thermal_of(json.loads(scenario_text(scenario)))
    assert section["version"] == 3
    assert section["cases"][-1] == {"name": "hot, highest beta", "preset": "hot", "beta_extreme": "highest",
                                    "attitude": "hillPoint"}  # the unset fields are not written
    assert all(set(case) <= {"name", "preset", "overrides"} for case in section["cases"][:-1])
    assert required_version({"cases": [{"name": "a", "epoch_utc": "2030-06-21T00:00:00"}]}) == 3
    assert required_version({"cases": [{"name": "a", "beta_target_deg": 0.0}]}) == 3
    assert required_version({"cases": [{"name": "a", "epoch_utc": "", "attitude": ""}]}) == 1
    assert compact({"version": 3, "environment": {}, "solver": {}, "cases": [
        {"name": "a", "preset": "", "overrides": {}, "epoch_utc": "", "beta_extreme": "", "beta_target_deg": None,
         "attitude": ""}]})["version"] == 1


@pytest.mark.parametrize("fields, message", [
    ({"epoch_utc": "midsummer"}, "is not an ISO 8601 date and time"),
    ({"beta_extreme": "hottest"}, "beta_extreme must be one of"),
    ({"beta_target_deg": 95.0}, "beta_target_deg must be in [-90, 90]"),
    ({"attitude": "locationPointing"}, "attitude must be one of"),
    ({"epoch_utc": "2030-06-21T00:00:00", "beta_extreme": "highest"}, "give one of epoch_utc, beta_extreme and "
                                                                       "beta_target_deg, not epoch_utc and "
                                                                       "beta_extreme"),
    ({"beta_extreme": "lowest", "beta_target_deg": 10.0}, "not beta_extreme and beta_target_deg"),
])
def test_wrong_case_fields_are_refused_with_the_case(tmp_path, fields, message):
    """Wrong case fields are refused with the case."""
    raw = _raw()
    _thermal_of(raw)["cases"].append({"name": "odd", **fields})
    path = tmp_path / "s.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ScenarioValidationError) as error:
        load_scenario(path)
    assert "case 'odd'" in str(error.value) and message in str(error.value)


def test_flown_tells_a_case_of_version_3():
    """Flown tells a case of version 3."""
    assert not ThermalCaseConfig("hot", "hot").flown()
    assert ThermalCaseConfig("a", attitude="sunSafePoint").flown()
    assert ThermalCaseConfig("a", beta_target_deg=0.0).flown()


# -- the orbit and the beta angle (TW-07, TW-08) -------------------------------------------------------------

def _sso() -> case_runs.Elements:
    """Template 33's orbit: 550 km, 97.59 deg, node 259.42 deg."""
    return case_runs.Elements(6928.0e3, 0.0, math.radians(97.59), math.radians(259.42), 0.0, 0.0)


def test_a_sun_synchronous_node_drifts_with_the_mean_sun():
    """A sun synchronous node drifts with the mean sun."""
    raan_rate, _ = _sso().drift_rad_s()
    assert math.degrees(raan_rate) * 86400.0 == pytest.approx(360.0 / 365.2422, rel=0.01)  # [deg/day]
    moved = _sso().at(86400.0 * 10.0)
    assert math.degrees(moved.raan_rad - _sso().raan_rad) == pytest.approx(9.856, rel=0.01)
    assert (moved.a_m, moved.e, moved.i_rad, moved.nu_rad) == (_sso().a_m, 0.0, _sso().i_rad, 0.0)


def test_elements_from_a_state_give_the_orbit_back():
    """Elements from a state give the orbit back."""
    mu = 398600.436e9  # [m^3/s^2]
    a, e, i, raan, argp, nu = 7000.0e3, 0.01, math.radians(51.6), math.radians(40.0), math.radians(30.0), 1.0
    p = a * (1.0 - e * e)
    r_pf = np.array([math.cos(nu), math.sin(nu), 0.0]) * p / (1.0 + e * math.cos(nu))
    v_pf = np.array([-math.sin(nu), e + math.cos(nu), 0.0]) * math.sqrt(mu / p)

    def rot(axis, angle):
        c, s = math.cos(angle), math.sin(angle)
        return {"z": np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]),
                "x": np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])}[axis]

    q = rot("z", raan) @ rot("x", i) @ rot("z", argp)
    found = case_runs._elements_from_state(q @ r_pf, q @ v_pf)
    assert found.a_m == pytest.approx(a, rel=1e-9) and found.e == pytest.approx(e, abs=1e-9)
    assert (found.i_rad, found.raan_rad, found.argp_rad, found.nu_rad) == pytest.approx((i, raan, argp, nu), abs=1e-8)


def test_the_beta_search_finds_the_year_s_extremes_and_targets():
    """The beta search finds the year's extremes and targets."""
    epoch = datetime(2030, 1, 1, 8, 30)
    elements = _sso()
    seconds, beta = case_runs.beta_over_year(elements, epoch)
    assert seconds[-1] == pytest.approx(365.25 * 86400.0, abs=6 * 3600.0) and len(seconds) == 1462
    for extreme, pick in (("highest", np.max), ("lowest", np.min)):
        flight = case_runs.flight(ThermalCaseConfig("c", beta_extreme=extreme), _scenario(), _scenario().spacecraft[0])
        assert abs(flight.beta_deg) == pytest.approx(pick(np.abs(beta)), abs=0.2)
        assert epoch <= flight.epoch <= datetime(2031, 1, 1, 14, 30) and flight.epoch.second == 0
    target = case_runs.flight(ThermalCaseConfig("c", beta_target_deg=-20.0), _scenario(), _scenario().spacecraft[0])
    assert target.beta_deg == pytest.approx(-20.0, abs=0.1)
    fixed = case_runs.flight(ThermalCaseConfig("c", epoch_utc="2030-06-21T12:00:00Z", attitude="hillPoint"),
                             _scenario(), _scenario().spacecraft[0])
    assert fixed.epoch == datetime(2030, 6, 21, 12, 0) and fixed.attitude == "hillPoint"
    assert fixed.key == ("2030-06-21T12:00:00", "hillPoint") and "attitude hillPoint" in fixed.how


def _scenario():
    return load_scenario(_TEMPLATE_33)


def test_the_pass_flies_the_spacecraft_alone_at_the_case_s_epoch():
    """The pass flies the spacecraft alone at the case's epoch."""
    scenario = _scenario()
    name = scenario.spacecraft[0].name
    flight = case_runs.CaseFlight(datetime(2030, 1, 11, 8, 30), "hillPoint", -20.0, "")
    period = 5739.0  # [s]
    flown = case_runs.flight_scenario(scenario, name, flight, period)
    sc = flown.spacecraft[0]
    assert len(flown.spacecraft) == 1 and flown.epoch_utc == "2030-01-11T08:30:00"
    assert sc.orbit.raan_deg == pytest.approx((259.42 + 9.856) % 360.0, abs=0.1)
    assert sc.fsw_mode == "hillPoint" and sc.fsw_params == {}
    assert flown.mission_sequence == [] and flown.operations is None
    assert flown.sim_settings.duration_days == pytest.approx(min(0.15, 2.0 * period / 86400.0))
    flown.validate()
    assert scenario.epoch_utc == "2030-01-01T08:30:00" and scenario.spacecraft[0].fsw_mode == "sunSafePoint"
    same = case_runs.flight_scenario(scenario, name, case_runs.CaseFlight(datetime(2030, 1, 1, 8, 30), "", 0.0, ""),
                                     period)
    assert same.spacecraft[0].orbit == scenario.spacecraft[0].orbit  # the run's epoch: the orbit as given


def test_only_earth_flies_a_case():
    """Only earth flies a case."""
    scenario = _scenario()
    scenario.gravity.central_body = "mars barycenter"
    with pytest.raises(case_runs.CaseRunError, match="needs Earth as the central body"):
        case_runs.flight(ThermalCaseConfig("c", attitude="hillPoint"), scenario, scenario.spacecraft[0])


# -- on a real run -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def run_33():
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api

    scenario = api.load(_TEMPLATE_33)
    scenario.sim_settings.duration_days = 0.07
    for node in scenario.spacecraft[0].thermal.nodes:
        node.mesh = None  # the lumped model these tests were written on (TM-07 meshes the template)
    return scenario, api.run(scenario)


@pytest.mark.requires_basilisk
def test_a_case_flies_at_the_year_s_highest_beta_on_its_own_pass(run_33, monkeypatch):
    """A case flies at the year's highest beta on its own pass."""
    from spacemissionstudio import api
    from spacemissionstudio.thermal import records

    scenario, result = run_33
    plain = api.thermal(scenario, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    flown = copy.deepcopy(scenario)
    thermal = flown.spacecraft[0].thermal
    thermal.cases = list(thermal.cases) + [
        ThermalCaseConfig("hot, highest beta", "hot", beta_extreme="highest"),
        ThermalCaseConfig("cold, highest beta", "cold", beta_extreme="highest"),
        ThermalCaseConfig("hot, nadir", "hot", attitude="hillPoint")]
    flown.validate()
    runs = []
    real_run = case_runs._run
    monkeypatch.setattr(case_runs, "_run", lambda s: runs.append(s.epoch_utc) or real_run(s))
    done = api.thermal(flown, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    assert len(runs) == 2  # the two highest-beta cases share one pass, the nadir case has its own
    year_low, year_high = done.prepared.beta_year
    assert year_low <= float(np.min(plain.prepared.environment.beta_deg)) + 0.5
    high = done.case("hot, highest beta")
    assert high.flight["own_pass"] and high.flight["epoch_utc"] != done.case("hot").flight["epoch_utc"]
    assert max(abs(high.flight["beta_min_deg"]), abs(high.flight["beta_max_deg"])) == pytest.approx(
        max(abs(year_low), abs(year_high)), abs=1.0)
    assert high.notes[0].startswith("flown on its own orbit and attitude pass: epoch ")
    nadir = done.case("hot, nadir")
    assert nadir.flight["attitude"] == "hillPoint" and nadir.flight["epoch_utc"] == "2030-01-01T08:30:00Z"
    # The cases of version 1 solve as before.
    for before in plain.cases:
        after = done.case(before.name)
        assert not after.flight["own_pass"]
        assert [n.max_c for n in after.summary] == [n.max_c for n in before.summary]
    record = records.record(flown, done, result)
    assert record["model"]["beta_year_deg"] == {"min": year_low, "max": year_high}
    assert next(c for c in record["results"]["cases"] if c["name"] == "hot, nadir")["flight"]["own_pass"] is True


@pytest.mark.requires_basilisk
def test_a_pass_that_cannot_fly_says_which_case(run_33, monkeypatch):
    """A pass that cannot fly says which case."""
    from spacemissionstudio import api
    from spacemissionstudio.thermal import analysis

    scenario, result = run_33
    flown = copy.deepcopy(scenario)
    flown.spacecraft[0].thermal.cases = [ThermalCaseConfig("moved", "hot", epoch_utc="2030-03-01T00:00:00")]

    def refuse(*_args, **_kwargs):
        raise RuntimeError("no kernels")

    monkeypatch.setattr(case_runs, "_run", refuse)
    with pytest.raises(analysis.ThermalAnalysisError, match="case 'moved': its own orbit and attitude pass failed"):
        api.thermal(flown, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
