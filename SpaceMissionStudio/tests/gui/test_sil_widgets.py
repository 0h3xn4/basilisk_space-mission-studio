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

"""Running the flight software in the loop (SRS-F-19): the Run SIL
dialog's consent (the program's path and SHA-256, confirmed again for
every new program), the Flight Software page during a run, and the
comparison panel."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import pytest

from spacemissionstudio.gui.widgets import layout_item_widgets

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_LAYOUT = {"itemsize": 16, "fields": [{"name": "torque", "offset": 0, "shape": [2], "kind": "<f8"}]}


def _program(tmp_path, name="fsw_host"):
    path = tmp_path / name
    path.write_bytes(b"#!/bin/sh\nexit 0\n")
    path.chmod(0o755)
    return path


def _report(missing=False):
    from spacemissionstudio.sil.contract import PortSpec
    from spacemissionstudio.sil.report import Comparator, SilReport, timing_summary

    port = PortSpec("rw_torqueOutMsg", "Demo", 16, "0" * 16)
    comparator = Comparator([port], [], {"Demo": _LAYOUT}, expected_steps=3)
    for t in (0.0, 1.0, 2.0):
        comparator.add(t, [None if missing else struct.pack("<2d", 1.0 + t, 0.5)], [struct.pack("<2d", 1.0, 0.5)])
    report = SilReport(spacecraft="sat-1", binary="/opt/fsw/fsw_host", binary_sha256="a" * 64, fsw_name="sat-1",
                       fsw_config_digest="1" * 64, scenario_config_digest="1" * 64, contract_version=1,
                       rate_ns=1_000_000_000, address_kind="unix", round_trip=timing_summary([200_000, 400_000]),
                       execution=timing_summary([5_000, 6_000]), completed=True)
    comparator.finish(report)
    report.steps = 3
    return report


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_the_dialog_shows_the_programs_hash_and_needs_consent_for_each_program(qtbot, tmp_path):
    """Run SIL stays off until the program exists, is executable and the
    user ticks the consent; a different program clears the consent. The
    options carry the hash the user saw, and the deadline."""
    from spacemissionstudio.gui.sil_dialog import SilRunDialog

    export = tmp_path / "export"
    (export / "build").mkdir(parents=True)
    program = _program(export / "build")
    dialog = SilRunDialog("sat-1", export)
    qtbot.addWidget(dialog)
    assert dialog.path_edit.text() == str(program)  # the export's own build found
    assert dialog.hash_label.text() == hashlib.sha256(program.read_bytes()).hexdigest()
    assert not dialog.run_button.isEnabled()
    dialog.consent_check.setChecked(True)
    assert dialog.run_button.isEnabled()
    plain = tmp_path / "notes.txt"
    plain.write_text("not a program")
    dialog.path_edit.setText(str(plain))
    assert not dialog.consent_check.isChecked() and not dialog.run_button.isEnabled()
    assert "not executable" in dialog.problem_label.text()
    other = _program(tmp_path, "fsw_adapter_host")
    dialog.path_edit.setText(str(other))
    dialog.consent_check.setChecked(True)
    dialog.deadline_spin.setValue(2.5)  # [ms]
    options = dialog.to_options()
    assert options.binary == str(other.resolve()) and options.expected_sha256 == dialog.hash_label.text()
    assert options.timeouts.deadline_s == pytest.approx(2.5e-3) and options.transport == "auto"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_a_program_the_app_built_runs_without_the_tick_and_another_still_needs_it(qtbot, tmp_path, monkeypatch):
    """A program of the app's own build, with the SHA-256 of its build
    record, needs no tick and the form says so (slice FIL-08, FA8-5); the
    same file with another hash in the record, or a program outside the
    app's folder, needs the tick again."""
    from spacemissionstudio.gui.sil_dialog import SilRunDialog

    root = tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.compilers.data_dir", lambda: root)
    build = root / "projects" / "att-1234abcd" / "builds" / "k1"
    build.mkdir(parents=True)
    program = _program(build, "fsw_adapter_host")
    record = {"succeeded": True, "programs": {"fsw_adapter_host": {
        "path": "fsw_adapter_host", "sha256": hashlib.sha256(program.read_bytes()).hexdigest()}}}
    (build / "build.json").write_text(json.dumps(record), encoding="utf-8")
    dialog = SilRunDialog("sat-1", None)
    qtbot.addWidget(dialog)
    dialog.path_edit.setText(str(program))
    assert dialog.run_button.isEnabled() and dialog.consented() and dialog.refusal() == ""
    assert dialog.consent_check.isHidden() and not dialog.app_built_label.isHidden()
    record["programs"]["fsw_adapter_host"]["sha256"] = "0" * 64  # the file is not the one the app built
    (build / "build.json").write_text(json.dumps(record), encoding="utf-8")
    dialog.path_edit.setText("")
    dialog.path_edit.setText(str(program))
    assert not dialog.run_button.isEnabled() and not dialog.consent_check.isHidden()
    dialog.path_edit.setText(str(_program(tmp_path, "fsw_adapter_host")))
    assert not dialog.run_button.isEnabled() and dialog.app_built_label.isHidden()


