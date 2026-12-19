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
"""The Solve monitor (thermal coherence review TC-01, TC-02, TC-10; slice
S1): while a solve runs, the thermal page shows what it is doing (the case
and stage, the cases' table, the periodic start converging, the log) in
place of "No thermal result. Press Solve"; Cancel stops it and keeps the
cases solved; each case shows as soon as it is done; Solve can solve only
the cases ticked; and the log stays for later, to copy or export."""

import re
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QThread, Signal

from spacemissionstudio.thermal import progress

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

pytestmark = pytest.mark.requires_gui

_TEMPLATE = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates" \
    / "33_microsat_thermal.json"


def _event(kind, message, case="", index=-1, count=0, elapsed=0.0, **fields):
    return progress.Event(kind, message, case, index, count, elapsed, **fields)


def test_the_monitor_follows_the_events_of_a_solve(qtbot, tmp_path):
    """Cases start queued; a case's orbits fill its row and its line on the
    chart; sizing steps are counted; the time left is estimated only once
    a case is done; the log has a line per event and exports with what it
    is a log of at the top."""
    from spacemissionstudio.gui.thermal_monitor import SOLVED, SolveMonitor, estimate_fraction, outcome_text

    monitor = SolveMonitor()
    qtbot.addWidget(monitor)
    monitor.start("microsat-1", "Run 2", ["nominal", "hot"], size_heaters=True)
    assert [monitor.table.cell(r, 1) for r in range(2)] == ["Queued", "Queued"]
    assert monitor.phase() == "Preparing the geometry and the fluxes"
    monitor.on_event(_event(progress.STAGE, "building the geometry and the fluxes on every facet", elapsed=0.2))
    monitor.on_event(_event(progress.CASE_START, "case 1 of 2: nominal", "nominal", 0, 2, 0.5))
    for orbit, left in enumerate((float("inf"), 0.4, 0.004), start=1):  # orbit 1 has nothing to compare with
        monitor.on_event(_event(progress.ORBIT, f"orbit {orbit}", "nominal", 0, 2, 0.5 + orbit, orbit=orbit,
                                max_orbits=50, residual_k=left, tolerance_k=0.01))
    assert monitor.phase() == "Case 1 of 2, nominal: periodic start, orbit 3"
    assert estimate_fraction(monitor.cases, 3.5) is None  # nothing done yet: no guess
    monitor.on_event(_event(progress.SIZING, "sizing heater A, step 1", "nominal", 0, 2, 4.0, heater="A",
                            power_w=10.0, margin_k=-1.0))
    monitor.on_event(_event(progress.CASE_DONE, "nominal solved", "nominal", 0, 2, 5.5))
    monitor.on_event(_event(progress.CASE_START, "case 2 of 2: hot", "hot", 1, 2, 5.5))
    row = [monitor.table.cell(0, c) for c in range(monitor.table.column_count())]
    assert row[:2] == ["nominal", SOLVED] and row[3:6] == ["3", "0.004", "1"] and row[6] == "5.0"
    assert estimate_fraction(monitor.cases, 8.0) == pytest.approx((1 + 2.5 / 5.0) / 2)
    assert estimate_fraction(monitor.cases, 5.5 + 4.9) is None  # slower than the cases before: no false "99 %"
    assert monitor.chart.series == [("nominal", [float("inf"), 0.4, 0.004])] and monitor.chart.tolerance_k == 0.01
    monitor.chart.resize(400, 200)
    monitor.chart.grab()  # paints with the first orbit's infinity left out
    assert "nominal: 3 orbits, 0.004 K left" in monitor.chart.toolTip()
    monitor.finish(outcome_text(1, [], True, 9.0, 2))
    assert monitor.cases[1].state == "Cancelled" and not monitor.running
    assert monitor.outcome == "Cancelled after 1 of 2 cases (0:09)."
    assert monitor.results_button.isEnabled()
    text = monitor.export_log(tmp_path / "solve.log").read_text(encoding="utf-8")
    assert text.startswith("# Thermal solve of microsat-1 on Run 2\n# Started ")
    assert "[00:01.5] nominal: orbit 1" in text and "nominal: sizing heater A, step 1" in text
    assert text.rstrip().endswith("Cancelled after 1 of 2 cases (0:09).")


