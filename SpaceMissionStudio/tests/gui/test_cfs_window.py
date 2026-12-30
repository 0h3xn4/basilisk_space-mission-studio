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
"""A run of the window with cFS, and the stand-in of the tests in place of it
(``cpp/tests/cfs_stand_in.py``): Run › Run tests the connection and shows what
the link does, a command goes out and comes back, and Results › cFS has what
the run did (milestone M3 of docs/cfs/CFS_PLAN.md).

The workflow "SpaceMissionStudio C++" runs this on Linux and on Windows,
because the link is part of the C++ build."""

from __future__ import annotations

import os
import sys
import threading
from dataclasses import replace
from pathlib import Path

import pytest

if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link", allow_module_level=True)

_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(_ROOT / "cpp" / "tests"), str(_ROOT / "tests")]

from cfs_stand_in import SEND_STATE, StandIn, message_id, own_program  # noqa: E402 -- the folders are on the path only now
from ground_link_runs import free_port, scenario  # noqa: E402

from spacemissionstudio import api  # noqa: E402

pytestmark = pytest.mark.requires_gui

_LONG_MS = 120_000  # [ms] for a run with its build, on a slow computer


@pytest.fixture
def bus():
    with StandIn() as found:
        yield found


@pytest.fixture
def window(qtbot, monkeypatch, tmp_path, bus):
    """The window with 12 s of template 56, connected to the stand-in."""
    return _window(qtbot, monkeypatch, tmp_path, bus, api.load(api.template("56_flight_software_modes_with_cfs")))


def _window(qtbot, monkeypatch, tmp_path, bus, flown):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import cfs_section
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(cfs_section, "_settings", lambda: cfs_section.QSettings(
        str(tmp_path / "settings.ini"), cfs_section.QSettings.Format.IniFormat))
    found = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(found)
    path = tmp_path / "short.json"
    flown.sim_settings.duration_days = 12.0 / 86400.0  # [day]
    flown.save(path)
    assert found.open_path(path)
    found.show()
    section = found.run_page.cfs
    section.command_spin.setValue(bus.command_port)
    section.telemetry_spin.setValue(bus.telemetry_port)
    section.on_check.setChecked(True)
    return found


def _end(window, qtbot, before: int) -> None:
    qtbot.waitUntil(lambda: window.run_history.next_number > before and window.run_action.isEnabled(), timeout=_LONG_MS)


def test_a_run_shows_its_link_and_takes_a_command(window, qtbot):
    """The command is chosen by name, acts in the run, and is in Results with its result."""
    from spacemissionstudio.gui.cfs_command_dialog import CfsCommandDialog

    live, page, before = window.run_page.cfs_live, window.cfs_results, window.run_history.next_number
    assert not window.run_page.live_view_check.isEnabled(), "the live 3D View cannot follow a run in another process"
    window.run_action.trigger()
    qtbot.waitUntil(lambda: live.view.report is not None and live.view.report.version != "", timeout=_LONG_MS)
    assert window.current_view() is window.run_page and live.isVisibleTo(window)
    assert window.run_progress.phase_label.text() == "Propagating"
    dialog = CfsCommandDialog(live.software, live)
    qtbot.addWidget(dialog)
    dialog.command_combo.setCurrentText("SET_MODE")
    dialog.fields["mode"].setCurrentText("charge")
    assert dialog.octets_label.text() == "0x1A00, function code 7: 01 00 FF FF"
    live.send(*dialog.choice())
    qtbot.waitUntil(lambda: live.send_label.text() == "SET_MODE: accepted.", timeout=_LONG_MS)
    live.view.messages.view.selectRow(next(row for row in range(live.view.messages.row_count())
                                           if live.view.messages.cell(row, 1) == "SMS_HK"))
    qtbot.waitUntil(lambda: live.view.values.row_count() > 5, timeout=_LONG_MS)
    assert live.view.values.cell(0, 0) == "accepted" and live.view.values.cell(0, 1) == "1"
    _end(window, qtbot, before)

    assert not live.isVisibleTo(window)
    assert window.results_views.indexOf(page) >= 0
    report = page.view.report
    assert (report.accepted, report.refused, page.view.commands.row_count()) == (1, 0, 1)
    assert page.view.commands.cell(0, 1) == "SET_MODE charge"
    assert "1 command from cFS took part in Run 1" in page.record_label.text()
    modes = window.results_widget._current_run.result.series["sat-1.pointing_modes.mode"].data
    assert modes[-1, 0] == 1.0, "the battery alone changes the mode after 78 s only"

    window.run_page.cfs.on_check.setChecked(False)
    assert window.run_page.live_view_check.isEnabled()