def test_the_tab_shows_the_run_in_the_loop_and_its_report(qtbot):
    """The cards have no Run SIL... of their own: SIL starts from Run in SIL
    mode (docs/ux-audit.md U-18), and the page says so. While a SIL run is
    in progress its spacecraft's card says so; the report comes back into
    the comparison panel and the card shows its export status again."""
    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(next(_TEMPLATES.glob("06_*.json")))
    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._refresh()
    card = widget.card("sat-1")
    assert not hasattr(card, "sil_button") and not hasattr(widget, "sil_requested")
    assert "SIL beside Run" in widget.sil_hint.text()
    widget.set_sil_running("sat-1")
    assert card.badge.text() == "In the loop..."
    widget.show_sil_report(_report())
    assert card.badge.text() != "In the loop..." and widget.comparison.report is not None


def test_the_comparison_panel_shows_the_numbers_and_saves_the_report(qtbot, tmp_path):
    """Tiles for steps, drops, the largest residual and timing; the signal
    table sorted by the largest residual, never-written outputs marked; the
    program's output; Save report writes the JSON and the residual CSV."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget

    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    assert not panel.save_button.isEnabled() and panel.title_label.text() == "No SIL run yet"
    report = _report()
    report.log_tail = "fsw_host: connected\n"
    panel.show_report(report)
    tiles = [tile for tile in layout_item_widgets(panel.tiles_row) if tile is not None]
    texts = [label.text() for tile in tiles for label in tile.findChildren(type(panel.title_label))]
    assert "3" in texts and "Max |residual|" in texts and "Round trip p99" in texts
    assert "2" in texts and "rw_torqueOutMsg.torque[0]" in texts  # the worst signal named: the signals' units differ
    assert panel.table.item(0, 0).text() == "rw_torqueOutMsg.torque[0]" and panel.table.item(0, 2).text() == "2"
    assert panel.table.rowCount() == 2 and panel.log_view.toPlainText() == "fsw_host: connected\n"
    assert panel.title_label.text() == "sat-1 in the loop with fsw_host"
    panel.choose_report_path = lambda: tmp_path / "sil.json"
    panel.save_button.click()
    assert json.loads((tmp_path / "sil.json").read_text())["steps"] == 3
    assert (tmp_path / "sil.residuals.csv").read_text().startswith("time_s,")
    panel.show_report(_report(missing=True), failure="the flight software did not answer for 10 s")
    assert panel.table.item(0, 2).text() == "not written"
    assert panel.status_label.text().startswith("Stopped: the flight software did not answer")
    panel.show_report(None)
    assert panel.table.rowCount() == 0 and not panel.views.isVisibleTo(panel)


def test_the_mouse_wheel_changes_nothing_on_the_comparison_panel(qtbot, qapp):
    """With a report shown, scrolling over the panel's tabs and boxes
    changes no view (the app-wide no-wheel rule)."""
    from test_wheel_in_dialogs import _changed_by_wheel

    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget

    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    panel.show_report(_report())
    panel.resize(1000, 800)  # [px]
    panel.show()
    qtbot.waitExposed(panel)
    changed, count = _changed_by_wheel(panel, qapp)
    assert count > 0 and not changed, changed


def test_the_comparison_table_shows_each_signals_unit(qtbot):
    """The Unit column (Phase 8a): each signal's, as Basilisk's header
    writes it, "-" where it gives none; the tile names the worst signal
    with its unit."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget

    report = _report()
    report.signals[0].unit = "Nm"
    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    panel.show_report(report)
    header = [panel.table.horizontalHeaderItem(i).text() for i in range(panel.table.columnCount())]
    assert header[-1] == "Unit"
    units = {panel.table.item(row, 0).text(): panel.table.item(row, len(header) - 1).text()
             for row in range(panel.table.rowCount())}
    assert units[report.signals[0].name] == "Nm" and set(units.values()) <= {"Nm", "-"}
    tiles = [tile for tile in layout_item_widgets(panel.tiles_row) if tile is not None]
    texts = [label.text() for tile in tiles for label in tile.findChildren(type(panel.title_label))]
    assert "2 Nm" in texts and report.signals[0].name in texts