def test_the_log_follows_its_newest_line_unless_scrolled_up(qtbot):
    """The log keeps its newest line in sight as a solve runs, and stays
    where the user scrolled to read an older one."""
    from spacemissionstudio.gui.thermal_monitor import SolveMonitor

    monitor = SolveMonitor()
    qtbot.addWidget(monitor)
    monitor.resize(1200, 600)
    monitor.show()
    monitor.start("microsat-1", "Run 2", ["nominal"], size_heaters=False)
    bar = monitor.log_view.verticalScrollBar()
    for orbit in range(1, 80):
        monitor.on_event(_event(progress.ORBIT, f"orbit {orbit} of at most 50: a long line that wraps " * 2,
                                "nominal", 0, 1, orbit * 0.1, orbit=orbit, max_orbits=80, residual_k=1.0,
                                tolerance_k=0.01))
    assert bar.maximum() > 0 and bar.value() == bar.maximum()
    monitor.resize(700, 600)  # narrower: the lines wrap again and the log grows
    qtbot.wait(50)
    assert bar.value() == bar.maximum()
    bar.setValue(0)
    monitor.on_event(_event(progress.STAGE, "solving the run window", "nominal", 0, 1, 9.0))
    assert bar.value() == 0
    monitor.start("microsat-1", "Run 3", ["hot"], size_heaters=False)  # the next solve starts a new log
    assert monitor.log_view.blockCount() == 1 and monitor.log_view.toPlainText().startswith("[00:00.0] solve of")


def test_the_outcome_says_what_failed():
    """The line at the end of a solve counts the cases solved, names each
    case that failed with its reason, and says when the user cancelled."""
    from spacemissionstudio.gui.thermal_monitor import outcome_text

    assert outcome_text(4, [], False, 226.0, 4) == "Solved 4 cases in 3:46."
    assert outcome_text(1, [], False, 5.0, 1) == "Solved 1 case in 0:05."
    assert outcome_text(3, [("hot", "no record x")], False, 70.0, 4) == \
        "Solved 3 of 4 cases in 1:10; hot failed: no record x."


class _WaitingWorker(QThread):
    """A thermal worker that reports one case starting and an orbit, then
    waits until Cancel."""

    progress = Signal(str)
    reported = Signal(object)
    case_solved = Signal(object)
    case_failed = Signal(str, str)
    cancelled = Signal(object)
    finished_ok = Signal(object)
    failed = Signal(str)
    made: list = []

    def __init__(self, scenario, result, name, base_dir, size_heaters, parent=None):
        super().__init__(parent)
        self.case_names = None
        self.stop = False
        _WaitingWorker.made.append(self)

    def cancel(self) -> None:
        self.stop = True

    def run(self) -> None:
        self.reported.emit(_event(progress.CASE_START, "case 1 of 4: nominal", "nominal", 0, 4, 0.1))
        self.reported.emit(_event(progress.ORBIT, "orbit 1", "nominal", 0, 4, 0.4, orbit=1, max_orbits=50,
                               residual_k=2.0, tolerance_k=0.01))
        while not self.stop:
            self.msleep(20)
        self.cancelled.emit(None)


@pytest.fixture
def page(qtbot, monkeypatch):
    from spacemissionstudio.gui import thermal_widget
    from spacemissionstudio.schema import load_scenario

    monkeypatch.setattr(thermal_widget, "_ThermalWorker", _WaitingWorker)
    _WaitingWorker.made = []
    widget = thermal_widget.ThermalWidget()
    qtbot.addWidget(widget)
    widget.set_run(load_scenario(_TEMPLATE), object(), _TEMPLATE.parent, "Run 3")
    return widget


