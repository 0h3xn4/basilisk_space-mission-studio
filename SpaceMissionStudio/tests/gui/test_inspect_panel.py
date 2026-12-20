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

"""The debug run in the app (transparency R5, slices R5-07, -10, -13 to
-16, -20): Run › Debug run, its controls (Continue F5, Pause F6, Step F10,
Run to) and the Inspect panel (messages, states, watches, breakpoints)."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(autouse=True)
def _isolated_settings(tmp_path, monkeypatch):
    """Keep the kept breakpoints and the autosave away from the real home directory."""
    from PySide6.QtCore import QSettings

    from spacemissionstudio.gui import autosave, inspect_panel

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    path = str(tmp_path / "settings.ini")
    monkeypatch.setattr(inspect_panel, "_settings", lambda: QSettings(path, QSettings.Format.IniFormat))


def test_breakpoints_are_kept_per_scenario_file(tmp_path):
    """R5-13: the breakpoints of a scenario file come back for that file
    only; a saved entry that is not a breakpoint is left out."""
    from spacemissionstudio.engine import run_control as rc
    from spacemissionstudio.gui import inspect_panel as ip

    first, second = str(tmp_path / "a.json"), str(tmp_path / "b.json")
    kept = [rc.Breakpoint(kind="time", time_s=120.0), rc.Breakpoint(kind="event", event="eclipse_entry")]
    ip.save_breakpoints(first, kept)
    assert [b.to_dict() for b in ip.load_breakpoints(first)] == [b.to_dict() for b in kept]
    assert ip.load_breakpoints(second) == []
    ip._settings().setValue(ip.breakpoints_key(second), '[{"kind": "time"}, {"kind": "time", "time_s": 5.0}]')
    assert [b.time_s for b in ip.load_breakpoints(second)] == [5.0]
    ip.save_breakpoints(first, [])
    assert ip.load_breakpoints(first) == []


def test_payload_rows_one_row_per_value():
    """Payload fields become rows: one for each array element or nested field, with the unit."""
    from spacemissionstudio.gui.inspect_panel import payload_rows, value_text

    rows = payload_rows([{"name": "r_BN_N", "value": [1.0, 2.5, 3.0], "unit": "m"},
                         {"name": "inner", "fields": [{"name": "flag", "value": True, "unit": ""}]},
                         {"name": "big", "value": None, "note": "not read: 4,096 values"},
                         {"name": "dcm", "value": [[1.0, 0.0], [0.0, 1.0]], "unit": ""}])
    assert rows == [("r_BN_N[0]", "1", "m"), ("r_BN_N[1]", "2.5", "m"), ("r_BN_N[2]", "3", "m"),
                    ("inner.flag", "true", ""), ("big", "not read: 4,096 values", ""),
                    ("dcm[0]", "1, 0", ""), ("dcm[1]", "0, 1", "")]
    assert value_text(1.0 / 3.0) == "0.3333333333"


def test_the_panel_adds_switches_and_removes_breakpoints_before_a_run(qtbot, tmp_path):
    """R5-16: breakpoints are set before the run, each kept as it changes."""
    from spacemissionstudio.gui.inspect_panel import InspectPanel, load_breakpoints

    panel = InspectPanel()
    qtbot.addWidget(panel)
    scenario = str(tmp_path / "s.json")
    panel.set_scenario(scenario, ["sat-a", "sat-b"])
    assert panel.breakpoint_table.view.model().rowCount() == 0
    assert not panel.remove_button.isEnabled() and not panel.watch_button.isEnabled()
    assert "debug run" in panel.watch_button.toolTip().lower()  # an off control says why
    panel.kind_combo.setCurrentIndex(panel.kind_combo.findData("time"))
    panel.time_field.setValue(600.0)
    panel.add_button.click()
    panel.kind_combo.setCurrentIndex(panel.kind_combo.findData("event"))
    panel.event_combo.setCurrentIndex(panel.event_combo.findData("pass_start"))
    panel.event_spacecraft_combo.setCurrentIndex(panel.event_spacecraft_combo.findData("sat-b"))
    panel.add_button.click()
    panel.kind_combo.setCurrentIndex(panel.kind_combo.findData("condition"))
    panel.add_button.click()  # no watched field: refused with the reason
    assert "watched field" in panel.breakpoint_problem.text()
    kept = load_breakpoints(scenario)
    assert [(b.kind, b.time_s, b.event, b.spacecraft) for b in kept] == [
        ("time", 600.0, "", ""), ("event", 0.0, "pass_start", "sat-b")]
    assert [b.number for b in panel.breakpoints()] == [1, 2]
    assert panel.breakpoint_table.view.model().rowCount() == 2
    panel.breakpoint_table.view.selectRow(0)
    panel.toggle_button.click()
    assert [b.enabled for b in load_breakpoints(scenario)] == [False, True]
    panel.breakpoint_table.view.selectRow(1)
    panel.remove_button.click()
    assert [b.kind for b in load_breakpoints(scenario)] == ["time"]
    # Another panel (the next session) finds them for the same file.
    again = InspectPanel()
    qtbot.addWidget(again)
    again.set_scenario(scenario, [])
    assert [b.time_s for b in again.breakpoints()] == [600.0]
    session = again.new_session()
    assert [b.time_s for b in session.breakpoints()] == [600.0]


def test_the_watch_plot_draws_its_series(qtbot):
    """R5-10: the watches over time, one colour each, with a legend."""
    import numpy as np

    from spacemissionstudio.gui.inspect_panel import WatchPlot

    plot = WatchPlot()
    qtbot.addWidget(plot)
    plot.resize(480, 200)
    assert "No watched field" in plot.text()
    t = np.linspace(0.0, 60.0, 61)
    plot.set_series([("a/m/x[0]", "m", t, np.sin(t)), ("a/m/y", "", t[:1], np.zeros(1)), ("b/m/z", "m", (), ())])
    assert plot.text().startswith("a/m/x[0]: 61 values, last ")
    image = plot.grab().toImage()  # it paints without an error
    assert image.width() == 480


def test_stop_text_says_where_and_why():
    """The stop line gives the mission time, the UTC and the reason of the stop."""
    from spacemissionstudio.engine import run_control as rc
    from spacemissionstudio.gui.inspect_panel import stop_text

    stop = rc.Stop(reason=rc.START, t_s=0.0, utc="2026-01-01T00:00:00.000Z", detail="", step=1)
    assert stop_text(stop) == "Paused at t = 0.000 s (2026-01-01T00:00:00.000Z): at the start of the run."
    stop = rc.Stop(reason=rc.BREAKPOINT, t_s=1234.5, utc="", detail="breakpoint 2: at t = 1,200 s", step=9)
    assert stop_text(stop) == "Paused at t = 1,234.500 s: breakpoint 2: at t = 1,200 s."


@pytest.fixture
def window(qtbot, monkeypatch):
    """A main window with template 06 open."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATES / "06_attitude_pointing_basic.json")
    return w