def test_the_requirement_verdicts_stand_above_the_residuals(qtbot):
    """FSW review slice SW-11: a report with the scenario's criteria shows
    the overall verdict, the requirement and one row per criterion above
    the tabs; a report without criteria shows no table."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget

    report = _report()
    report.criteria = {"requirement": "ATT-REQ-3", "verdict": "failed", "error": "", "rows": [
        {"metric": "max", "signal": "pointing_error_deg", "comparator": "<=", "limit": 0.5, "unit": "deg",
         "window": None, "value": 0.75, "margin": -0.25, "at_s": 12.0, "verdict": "failed", "note": ""},
        {"metric": "settling_time", "signal": "rate_error_deg_s", "comparator": "<=", "limit": 30.0, "unit": "s",
         "window": None, "value": None, "margin": None, "at_s": None, "verdict": "no value",
         "note": "no step in the window"}]}
    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    panel.show()
    panel.show_report(report)
    table = panel.criteria_table
    assert table.isVisible() and table.title_label.text() == "Requirement criteria: Failed (ATT-REQ-3)"
    assert table.rows[0][:3] == ["Failed", "max of pointing_error_deg <= 0.5 deg", "0.75 deg"]
    assert table.rows[1][0] == "No value" and "(no step in the window)" in table.rows[1][1]
    layout = panel.layout()
    assert layout.indexOf(table) < layout.indexOf(panel.views)
    panel.show_report(_report())
    assert not table.isVisible()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_a_test_file_needs_its_own_tick_and_its_verdicts_show_on_the_comparison(qtbot, tmp_path):
    """FSW review slice SW-13, app part: a test file on the SIL form keeps
    Run off until the user ticks that they trust it; another file needs
    the tick again. The options carry the file. The comparison then lists
    each check's verdict, and a run without checks shows no table."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget
    from spacemissionstudio.gui.sil_dialog import SilRunDialog

    program = _program(tmp_path)
    checks = tmp_path / "checks.py"
    checks.write_text("def test_ok(sil):\n    pass\n")
    dialog = SilRunDialog("sat-1", None)
    qtbot.addWidget(dialog)
    dialog.path_edit.setText(str(program))
    dialog.consent_check.setChecked(True)
    assert dialog.run_button.isEnabled() and not dialog.checks_consent.isVisibleTo(dialog)
    dialog.checks_edit.setText(str(checks))
    assert dialog.checks_consent.isVisibleTo(dialog) and not dialog.run_button.isEnabled()
    assert "trust the test file" in dialog.refusal()
    dialog.checks_consent.setChecked(True)
    assert dialog.run_button.isEnabled() and dialog.refusal() == ""
    assert dialog.to_options().test_files == (str(checks.resolve()),)
    dialog.checks_edit.setText(str(tmp_path / "other.py"))
    assert not dialog.checks_consent.isChecked() and "is not a file" in dialog.refusal()
    dialog.checks_edit.setText("")
    assert dialog.to_options().test_files == ()
    assert dialog.to_options().pace is None  # as fast as the program answers (idea I42-23)
    dialog.pace_spin.setValue(1.0)
    assert dialog.to_options().pace == 1.0

    report = _report()
    report.checks = [{"file": "checks", "name": "test_ok", "verdict": "passed", "message": ""},
                     {"file": "checks", "name": "test_strict", "verdict": "failed",
                      "message": "rate_error_deg_s < -1 fails at t = 0 s\nmore"}]
    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    panel.show()
    panel.show_report(report)
    table = panel.checks_table
    assert table.isVisible() and table.title_label.text() == "Your checks: 1 of 2 passed"
    assert table.rows[1] == ["Failed", "test_strict", "checks", "rate_error_deg_s < -1 fails at t = 0 s"]
    panel.show_report(_report())
    assert not table.isVisible()


def _sil_page(qtbot, folder):
    """Run › Run in SIL mode for sat-1, its export in ``folder``."""
    from spacemissionstudio.gui.run_page import RunPage

    page = RunPage()
    qtbot.addWidget(page)
    page.show_mode("sil")
    page.set_sil_spacecraft(["sat-1"], lambda _name: folder)
    return page


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_a_rebuilt_program_is_asked_about_in_place_and_then_runs(qtbot, tmp_path):
    """Review FSW-UX-01 (slice SW-01): the program is replaced after the
    user confirmed it (a rebuild). Run hashes it again: the first press
    names the rebuild and clears the tick, in the form; it never says
    "start the run again". After a new tick, Run gives the options with
    the new build's hash, which the runner's check accepts."""
    from spacemissionstudio.sil.runner import file_sha256

    export = tmp_path / "export"
    (export / "build").mkdir(parents=True)
    program = _program(export / "build")
    page = _sil_page(qtbot, export)
    form = page.sil_form
    assert form.path_edit.text() == str(program)
    form.consent_check.setChecked(True)
    program.write_bytes(b"#!/bin/sh\necho rebuilt\nexit 0\n")  # the user rebuilds
    name, why = page.sil_choice()
    assert name is None and "rebuilt" in why.lower() and "start the run again" not in why
    assert not form.consent_check.isChecked() and "rebuilt" in form.problem_label.text().lower()
    assert form.hash_label.text() == file_sha256(program)
    name, why = page.sil_choice()  # pressed again without the tick: the reason, not the same dead end
    assert name is None and "tick" in why.lower()
    form.consent_check.setChecked(True)
    name, options = page.sil_choice()
    assert name == "sat-1" and options.expected_sha256 == file_sha256(program)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_the_run_page_finds_a_program_built_after_it_was_shown(qtbot, tmp_path):
    """Review FSW-UX-03 (slice SW-01): the export is built while Run › Run
    is open. The form finds the program when its build folder changes,
    and when the page is shown again, without a rebuild of the form."""
    export = tmp_path / "export"
    export.mkdir()
    page = _sil_page(qtbot, export)
    page.show()
    qtbot.waitExposed(page)
    form = page.sil_form
    assert form.path_edit.text() == ""
    (export / "build").mkdir()
    program = _program(export / "build")
    qtbot.waitUntil(lambda: form.path_edit.text() == str(program), timeout=5000)
    assert page.sil_form is form
    page.hide()
    other = tmp_path / "export2"
    (other / "build").mkdir(parents=True)
    second = _program(other / "build")
    page.set_sil_spacecraft(["sat-1"], lambda _name: other)  # the spacecraft exported to another folder
    page.show()
    assert page.sil_form.path_edit.text() == str(second)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_each_sil_refusal_names_its_own_cause(qtbot, tmp_path):
    """Review FSW-UX-04 (slice SW-01): Run in SIL mode says why it does not
    start, one reason per case, and none sends the user to the page they
    are on: not built yet (with the folder), not a program, not ticked."""
    export = tmp_path / "export"
    export.mkdir()
    page = _sil_page(qtbot, export)
    name, why = page.sil_choice()
    assert name is None and why.startswith("Not built yet") and str(export / "build") in why
    assert "Run › Run" not in why
    plain = tmp_path / "notes.txt"
    plain.write_text("not a program")
    page.sil_form.path_edit.setText(str(plain))
    name, why = page.sil_choice()
    assert name is None and "not executable" in why and "Run › Run" not in why
    page.sil_form.path_edit.setText(str(_program(tmp_path)))
    name, why = page.sil_choice()
    assert name is None and why.startswith("Tick") and "Run › Run" not in why


