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
"""The worst case per node and the review margins (thermal review R5,
TH-05, decisions TW-01 to TW-04): the thermal section's version 2 adds
``margins``, read from files of version 1 and 2 and written with the lowest
version that holds them; the worst case takes the coldest and the hottest
temperature over every case with the case that gives each; the
uncertainty margin widens the range before the limits are checked (0
keeps version 1's verdicts); acceptance and qualification ranges follow
the operating range; the record and the CSV carry the table; a solve on a
real run gives the same temperatures with and without margins."""

import copy
import csv
import dataclasses
import json

import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import Scenario, scenario_text
from spacemissionstudio.schema.thermal import (THERMAL_VERSION, ThermalMarginsConfig, compact, required_version)
from spacemissionstudio.thermal import margins
from spacemissionstudio.thermal.results import NodeSummary, limit_status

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


# -- the format (TW-01) -------------------------------------------------------------------------------------

def test_a_version_1_section_reads_and_saves_as_version_1():
    """Template 33 (version 1, no margins) reads as the current version and
    saves its section as version 1 again, so its text and hash stay."""
    raw = _raw()
    assert _thermal_of(raw)["version"] == 1
    scenario = Scenario.from_dict(copy.deepcopy(raw))
    sc = next(s for s in scenario.spacecraft if s.thermal is not None)
    assert sc.thermal.version == THERMAL_VERSION and sc.thermal.margins is None
    saved = json.loads(scenario_text(scenario))
    assert _thermal_of(saved)["version"] == 1 and "margins" not in _thermal_of(saved)


def test_margins_save_as_version_2_and_read_back():
    """Margins save as version 2 and read back."""
    raw = _raw()
    _thermal_of(raw)["margins"] = {"uncertainty_k": 10.0, "acceptance_k": 5.0}
    scenario = Scenario.from_dict(copy.deepcopy(raw))
    scenario.validate()
    saved = json.loads(scenario_text(scenario))
    section = _thermal_of(saved)
    assert section["version"] == 2
    assert section["margins"] == {"uncertainty_k": 10.0, "acceptance_k": 5.0}  # unset values are not written
    again = Scenario.from_dict(saved)
    thermal = next(s for s in again.spacecraft if s.thermal is not None).thermal
    assert thermal.margins == ThermalMarginsConfig(10.0, 5.0, None)
    assert thermal.uncertainty_k() == 10.0


def test_margins_that_change_nothing_are_not_written():
    """Margins at their defaults (an editor's untouched row) keep a section
    at version 1: an older app still reads it."""
    section = {"version": 2, "nodes": [], "environment": {}, "solver": {},
               "margins": dataclasses.asdict(ThermalMarginsConfig())}
    out = compact(section)
    assert out["version"] == 1 and "margins" not in out
    assert required_version({"margins": {"uncertainty_k": 3.0}}) == 2 and required_version({}) == 1


@pytest.mark.parametrize("margins, message", [
    ({"uncertainty_k": -1.0}, "uncertainty_k must be in [0, 100]"),
    ({"uncertainty_k": 101.0}, "uncertainty_k must be in [0, 100]"),
    ({"acceptance_k": -2.0}, "acceptance_k must be in [0, 100]"),
    ({"qualification_k": 5.0}, "give acceptance_k too"),
    ({"uncertainty_k": True}, "uncertainty_k: expected a number"),
])
def test_wrong_margins_are_refused_with_the_field(tmp_path, margins, message):
    """Wrong margins are refused with the field."""
    raw = _raw()
    _thermal_of(raw)["margins"] = margins
    path = tmp_path / "s.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ScenarioValidationError) as error:
        load_scenario(path)
    assert ("thermal: margins" in str(error.value) or "thermal.margins" in str(error.value)) \
        and message in str(error.value)


def test_a_newer_section_version_is_refused(tmp_path):
    """A newer section version is refused."""
    raw = _raw()
    _thermal_of(raw)["version"] = THERMAL_VERSION + 1
    path = tmp_path / "s.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ScenarioValidationError, match="a newer SpaceMissionStudio wrote it"):
        load_scenario(path)


