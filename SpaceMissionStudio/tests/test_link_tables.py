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
"""The link tables of a downlink (``budgets.link_tables``,
``engine.link_tables``; System Budget Studio merge phase 3, decisions B-34
to B-37). The reference cases of the old tool are lost, so the published
values are checked here by calculations of their own: the closed form of
uncoded BPSK, the union bound of the K=7 convolutional code, the error
count of the Reed-Solomon code, and the capacity of the channel, which no
code beats."""

from __future__ import annotations

import math

import numpy as np
import pytest

import budgets_fixtures as fx
from spacemissionstudio import api
from spacemissionstudio.engine import link_budget, link_tables
from spacemissionstudio.schema.scenario import Scenario, ScenarioValidationError
from test_data_handling import _orbit_only_downlink

REFERENCE = {row.name: row for row in link_tables.reference_rows()}
FRAME_BITS = 8920  # [-] the frame of ECSS-E-ST-50-01C Table D-2


def _q(x: float) -> float:
    return 0.5 * math.erfc(x / math.sqrt(2.0))


def _bisect(rate_at, target: float) -> float:
    """[dB] Where the falling ``rate_at(ebno_db)`` is ``target``."""
    low, high = -2.0, 16.0
    for _ in range(50):
        middle = 0.5 * (low + high)
        low, high = (middle, high) if rate_at(middle) > target else (low, middle)
    return 0.5 * (low + high)


# -- the published values --------------------------------------------------------------------------------------------

def test_uncoded_bpsk_needs_the_textbook_values():
    """9.59 dB for 1e-5 and 10.53 dB for 1e-6 (Proakis, Digital
    Communications; Q(sqrt(2 Eb/N0)))."""
    assert link_tables.uncoded_ebno_db(1e-5) == pytest.approx(9.59, abs=0.005)
    assert link_tables.uncoded_ebno_db(1e-6) == pytest.approx(10.53, abs=0.005)
    assert REFERENCE["uncoded, BER 1e-5"].required_ebno_db.value == 9.59
    with pytest.raises(ValueError, match="no uncoded"):
        link_tables.uncoded_ebno_db(0.2)


def test_the_ecss_reference_for_uncoded_frames_follows_from_the_bit_error_rate():
    """Table D-2 measures its coding gains from 11.9 dB (+- 0.05 dB): a
    frame of 8920 bits is lost when any bit is."""
    found = _bisect(lambda x: -math.expm1(FRAME_BITS * math.log1p(-link_tables.uncoded_ber(x))), 1e-4)
    assert found == pytest.approx(11.9, abs=0.05)


def test_the_convolutional_value_agrees_with_the_union_bound():
    """The first terms of the code's weight spectrum (free distance 10, then
    12, 14, 16 with 11, 38, 193 and 1331 paths; Viterbi decoding, soft
    decisions) bound the frame error rate."""
    def frame_error_rate(ebno_db: float) -> float:
        ebno = 10.0 ** (ebno_db / 10.0)
        return FRAME_BITS * sum(paths * _q(math.sqrt(2.0 * distance * 0.5 * ebno))
                                for distance, paths in ((10, 11), (12, 38), (14, 193), (16, 1331)))

    value = REFERENCE["convolutional 1/2"].required_ebno_db.value
    assert value == pytest.approx(5.8)
    assert value == pytest.approx(_bisect(frame_error_rate, 1e-4), abs=0.3)


def test_the_reed_solomon_value_agrees_with_counting_symbol_errors():
    """RS (255,223) corrects 16 of its 255 eight-bit symbols; five
    codewords make a frame."""
    def frame_error_rate(ebno_db: float) -> float:
        bit = link_tables.uncoded_ber(ebno_db + 10.0 * math.log10(223.0 / 255.0))
        symbol = -math.expm1(8 * math.log1p(-bit))
        codeword = math.fsum(math.comb(255, k) * symbol ** k * (1.0 - symbol) ** (255 - k) for k in range(17, 256))
        return 5.0 * codeword

    value = REFERENCE["Reed-Solomon (255,223)"].required_ebno_db.value
    assert value == pytest.approx(6.5)
    assert value == pytest.approx(_bisect(frame_error_rate, 1e-4), abs=0.1)


@pytest.mark.parametrize(("name", "rate"), [("RS and convolutional 1/2", 0.5 * 223 / 255), ("turbo 1/2", 0.5),
                                            ("turbo 1/4", 0.25), ("LDPC 1/2, k=16384", 0.5), ("LDPC 2/3, k=16384", 2 / 3),
                                            ("LDPC 4/5, k=16384", 0.8)])