def test_a_refused_sil_run_shows_in_the_comparison_panel(qtbot):
    """Review FSW-UX-09 (slice SW-01): a SIL run refused before it started
    shows in the comparison panel as "not started", with the full reason,
    not "No SIL run yet"; a later report replaces it."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget

    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    reason = "Tick \"I trust this program\" under the program to run it."
    panel.show_refusal("sat-1", reason)
    assert panel.title_label.text() == "sat-1: SIL run not started"
    assert reason in panel.status_label.text() and panel.status_label.property("tone") == "critical"
    assert not panel.views.isVisibleTo(panel) and not panel.save_button.isEnabled()
    panel.show_report(_report())
    assert panel.title_label.text() == "sat-1 in the loop with fsw_host"


def test_the_comparison_shows_readable_signal_names_with_the_raw_ones_at_hand(qtbot):
    """Review FSW-UX-11 and -12 (slice SW-05): a signal the ICD knows reads
    as words ("Commanded torque, body x"), its raw name in its tooltip and
    in Copy; the headline tile holds the value and unit, the signal on a
    line of its own."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget
    from spacemissionstudio.sil.report import SignalStats

    report = _report()
    report.signals = [SignalStats(f"mrpFeedback_cmdTorqueOutMsg.torqueRequestBody[{i}]", "mrpFeedback_cmdTorqueOutMsg",
                                  "output", max_abs_error=0.5 * i, max_abs_reference=1.0, unit="Nm") for i in range(3)]
    report.residuals = {s.name: [0.0, 0.0, 0.0] for s in report.signals}
    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    panel.show_report(report)
    raw = "mrpFeedback_cmdTorqueOutMsg.torqueRequestBody[2]"
    assert panel.table.item(0, 0).text() == "Commanded torque, body z"
    assert raw in panel.table.item(0, 0).toolTip()
    panel.table.selectRow(0)
    copied = panel.copy_text()
    assert raw in copied and "Commanded torque, body z" in copied and copied.splitlines()[0].startswith("Signal\t")
    tiles = [tile for tile in layout_item_widgets(panel.tiles_row) if tile is not None]
    texts = [label.text() for tile in tiles for label in tile.findChildren(type(panel.title_label))]
    assert "1 Nm" in texts and "Commanded torque, body z" in texts
    assert not any("\n" in text or "(" in text for text in texts if "Nm" in text)


def test_the_residual_plots_are_in_the_flight_software_group_with_readable_titles():
    """Slice SW-05: the residual series are in the plot catalog's "Flight
    software" group, titled by what they hold, each column named; so are
    the live panel's commands (SW-15)."""
    import numpy as np

    from spacemissionstudio import plot_categories
    from spacemissionstudio.engine.results import TimeSeries

    name = "sat-1.sil_residual.mrpFeedback_cmdTorqueOutMsg"
    series = TimeSeries(name, np.zeros(0), [f"torqueRequestBody[{i}]" for i in range(3)], np.zeros((0, 3)))
    assert plot_categories.plot_group(name, series) == "Flight software" in plot_categories.PLOT_GROUPS
    display = plot_categories.categorize(name, series)
    assert display is not None and "Commanded torque, body" in display.title
    assert display.columns == {"torqueRequestBody[0]": "Commanded torque, body x",
                               "torqueRequestBody[1]": "Commanded torque, body y",
                               "torqueRequestBody[2]": "Commanded torque, body z"}
    # The program's commands on the live panel (SW-15): the same group, titled as commands.
    command = name.replace(".sil_residual.", ".sil_command.")
    assert plot_categories.plot_group(command, series) == "Flight software"
    display = plot_categories.categorize(command, series)
    assert display.title.startswith("Command: ") and display.y_label == "Command of the program"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_debug_mode_lifts_the_time_limits_and_can_start_through_a_debugger(qtbot, tmp_path):
    """Review FSW-UX-16 (slice SW-07): the Run SIL form has a Debug mode.
    Ticked, the deadline and the timeout do not apply (greyed), "Start
    through" shows, and the options carry debug mode and the wrapper; a
    wrapper that is not installed, or cannot be read, is refused with its
    reason before the run."""
    from spacemissionstudio.gui.sil_dialog import SilRunDialog

    export = tmp_path / "export"
    (export / "build").mkdir(parents=True)
    _program(export / "build")
    dialog = SilRunDialog("sat-1", export)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.consent_check.setChecked(True)
    assert not dialog.wrapper_edit.isVisibleTo(dialog) and dialog.timeout_spin.isEnabled()
    options = dialog.to_options()
    assert not options.debug and options.wrapper == []
    dialog.debug_check.setChecked(True)
    assert dialog.wrapper_edit.isVisibleTo(dialog)
    assert not dialog.timeout_spin.isEnabled() and not dialog.deadline_spin.isEnabled()
    dialog.wrapper_edit.setText("sh -c 'exec \"$@\"' wrap")
    assert dialog.refusal() == ""
    options = dialog.to_options()
    assert options.debug and options.wrapper == ["sh", "-c", 'exec "$@"', "wrap"] and options.debugging
    dialog.wrapper_edit.setText("no-such-debugger-here --args")
    assert dialog.refusal() == "\"Start through\": no-such-debugger-here was not found. Give its full path, or " \
                               "install it."
    dialog.wrapper_edit.setText("gdb 'unclosed")
    assert dialog.refusal().startswith("\"Start through\" cannot be read (")
    dialog.debug_check.setChecked(False)  # without debug mode the field is not used
    assert dialog.refusal() == "" and dialog.to_options().wrapper == []