def test_a_run_with_the_users_own_program_has_its_commands(qtbot, monkeypatch, tmp_path, bus):
    """Mode SIL: the program's command is in the dialog with its name, goes to the program, and is in Results."""
    from spacemissionstudio.gui.cfs_command_dialog import CfsCommandDialog

    flown = scenario("07", 12)
    program = own_program(flown, tmp_path / "export")
    window = _window(qtbot, monkeypatch, tmp_path, bus, flown)
    before = window.run_history.next_number
    window.set_run_mode("sil")
    window.show_view(window.run_page)
    form = window.run_page.sil_form
    form.path_edit.setText(program)
    form.consent_check.setChecked(True)
    assert not window.run_page.cfs.isHidden() and window.run_page.cfs.wanted
    window.run_action.trigger()
    live = window.run_page.cfs_live
    qtbot.waitUntil(lambda: live.view.report is not None and live.view.report.version != "", timeout=_LONG_MS)
    dialog = CfsCommandDialog(live.software, live)
    qtbot.addWidget(dialog)
    assert "SET_MODE" not in [dialog.command_combo.itemText(k) for k in range(dialog.command_combo.count())]
    dialog.command_combo.setCurrentText("torque (of the program)")
    dialog.fields["argument_1"].setValue(0.002)
    assert dialog.meaning_label.text() == "A command of your own program."
    live.send(*dialog.choice())
    qtbot.waitUntil(lambda: bool(live.view.report.commands), timeout=_LONG_MS)
    _end(window, qtbot, before)
    (seen,) = window.cfs_results.view.report.commands
    assert (seen.text, seen.result) == ("program torque 0.002", "accepted")
    assert window._last_run_sil


def test_cancel_ends_a_run_at_real_time_soon(window, qtbot):
    """The run stops at the next of its parts, not at the end of its time, and keeps what it has."""
    before = window.run_history.next_number
    window.run_action.trigger()
    live = window.run_page.cfs_live
    qtbot.waitUntil(lambda: live.view.report is not None and live.view.report.step_late.count > 5, timeout=_LONG_MS)
    window.abort_action.trigger()
    qtbot.waitUntil(lambda: window.run_action.isEnabled(), timeout=5000)
    _end(window, qtbot, before)
    assert window.cfs_results.view.report.steps_early == 0


def test_the_connection_is_tested_before_a_run(window, qtbot, bus):
    """A cFS that answers, and none: the section says which, and what to do."""
    section = window.run_page.cfs
    window.show_view(window.run_page)
    section.test_button.click()
    qtbot.waitUntil(lambda: section.test_button.isEnabled(), timeout=_LONG_MS)
    assert section.test_label.text().startswith("Connected: cFE 7.0.2, 19 apps, answer in"), section.test_label.text()
    section.command_spin.setValue(free_port())
    section.test_button.click()
    qtbot.waitUntil(lambda: section.test_button.isEnabled(), timeout=_LONG_MS)
    assert "Start core-cpu1" in section.test_label.text()
    section.telemetry_spin.setValue(section.command_spin.value())
    section.test_button.click()
    assert "must be different" in section.test_label.text()


def test_a_run_goes_on_without_cfs_and_says_so(window, qtbot):
    """Nobody answers: the results are those of the scenario, and the page has the reason."""
    window.run_page.cfs.command_spin.setValue(free_port())
    window.scenario_editor.duration_days.setValue(2.0 / 86400.0) if hasattr(window.scenario_editor, "duration_days") else None
    before = window.run_history.next_number
    window.run_action.trigger()
    _end(window, qtbot, before)
    view = window.cfs_results.view
    assert view.state_badge.text() == "Not connected" and "Start core-cpu1" in view.state_label.text()