def test_debug_run_is_a_run_mode_with_its_controls(window):
    """R5-14: Debug run beside Run; Continue F5, Pause F6, Step F10 and Run
    to, off with the reason while no debug run goes; the Run page shows
    them and the Inspect panel in this mode."""
    commands = {command.id: command for command in window.commands}
    assert [a.data() for a in window.run_mode_group.actions()][-1] == "debug"
    for command_id, keys in (("run.debug.continue", "F5"), ("run.debug.pause", "F6"), ("run.debug.step", "F10"),
                             ("run.debug.run_to", "")):
        action = commands[command_id].action
        assert action.shortcut().toString() == keys
        assert not action.isEnabled() and "No debug run" in action.toolTip()
    window.set_run_mode("debug")
    assert window.run_mode_button.text().startswith("Debug run")
    assert window.run_page.stack.currentWidget() is window.run_page.pages["debug"]
    assert set(window.run_page.debug_buttons) == {"run.debug.continue", "run.debug.pause", "run.debug.step",
                                                  "run.debug.run_to"}
    assert "stopped at its start" in window.run_page.mode_label.text()
    window.run_page.run_to_combo.setCurrentIndex(window.run_page.run_to_combo.findData("event"))
    assert window.run_page.run_to_choice() == ("event", 0.0)


