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

"""``trace.json`` from the app (slice TR-R1a-24, decision TR-38):
**Export all** writes it, the Exports page says so, and a run opened
from disk shows the lineage it recorded."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

sys.path.insert(0, str(Path(__file__).resolve().parent))

_PAGE_LOAD_TIMEOUT_MS = 30000  # [ms] as tests/gui/test_plot_workspace.py


def test_export_all_writes_trace_json(qtbot, tmp_path, monkeypatch):
    """Results › Plots › Export all writes ``trace.json`` beside the plots,
    valid against its schema, with the lineage of the run's series."""
    from test_plot_workspace import _EPOCH, _result, _tick

    from spacemissionstudio.engine import trace_export
    from spacemissionstudio.engine.results import RunProvenance
    from spacemissionstudio.gui import feedback
    from spacemissionstudio.gui.results_widget import ResultsWidget

    monkeypatch.setattr(feedback, "show_toast", lambda *a, **k: None)
    widget = ResultsWidget()
    qtbot.addWidget(widget)
    widget.resize(1100, 700)  # [px]
    with qtbot.waitExposed(widget):
        widget.show()
    result = _result()
    result.provenance = RunProvenance("test", "2.12.0", "2030-01-01T00:00:00+00:00", "rk4", 1.0)
    widget.set_result(result, _EPOCH)
    with qtbot.waitSignal(widget.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        _tick(widget, "sat-1.velocity_N")
    widget.export_all(tmp_path, "svg")
    qtbot.waitUntil(lambda: (tmp_path / "provenance.json").exists() and widget._export_worker is None, timeout=30000)
    record = trace_export.read(tmp_path)
    assert record is not None and trace_export.problems(record) == []
    assert "sat-1.position_N" in record["lineage"]


def test_the_exports_page_names_trace_json():
    """The Exports page's rows of Export all and the reproduction bundle
    name ``trace.json``."""
    from spacemissionstudio.gui.exports_page import EXPORTS

    rows = {export.key: export for export in EXPORTS}
    assert "trace.json" in rows["plots_all"].provenance and "trace.json" in rows["bundle"].provenance


def test_a_run_opened_from_disk_shows_its_recorded_lineage(tmp_path):
    """A run read back from the run store carries the lineage that its
    trace.json recorded, so the views show it, not one made again."""
    from dataclasses import replace

    from test_plot_workspace import _result

    from spacemissionstudio.engine import lineage, run_store

    result = _result()
    result.lineage = {name: replace(lineage.lineage_of(name, units=series.units) or
                                    lineage.SeriesLineage("python_post"), note="as recorded")
                      for name, series in result.series.items()}
    saved = run_store.save(tmp_path, 1, {"name": "demo"}, result, "2030-01-01T00:00:00", datetime(2026, 12, 7, 12))
    back = run_store.load_result(tmp_path, saved)
    assert {name: made.note for name, made in back.lineage.items()} == {name: "as recorded" for name in result.series}


def test_the_calculation_report_is_written_from_the_exports_page(qtbot, tmp_path, monkeypatch):
    """Exports › All exports › Calculation report... is off without a run; with
    one, it writes both files in a worker and logs the export."""
    from test_plot_workspace import _result

    from spacemissionstudio.gui import export_log, feedback
    from spacemissionstudio.gui.exports_page import ExportsPage

    monkeypatch.setattr(feedback, "show_toast", lambda *a, **k: None)
    logged = []
    monkeypatch.setattr(export_log, "record", lambda key, path: logged.append((key, path)))
    page = ExportsPage()
    qtbot.addWidget(page)
    assert not page.report_button.isEnabled() and not page.write_report(tmp_path)
    page.set_run(_result(), "Run 1")
    assert page.report_button.isEnabled()
    with qtbot.waitSignal(page.report_written, timeout=30000):
        assert page.write_report(tmp_path)
    assert (tmp_path / "calculation_report.md").read_text(encoding="utf-8").startswith("# Calculation report: Run 1")
    assert (tmp_path / "calculation_report.html").is_file()
    assert logged == [("calculation_report", str(tmp_path))]


def _slow_report(monkeypatch, start=None, after_s: float = 0.0) -> list:  # [s]
    """The report worker's run(), which waits for the event ``start`` or is
    slowed after its last emit, as on a loaded CI runner; the list gets
    each worker."""
    import time

    from spacemissionstudio.gui import exports_page

    original, workers = exports_page._ReportWorker.run, []

    def run(self):
        workers.append(self)
        assert start is None or start.wait(30)
        original(self)
        time.sleep(after_s)

    monkeypatch.setattr(exports_page._ReportWorker, "run", run)
    return workers


def test_the_page_can_go_while_the_report_worker_returns(qtbot, tmp_path, monkeypatch):
    """The page is deleted right after the report is written, while the
    worker thread still returns from run() (it emitted from its last
    line). A QThread destroyed while it runs aborts the process; it
    crashed CI's test workers ("worker 'gw0' crashed", SRelD K-44)."""
    from shiboken6 import delete
    from test_plot_workspace import _result

    from spacemissionstudio.gui import export_log, exports_page, feedback

    workers = _slow_report(monkeypatch, after_s=0.5)
    monkeypatch.setattr(feedback, "show_toast", lambda *a, **k: None)
    monkeypatch.setattr(export_log, "record", lambda key, path: None)
    page = exports_page.ExportsPage()
    page.set_run(_result(), "Run 1")
    with qtbot.waitSignal(page.report_written, timeout=30000):
        assert page.write_report(tmp_path)
    delete(page)  # as when its window closes
    assert all(worker.wait(30000) for worker in workers)
    qtbot.waitUntil(lambda: not exports_page._REPORTS, timeout=30000)
    assert (tmp_path / "calculation_report.md").is_file()


def test_the_page_can_go_while_the_report_is_written(qtbot, tmp_path, monkeypatch):
    """The page is deleted while the worker writes: the worker is no child
    of the page, ends and writes the report; no slot of the deleted page
    runs."""
    import threading

    from shiboken6 import delete
    from test_plot_workspace import _result

    from spacemissionstudio.gui import export_log, exports_page, feedback

    page_is_gone = threading.Event()  # not a time: a loaded runner took longer than it
    workers = _slow_report(monkeypatch, start=page_is_gone)
    monkeypatch.setattr(feedback, "show_toast", lambda *a, **k: None)
    logged = []
    monkeypatch.setattr(export_log, "record", lambda key, path: logged.append(key))
    page = exports_page.ExportsPage()
    page.set_run(_result(), "Run 1")
    assert page.write_report(tmp_path)
    qtbot.waitUntil(lambda: bool(workers), timeout=30000)
    delete(page)  # as when its window closes
    page_is_gone.set()
    assert all(worker.wait(30000) for worker in workers)
    qtbot.waitUntil(lambda: not exports_page._REPORTS, timeout=30000)
    assert (tmp_path / "calculation_report.md").is_file()
    assert logged == []