def test_a_failed_run_shows_where_it_stopped_its_last_inputs_and_its_output_file(qtbot, tmp_path):
    """Review FSW-UX-08 (slice SW-03): a crash showed "status -11" and
    "1001 steps" only. The panel now leads with the step it stopped at,
    lists the inputs of that step (equal array slots folded), and says
    where the program's whole output is kept; the saved report has the
    reason as its first warning. A run that did not fail shows none of
    it."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget
    from spacemissionstudio.sil.report import SilFailure

    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    panel.show()
    report = _report()
    report.completed = False
    message = "the flight software closed the link: the program ended with segmentation fault (SIGSEGV, signal 11)"
    report.failure = SilFailure(phase="step", step=31, time_s=30.0, exit_status=-11,
                                exit_text="segmentation fault (SIGSEGV, signal 11)",
                                last_inputs=[("nav.timeTag", 30.0, "s"), ("rw.speeds[0]", 2.5, "r/s")]
                                + [(f"rw.speeds[{i}]", 0.0, "r/s") for i in range(1, 36)] + [("eph", None, "")],
                                log_path=str(tmp_path / "fsw.log"), message=message)
    panel.show_report(report, failure=message)
    tiles = [tile for tile in layout_item_widgets(panel.tiles_row) if tile is not None]
    first = [label.text() for label in tiles[0].findChildren(type(panel.title_label))]
    assert "Stopped at step 31" in first and "30" in first
    inputs = panel.views.indexOf(panel._inputs_page)
    assert panel.views.isTabVisible(inputs) and panel.views.tabText(inputs) == "Last inputs"
    assert panel.inputs_sheet.title_label.text() == "Inputs sent at step 31, t = 30 s"
    assert panel.inputs_sheet.rows == [("nav.timeTag", "30", "s"), ("rw.speeds[0]", "2.5", "r/s"),
                                       ("rw.speeds[1..35]", "0", "r/s"), ("eph", "not written", "")]
    assert not panel.output_path_label.isHidden()  # on the Program output tab, not the one shown
    assert str(tmp_path / "fsw.log") in panel.output_path_label.text()
    panel.choose_report_path = lambda: tmp_path / "sil.json"
    panel.save_button.click()
    saved = json.loads((tmp_path / "sil.json").read_text())
    assert saved["warnings"][0] == f"failed: {message}" and "failure" not in saved and not saved["completed"]
    panel.show_report(_report())
    assert not panel.views.isTabVisible(inputs) and panel.output_path_label.isHidden()
    assert "Stopped at step" not in " ".join(label.text() for tile in layout_item_widgets(panel.tiles_row)
                                             if tile is not None for label in tile.findChildren(type(panel.title_label)))


def test_the_timing_tab_gives_percentiles_a_histogram_and_says_they_are_host_times(qtbot):
    """Review FSW-UX-10 (slice SW-04): "jitter (std)" read 5.9 ms while
    the p99 was 0.43 ms. The tile now says Jitter (p99 - p50), and the
    Timing tab lists mean, p50, p99, max and jitter of the host round trip
    and of the program's own step, says that these are times on this
    computer, and draws the round trips' histogram on log axes when the
    tab is shown."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget
    from spacemissionstudio.sil.report import timing_histogram, timing_summary

    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    panel.show()
    report = _report()
    round_trips = [100_000] * 98 + [400_000, 5_000_000]  # [ns]: a stall of 5 ms
    report.round_trip = timing_summary(round_trips)
    report.histograms = {"round_trip": timing_histogram(round_trips), "execution": timing_histogram([5_000])}
    panel.show_report(report)
    texts = [label.text() for tile in layout_item_widgets(panel.tiles_row) if tile is not None
             for label in tile.findChildren(type(panel.title_label))]
    assert "Jitter (p99 - p50)" in texts and "Jitter (std)" not in texts
    p99_minus_p50 = (report.round_trip["p99_s"] - report.round_trip["p50_s"]) * 1e6  # [us]
    assert f"{p99_minus_p50:.3g} \u00b5s" in texts
    rows = panel.timing_table.rows
    assert rows[0][0].startswith("Host round trip") and rows[1][0].startswith("Flight-software step")
    assert rows[0][2] == "100" and rows[0][4] == "5000"
    assert rows[0][5] == f"{p99_minus_p50:.3g}"
    assert "not on the flight computer" in panel.timing_notes.text()
    assert panel.timing_plot is None  # no web view until the tab is shown
    panel.views.setCurrentWidget(panel._timing_page)
    figure = panel.timing_plot.figure
    assert figure["layout"]["xaxis"]["type"] == "log" and figure["layout"]["yaxis"]["type"] == "log"
    assert sum(c for c in figure["data"][0]["y"][:-1] if c) == 100
    panel.timing_plot.wait()
    panel.show_report(None)
    assert panel.timing_table.rows == [] and panel.timing_plot.figure is None


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_the_sil_form_remembers_the_last_run_per_scenario_and_spacecraft(qtbot, tmp_path):
    """Review FSW-UX-14 (slice SW-09): the program, link, deadline,
    timeout and wrapper of the last SIL run come back for the same
    scenario and spacecraft, in the app's settings, and the Kind row says
    which program it is. The tick does not come back. Another scenario
    starts from the export's own build."""
    from spacemissionstudio.gui.run_page import RunPage

    export = tmp_path / "export"
    (export / "build").mkdir(parents=True)
    exported = _program(export / "build")
    (tmp_path / "mine").mkdir()
    own = _program(tmp_path / "mine", "flight_app")

    def page_for(key):
        page = RunPage()
        qtbot.addWidget(page)
        page.show_mode("sil")
        page.set_sil_spacecraft(["sat-1"], lambda _name: export, scenario_key=key)
        return page

    page = page_for("scenario-a")
    form = page.sil_form
    assert form.path_edit.text() == str(exported)
    assert form.kind_label.text().startswith("The export's own flight software (fsw_host)")
    form.path_edit.setText(str(own))
    assert form.kind_label.text() == "Your own program: not built from this export."
    form.deadline_spin.setValue(3.5)  # [ms]
    form.timeout_spin.setValue(42.0)  # [s]
    form.transport_combo.setCurrentIndex(form.transport_combo.findData("tcp"))
    form.consent_check.setChecked(True)
    name, options = page.sil_choice()
    assert name == "sat-1"
    assert "Remembered" in form.kind_label.text()
    again = page_for("scenario-a").sil_form
    assert again.path_edit.text() == str(own.resolve()) and not again.consent_check.isChecked()
    assert again.deadline_spin.value() == pytest.approx(3.5) and again.timeout_spin.value() == pytest.approx(42.0)
    assert again.transport_combo.currentData() == "tcp"
    assert again.kind_label.text() == ("Your own program: not built from this export. Remembered from your last "
                                       "SIL run of this spacecraft.")
    assert not (tmp_path / "scenario.json").exists()  # nothing in a scenario file: the settings only
    other = page_for("scenario-b").sil_form
    assert other.path_edit.text() == str(exported) and other.deadline_spin.value() == 0.0
    own.unlink()  # the remembered program is gone: the export's build again
    assert page_for("scenario-a").sil_form.path_edit.text() == str(exported)
    page.set_sil_spacecraft(["sat-1"], lambda _name: export, scenario_key="scenario-b")  # another scenario opened
    assert page.sil_form is not form and page.sil_form.path_edit.text() == str(exported)