def test_no_published_value_beats_the_channel_and_each_is_near_it(name, rate):
    """The capacity of the binary-input white-noise channel, integrated
    here, is the least Eb/N0 of any code of that rate; these codes are
    within 3 dB of it."""
    y = np.linspace(-12.0, 12.0, 4001)

    def capacity(ebno_db: float) -> float:
        sigma2 = 1.0 / (2.0 * rate * 10.0 ** (ebno_db / 10.0))
        scaled = 1.0 + y * math.sqrt(sigma2)  # the received value when +1 is sent
        density = np.exp(-y ** 2 / 2.0) / math.sqrt(2.0 * math.pi)
        return 1.0 - float(np.trapezoid(density * np.logaddexp(0.0, -2.0 * scaled / sigma2) / math.log(2.0), y))

    limit = _bisect(lambda x: -capacity(x), -rate)
    assert 0.0 < REFERENCE[name].required_ebno_db.value - limit < 3.0


def test_a_longer_code_and_a_lower_rate_need_less():
    """The LDPC values fall with a longer block and rise with the code rate,
    as coding theory says."""
    ldpc = {name: row.required_ebno_db.value for name, row in REFERENCE.items() if name.startswith("LDPC")}
    for rate in ("1/2", "2/3", "4/5"):
        assert ldpc[f"LDPC {rate}, k=1024"] > ldpc[f"LDPC {rate}, k=4096"] > ldpc[f"LDPC {rate}, k=16384"]
    for k in (1024, 4096, 16384):
        assert ldpc[f"LDPC 1/2, k={k}"] < ldpc[f"LDPC 2/3, k={k}"] < ldpc[f"LDPC 4/5, k={k}"]


# -- a downlink that uses the tables ---------------------------------------------------------------------------------

ROW = {"name": "conv", "modulation": "QPSK", "coding": "convolutional 1/2, K=7", "error_rate": 1e-4, "error_kind": "fer",
       "required_ebno_db": fx.sourced(5.8, "ECSS-E-ST-50-01C Table D-2")}
RAIN = {"name": "rain", "source": "station survey", "rows": [[10.0, 4.0], [30.0, 1.5], [90.0, 0.8]]}


def scenario(tables=None, template="19_sun_pointing_comms_link", minutes: float | None = None) -> Scenario:
    data = api.load(api.template(template)).to_dict()
    if tables is not None:
        data["spacecraft"][0]["budgets"] = {"version": 4, "link_tables": tables}
    data["sim_settings"].update(dynamics_task_rate_s=2.0, integrator="rk2")
    if minutes is not None:
        data["sim_settings"]["duration_days"] = minutes / 1440.0
    found = Scenario.from_dict(data)
    found.validate()
    return found


def test_without_a_choice_the_link_is_the_same_object():
    """No tables, or tables that nothing chooses: the downlink is the RF link
    itself, so no result can change."""
    plain = scenario().spacecraft[0]
    listed = scenario({"ebn0": [ROW], "attenuation": [RAIN]}).spacecraft[0]
    assert link_budget.effective_link(plain) is plain.rf_link
    assert link_budget.effective_link(listed) is listed.rf_link


def test_the_table_loss_is_linear_between_rows_and_grows_as_the_cosecant_below():
    """The loss at a row, between two rows and below the first row (as
    1 / sin(elevation), down to 1 deg) by hand calculation."""
    table = scenario({"attenuation": [RAIN], "use_attenuation": "rain"}).spacecraft[0].budgets.link_tables.attenuation[0]
    loss = link_budget.path_table_loss_db
    assert [loss(table, e) for e in (10.0, 20.0, 30.0, 90.0)] == pytest.approx([4.0, 2.75, 1.5, 0.8])
    assert loss(table, 5.0) == pytest.approx(4.0 * math.sin(math.radians(10.0)) / math.sin(math.radians(5.0)))
    assert loss(table, 0.1) == loss(table, 1.0)


def test_a_run_takes_the_chosen_eb_n0_and_the_loss_at_its_elevation():
    """At each sample in access the margin falls by the change of the
    required Eb/N0 and by the table's loss at the recorded elevation."""
    before = scenario()
    after = scenario({"ebn0": [ROW], "attenuation": [RAIN], "use_ebn0": "conv", "use_attenuation": "rain"})
    first, second = api.run(before), api.run(after)
    name = next(n for n in first.series if n.endswith(".link_margin_db"))
    elevation = first.series[name.replace(".link_margin_db", ".elevation")]
    margin, lower = first.series[name].data[:, 0], second.series[name].data[:, 0]
    linked = np.isfinite(margin)
    assert linked.any() and np.array_equal(linked, np.isfinite(lower))
    table = after.spacecraft[0].budgets.link_tables.attenuation[0]
    loss = [link_budget.path_table_loss_db(table, math.degrees(e)) for e in elevation.data[linked, 0]]
    change = 5.8 - before.spacecraft[0].rf_link.required_ebno_db  # [dB]
    assert np.allclose(margin[linked] - lower[linked], change + np.array(loss), atol=1e-9)


