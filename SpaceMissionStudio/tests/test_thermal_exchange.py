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
"""Thermal review R11 (decisions NX-01 to NX-06): a case's network
written for other thermal tools, and nodes and couplings read back."""

from __future__ import annotations

import csv
from types import SimpleNamespace as NS

import numpy as np
import pytest

from spacemissionstudio.schema import thermal as thermal_schema
from spacemissionstudio.thermal import exchange
from spacemissionstudio.thermal.network import ZERO_C_K, HeatPipe, Heater, Link, Network
from spacemissionstudio.thermal.solver import SIGMA, Loads


def _case(internal: bool = True):
    """An invented solved case: three nodes, a conductor, a heat pipe, a
    radiative link, a heater, two faces to space and loads on 5 times."""
    names = ["bus", "battery", "radiator"]
    k = lambda c: c + ZERO_C_K  # noqa: E731
    net = Network(names, np.array([5000.0, 800.0, 1200.0]), ["given"] * 3, [],
                  [Link("bus-battery", 0, 1, 0.8, "value")],
                  [HeatPipe("hp1", 0, 2, 4.0, 0.05, k(-20.0), k(60.0))],
                  [Link("bus-radiator", 0, 2, 0.12, "radiative link")], np.array([10.0, 2.0, 0.0]), [],
                  [Heater("battery heater", 1, 6.0, k(5.0), k(10.0))],
                  [None, (k(0.0), k(30.0)), None], [None, (k(-10.0), k(40.0)), None],
                  np.array([np.nan, k(15.0), np.nan]))
    t = np.linspace(0.0, 4000.0, 5)
    solar = np.column_stack([20 + 0 * t, 0 * t, 50 * (t < 2500)])
    loads = Loads(t, solar, 0.1 * solar, np.full((5, 3), 3.0), SIGMA * np.array([0.5, 0.0, 0.8]),
                  internal_w=np.column_stack([0 * t, 0 * t + 1.5, 0 * t]) if internal else None)
    return NS(name="hot case", network=net, loads=loads, time_s=t)


def test_the_csv_files_give_every_node_coupling_and_load():
    """The CSV files hold each node's values, every conductor (GL, heat
    pipe at its operating conductance, GR, GR to space as e*A) and the
    loads over the case's times."""
    case = _case()
    nodes = {r["node"]: r for r in exchange.node_rows(case)}
    assert nodes["battery"]["capacitance_j_k"] == 800.0 and nodes["battery"]["internal_w"] == pytest.approx(3.5)
    assert nodes["battery"]["initial_c"] == pytest.approx(15.0) and nodes["bus"]["initial_c"] is None
    assert (nodes["battery"]["operating_low_c"], nodes["battery"]["survival_high_c"]) == pytest.approx((0.0, 40.0))
    assert nodes["radiator"]["space_ea_m2"] == pytest.approx(0.8)
    rows = exchange.conductor_rows(case)
    assert [(r["type"], r["node_a"], r["node_b"]) for r in rows] == [
        ("GL", "bus", "battery"), ("GL", "bus", "radiator"), ("GR", "bus", "radiator"), ("GR", "bus", "SPACE"),
        ("GR", "radiator", "SPACE")]
    assert rows[1]["value"] == 4.0 and "heat pipe" in rows[1]["how"]
    names, t, heat = exchange.load_table(case)
    assert names == ["bus", "battery", "radiator"] and heat.shape == (5, 3)
    assert heat[0] == pytest.approx([20 + 2 + 3, 0 + 3 + 1.5, 50 + 5 + 3])