_MESHED = {"33_microsat_thermal", "34_microsat_flexible_thermal", "48_eo_detailed_thermal"}  # decision TM-07


def test_every_template_still_saves_its_thermal_section_as_version_1():
    """No template sets margins (decision TW-04): each thermal section keeps
    version 1, so the golden files and hashes stay; the three meshed
    templates (TM-07) save as version 5, the mesh's."""
    for path in sorted(_TEMPLATES.glob("*.json")):
        saved = json.loads(scenario_text(load_scenario(path)))
        for sc in saved["spacecraft"]:
            if sc.get("thermal"):
                assert sc["thermal"]["version"] == (5 if path.stem in _MESHED else 1), path.name
                assert "margins" not in sc["thermal"], path.name


# -- the worst case (TW-02, TW-03) ---------------------------------------------------------------------------

def _node(name, low, high, operating=(-10.0, 40.0), survival=(-30.0, 60.0), margin=0.0):
    return NodeSummary(name, low, high, (low + high) / 2.0, operating, survival, margin)


class _Case:
    def __init__(self, name, summary):
        self.name, self.summary = name, summary


def _cases():
    return [_Case("nominal", [_node("battery", 5.0, 20.0), _node("radiator", -20.0, 10.0, None, None)]),
            _Case("hot", [_node("battery", 12.0, 35.0), _node("radiator", -5.0, 25.0, None, None)]),
            _Case("cold", [_node("battery", -4.0, 9.0), _node("radiator", -40.0, -10.0, None, None)])]


def test_the_worst_case_takes_the_extremes_over_every_case_with_the_driving_case():
    """The worst case takes the extremes over every case with the driving case."""
    found = margins.worst_cases(_cases())
    battery, radiator = found
    assert (battery.min_c, battery.cold_case, battery.max_c, battery.hot_case) == (-4.0, "cold", 35.0, "hot")
    assert (radiator.min_c, radiator.cold_case, radiator.max_c, radiator.hot_case) == (-40.0, "cold", 25.0, "hot")
    assert battery.cold_margin_k == pytest.approx(6.0) and battery.hot_margin_k == pytest.approx(5.0)
    assert battery.status == "within" and radiator.status == "none"
    assert battery.acceptance_c is None and battery.qualification_c is None


def test_without_margins_the_verdicts_are_version_1_s():
    """Margin 0: each case's status and margins are the computed ones."""
    for case in _cases():
        for node in case.summary:
            plain = NodeSummary(node.name, node.min_c, node.max_c, node.mean_c, node.operating_c, node.survival_c)
            assert limit_status(node) == limit_status(plain)
            assert node.cold_margin_k == plain.cold_margin_k and node.hot_margin_k == plain.hot_margin_k


def test_the_uncertainty_margin_widens_the_range_before_the_limits():
    """The uncertainty margin widens the range before the limits."""
    found = margins.worst_cases(_cases(), ThermalMarginsConfig(uncertainty_k=10.0, acceptance_k=5.0,
                                                               qualification_k=5.0))
    battery = found[0]
    assert battery.predicted_c == (-14.0, 45.0)
    assert battery.cold_margin_k == pytest.approx(-4.0) and battery.hot_margin_k == pytest.approx(-5.0)
    assert battery.status == "below operating" and battery.computed_status == "within"
    assert battery.acceptance_c == (-15.0, 45.0) and battery.qualification_c == (-20.0, 50.0)
    node = _node("battery", -4.0, 35.0, margin=10.0)
    assert limit_status(node) == "below operating" and node.cold_margin_k == pytest.approx(-4.0)


def test_a_node_within_its_limits_only_without_the_margin_gets_a_finding():
    """A node within its limits only without the margin gets a finding."""
    found = margins.worst_cases(_cases(), ThermalMarginsConfig(uncertainty_k=10.0))
    findings = margins.findings(found, "sat")
    assert len(findings) == 1 and findings[0].rule_id == "thermal.margin"
    assert "battery" in findings[0] and "10 K uncertainty margin" in findings[0] and "cold case" in findings[0]
    assert findings[0].actual == "-14.0 degC" and findings[0].limit == "-10 degC"
    assert margins.findings(margins.worst_cases(_cases()), "sat") == []  # no margin, no new finding