def test_the_sil_runs_page_follows_a_run_live_and_the_form_can_stop_it_early(qtbot, tmp_path):
    """Review FSW-UX-15 (slice SW-15): while a SIL run goes, Software ›
    SIL runs shows a live panel over the comparison: the step, the largest
    |residual| so far with its readable signal name, unit and time, and
    plots of the residuals and commands. When the run's report comes, the
    panel hides and the comparison shows it. The SIL form's "Stop above"
    gives the runner its limit; 0 means never."""
    from spacemissionstudio.gui.software_workspace import SilRun, SilRunsPage
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget
    from spacemissionstudio.gui.sil_dialog import SilRunDialog
    from spacemissionstudio.sil.contract import PortSpec
    from spacemissionstudio.sil.report import Comparator
    from spacemissionstudio.sil.runner import LiveState

    comparison = SilComparisonWidget()
    page = SilRunsPage(comparison)
    qtbot.addWidget(page)
    page.show()
    page.run_started("sat-1")
    assert page.live_panel.isVisibleTo(page) and not comparison.isVisibleTo(page)
    assert page.live_panel.title_label.text() == "sat-1 in the loop: live"
    port = PortSpec("mrpFeedback_cmdTorqueOutMsg", "Demo", 16, "0" * 16)
    live = Comparator([port], [], {"Demo": _LAYOUT}, expected_steps=10)
    for t in (0.0, 1.0):
        live.add(t, [struct.pack("<2d", 1.0 + t * 1e-3, 0.5)], [struct.pack("<2d", 1.0, 0.5)])
    worst, name, at, unit = live.worst
    page.live_panel.update_state(LiveState("sat-1", 2, 10, 1.0, worst, name, at, "Nm", 0, 1e-2,
                                           live.live_result("sat-1")))
    text = page.live_panel.status_label.text()
    assert text.startswith("Step 2 of about 10, t = 1 s.") and "Largest |residual| so far: 0.001 Nm" in text
    assert "at t = 1 s" in text and "Stops at the first residual over 0.01." in text
    assert page.live_panel.plots is not None
    assert set(page.live_panel.plots.result.series) == {"sat-1.sil_residual.mrpFeedback_cmdTorqueOutMsg",
                                                        "sat-1.sil_command.mrpFeedback_cmdTorqueOutMsg"}
    comparison.show_report(_report())
    page.add_run(SilRun("sat-1", _report()))
    assert not page.live_panel.isVisibleTo(page) and comparison.isVisibleTo(page)
    page.run_started("sat-1")
    page.run_ended()  # failed before a report: the comparison of the earlier run is back
    assert not page.live_panel.isVisibleTo(page) and comparison.isVisibleTo(page)

    export = tmp_path / "export"
    (export / "build").mkdir(parents=True)
    _program(export / "build")
    form = SilRunDialog("sat-1", export)
    qtbot.addWidget(form)
    form.consent_check.setChecked(True)
    assert form.to_options().stop_above is None and form.stop_spin.text() == "Never (run to the end)"
    form.stop_spin.setValue(1e-6)
    assert form.to_options().stop_above == pytest.approx(1e-6)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell script as the program")