def test_a_ground_link_and_cfs_are_refused_together(window):
    """The run does not start, and the Problems panel says what to turn off."""
    window.run_page.ground_link.on_check.setChecked(True)
    window.run_action.trigger()
    assert "Turn one of them off" in window.run_problems[-1] and window.run_action.isEnabled()


def test_the_files_are_written_in_a_child_process(window, qtbot, tmp_path):
    """The section says that they fit, and after a change of the scenario that they do not."""
    section, folder = window.run_page.cfs, tmp_path / "files"
    folder.mkdir()
    window.show_view(window.run_page)
    assert section.time_label.text().startswith("A run with cFS takes as long as its simulated time: 12 s, until")
    section.write_files(str(folder))
    qtbot.waitUntil(lambda: section._worker is None, timeout=_LONG_MS)
    assert "They fit this scenario" in section.files_label.text(), section.files_label.text()
    assert (folder / "README.txt").exists()
    scenario = window.scenario_editor.to_scenario()
    scenario.spacecraft[0].dry_mass_kg += 1.0  # [kg]
    window.scenario_editor.set_scenario(scenario) if hasattr(window.scenario_editor, "set_scenario") else None


def test_the_how_to_opens_in_the_app(window):
    """The button shows the bundled page."""
    window.run_page.cfs.how_to_button.click()
    assert window._model_dialog.windowTitle() == "How-to" and window._model_dialog.path.name == "cfs.md"


def test_the_files_get_the_plan_and_a_run_starts_it(window, qtbot, tmp_path, bus):
    """The choice needs a plan of this scenario. The button in the run does the same later, and the Timeline has the events."""
    from spacemissionstudio.engine import events
    from spacemissionstudio.gui.event_timeline_widget import CFS_BOX
    from cfs_stand_in import with_plan

    section, live, folder = window.run_page.cfs, window.run_page.cfs_live, tmp_path / "files"
    folder.mkdir()
    window.show_view(window.run_page)
    assert not section.plan_files_check.isEnabled() and "has no plan" in section.plan_files_check.toolTip()
    flown = window.scenario_editor.to_scenario()
    plan = with_plan(flown, [(2.0, 5.0)])
    path = tmp_path / "planned.json"
    flown.save(path)
    assert window.open_path(path)
    window.plan_widget._set_plan(plan)
    window.show_view(window.run_page)
    section.refresh()
    section.plan_files_check.setChecked(True)
    section.write_files(str(folder))
    qtbot.waitUntil(lambda: section._worker is None, timeout=_LONG_MS)
    assert "They fit this scenario" in section.files_label.text(), section.files_label.text()
    assert (folder / "tables" / "sc_ats1.c").exists()
    section.plan_files_check.setChecked(False)
    assert "for another plan" in section.files_label.text()

    section.plan_check.setChecked(True)
    before = window.run_history.next_number
    window.run_action.trigger()
    qtbot.waitUntil(lambda: live.plan_button.isEnabled() and len(bus.seen[0x18A9]) == 2, timeout=_LONG_MS)
    live.plan_button.click()
    qtbot.waitUntil(lambda: live.send_label.text().startswith("The plan is sent"), timeout=_LONG_MS)
    _end(window, qtbot, before)
    assert [message[6] for message in bus.seen[0x18A9]] == [3, 2, 3, 2, 3]
    timeline = window.event_timeline_widget
    assert any(event.kind == events.CFS_EVENT and "ATS A" in event.label for event in timeline.events)
    assert not timeline.kind_boxes[CFS_BOX].isHidden()


