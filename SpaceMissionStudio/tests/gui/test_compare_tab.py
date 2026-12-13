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
"""The Compare tab (docs/ux-audit.md U-33, decision 5): two or more runs,
saved to disk, compared with the oldest ticked one -- a summary with
deltas, the inputs that differ, the events and overlaid plots."""

from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.engine import run_store
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui.run_history import RunHistory

pytestmark = pytest.mark.requires_gui

_T = np.arange(0.0, 7200.0, 60.0)  # [s]
_N = _T.size


def _result(delta_v_m_s, passes=1):
    result = ResultSet("demo")
    result.add(TimeSeries("sat.position_N", _T, ("x", "y", "z"), np.zeros((_N, 3)), "m"))
    result.add(TimeSeries("sat.station_keeping.delta_v", _T, ("cumulative_delta_v",),
                          np.linspace(0.0, delta_v_m_s, _N), "m/s"))
    access = np.zeros(_N)
    for k in range(passes):
        access[10 + 30 * k:20 + 30 * k] = 1
    result.add(TimeSeries("gs.access_to_sat.has_access", _T, ("has_access",), access))
    return result


def _scenario(duration_days, drag=0.0):
    return {"name": "demo", "sim_settings": {"duration_days": duration_days}, "drag": drag}


@pytest.fixture
def compare(qtbot, tmp_path):
    from spacemissionstudio.gui.compare_widget import CompareWidget

    widget = CompareWidget()
    qtbot.addWidget(widget)
    history = RunHistory(store_root=tmp_path / "runs")
    history.add(_scenario(1.0), _result(1.0, passes=1), "2030-01-01T00:00:00", finished=datetime(2026, 10, 14, 9, 0))
    history.add(_scenario(1.0, drag=2.2), _result(1.5, passes=2), "2030-01-01T00:00:00",
                finished=datetime(2026, 10, 14, 9, 5))
    history.add(_scenario(2.0), _result(0.5, passes=3), "2030-01-01T00:00:00", finished=datetime(2026, 10, 14, 9, 10))
    widget.set_runs(history.runs, history.runs[-1], None, history.store_root)
    widget.resize(1200, 700)
    return widget, history


def _column(table, heading):
    return [table.header_text(c) for c in range(table.column_count())].index(heading)


def _row(table, first_cell):
    return [table.cell(r, 0) for r in range(table.row_count())].index(first_cell)


def test_a_new_run_is_compared_with_the_one_before_it(compare):
    """A new run is ticked with the one before it and compared with it."""
    widget, _history = compare
    assert [r.number for r in widget.checked_runs()] == [2, 3]
    assert "Comparing with Run 2" in widget.status_label.text()
    assert widget.run_list.count() == 3
    assert widget.run_list.item(0).text() == "Run 3, 09:10 (shown)\ndemo"


def test_the_summary_has_a_delta_per_run_against_the_oldest_ticked(compare):
    """The summary has each run's figure and its difference from the oldest
    ticked run, units, and right-aligned numbers."""
    widget, _history = compare
    widget.set_checked([1, 2, 3])
    table = widget.summary_table
    headings = [table.header_text(c) for c in range(table.column_count())]
    assert headings == ["Figure", "Unit", "Run 1 (base)", "Run 2", "Δ Run 2", "Run 3", "Δ Run 3"]
    row = _row(table, "Delta-V")
    assert table.cell(row, 1) == "m/s"
    assert [table.cell(row, c) for c in range(2, 7)] == ["1.000", "1.500", "+0.500", "0.500", "-0.500"]
    assert table.cell(_row(table, "Passes"), _column(table, "Δ Run 3")) == "+2"
    assert table.cell_alignment(row, 2) & 0x2  # right-aligned numbers (Qt.AlignRight)


def test_the_inputs_that_differ_from_the_base_old_to_new(compare):
    """The inputs table lists each input that differs from the base run, per
    run; fewer than two runs ticked asks for two."""
    widget, _history = compare
    widget.set_checked([1, 2, 3])
    table = widget.inputs_table
    drag, duration = _row(table, "Drag"), _row(table, "Duration (Sim settings)")
    assert [table.cell(drag, c) for c in range(2, 5)] == ["0.0", "2.2", "(same)"]
    # The words and the unit, the path in the tooltip (audit UX-11).
    assert [table.cell(duration, c) for c in range(1, 5)] == ["day", "1.0", "(same)", "2.0"]
    assert table.cell_tooltip(duration, 0) == "sim_settings.duration_days"
    widget.set_checked([1, 1])
    assert "Tick two or more" in widget.status_label.text() and table.row_count() == 0


def test_the_events_are_counted_with_their_total_time(compare):
    """Events are counted with their total time per run and their difference
    from the base."""
    widget, _history = compare
    table = widget.events_table
    row = _row(table, "pass over gs")
    assert table.cell(row, 1) == "2 × 20.0 min"  # Run 2, the base here
    assert table.cell(row, 2) == "3 × 30.0 min"
    assert table.cell(row, 3) == "+1 × +10.0 min"