def test_a_recorded_run_replays_offline_from_the_comparison(qtbot, tmp_path):
    """Review FSW-UX-11 (slice SW-08): a recorded run says where it is
    kept, copies its replay command, and Replay Offline runs that command
    without blocking: same answers, other answers, or a program that
    changed after the run (refused: it is no longer the program trusted
    for the run). A run that was not recorded shows no record."""
    from PySide6.QtGui import QGuiApplication

    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget
    from spacemissionstudio.hashing import file_sha256

    folder = tmp_path / "run"
    folder.mkdir()
    for name in ("inputs.trace", "outputs.trace"):
        (folder / name).write_bytes(b"SMSFTRC1")
    program = tmp_path / "fsw_host"
    program.write_bytes(b'#!/bin/sh\necho "replayed 3 steps $1"\necho "all outputs match"\nexit 0\n')
    program.chmod(0o755)
    report = _report()
    report.binary, report.binary_sha256, report.trace_dir = str(program), file_sha256(program), str(folder)
    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    replay = panel.replay_panel
    panel.show_report(_report())
    assert replay.isHidden() and replay.command() == []
    panel.show_report(report)
    assert not replay.isHidden() and str(folder) in replay.record_label.text()
    replay.copy_button.click()
    assert QGuiApplication.clipboard().text().startswith(f"{program} replay {folder / 'inputs.trace'}")
    replay.replay_button.click()
    replay.wait_for_replay()
    qtbot.waitUntil(lambda: replay.replay_button.isEnabled())
    assert "same answers" in replay.status_label.text() and "replayed 3 steps replay" in replay.output_view.toPlainText()
    program.write_bytes(b'#!/bin/sh\necho "MISMATCH"\nexit 1\n')
    report.binary_sha256 = file_sha256(program)
    replay.replay_button.click()
    replay.wait_for_replay()
    qtbot.waitUntil(lambda: replay.replay_button.isEnabled())
    assert "differ" in replay.status_label.text() and "MISMATCH" in replay.output_view.toPlainText()
    program.write_bytes(b"#!/bin/sh\nexit 0\n")
    replay.replay_button.click()
    assert "changed after the run" in replay.status_label.text() and replay.output_view.isHidden()


def test_the_panel_lists_the_commands_and_events_of_a_run(qtbot):
    """The tab shows only for a run that has some (slice SW-19), with the
    command before the event it caused."""
    from spacemissionstudio.gui.sil_comparison_widget import SilComparisonWidget

    panel = SilComparisonWidget()
    qtbot.addWidget(panel)
    tab = panel.views.indexOf(panel.messages_page)
    report = _report()
    panel.show_report(report)
    assert panel.views.tabText(tab) == "Commands and events" and not panel.views.isTabVisible(tab)
    report.commands = [{"time_s": 5.0, "name": "set_mode", "arguments": [2.0], "accepted": True, "text": ""}]
    report.events = [{"time_s": 5.0, "severity": "warning", "name": "mode", "text": "now 2"}]
    panel.show_report(report)
    table = panel.messages_page.table
    assert panel.views.isTabVisible(tab) and table.row_count() == 2
    assert [table.cell(0, k) for k in range(5)] == ["5", "Command", "set_mode", "2", "Taken"]
    assert [table.cell(1, k) for k in range(5)] == ["5", "Event, warning", "mode", "", "now 2"]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_the_form_flies_other_spacecraft_too_with_their_own_trust(qtbot, tmp_path):
    """Also fly (slice SW-25): a ticked spacecraft needs its program and
    the user's trust; the options then name it with its hash. A rebuilt
    program needs the trust again. The choices come back, the trust not."""
    from spacemissionstudio.gui.sil_dialog import SilRunDialog

    first, second = _program(tmp_path, "one"), _program(tmp_path, "two")

    def form():
        dialog = SilRunDialog("sat-1", None, scenario_key="also-fly", others={"sat-2": None, "sat-3": None})
        qtbot.addWidget(dialog)
        dialog.path_edit.setText(str(first))
        dialog.consent_check.setChecked(True)
        return dialog

    dialog = form()
    others = dialog.other_programs
    assert dialog.refusal() == "" and dialog.to_options().others == () and others.trust.isHidden()
    line = others.lines[0]
    line.check.setChecked(True)
    assert "No program for sat-2" in dialog.refusal()
    line.path_edit.setText(str(second))
    assert "I trust these programs" in dialog.refusal() and not others.trust.isHidden()
    others.trust.setChecked(True)
    assert dialog.refusal() == ""
    [other] = dialog.to_options().others
    assert (other.spacecraft, other.binary, other.expected_sha256) == ("sat-2", str(second), line.sha256)
    dialog.remember()
    second.write_bytes(b"#!/bin/sh\nexit 1\n")
    assert "I trust these programs" in dialog.refusal()
    again = form().other_programs
    assert [entry.check.isChecked() for entry in again.lines] == [True, False] and not again.trust.isChecked()