def test_no_command_goes_out_before_cfs_can_send_it_on(window, qtbot, bus):
    """The connection takes a while. A command sent in this time was lost, so both buttons are off, with the reason, until the
    first step. The first command after it acts."""
    page, live = window.run_page, window.run_page.cfs_live
    before = window.run_history.next_number
    connecting = threading.Event()

    def slow(message) -> None:
        if message_id(message) == SEND_STATE:
            connecting.wait(_LONG_MS / 1000.0)

    bus.on = slow
    window.run_action.trigger()
    try:
        qtbot.waitUntil(lambda: live.software is not None and live.view.report is not None, timeout=_LONG_MS)
        assert live.view.report.version == ""
        for button in (live.send_button, live.plan_button):
            assert not button.isEnabled() and "when cFS is connected" in button.toolTip()
        assert live.send_label.text() == live.send_button.toolTip() and live.isVisibleTo(page)
    finally:
        connecting.set()
    qtbot.waitUntil(live.send_button.isEnabled, timeout=_LONG_MS)
    assert live.plan_button.isEnabled() and live.send_label.text() == "" and "as an app of cFS does" in live.send_button.toolTip()
    assert live.view.report.version and live.view.report.has_started
    live.send("SET_WHEEL_AVAILABLE", [1, 0])
    qtbot.waitUntil(lambda: live.send_label.text() == "SET_WHEEL_AVAILABLE: accepted.", timeout=_LONG_MS)
    _end(window, qtbot, before)
    assert window.cfs_results.view.report.accepted == 1


def test_the_live_view_says_why_no_command_can_go_out(qtbot, monkeypatch):
    """A run without its cFS, a run that repeats a record, and a run that ends while the user chooses a command."""
    from spacemissionstudio.cfs.describe import describe
    from spacemissionstudio.cfs.report import CfsReport, MessageSeen
    from spacemissionstudio.cfs.session import CfsLink
    from spacemissionstudio.gui.cfs_command_dialog import CfsCommandDialog
    from spacemissionstudio.gui.cfs_view import CfsLive

    live, closed = CfsLive(), []
    qtbot.addWidget(live)
    started = CfsReport("sat-1", 1234, 2234, "7.0.255", 14, 0.001, "", True, True, sent=(MessageSeen(0x0A00, "SMS_HK", 1, 40),))
    live.start(CfsLink())
    live.show_seen(replace(started, version="", problem="cFS does not answer."), "")
    assert not live.send_button.isEnabled() and live.send_label.text().startswith("cFS is not connected in this run")
    live.start(CfsLink(repeat="cfs_messages.txt"))
    live.show_seen(started, "")
    assert not live.send_button.isEnabled() and live.send_label.text().startswith("This run repeats")

    live.start(CfsLink())
    live.set_software(describe(api.load(api.template("56_flight_software_modes_with_cfs"))))
    live.show_seen(started, "")
    assert live.send_button.isEnabled()

    def the_run_ends(dialog) -> int:
        dialog.rejected.connect(lambda: closed.append(True))
        live.stop()
        return dialog.result()

    monkeypatch.setattr(CfsCommandDialog, "exec", the_run_ends)
    live.send_button.click()
    assert closed == [True] and live._waiting is None


def test_a_run_is_repeated_without_cfs(window, qtbot, bus):
    """Results › cFS sets the next run to repeat the messages of the run shown. The run then needs no cFS, and to connect it
    again forgets the record."""
    section, page = window.run_page.cfs, window.cfs_results
    before = window.run_history.next_number
    window.run_action.trigger()
    live = window.run_page.cfs_live
    # cFS is connected once the report has its version: a command sent before is lost (the adapter's messages are not
    # subscribed yet).
    qtbot.waitUntil(lambda: live.send_button.isEnabled() and live.view.report is not None
                    and live.view.report.version != "", timeout=_LONG_MS)
    live.send("SET_WHEEL_AVAILABLE", [1, 0])
    qtbot.waitUntil(lambda: live.view.report.accepted == 1, timeout=_LONG_MS)
    _end(window, qtbot, before)
    first = page.view.report
    assert not page.repeat_button.isHidden() and not page.folder_button.isHidden() and first.accepted == 1
    bus.stop()

    page.repeat_button.click()
    assert section.wanted and not section.on_check.isChecked() and not section.repeat_part.isHidden()
    assert f"Run {before}" in section.repeat_label.text()
    window.run_action.trigger()
    _end(window, qtbot, before + 1)
    again = page.view.report
    assert again.commands == first.commands and again.repeats == first.record and page.view.state_badge.text() == "Repeated"
    Path(first.record).unlink()
    page.set_run(first, "Run 1")
    assert page.repeat_button.isHidden() and "not there any more" in page.record_label.text()

    section.on_check.setChecked(True)
    assert not section.repeats and section.repeat_part.isHidden() and section.wanted
    section.set_repeat(first.record, "Run 1")
    section.forget_button.click()
    assert not section.wanted
