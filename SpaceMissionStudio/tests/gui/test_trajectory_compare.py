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
"""Results › Compare › Trajectory (gui.trajectory_compare), GMAT review
GM-08: the table of the differences, their plot and their CSV."""

from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.constants import EARTH_GM_M3_S2
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui.run_history import RunHistory

pytestmark = pytest.mark.requires_gui

_T = np.arange(0.0, 6000.0, 60.0)  # [s]
A_M = 7.0e6  # [m]
N = np.sqrt(EARTH_GM_M3_S2 / A_M ** 3)  # [rad/s]
SCENARIO = {"name": "t", "epoch_utc": "2030-01-01T00:00:00", "gravity": {"central_body": "earth"},
            "sim_settings": {"duration_days": 0.1}}


def _run(times, ahead_rad=0.0, name="sat") -> ResultSet:
    """A circular orbit ``ahead_rad`` in front of the plain one."""
    times = np.asarray(times, dtype=float)
    u, i = N * times + ahead_rad, np.radians(60.0)
    r = A_M * np.column_stack([np.cos(u), np.sin(u) * np.cos(i), np.sin(u) * np.sin(i)])
    v = A_M * N * np.column_stack([-np.sin(u), np.cos(u) * np.cos(i), np.cos(u) * np.sin(i)])
    result = ResultSet("t")
    result.add(TimeSeries(f"{name}.position_N", times, ("x", "y", "z"), r, "m"))
    result.add(TimeSeries(f"{name}.velocity_N", times, ("x", "y", "z"), v, "m/s"))
    return result


@pytest.fixture
def compare(qtbot, tmp_path):
    from spacemissionstudio.gui.compare_widget import CompareWidget

    widget = CompareWidget()
    qtbot.addWidget(widget)
    history = RunHistory(store_root=tmp_path / "runs")
    for minute, ahead in enumerate((0.0, 1e-3, 2e-3)):
        history.add(SCENARIO, _run(_T, ahead), "2030-01-01T00:00:00", finished=datetime(2026, 10, 14, 9, minute))
    widget.set_runs(history.runs, history.runs[-1], None, history.store_root)
    widget.set_checked([1, 2, 3])
    widget.resize(1200, 700)
    return widget


def _computed(qtbot, widget):
    """The Trajectory tab on screen with its table."""
    tab = widget.trajectory_tab
    widget.show()
    widget.views.setCurrentWidget(tab)
    tab.wait()
    qtbot.waitUntil(lambda: bool(tab.found), timeout=10000)
    return tab


def test_the_tab_compares_each_run_with_the_base(qtbot, compare):
    """Nothing is computed while the tab is hidden; shown, it has eight rows
    per run: three axes and the distance, and the same of the velocity."""
    tab = compare.trajectory_tab
    assert tab.found == [] and not tab.plot_button.isEnabled()
    tab = _computed(qtbot, compare)
    assert tab.table.row_count() == 16
    rows = [[tab.table.cell(r, c) for c in range(7)] for r in range(16)]
    assert rows[1][1:4] == ["sat", "Along-track position", "m"] and rows[1][4] == "6,999.999"
    assert rows[9][2:4] == ["Along-track position", "km"] and rows[9][4] == "14.0000"
    compare.set_checked([1])
    assert tab.table.row_count() == 0 and not tab.save_button.isEnabled()


def test_show_plot_draws_the_difference_over_time(qtbot, compare):
    """The Plots tab with one line per run compared with the base, for each
    axis and the distance; at first it still shows a recorded series."""
    assert not compare.series_combo.currentData().startswith("difference:")
    tab = _computed(qtbot, compare)
    tab.plot_button.click()
    assert compare.views.currentWidget() is compare.plots_page
    assert compare.series_combo.currentText() == "sat: Position difference from the base run"
    assert [compare.column_combo.itemText(k) for k in range(4)] == ["Radial", "Along-track", "Cross-track", "Distance"]
    compare.column_combo.setCurrentIndex(1)
    lines = compare.figure.data
    assert len(lines) == 2 and "km" in compare.figure.layout.yaxis.title.text
    assert np.asarray(lines[0].y) == pytest.approx(7.0, abs=1e-4)


def test_save_csv_writes_the_row_picked(qtbot, compare, tmp_path, monkeypatch):
    """The run of the row picked, over time in SI units."""
    from PySide6.QtWidgets import QFileDialog

    tab = _computed(qtbot, compare)
    path = tmp_path / "difference.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), "")))
    tab.table.view.selectRow(9)
    tab.save_button.click()
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2 + len(_T) and float(lines[2].split(",")[2]) == pytest.approx(14000.0, abs=0.1)


def test_runs_that_cannot_be_compared_say_why(qtbot, compare):
    """Another central body: a note with the reason, no row."""
    record = compare.checked_runs()[2]
    record.scenario = {**record.scenario, "gravity": {"central_body": "moon"}}
    compare.set_checked([1, 3])
    compare.show()
    compare.views.setCurrentWidget(compare.trajectory_tab)
    compare.trajectory_tab.wait()
    qtbot.waitUntil(lambda: bool(compare.trajectory_tab.notes.notes), timeout=10000)
    assert "central bodies" in compare.trajectory_tab.notes.text() and compare.trajectory_tab.found == []


def test_an_ephemeris_file_compares_with_the_run_shown(qtbot, compare, tmp_path):
    """Add ephemeris... lists the file as the base beside the run shown and
    opens the tab; it stays when a new run comes, and Delete run... takes
    it off the list without a question."""
    from spacemissionstudio.engine.ccsds_odm import oem_from_result

    path = tmp_path / "other_tool.oem"
    path.write_text(oem_from_result(_run(_T, name="ISS"), "2030-01-01T00:00:00Z", "earth", ["ISS"])["ISS"], encoding="utf-8")
    compare.show()
    compare.add_ephemeris(path)
    tab = compare.trajectory_tab
    qtbot.waitUntil(lambda: bool(tab.found), timeout=10000)
    assert [record.name for record in compare.checked_runs()][0] == "other_tool.oem"
    assert [record.number for record in compare.checked_runs()][1:] == [3]
    assert tab.table.cell(1, 1) == "sat from ISS" and tab.table.cell(1, 5) == "14.0000"
    assert "ephemeris" in compare.script_unavailable()
    compare.follow_results_choice(None)  # Results cannot draw the file, so its choice goes back to none
    assert len(compare.checked_runs()) == 2
    compare.set_extra_runs([])
    compare.set_runs([r for r in compare._runs if r.number > 0], compare._current)
    names = [compare.run_list.item(k).text().splitlines()[0] for k in range(compare.run_list.count())]
    assert names[-1] == "other_tool.oem"
    compare.run_list.setCurrentRow(len(names) - 1)
    assert compare.delete_button.isEnabled()
    compare.delete_button.click()
    assert compare.run_list.count() == 3


def test_a_file_that_is_no_ephemeris_is_reported(qtbot, compare, tmp_path):
    """The run list stays as it was."""
    path = tmp_path / "notes.txt"
    path.write_text("not an ephemeris", encoding="utf-8")
    compare.add_ephemeris(path)
    compare._ephemeris_worker.wait()
    qtbot.wait(50)
    assert compare.run_list.count() == 3


def test_one_run_is_enough_to_add_an_ephemeris(qtbot, compare):
    """With one run the page is empty, but offers Add ephemeris...; with
    none it does not."""
    record = compare._current
    compare.set_runs([record], record)
    compare.show()
    assert compare.empty_ephemeris_button.isVisible()
    compare.set_runs([], None)
    assert not compare.empty_ephemeris_button.isVisible()