def test_each_spacecraft_of_a_run_is_listed_with_its_own_comparison(qtbot):
    """A run with two programs gives two rows on SIL runs, the first
    program's on top and shown (slice SW-25)."""
    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget
    from spacemissionstudio.gui.software_workspace import SilRunsPage

    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    page = SilRunsPage(widget.comparison)
    qtbot.addWidget(page)
    widget.sil_result.connect(page.add_run)
    report, other = _report(), _report()
    other.spacecraft, report.others = "sat-2", [other]
    widget.show_sil_report(report)
    assert [run.spacecraft for run in page.runs] == ["sat-1", "sat-2"]
    assert widget.comparison.report is report and page.shown_run().report is report
    page.table.view.selectRow(1)
    assert widget.comparison.report is other


def test_the_form_names_the_python_and_cpp_starters(tmp_path):
    """**Kind** tells an export's Python or C++ starter from another
    export's, and says who runs a Python file (slice SW-17)."""
    from spacemissionstudio.gui.sil_dialog import program_kind

    export, elsewhere = tmp_path / "export", tmp_path / "other"
    for name, title in (("fsw_starter.py", "Python"), ("fsw_cpp_host", "C++")):
        assert title in program_kind(export / name, export) and "of this export" in program_kind(export / name, export)
        assert "from another export folder" in program_kind(elsewhere / name, export)
    assert "its own Python" in program_kind(elsewhere / "mine.py", export)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_a_batch_flies_the_confirmed_program_of_the_sil_form(qtbot, tmp_path):
    """The Monte Carlo page's tick takes the program of the SIL form, and
    says why it cannot until that program is confirmed (slice SW-24)."""
    export = tmp_path / "export"
    (export / "build").mkdir(parents=True)
    program = _program(export / "build")
    page = _sil_page(qtbot, export)
    page.show_mode("monte_carlo")
    assert not page.batch_sil_section.isHidden()
    assert page.batch_flight_software(tmp_path) == (None, "")
    page.batch_sil_check.setChecked(True)
    assert not page.batch_sil_label.isHidden() and program.name in page.batch_sil_label.text()
    flown, why = page.batch_flight_software(tmp_path)
    assert flown is None and "tick" in why.lower()
    page.sil_form.consent_check.setChecked(True)
    flown, why = page.batch_flight_software(tmp_path)
    assert why == "" and (flown.spacecraft, flown.options.binary) == ("sat-1", str(program))
    page.sil_form.debug_check.setChecked(True)
    flown, why = page.batch_flight_software(tmp_path)
    assert flown is None and "debug mode" in why


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_telemetry_packets_are_off_until_a_port_is_given_and_are_remembered(qtbot, tmp_path):
    """The form sends nothing by default. A UDP port gives the link, and the
    next form starts from it (slice SW-21)."""
    from spacemissionstudio.gui.sil_dialog import SilRunDialog
    from spacemissionstudio.sil.telemetry_link import TelemetryLink

    program = _program(tmp_path)

    def form():
        dialog = SilRunDialog("sat-1", None, scenario_key="telemetry")
        qtbot.addWidget(dialog)
        dialog.path_edit.setText(str(program))
        dialog.consent_check.setChecked(True)
        return dialog

    dialog = form()
    assert dialog.to_options().telemetry is None and dialog.telemetry_spin.text() == "Off"
    dialog.telemetry_spin.setValue(10015)
    dialog.telemetry_interval_spin.setValue(0.5)
    dialog.remember()
    assert form().to_options().telemetry == TelemetryLink(10015, 0.5)


def test_a_case_of_a_sil_batch_runs_with_the_program_of_the_form(tmp_path):
    """A batch flown with a program names it, so Run this case takes the
    SIL form's program or says what is missing (slice SW-24)."""
    from spacemissionstudio.engine.monte_carlo_case import batch_flight_software, needs_flight_software

    assert batch_flight_software(tmp_path) == []
    (tmp_path / "archive.provenance.json").write_text(json.dumps({"monte_carlo_settings": {"flight_software": [
        {"spacecraft": "sat-1", "binary": "/x/fsw_host", "binary_sha256": "0" * 64}]}}), encoding="utf-8")
    [flown] = batch_flight_software(tmp_path)
    assert flown["spacecraft"] == "sat-1"
    assert "/x/fsw_host as sat-1" in needs_flight_software(tmp_path, 3)