def test_the_worst_case_rows_carry_every_value():
    """The worst case rows carry every value."""
    rows = margins.rows(margins.worst_cases(_cases(), ThermalMarginsConfig(2.0, 5.0)))
    assert rows[0] == {"node": "battery", "min_c": -4.0, "cold_case": "cold", "max_c": 35.0, "hot_case": "hot",
                       "uncertainty_k": 2.0, "predicted_low_c": -6.0, "predicted_high_c": 37.0,
                       "operating_low_c": -10.0, "operating_high_c": 40.0, "cold_margin_k": 4.0,
                       "hot_margin_k": 3.0, "acceptance_low_c": -15.0, "acceptance_high_c": 45.0,
                       "qualification_low_c": None, "qualification_high_c": None, "status": "within"}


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
def test_margins_change_the_verdicts_not_the_temperatures(run_33, tmp_path):
    """Margins change the verdicts not the temperatures."""
    from spacemissionstudio import api
    from spacemissionstudio.thermal import records

    scenario, result = run_33
    plain = api.thermal(scenario, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    margined = copy.deepcopy(scenario)
    sc = next(s for s in margined.spacecraft if s.thermal is not None)
    sc.thermal.margins = ThermalMarginsConfig(uncertainty_k=15.0, acceptance_k=5.0, qualification_k=5.0)
    done = api.thermal(margined, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    for before, after in zip(plain.cases, done.cases, strict=True):
        assert [n.min_c for n in before.summary] == [n.min_c for n in after.summary]
        assert [n.max_c for n in before.summary] == [n.max_c for n in after.summary]
        for a, b in zip(before.summary, after.summary, strict=True):
            if a.operating_c is not None:
                assert b.cold_margin_k == pytest.approx(a.cold_margin_k - 15.0)
                assert b.hot_margin_k == pytest.approx(a.hot_margin_k - 15.0)
        assert after.traces[f"node/{after.summary[0].name}/status"].equation.startswith("the first that holds: T_min - U")
    worst = done.worst_cases()
    assert [w.name for w in worst] == [n.name for n in done.cases[0].summary]
    for item in worst:
        assert item.min_c == min(c.summary[[n.name for n in c.summary].index(item.name)].min_c for c in done.cases)
    record = records.record(margined, done, result)
    assert record["results"]["worst_case"] == margins.rows(worst)
    assert record["results"]["tables"] == records.tables(done)  # the earlier tables are as they were
    written = records.write_tables(done, tmp_path, record)
    path = tmp_path / "thermal_worst_case.csv"
    assert path in written and (tmp_path / "thermal_worst_case.csv.provenance.json").exists()
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(worst) and float(rows[0]["uncertainty_k"]) == 15.0
    by_rule = {getattr(f, "rule_id", None) for f in done.findings()}
    assert "thermal.margin" in by_rule or all(w.computed_status != "within" or w.status == "within" for w in worst)


@pytest.mark.requires_basilisk
def test_a_study_table_saves_as_csv_with_its_provenance(run_33, tmp_path):
    """A study table saves as csv with its provenance."""
    from spacemissionstudio import api
    from spacemissionstudio.thermal import records

    scenario, result = run_33
    done = api.thermal(scenario, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    study = {"kind": "sweep", "case": "hot", "parameter": "faces[battery].emissivity", "title": "Sweep",
             "columns": ["value", "battery min [degC]"], "rows": [[0.5, 1.25], [0.9, -3.5]], "earlier": False}
    record = records.record(scenario, done, result)
    path = records.write_study(study, tmp_path / "study.csv", record)
    assert path.read_text(encoding="utf-8").splitlines() == ["value,battery min [degC]", "0.5,1.25", "0.9,-3.5"]
    sidecar = json.loads((tmp_path / "study.csv.provenance.json").read_text(encoding="utf-8"))
    assert sidecar["study"] == "sweep" and sidecar["case"] == "hot"
    assert records.study_record(study)["rows"] == study["rows"]
