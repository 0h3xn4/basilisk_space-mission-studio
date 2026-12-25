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

"""The four command-line features the app had no path to (the owner: no
feature hidden; ``docs/reference/feature-access.md``), followed end to end
in the app, each with the command line's own numbers (decisions FA-11 to
FA-14):

- Results › Compare › Export JSON... and File › Export run comparison...
  write the bytes ``compare --out`` writes;
- Scenario › Environment shows the space-weather file ``spaceweather-resolve``
  names (Tools › Space-weather file of the run);
- Tools › Link budget at a geometry... gives ``link-budget``'s figures and,
  with Show calculation, its ``--explain`` traces;
- Exports › Reproduce a bundle... prints ``reproduce``'s lines, asks before
  a bundle's script blocks run, cancels, and compares the two runs.
"""

import contextlib
import io
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import cli

pytestmark = pytest.mark.requires_gui

_TEMPLATE_19 = "19_sun_pointing_comms_link.json"
_TEMPLATE_23 = "23_starter_complete_small_satellite.json"


def _cli(argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        status = cli.main(argv)
    return status, out.getvalue()


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    """The main window in a home of its own (its run store too), at 1280 x 720."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(1280, 720)
    w.show()
    yield w
    if w._reproduction is not None:
        w._reproduction.request_cancel()
        w._reproduction.wait()
    w.close_own_windows()


def _open(window, qapp, name):
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    assert window.open_path(TEMPLATES_DIR / name)
    qapp.processEvents()


# -- the run comparison as JSON (compare --out, FA-11) -------------------------------------------------------------

def _store_with_two_runs(root: Path):
    from spacemissionstudio.engine import run_store
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    t = np.arange(0.0, 3600.0, 60.0)  # [s]
    for number, mass in ((1, 10.0), (2, 12.5)):  # [kg]
        result = ResultSet("demo")
        result.add(TimeSeries("sat.position_N", t, ("x", "y", "z"), np.full((t.size, 3), 7.0e6 + number), "m"))
        access = np.zeros(t.size)
        access[10:10 + 10 * number] = 1.0
        result.add(TimeSeries("gs.access_to_sat.has_access", t, ("has_access",), access))
        scenario = {"name": "demo", "epoch_utc": "2030-01-01T00:00:00", "spacecraft": [{"dry_mass_kg": mass}]}
        run_store.save(root, number, scenario, result, "2030-01-01T00:00:00", datetime(2026, 11, 29, 9, number))


def test_compare_export_writes_what_compare_out_writes(qtbot, tmp_path, monkeypatch, reported):
    """Two saved runs ticked in Results › Compare: Export JSON... writes,
    in a worker, the same bytes as ``compare 1 2 --out``; with one or
    three ticked it is off and says why; the export is logged for Exports ›
    Exports."""
    from spacemissionstudio.gui import export_log
    from spacemissionstudio.gui.compare_widget import CompareWidget
    from spacemissionstudio.gui.run_history import RunHistory

    store = tmp_path / "runs"
    _store_with_two_runs(store)
    status, _out = _cli(["compare", "1", "2", "--store", str(store), "--out", str(tmp_path / "cli.json")])
    assert status == 0
    history = RunHistory(store_root=store)
    widget = CompareWidget()
    qtbot.addWidget(widget)
    widget.set_runs(history.runs, history.runs[-1], None, store)
    assert [r.number for r in widget.checked_runs()] == [1, 2]
    assert widget.export_button.isEnabled() and widget.export_unavailable() == ""
    asked = []
    monkeypatch.setattr("PySide6.QtWidgets.QFileDialog.getSaveFileName",
                        lambda *a, **k: asked.append(a[1:3]) or (str(tmp_path / "app.json"), ""))
    widget.export_button.click()
    widget.wait_for_export()
    qtbot.waitUntil(lambda: widget._export_worker is None)
    assert asked == [("Export the run comparison as JSON", "comparison_run_1_run_2.json")]
    assert (tmp_path / "app.json").read_bytes() == (tmp_path / "cli.json").read_bytes()
    record = json.loads((tmp_path / "app.json").read_text(encoding="utf-8"))
    assert record["a"] == "run 1" and record["b"] == "run 2" and record["provenance"].keys() == {"a", "b"}
    assert export_log.last("comparison_json")[1] == str(tmp_path / "app.json")
    assert any("Exported the run comparison" in message and kind == "success" for message, kind in reported)
    widget.set_checked([2])
    assert not widget.export_button.isEnabled() and "1 run(s) are ticked" in widget.export_button.toolTip()


def test_the_file_command_shows_compare_and_exports(window, qapp, monkeypatch, tmp_path):
    """File › Export run comparison... shows Results › Compare and does its
    Export JSON...; the Exports row opens Compare too."""
    from spacemissionstudio.gui.exports_page import EXPORTS

    _open(window, qapp, _TEMPLATE_23)
    asked = []
    monkeypatch.setattr("PySide6.QtWidgets.QFileDialog.getSaveFileName", lambda *a, **k: asked.append(a) or ("", ""))
    window.commands.action("file.export_comparison").trigger()
    qapp.processEvents()
    assert window.current_view() is window.compare_widget
    assert asked == []  # no two runs: it says why instead of asking for a file
    row = next(e for e in EXPORTS if e.key == "comparison_json")
    assert row.name == "Run comparison" and row.made_in == "Results › Compare › Export JSON..."
    window.show_view(window.exports_page)
    table = window.exports_page.table
    table.view.activated.emit(table.proxy.index([e.key for e in EXPORTS].index("comparison_json"), 0))
    assert window.current_view() is window.compare_widget


# -- the space-weather file of the run (spaceweather-resolve, FA-12) -----------------------------------------------

def test_the_environment_page_names_the_file_spaceweather_resolve_names(window, qapp, tmp_path):
    """Tools › Space-weather file of the run shows Scenario › Environment;
    beside the source it names the file ``spaceweather-resolve`` names,
    with its days, the data file and the resolver's notes, found in a
    worker; a change of the source finds it again, and an atmosphere
    without space weather says that the run reads none."""
    _open(window, qapp, _TEMPLATE_23)
    path = tmp_path / "s.json"
    window.scenario_editor.to_scenario().save(path)
    status, out = _cli(["spaceweather-resolve", str(path)])
    assert status == 0
    lines = out.splitlines()
    resolved = Path(next(line for line in lines if line.startswith("Resolved to: ")).partition(": ")[2])
    data_file = Path(next(line for line in lines if line.startswith("From real data: ")).partition(": ")[2])
    warnings = [line.partition("warning: ")[2] for line in lines if line.startswith("  warning: ")]

    window.commands.action("tools.space_weather_file").trigger()
    qapp.processEvents()
    editor = window.scenario_editor
    assert editor.page_tree.current_page() is editor.environment_page
    view = editor._environment_form.space_weather_file
    assert view.isVisible()
    view.wait()
    assert view.resolution.path == resolved and view.resolution.problems == []
    assert view.sheet.value("File the run reads") == resolved.name
    assert view.sheet.value("Made from") == data_file.name
    days = view.sheet.value("Its days")
    rows = resolved.read_text(encoding="utf-8").splitlines()
    assert days == f"{rows[1].split(',')[0]} to {rows[-1].split(',')[0]}"
    assert [note for note in view.resolution.notes if note in warnings] == warnings

    form = editor._environment_form
    form.atmosphere_model_combo.setCurrentIndex(1)  # Exponential
    assert view.busy  # found again 250 ms after the change, not at once
    view.wait()
    assert view.resolution.rows == [] and "reads no space-weather file" in view.notes.text()


# -- the link budget at a geometry (link-budget, FA-13) ------------------------------------------------------------

def _explain_blocks(out: str) -> list[str]:
    text = out.partition("How each figure was computed:\n")[2]
    return [block.strip("\n") for block in text.split("\n\n") if block.strip()]


@pytest.mark.parametrize("from_orbit", [False, True], ids=["range given", "range from the orbit"])
def test_the_link_budget_window_gives_link_budgets_numbers(window, qapp, qtbot, tmp_path, from_orbit):
    """Tools › Link budget at a geometry...: the figures and the verdict of
    ``link-budget`` at the same range (or the orbit's slant range at the
    elevation), elevation and pointing error; Show calculation opens the
    Calculation panel with the margin first and every trace ``--explain``
    prints, the same but for where the app's inputs come from."""
    from spacemissionstudio.engine import link_budget
    from spacemissionstudio.gui.link_budget_window import GUI_INPUTS

    _open(window, qapp, _TEMPLATE_19)
    path = tmp_path / "s.json"
    window.scenario_editor.to_scenario().save(path)
    argv = ["link-budget", str(path), "--spacecraft", "leo-comms-1", "--station", "berlin-gs",
            "--elevation-deg", "12.5", "--pointing-deg", "3.25", "--explain"]
    if not from_orbit:
        argv += ["--range-km", "1850.5"]
    status, out = _cli(argv)
    assert status == 0

    window.commands.action("tools.link_budget").trigger()
    lb = window._link_budget_window
    assert lb is not None and lb.isVisible()
    lb.set_geometry("leo-comms-1", "berlin-gs", None if from_orbit else 1850.5, 12.5, 3.25)
    if from_orbit:
        lb.from_orbit_check.setChecked(True)
        qtbot.waitUntil(lambda: not lb._timer.isActive(), timeout=2000)  # computed 250 ms after the edit
    lines = out.splitlines()
    assert lb.sheet.title_label.text() == lines[0].rstrip(":")
    printed = [line for line in lines[1:] if line.startswith("  ") and line.strip()][:len(lb.sheet.rows)]
    for (name, value, unit), line in zip(lb.sheet.rows, printed):
        assert line.split()[-2:] == [value, f"[{unit}]"] and line.strip().startswith(name)
    verdict = next(line for line in lines if line.startswith("The link "))
    assert lb.verdict.text() == verdict.partition(" (")[0] + " (required margin " + \
        verdict.partition("required margin ")[2].partition(",")[0] + ")"

    shown = []
    lb.calculation_requested.connect(shown.append)
    lb.calculation_button.click()
    traces = shown[0].traces
    assert traces[0].quantity == "Link margin"
    cli_sources = {GUI_INPUTS[key]: link_budget.CLI_INPUTS[key]
                   for key in ("range_source", "elevation_source", "pointing_source")}

    def as_cli(trace):
        text = "\n".join(trace.text())
        for app_source, cli_source in cli_sources.items():
            text = text.replace(app_source, cli_source)
        return text

    blocks = _explain_blocks(out)
    assert sorted(as_cli(trace) for trace in traces) == sorted(blocks)
    assert window.calculation_panel.isVisibleTo(window)  # the main window opened the panel


def test_the_dashboards_what_if_opens_the_window_at_its_geometry(window, qapp):
    """Results › Dashboard › What if... opens the window at the time
    cursor's range, elevation and pointing error (rounded to the fields'
    steps)."""
    _open(window, qapp, _TEMPLATE_19)
    window.on_link_budget_what_if({"spacecraft": "leo-comms-1", "station": "berlin-gs", "range_km": 1275.5901,
                                   "elevation_deg": 21.115384, "pointing_deg": 4.0368})
    lb = window._link_budget_window
    assert lb.inputs() == {"spacecraft": "leo-comms-1", "station": "berlin-gs", "range_km": 1275.6,
                           "elevation_deg": 21.12, "pointing_deg": 4.04}
    assert lb.budget is not None and lb.budget.range_m == pytest.approx(1275.6e3)
    assert window.mission_dashboard_widget.what_if_button.text() == "What if..."


def test_the_window_says_why_there_is_no_budget(window, qapp):
    """A scenario with no RF link: no budget, the reason in a note, Show
    calculation off; the orbit's slant range is off, with its reason, for
    an orbit not given as classical elements."""
    _open(window, qapp, _TEMPLATE_19)
    lb = window.on_link_budget()
    assert lb.budget is not None and lb.calculation_button.isEnabled()
    scenario = window.scenario_editor.to_scenario()
    for sc in scenario.spacecraft:
        sc.rf_link = None
    lb.set_scenario(scenario)
    assert lb.budget is None and "RF link" in lb.problems.text()
    assert not lb.calculation_button.isEnabled()
    lb.set_scenario(None)
    assert "No scenario that validates" in lb.problems.text()


# -- Reproduce a bundle... (reproduce, FA-14) ----------------------------------------------------------------------

def _bundle(tmp_path: Path, script: bool = False, days: float = 0.01) -> Path:
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SimSettings, SpacecraftConfig
    from spacemissionstudio.schema.command import Command

    scenario = Scenario(name="bundle test", epoch_utc="2030-01-01T00:00:00",
                        gravity=GravityConfig(central_body="earth", central_body_degree=0),
                        sim_settings=SimSettings(duration_days=days),  # [day]
                        spacecraft=[SpacecraftConfig(name="sat-1", orbit=OrbitIC(
                            type="cartesian", position_km=[6778.0, 0.0, 0.0], velocity_km_s=[0.0, 7.67, 0.0]))])
    if script:
        scenario.mission_sequence = [
            Command(kind="script_block", label="Note the start", params={"code": "x = 1"}),
            Command(kind="propagate", params={"duration_days": 0.005})]
    path = tmp_path / "s.json"
    scenario.save(path)
    bundle = tmp_path / "bundle"
    argv = ["run", str(path), "--out-dir", str(bundle), "--bundle"] + (["--allow-scripts"] if script else [])
    assert _cli(argv)[0] == 0
    return bundle


def _wait_reproduced(window, qtbot):
    qtbot.waitUntil(lambda: window._reproduction is None, timeout=300_000)


@pytest.mark.requires_basilisk
def test_reproduce_a_bundle_prints_reproduces_lines_and_compares_the_runs(window, qapp, qtbot, tmp_path, monkeypatch,
                                                                         reported):
    """Exports › Reproduce a bundle... (its header button, the File menu,
    the palette): the folder chosen, the bundle checked and run again in
    workers with the progress strip; the report has the lines
    ``reproduce`` prints; the new run is kept (Run › History) and Results ›
    Compare shows it beside the bundle's run, the bundle the base."""
    _open(window, qapp, _TEMPLATE_23)
    bundle = _bundle(tmp_path)
    status, out = _cli(["reproduce", str(bundle), "--out-dir", str(tmp_path / "again")])
    assert status == 0
    cli_lines = out.splitlines()[1:]

    from PySide6.QtWidgets import QToolButton

    header = window.shell.page("reports").header
    assert any(button.defaultAction() is window.reproduce_bundle_action
               for button in header.findChildren(QToolButton))
    asked = []
    monkeypatch.setattr("PySide6.QtWidgets.QFileDialog.getExistingDirectory",
                        lambda *a, **k: asked.append(a[1]) or str(bundle))
    window.commands.action("file.reproduce_bundle").trigger()
    assert asked == ["Reproduce a bundle (choose the bundle's folder)"]
    assert window._reproduction is not None and window.commands.action("run.cancel").isEnabled()
    assert not window.commands.action("file.reproduce_bundle").isEnabled()
    _wait_reproduced(window, qtbot)
    qapp.processEvents()

    compare = window.compare_widget
    assert window.current_view() is compare
    report = compare.reproduction_text()
    assert cli_lines[0].startswith("REPRODUCED:")
    for line in cli_lines:
        verdict, _colon, rest = line.strip().partition(": ")
        assert (line.strip() in report) or (verdict in report and rest in report), line
    runs = compare.checked_runs()
    assert [r.name for r in runs][0] == f"Bundle {bundle.name}" and len(runs) == 2
    new = runs[1]
    assert new in window.run_history.runs and window._run_modes[new.number] == "Reproduction"
    assert compare.summary_table.header_text(2) == "Bundle (base)"
    assert any(f"Bundle {bundle.name}: REPRODUCED" in message and kind == "success" for message, kind in reported)
    assert window.commands.action("file.reproduce_bundle").isEnabled()
    compare.run_list.setCurrentRow(next(i for i in range(compare.run_list.count())
                                        if compare.run_list.item(i).text().startswith("Bundle")))
    assert not compare.delete_button.isEnabled()  # the bundle's run stays in its folder


@pytest.mark.requires_basilisk
def test_a_bundle_that_does_not_check_out_is_refused_before_it_runs(window, qapp, qtbot, tmp_path):
    """A folder without bundle.json, or a copy whose SHA-256 changed: the
    check refuses it, nothing runs, the reason is in the Log."""
    _open(window, qapp, _TEMPLATE_23)
    before = len(window.run_history.runs)
    assert window.reproduce_bundle(tmp_path)
    _wait_reproduced(window, qtbot)
    assert len(window.run_history.runs) == before
    assert any("no bundle.json" in text for text in window.run_problems)


_CANCEL_WAIT_S = 60  # [s] the longest the run waits at its first checkpoint for the window's Cancel


def _cancel_when_building(window, monkeypatch) -> None:
    """Run › Cancel run is pressed when the progress strip says "Building",
    and the run waits at its first checkpoint until it has been.

    The worker sends "Building" to the window as a queued signal. Basilisk
    holds the interpreter for each chunk it runs, and the first chunk (the
    simulation's set-up) takes most of a second, so the window handles
    "Building" only after it; the rest of a 0.1-day run then takes about
    10 ms. Without the wait, Cancel landed before the end only when the
    window answered within those milliseconds: after the windows of
    ``test_shell_chrome.py`` it answered later and the run was kept. The
    run checks for Cancel right after each chunk's progress
    (``SimulationService.run_live``), so it stops there, at a real
    checkpoint, whenever the window answers."""
    import threading

    from spacemissionstudio.gui import reproduce_bundle

    pressed = threading.Event()
    progress = reproduce_bundle._RunWorker._progress

    def progress_then_wait(worker, partial, fraction):
        progress(worker, partial, fraction)
        pressed.wait(_CANCEL_WAIT_S)

    def press(text):
        if text.startswith("Building") and not pressed.is_set():
            window.commands.action("run.cancel").trigger()
            pressed.set()

    monkeypatch.setattr(reproduce_bundle._RunWorker, "_progress", progress_then_wait)
    window._reproduction.phase.connect(press)


def _cancel_a_reproduction(window, qapp, qtbot, tmp_path, monkeypatch, busy_s: float = 0.0) -> int:
    """A bundle's reproduction cancelled when it says "Building"; the window
    busy for ``busy_s`` once the run's worker has started. Returns the
    number of runs kept before it."""
    import time

    from spacemissionstudio.gui import reproduce_bundle

    _open(window, qapp, _TEMPLATE_23)
    bundle = _bundle(tmp_path, days=0.1)
    if busy_s:
        checked = reproduce_bundle.BundleReproduction._on_checked

        def checked_then_busy(job, result):
            checked(job, result)  # starts the run's worker
            time.sleep(busy_s)  # the window answers nothing meanwhile

        monkeypatch.setattr(reproduce_bundle.BundleReproduction, "_on_checked", checked_then_busy)
    before = len(window.run_history.runs)
    assert window.reproduce_bundle(bundle)
    _cancel_when_building(window, monkeypatch)
    _wait_reproduced(window, qtbot)
    return before


@pytest.mark.requires_basilisk
def test_cancel_stops_the_reproduction_and_keeps_nothing(window, qapp, qtbot, tmp_path, monkeypatch):
    """Run › Cancel run (Esc) during the run: it stops at the next
    checkpoint; no run is kept and no report shown."""
    before = _cancel_a_reproduction(window, qapp, qtbot, tmp_path, monkeypatch)
    assert len(window.run_history.runs) == before
    assert window.compare_widget.reproduction_text() == ""
    assert not window.commands.action("run.cancel").isEnabled()


@pytest.mark.requires_basilisk
def test_cancel_stops_the_reproduction_when_the_window_answers_late(window, qapp, qtbot, tmp_path, monkeypatch):
    """The test above does not depend on how soon the window handles the
    worker's signals: with the window busy for 2 s once the run has
    started (longer than the whole run), Cancel still stops it and nothing
    is kept. Without the wait of :func:`_cancel_when_building` the run
    ended first and was kept, as the test above failed after
    ``test_shell_chrome.py``."""
    before = _cancel_a_reproduction(window, qapp, qtbot, tmp_path, monkeypatch, busy_s=2.0)
    assert len(window.run_history.runs) == before
    assert window.compare_widget.reproduction_text() == ""


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("allowed", [False, True], ids=["No", "Yes"])
def test_a_bundles_script_blocks_run_only_after_the_consent_dialog(window, qapp, qtbot, tmp_path, monkeypatch,
                                                                    allowed):
    """A bundle whose scenario has a script block: the dialog says that the
    bundle's scripts run, with the code (Show Details); No runs nothing,
    Yes reproduces it (``reproduce --allow-scripts``)."""
    from PySide6.QtWidgets import QMessageBox

    _open(window, qapp, _TEMPLATE_23)
    bundle = _bundle(tmp_path, script=True)
    asked = []

    def answer(box):
        asked.append((box.windowTitle(), box.text(), box.detailedText()))
        return QMessageBox.StandardButton.Yes if allowed else QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "exec", answer)
    before = len(window.run_history.runs)
    assert window.reproduce_bundle(bundle)
    _wait_reproduced(window, qtbot)
    title, text, details = asked[0]
    assert title == "Run the bundle's script blocks?" and text.startswith("The bundle's scenario has 1 script block")
    assert "x = 1" in details
    assert len(window.run_history.runs) == before + (1 if allowed else 0)
    if allowed:
        assert window.compare_widget.reproduction_text().startswith("REPRODUCED")