def test_the_live_gate_of_the_data_downlink_takes_the_tables_loss():
    """The gate that lets data out of the memory has the same terms, and a
    table with a loss no link closes through keeps the data on board."""
    tables = {"ebn0": [ROW], "attenuation": [RAIN], "use_ebn0": "conv", "use_attenuation": "rain"}
    before = api.load(api.template("26_earth_observation_data_downlink"))
    data = before.to_dict()
    data["spacecraft"][0]["budgets"]["link_tables"] = tables
    after = Scenario.from_dict(data)
    after.validate()
    link = link_budget.effective_link(after.spacecraft[0])
    station = after.ground_stations[0]
    base = link_budget.margin_at_one_metre_db(before.spacecraft[0].rf_link, station)
    assert base - link_budget.margin_at_one_metre_db(link, station) == pytest.approx(
        5.8 - before.spacecraft[0].rf_link.required_ebno_db)
    assert link_budget.elevation_loss_function(link, after)(10.0) == pytest.approx(4.0)
    data = _orbit_only_downlink(days=0.5).to_dict()
    blocked = {"attenuation": [{**RAIN, "rows": [[5.0, 200.0]]}], "use_attenuation": "rain"}
    downlinked = []
    for section in (None, {"version": 4, "link_tables": blocked}):
        data["spacecraft"][0]["budgets"] = section
        result = api.run(Scenario.from_dict(data))
        downlinked.append(float(result.series["sat.data_handling.data_downlinked"].data[-1, 0]))
    assert downlinked[0] > 0.0 and downlinked[1] == 0.0


def test_the_budget_at_a_geometry_says_where_its_numbers_come_from():
    """The link budget without a run takes both entries, names them in its
    calculation, and asks for the elevation when only a range is given."""
    chosen = scenario({"ebn0": [ROW], "attenuation": [RAIN], "use_ebn0": "conv", "use_attenuation": "rain"})
    found = link_budget.budget_at_geometry(chosen, range_km=1500.0, elevation_deg=20.0)
    traces = found.traces
    assert traces["path_attenuation"].value == pytest.approx(2.75)
    assert "- A_table" in traces["received"].equation
    required = next(q for q in traces["margin"].inputs if q.symbol == "(Eb/N0)_req")
    assert required.value == 5.8 and "budgets.link_tables.ebn0[conv]" in required.source
    assert "ECSS-E-ST-50-01C" in required.source and "FER 0.0001" in required.source
    plain = link_budget.budget_at_geometry(scenario(), range_km=1500.0, elevation_deg=20.0).traces
    assert "path_attenuation" not in plain
    assert plain["margin"].value - traces["margin"].value == pytest.approx(
        2.75 + 5.8 - scenario().spacecraft[0].rf_link.required_ebno_db)
    with pytest.raises(link_budget.GeometryError, match="attenuation table takes the elevation"):
        link_budget.budget_at_geometry(chosen, range_km=1500.0)


# -- what refuses and what warns -------------------------------------------------------------------------------------

@pytest.mark.parametrize(("tables", "match"), [
    ({"ebn0": [ROW], "use_ebn0": "turbo"}, "use_ebn0 'turbo' is not an entry"),
    ({"ebn0": [{**ROW, "required_ebno_db": fx.sourced(None, "TBD")}], "use_ebn0": "conv"}, "'conv' is a placeholder"),
    ({"attenuation": [{**RAIN, "source": "TBD"}], "use_attenuation": "rain"}, "'rain' is a placeholder"),
    ({"attenuation": [{**RAIN, "rows": [[30.0, 1.0], [10.0, 4.0]]}]}, "elevations must rise"),
    ({"attenuation": [{**RAIN, "rows": [[0.0, 1.0]]}]}, "elevations must be above 0"),
    ({"attenuation": [{**RAIN, "rows": [[10.0, -1.0]]}]}, "losses must be 0 to 200 dB"),
    ({"ebn0": [{**ROW, "error_kind": "per"}]}, "error_kind 'per' must be one of"),
    ({"ebn0": [{**ROW, "error_rate": 0.0}]}, "error_rate must be above 0"),
    ({"ebn0": [ROW, ROW]}, "names must be unique")])
def test_a_wrong_table_is_refused_by_name(tables, match):
    """A section with a wrong entry or choice is refused, and the message
    names what is wrong."""
    with pytest.raises(ScenarioValidationError, match=match):
        scenario(tables)


def test_the_checks_warn_of_a_table_for_another_link():
    """Another frequency, and a station below the first row; a table the
    downlink does not use says nothing."""
    table = {**RAIN, "frequency_hz": 26.0e9}
    chosen = scenario({"attenuation": [table], "use_attenuation": "rain"})
    chosen.ground_stations[0].min_elevation_deg = 5.0
    rules = {finding.rule_id for finding in link_tables.findings(chosen)}
    assert rules == {"budget.link_table_frequency", "budget.link_table_range"}
    assert link_tables.findings(scenario({"attenuation": [table]})) == []


def test_the_tables_save_only_what_they_set_and_load_back():
    """The tables save without the fields left at their defaults and load
    back equal."""
    tables = {"ebn0": [ROW], "attenuation": [RAIN], "use_ebn0": "conv"}
    saved = scenario(tables)
    assert saved.to_dict()["spacecraft"][0]["budgets"] == {"version": 4, "link_tables": tables}
    again = Scenario.from_dict(saved.to_dict())
    assert again.spacecraft[0].budgets == saved.spacecraft[0].budgets