def test_the_plots_overlay_one_series_of_every_ticked_run(compare):
    """The plot overlays the chosen series of every ticked run, the base solid
    and the others dashed."""
    widget, _history = compare
    widget.set_checked([1, 2, 3])
    widget.series_combo.setCurrentIndex(widget.series_combo.findData("sat.station_keeping.delta_v"))
    traces = widget.figure.data
    assert [t.name for t in traces] == ["Run 1, 09:00 (base)", "Run 2, 09:05", "Run 3, 09:10"]
    assert [t.line.dash for t in traces] == ["solid", "dash", "dash"]
    assert np.isclose(traces[1].y[-1], 1.5)  # [m/s]
    assert widget.figure.layout.xaxis.title.text == "Elapsed time since t0, TDB [h]"
    assert not widget.column_combo.isVisibleTo(widget)  # one column: nothing to pick


def test_runs_of_an_earlier_session_are_listed_and_read_back_when_ticked(qtbot, tmp_path):
    """The main window lists the saved runs of the scenario opened (the
    landing page: none before) and reads a run's series from disk only when
    it is compared."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.schema.scenario import load_scenario

    earlier = RunHistory(store_root=run_store.default_root())  # under the test's home folder
    # Run from the file opened below (a file without an ID: its runs are found by the file, audit HF-06).
    earlier.add(_scenario(1.0), _result(1.0), "", finished=datetime(2026, 10, 13, 17, 0),
                scenario_path=str(tmp_path / "demo.json"))
    earlier.add(_scenario(2.0), _result(2.0), "", finished=datetime(2026, 10, 13, 17, 30),
                scenario_path=str(tmp_path / "demo.json"))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    demo = load_scenario(TEMPLATES_DIR / "01_two_body_circular_orbit.json")
    demo.name = "demo"  # the runs' scenario
    demo.save(tmp_path / "demo.json")
    assert window.open_path(tmp_path / "demo.json")
    compare = window.compare_widget
    window.show_view(compare)  # listed in a worker, Compare refreshed when shown (M5a)
    qtbot.waitUntil(lambda: compare.run_list.count() == 2, timeout=10000)
    assert compare.run_list.count() == 2 and compare.run_list.item(0).text().startswith("Run 2, 13 Oct 17:30")
    assert not any(r.in_memory for r in window.run_history.runs)
    compare.set_checked([1, 2])
    assert all(r.in_memory for r in window.run_history.runs)
    table = compare.summary_table
    assert table.cell(_row(table, "Delta-V"), _column(table, "Δ Run 2")) == "+1.000"
    compare.run_list.setCurrentRow(1)  # Run 1
    original_question = QMessageBox.question
    try:
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
        compare.delete_button.click()
    finally:
        QMessageBox.question = original_question
    assert [r.number for r in run_store.load_index(run_store.default_root())] == [2]
    assert compare.run_list.count() == 1 and compare.empty_label.isVisibleTo(compare)


def test_the_shown_run_cannot_be_deleted_and_an_unreadable_one_is_named(compare):
    """The run on show cannot be deleted; a run whose file cannot be read is
    named."""
    widget, history = compare
    widget.run_list.setCurrentRow(0)  # Run 3, shown
    assert not widget.delete_button.isEnabled()
    widget.run_list.setCurrentRow(1)
    assert widget.delete_button.isEnabled()
    old = history.find(1)
    old.forget_series()
    (history.store_root / old.saved.run_id / "series.npz").write_bytes(b"not a zip file")
    widget.set_checked([1, 2, 3])
    assert "Run 1, 09:00 could not be read back" in widget.status_label.text()


def test_the_environment_tab_lists_what_differs_outside_the_scenario(qtbot, tmp_path):
    """Audit HF-10: two runs of the same scenario made with different data
    files show the difference under Environment; the same environment says so."""
    from spacemissionstudio.engine.results import RunProvenance
    from spacemissionstudio.gui.compare_widget import CompareWidget

    def provenance(digest):
        return RunProvenance("3.0.0", "2.12.0", "2026-12-01T00:00:00Z", "rk4", 10.0,
                             data_files={"space_weather": {"path": "/d/sw.csv", "size_bytes": 5, "sha256": digest}})

    widget = CompareWidget()
    qtbot.addWidget(widget)
    history = RunHistory(store_root=tmp_path / "runs")
    for minute, digest in ((0, "a" * 64), (5, "a" * 64), (10, "b" * 64)):
        result = _result(1.0)
        result.provenance = provenance(digest)
        history.add(_scenario(1.0), result, "2030-01-01T00:00:00", finished=datetime(2026, 10, 14, 9, minute))
    widget.set_runs(history.runs, history.runs[-1], None, history.store_root)
    widget.set_checked([1, 3])
    table = widget.environment_table
    row = _row(table, "Data file space_weather")
    assert [table.cell(row, c) for c in range(1, 3)] == ["sw.csv, SHA-256 aaaaaaaaaaaa", "sw.csv, SHA-256 bbbbbbbbbbbb"]
    assert widget.views.tabText(widget.views.indexOf(table)) == "Environment (1)"
    widget.set_checked([1, 2])
    assert table.cell(0, 0) == "The same versions, data files and configuration."