def test_write_network_writes_the_csv_files_and_both_decks(tmp_path):
    """Every format is written; each file names the case and the
    spacecraft, the decks number SPACE as a boundary node and mark the
    radiation conductors."""
    paths = exchange.write_network(_case(), tmp_path, spacecraft="EO-1", run="Run 3")
    assert [p.name for p in paths] == [
        "thermal_network_hot_case_nodes.csv", "thermal_network_hot_case_conductors.csv",
        "thermal_network_hot_case_loads.csv", "thermal_network_hot_case.d", "thermal_network_hot_case.sinda"]
    with paths[2].open(encoding="utf-8") as handle:
        loads = list(csv.reader(handle))
    assert loads[0] == ["time_s", "bus [W]", "battery [W]", "radiator [W]"] and len(loads) == 6
    esatan = paths[3].read_text(encoding="utf-8")
    assert "spacecraft EO-1, case hot case, run Run 3" in esatan.splitlines()[0]
    assert "D2 = 'battery', T = 15, C = 800;" in esatan and "B99999 = 'SPACE', T = -270.15;" in esatan
    assert "GR(3, 99999) = 0.8;" in esatan and "GL(1, 2) = 0.8;" in esatan and "# heater battery heater" in esatan
    sinda = paths[4].read_text(encoding="utf-8")
    assert sinda.splitlines()[0].startswith("C SpaceMissionStudio thermal network")
    assert " -99999, -270.15, 0.0" in sinda and " -3, 1, 3, SIGMA*0.12" in sinda and sinda.endswith("END OF DATA\n")
    assert exchange.write_network(_case(), tmp_path / "csv", formats=("csv",))[-1].suffix == ".csv"


def test_the_exported_csv_reads_back_as_valid_records(tmp_path):
    """The export's nodes and conductors read back as thermal section
    records that validate; GR to SPACE is left out with why."""
    paths = exchange.write_network(_case(), tmp_path, formats=("csv",))
    found = exchange.read_network_csv(paths[0], paths[1])
    assert [n.name for n in found.nodes] == ["bus", "battery", "radiator"]
    battery = found.nodes[1]
    assert (battery.capacitance_j_k, battery.initial_c, battery.operating_c) == (800.0, 15.0, [0.0, 30.0])
    assert [(c.name, c.a, c.b, c.kind, c.conductance_w_k) for c in found.conductors] == [
        ("bus-battery", "bus", "battery", "value", 0.8), ("hp1", "bus", "radiator", "value", 4.0)]
    assert [(r.a, r.b, r.effective_area_m2) for r in found.radiative_links] == [("bus", "radiator", 0.12)]
    assert len(found.skipped) == 2 and "faces' optics" in found.skipped[0]
    model = thermal_schema.ThermalConfig(nodes=found.nodes, conductors=found.conductors,
                                         radiative_links=found.radiative_links)
    for item in model.nodes + model.conductors + model.radiative_links:
        item.validate("thermal")


@pytest.mark.parametrize(("text", "message"), [
    ("node,capacitance_j_k\nbus,abc\n", "nodes.csv:2: capacitance_j_k 'abc' is not a number"),
    ("node,capacitance_j_k\nbus,0\n", "nodes.csv:2: node 'bus' needs a capacitance_j_k above 0"),
    ("node,capacitance_j_k,operating_low_c\nbus,5,1\n", "give both operating_low_c and operating_high_c"),
    ("", "nodes.csv: the file is empty"),
])
def test_a_bad_nodes_file_is_refused_naming_the_line(tmp_path, text, message):
    """A nodes file with a bad value is refused, naming the file and line."""
    path = tmp_path / "nodes.csv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(exchange.NetworkImportError, match=message.replace("(", r"\(").replace(")", r"\)")):
        exchange.read_network_csv(path)


def test_a_bad_conductors_file_is_refused_naming_the_line(tmp_path):
    """A conductor without a value, or of an unknown type, is refused;
    the minimal columns (two nodes and a value) are enough."""
    path = tmp_path / "c.csv"
    path.write_text("node_a,node_b,value\nbus,battery,0.5\n", encoding="utf-8")
    assert exchange.read_network_csv(conductors_csv=path).conductors[0].name == "bus-battery"
    path.write_text("node_a,node_b,value\nbus,battery,\n", encoding="utf-8")
    with pytest.raises(exchange.NetworkImportError, match="c.csv:2: a conductor needs node_a, node_b and value"):
        exchange.read_network_csv(conductors_csv=path)
    path.write_text("type,node_a,node_b,value\nGX,bus,battery,1\n", encoding="utf-8")
    with pytest.raises(exchange.NetworkImportError, match="type 'GX' is not GL or GR"):
        exchange.read_network_csv(conductors_csv=path)
