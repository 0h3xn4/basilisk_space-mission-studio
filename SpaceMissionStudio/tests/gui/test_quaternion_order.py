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
"""A recorded quaternion is shown as Markley and Crassidis write it: the
vector part q1, q2, q3 first and the scalar part q4 last (decision VAL-7).
The series, the saved run and the exported files keep Basilisk's order,
the scalar part first."""

from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.engine import point_trace
from spacemissionstudio.engine.results import (QUATERNION_COLUMNS, CommandSummary, ReportEntry, ResultSet, TimeSeries)
from spacemissionstudio.gui.run_history import RunHistory

pytestmark = pytest.mark.requires_gui

_NAME = "sat.sensor.st-1"
_RECORDED = (0.5, 0.1, 0.7, 0.5)  # [-] the scalar part, then the vector part
_SHOWN = {"q1": 0.1, "q2": 0.7, "q3": 0.5, "q4 (scalar)": 0.5}  # [-] in this order
_EPOCH = "2030-01-01T00:00:00"


def _result():
    t = np.arange(0.0, 600.0, 60.0)  # [s]
    result = ResultSet("demo")
    result.add(TimeSeries(_NAME, t, QUATERNION_COLUMNS, np.tile(_RECORDED, (t.size, 1)), "-"))
    return result


def _history(tmp_path):
    history = RunHistory(store_root=tmp_path / "runs")
    for minute in (0, 5):
        history.add({"name": "demo"}, _result(), _EPOCH, finished=datetime(2026, 10, 14, 9, minute))
    return history


def test_a_plot_and_its_readout_have_the_scalar_part_last(qtbot):
    """The legend and the readout name q1, q2, q3 and "q4 (scalar)", each
    with its own values, and the first colours go to the first ones; "Why
    this value?" of a row is of the column it shows."""
    from spacemissionstudio.gui.results_widget import ResultsWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget = ResultsWidget()
    qtbot.addWidget(widget)
    widget.set_result(_result(), _EPOCH)
    traces = widget.figure.data
    assert {trace.name: float(trace.y[0]) for trace in traces} == _SHOWN
    assert [trace.name for trace in traces] == list(_SHOWN)
    cursor = TimeCursor()
    widget.set_time_cursor(cursor)
    cursor.set_time(120.0)  # [s]
    rows = [row for row in widget.readout.rows() if row[0] in _SHOWN]
    assert [(name, float(value)) for name, value, _unit in rows] == list(_SHOWN.items())
    assert widget._readout_points[1:] == [(_NAME, column, False) for column in (1, 2, 3, 0)]


def test_a_compared_run_has_the_same_order_and_colours(qtbot, tmp_path):
    """In Results and in Compare: the other run's lines pair with the shown
    run's by name and colour, and the list of columns starts with q1."""
    from spacemissionstudio.gui.compare_widget import CompareWidget
    from spacemissionstudio.gui.results_widget import ResultsWidget

    history = _history(tmp_path)
    widget = ResultsWidget()
    qtbot.addWidget(widget)
    widget.set_result(_result(), _EPOCH)
    widget.set_runs(history.runs, history.runs[-1])
    widget.compare_combo.setCurrentIndex(widget.compare_combo.findData(1))
    traces = widget.figure.data
    own, other = traces[:4], traces[4:]
    assert [t.name for t in other] == [f"{name} (Run 1)" for name in _SHOWN]
    assert [t.line.color for t in own] == [t.line.color for t in other]
    assert [float(t.y[0]) for t in other] == [float(t.y[0]) for t in own] == list(_SHOWN.values())

    compare = CompareWidget()
    qtbot.addWidget(compare)
    compare.set_runs(history.runs, history.runs[-1], None, history.store_root)
    compare.set_checked([1, 2])
    compare.series_combo.setCurrentIndex(compare.series_combo.findData(_NAME))
    combo = compare.column_combo
    assert [combo.itemText(k) for k in range(combo.count())] == list(_SHOWN)
    combo.setCurrentIndex(1)
    assert float(compare.figure.data[0].y[0]) == _SHOWN["q2"]


def test_a_report_s_table_pairs_each_name_with_its_value(qtbot):
    """Results › Output: a Report step's quaternion in the same order, each
    component beside its own value."""
    from spacemissionstudio.gui.mission_output_widget import MissionOutputWidget

    widget = MissionOutputWidget()
    qtbot.addWidget(widget)
    widget.set_command_summary(CommandSummary(reports=[
        ReportEntry(label="now", t_s=60.0, values={_NAME: np.array(_RECORDED)})], commands_executed=1), _result())
    rows = [line.split("\t") for line in widget.table_text().splitlines()[1:]]
    assert [(name.split("st-1 ")[1], float(value)) for name, value in rows] == list(_SHOWN.items())


def test_the_calculation_names_the_component_as_it_is_shown():
    """A sample's trace says what the recorded column is called in the
    plots; a sample run again has the plots' names and order."""
    from spacemissionstudio.engine.deep_trace import DeepTrace
    from spacemissionstudio.gui.calculation_panel import deep_summary_rows

    trace = point_trace.at(_result(), _NAME, 0, index=1)
    assert trace.value == 0.5 and any("q0 is shown as q4 (scalar)" in note for note in trace.notes)
    found = DeepTrace(_NAME, "sat", 60.0, 1, QUATERNION_COLUMNS, _RECORDED, _RECORDED, 1.0, "-", (), ())
    recorded = [(name.removesuffix(", recorded"), float(value)) for name, value, _unit in deep_summary_rows(found)
                if name.endswith(", recorded")]
    assert recorded == list(_SHOWN.items())


def test_an_exported_file_keeps_the_recorded_order(tmp_path):
    """The columns and values of a CSV are as before: the scalar part first."""
    path = _result().series[_NAME].to_csv(tmp_path / "st-1.csv")
    header, first = path.read_text(encoding="utf-8").splitlines()[:2]
    assert [name.split("_")[0] for name in header.split(",")[1:]] == list(QUATERNION_COLUMNS)
    assert tuple(float(value) for value in first.split(",")[1:]) == _RECORDED
