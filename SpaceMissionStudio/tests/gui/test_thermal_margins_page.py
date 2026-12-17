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
"""Run › Thermal › Summary's worst case per node and the margins in the
thermal editor (thermal review R5, TH-05), and studies kept over a solve
and saved as CSV (TH-09)."""

import copy
import json

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture(scope="module")
def run_33():
    """Template 33 run for 0.07 days."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api

    path = api.template("33_microsat_thermal")
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.07
    return scenario, api.run(scenario), path.parent


def _solved(run_33, margins=None):
    from spacemissionstudio import api

    scenario, result, base_dir = run_33
    scenario = copy.deepcopy(scenario)
    if margins is not None:
        next(s for s in scenario.spacecraft if s.thermal is not None).thermal.margins = margins
    return scenario, result, base_dir, api.thermal(scenario, result, base_dir=base_dir, size_heaters=False)


def _page(qtbot, solved):
    from spacemissionstudio.gui.thermal_widget import ThermalWidget

    scenario, result, base_dir, analysis = solved
    widget = ThermalWidget()
    qtbot.addWidget(widget)
    widget.set_run(scenario, result, base_dir)
    widget.resize(1280, 720)
    widget.show()
    qtbot.waitExposed(widget)
    widget.show_analysis(analysis)
    return widget


def _column(table, heading: str) -> int:
    return [h.replace("\n", " ") for h in table.model.headers].index(heading)


def test_the_summary_shows_the_worst_case_per_node(qtbot, run_33):
    """One row per node, its coldest and hottest over the cases with the
    case of each; without margins no Predicted column, and the status is
    the computed range's."""
    widget = _page(qtbot, _solved(run_33))
    analysis = widget.analysis
    table = widget.worst_table
    names = [n.name for n in analysis.cases[0].summary]
    assert table.row_count() == len(names)
    headings = [h.replace("\n", " ") for h in table.model.headers]
    assert headings[:5] == ["Node", "Coldest [°C]", "Cold case", "Hottest [°C]", "Hot case"]
    assert "Predicted [°C]" not in headings and "Acceptance [°C]" not in headings
    assert "No uncertainty margin" in widget.margins_label.text()
    battery = names.index("battery")
    coldest = min((c.summary[battery].min_c, c.name) for c in analysis.cases)
    assert table.model.rows[battery].cells[_column(table, "Cold case")] == coldest[1]
    assert float(table.model.rows[battery].cells[_column(table, "Coldest [°C]")]) == pytest.approx(coldest[0],
                                                                                                    abs=0.01)


def test_margins_add_the_predicted_and_test_ranges(qtbot, run_33):
    """Margins add the predicted and test ranges."""
    from spacemissionstudio.schema.thermal import ThermalMarginsConfig

    widget = _page(qtbot, _solved(run_33, ThermalMarginsConfig(10.0, 5.0, 5.0)))
    table = widget.worst_table
    headings = [h.replace("\n", " ") for h in table.model.headers]
    assert {"Predicted [°C]", "Acceptance [°C]", "Qualification [°C]"} <= set(headings)
    assert "uncertainty margin 10 K" in widget.margins_label.text()
    worst = widget.analysis.worst_cases()
    for row, item in zip(table.model.rows, worst, strict=True):
        assert row.cells[_column(table, "Predicted [°C]")] == \
            f"{item.min_c - 10.0:.4g} to {item.max_c + 10.0:.4g}"
    # A cell explains itself with the driving case's trace.
    index = table.proxy.mapFromSource(table.model.index(0, _column(table, "Coldest [°C]")))
    table.view.setCurrentIndex(index)
    explanation = widget._worst_explanation()
    assert explanation is not None and worst[0].cold_case in explanation.title


def test_a_study_stays_after_a_solve_and_saves_as_csv(qtbot, run_33, tmp_path):
    """TH-09: the next Solve lost the sweep. Now it stays, marked as made
    on an earlier solve, goes into thermal.json and saves as CSV."""
    widget = _page(qtbot, _solved(run_33))
    assert not widget.export_study_button.isEnabled()
    from spacemissionstudio.thermal import sweeps

    parameter = sweeps.default_parameters(widget.analysis.prepared.spacecraft.thermal)[0]
    widget.case_combo.setCurrentText("hot")
    widget.choose_parameter(parameter)
    widget.sweep_values.setText("0.5, 0.9")
    widget.run_sweep()
    qtbot.waitUntil(lambda: widget._study_worker is None and not widget.study_table.isHidden(), timeout=120000)
    assert widget.export_study_button.isEnabled() and widget.study["kind"] == "sweep"
    widget.show_analysis(widget.analysis)  # a new solve
    assert not widget.study_table.isHidden() and widget.study_table.row_count() == 2
    assert "Made on an earlier solve" in widget.study_label.text()
    path = widget.save_study(tmp_path / "sweep.csv")
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("value") and len(lines) == 3
    assert (tmp_path / "sweep.csv.provenance.json").exists()
    written = widget.save(tmp_path / "all")
    assert (tmp_path / "all" / "thermal_sweep_hot.csv") in written
    assert (tmp_path / "all" / "thermal_worst_case.csv") in written
    record = json.loads((tmp_path / "all" / "thermal.json").read_text(encoding="utf-8"))
    assert record["studies"][0]["parameter"] == parameter
    assert record["studies"][0]["earlier"] is True


def test_the_editor_edits_the_margins(qtbot):
    """Spacecraft › Thermal model › Solver › Margins: a row with the
    defaults; values typed there come back in the section, defaults give
    none (so the section stays version 1)."""
    from spacemissionstudio import api
    from spacemissionstudio.gui.thermal_editor import TAB_OF, ThermalGroup

    path = api.template("33_microsat_thermal")
    sc = next(s for s in api.load(path).spacecraft if s.thermal is not None)
    group = ThermalGroup(copy.deepcopy(sc.thermal), lambda: sc, lambda: path.parent)
    qtbot.addWidget(group)
    assert TAB_OF["margins"] == "Solver"
    assert group.to_config().margins is None
    table = group.margins_table
    table.set_cell(0, table.column("uncertainty_k"), "10")
    table.set_cell(0, table.column("acceptance_k"), "5")
    margins = group.to_config().margins
    assert (margins.uncertainty_k, margins.acceptance_k, margins.qualification_k) == (10.0, 5.0, None)
    group.set_config(group.to_config())
    assert table.cell(0, table.column("uncertainty_k")) in ("10", "10.0")