@pytest.mark.requires_basilisk
def test_a_debug_run_stops_steps_inspects_and_ends(window, qtbot, monkeypatch):
    """R5-07, -14, -15: the run stops at its start; the panel lists the
    messages and the states; Step runs one task step; a watch fills while
    it runs; Continue runs it to its end, shown like any run."""
    from spacemissionstudio import api
    from spacemissionstudio.engine.watch_probe import WatchField

    scenario = api.load(api.template("06_attitude_pointing_basic"))
    scenario.sim_settings.duration_days = 0.002  # [day]
    monkeypatch.setattr(window.scenario_editor, "to_scenario", lambda: scenario)
    monkeypatch.setattr(window, "_confirm_not_flyable", lambda: True)
    window.set_run_mode("debug")
    panel = window.run_page.inspect_panel
    window.run_action.trigger()
    qtbot.waitUntil(lambda: panel.stop_label.text().startswith("Paused at t = 0.000 s"), timeout=120000)  # [ms]
    commands = {command.id: command.action for command in window.commands}
    assert commands["run.debug.step"].isEnabled() and not commands["run.debug.pause"].isEnabled()
    qtbot.waitUntil(lambda: panel.message_table.view.model().rowCount() > 0, timeout=30000)  # [ms]
    qtbot.waitUntil(lambda: bool(panel.state_sheets), timeout=30000)  # [ms]
    assert "position r_BN_N x" in panel.state_sheets[0].text()
    module = next(m["module"] for m in panel._messages if m["message"] == "scStateOutMsg" and m["linked"])
    panel.add_watch(WatchField(module, "scStateOutMsg", "r_BN_N", 0))
    commands["run.debug.step"].trigger()
    qtbot.waitUntil(lambda: "one task step done" in panel.stop_label.text(), timeout=30000)  # [ms]
    step_s = scenario.sim_settings.dynamics_task_rate_s
    assert f"t = {step_s:,.3f} s" in panel.stop_label.text()
    window.run_page.run_to_combo.setCurrentIndex(window.run_page.run_to_combo.findData("time"))
    window.run_page.run_to_time.setValue(60.0)  # [s]
    commands["run.debug.run_to"].trigger()
    qtbot.waitUntil(lambda: panel.stop_label.text().startswith("Paused at t = 60.000 s"), timeout=30000)  # [ms]
    t, values = window._debug_session.samples.get(f"{module}/scStateOutMsg/r_BN_N[0]")
    assert len(t) >= 2 and t[-1] == pytest.approx(60.0)
    # R5-19: set a state while paused; the edit is said and kept in the run's provenance.
    panel.state_combo.setCurrentIndex(panel.state_combo.findText("body rate omega_BN_B"))
    panel.state_axis_combo.setCurrentIndex(2)
    panel.state_value.setValue(0.01)  # [rad/s]
    assert panel.state_value.suffix().strip() == "rad/s" and panel.set_state_button.isEnabled()
    panel.set_state_button.click()
    qtbot.waitUntil(lambda: panel.edit_label.text().startswith("Set "), timeout=30000)  # [ms]
    assert "omega_BN_B[2]" in panel.edit_label.text() and "to 0.01 rad/s" in panel.edit_label.text()
    commands["run.debug.continue"].trigger()
    qtbot.waitUntil(lambda: not window._running and not window.run_end_pending, timeout=120000)  # [ms]
    assert window._debug_session is None and not commands["run.debug.step"].isEnabled()
    assert panel.stop_label.text().endswith("The debug run ended.")
    assert window._run_modes[max(window._run_modes)] == "Debug run"
    assert panel.watch_table.view.model().rowCount() == 1  # the watch and its values stay
    edits = max(window.run_history.runs, key=lambda r: r.number).result.provenance.debug_edits
    assert [(e["kind"], e["index"], e["new"]) for e in edits] == [("state", 2, 0.01)]