def test_a_solve_shows_the_monitor_not_press_solve_and_cancel_stops_it(qtbot, page):
    """TC-01: during the solve the page shows the monitor (the empty state
    said "No thermal result. Press Solve"), the status line names the case
    and stage, and the status chip follows; Cancel asks the worker to stop,
    and the monitor then says so and stays reachable from Solve log."""
    widget = page
    states = []
    widget.solve_state_changed.connect(lambda state, text: states.append((state, text)))
    widget.solve()
    assert widget.stack.currentWidget() is widget.monitor
    qtbot.waitUntil(lambda: len(widget.monitor.cases[0].residuals) == 1, timeout=10000)
    assert widget.status_label.text() == "Case 1 of 4, nominal: periodic start, orbit 1..."
    assert not widget.solve_button.isEnabled() and widget.solve_button.toolTip().startswith("Off:")
    assert not widget.cases_button.isEnabled() and widget.cases_button.toolTip().startswith("Off:")
    assert not widget.monitor.strip.isHidden() and widget.monitor.strip.cancel_button.isEnabled()
    assert states[0] == ("running", "Thermal: solving 4 cases") and states[-1] == ("running", "Thermal: case 1 of 4")
    widget.monitor.strip.cancel_button.click()
    assert _WaitingWorker.made[-1].stop
    qtbot.waitUntil(lambda: widget._worker is None, timeout=10000)
    # The clock is the solve's wall time: under 10 s, not 0 s (a loaded Windows runner took 1 s).
    assert re.fullmatch(r"Cancelled after 0 of 4 cases \(0:0\d\)\.", widget.monitor.outcome), widget.monitor.outcome
    assert widget.status_label.text() == widget.monitor.outcome
    assert [widget.monitor.table.cell(r, 1) for r in range(4)] == ["Cancelled"] * 4
    assert states[-1] == ("cancelled", "Thermal: cancelled")
    assert not widget.log_button.isHidden() and widget.solve_button.isEnabled()
    assert "Cancel asked for" in widget.monitor.log_text()


def test_solve_solves_only_the_cases_ticked(qtbot, page):
    """TC-10: the Cases menu lists the model's cases; unticking two makes
    the button say "2 of 4 cases" and the worker solve only the others."""
    widget = page
    widget._fill_cases_menu()
    actions = [a for a in widget.cases_menu.actions() if a.isCheckable()]
    assert [a.text() for a in actions] == ["nominal", "hot", "cold", "cold safe mode"]
    assert all(a.isChecked() for a in actions) and widget.cases_button.text() == "All cases"
    actions[0].setChecked(False)
    actions[3].setChecked(False)
    assert widget.cases_button.text() == "2 of 4 cases"
    widget.solve()
    worker = _WaitingWorker.made[-1]
    assert worker.case_names == ["hot", "cold"]
    assert [c.name for c in widget.monitor.cases] == ["hot", "cold"]
    widget.cancel_solve()
    qtbot.waitUntil(lambda: widget._worker is None, timeout=10000)
    widget._fill_cases_menu()
    next(a for a in widget.cases_menu.actions() if a.text() == "All cases").trigger()
    assert widget.cases_button.text() == "All cases"


@pytest.mark.requires_basilisk
def test_a_real_solve_shows_each_case_as_it_is_done_and_keeps_its_log(qtbot):
    """Template 32 for 0.15 days (the engine tests' run), two of its three
    cases ticked: the monitor's cases end Solved, the chart has a line per
    case, the log holds each orbit, the tabs got the first case before the
    second was done, and when all are done the page shows the results with
    the usual one-line status; Solve log brings the monitor back."""
    from test_thermal_analysis import _scenario

    from spacemissionstudio import api
    from spacemissionstudio.gui.thermal_widget import ThermalWidget

    scenario = _scenario()
    result = api.run(scenario)
    widget = ThermalWidget()
    qtbot.addWidget(widget)
    widget.set_run(scenario, result)
    widget._skipped_cases = {"nominal"}
    seen = []
    widget.analysis_changed.connect(lambda analysis, _r: seen.append(
        None if analysis is None else [c.name for c in analysis.cases]))
    widget.solve()
    qtbot.waitUntil(lambda: widget._worker is None, timeout=600000)
    monitor = widget.monitor
    assert [(c.name, c.state) for c in monitor.cases] == [("hot", "Solved"), ("cold", "Solved")]
    assert [name for name, _values in monitor.chart.series] == ["hot", "cold"]
    assert ["hot"] in seen and seen[-1] == ["hot", "cold"]
    assert widget.status_label.text() == "Solved 2 cases."
    assert widget.stack.currentWidget() is widget.tabs
    assert monitor.outcome.startswith("Solved 2 cases in ")
    log = monitor.log_text()
    assert "hot: orbit 1 of at most" in log and "cold: checking the time step" in log
    assert "cold: sizing heater battery-heater, step 1" in log
    widget.log_button.click()
    assert widget.stack.currentWidget() is monitor
    monitor.results_button.click()
    assert widget.stack.currentWidget() is widget.tabs
