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
"""A run of the window with the ground link, and a ground tool of the test on
a socket: Run › Run shows what the link does, Results › Ground Link what it
did, and a run with the recorded commands repeats the results (milestone M5 of
docs/ground-link/GROUND_LINK_PLAN.md).

The workflow "SpaceMissionStudio C++" runs this on Linux and on Windows,
because the link is part of the C++ build."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
    pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link", allow_module_level=True)

_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(_ROOT / "cpp" / "tests"), str(_ROOT / "tests")]

from ground_link_packets import CommandWriter  # noqa: E402 -- the folders are on the path only now
from ground_link_runs import Commander, GroundTool, differences, free_port, scenario  # noqa: E402

from spacemissionstudio.ground_link.description import description_of  # noqa: E402
from spacemissionstudio.ground_link.xtce import xtce  # noqa: E402

pytestmark = pytest.mark.requires_gui

_LONG_MS = 120_000  # [ms] for a run with its build, on a slow computer


@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    """The window with a short scenario with wheels, its ground link on with a free port."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import ground_link_section, main_window_ground_link
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(main_window_ground_link, "commands_folder", lambda: tmp_path / "commands")
    monkeypatch.setattr(ground_link_section, "_settings", lambda: ground_link_section.QSettings(
        str(tmp_path / "settings.ini"), ground_link_section.QSettings.Format.IniFormat))
    found = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(found)
    path = tmp_path / "short.json"
    scenario("07", 400).save(path)
    assert found.open_path(path)
    found.show()
    section = found.run_page.ground_link
    section.port_spin.setValue(free_port())
    section.on_check.setChecked(True)
    return found


def _run(window, qtbot) -> None:
    """Press Run and wait for the end of the run."""
    before = window.run_history.next_number
    window.run_action.trigger()
    qtbot.waitUntil(lambda: window.run_history.next_number > before and window.run_action.isEnabled(), timeout=_LONG_MS)


def test_a_run_takes_a_command_and_the_next_run_repeats_it(window, qtbot):
    """The command is on the live view and in Results, and the repeated run gives the same results."""
    section, live, page = window.run_page.ground_link, window.run_page.ground_live, window.ground_link_results
    section.commands_check.setChecked(True)
    flown = window.scenario_editor.to_scenario()
    name = flown.spacecraft[0].name
    writer = CommandWriter(xtce(description_of(flown, name)))
    seen = []
    look = live.look
    live._timer.timeout.disconnect()
    live._timer.timeout.connect(lambda: (look(), seen.append((live.view.report.state if live.view.report else "",
                                                              live.view.values.row_count()))))
    Commander(section.port_spin.value(), flown.sim_settings.dynamics_task_rate_s,
              [(100, writer.write("SET_WHEEL_AVAILABLE", WHEEL="WHEEL_1", AVAILABLE="NO"))])
    _run(window, qtbot)

    assert not live.isVisibleTo(window) and live.session is None
    assert any(rows for _, rows in seen), "the live view never showed the values of a packet"
    assert window.results_views.indexOf(page) >= 0
    report = page.view.report
    assert (report.commands_accepted, report.commands_refused, page.view.commands.row_count()) == (1, 0, 1)
    assert page.repeat_button.isVisibleTo(page) and page._folder is not None
    first = window.results_widget._current_run.result

    page.repeat_button.click()
    assert window.current_view() is window.run_page and "repeats 1 command of Run 1" in section.repeat_label.text()
    section.on_check.setChecked(False)
    _run(window, qtbot)
    assert window.ground_link_results.view.report.port is None
    assert differences(first, window.results_widget._current_run.result) == []

    section.forget_button.click()
    _run(window, qtbot)
    assert window.results_views.indexOf(page) < 0, "a run without a link has no page"
    assert differences(first, window.results_widget._current_run.result) != []


def test_a_run_waits_for_the_ground_tool_and_can_start_without_it(window, qtbot):
    """While it waits, the page says where the ground tool connects, and a button starts the run."""
    live = window.run_page.ground_live
    window.run_action.trigger()
    qtbot.waitUntil(lambda: live.view.start_button.isVisibleTo(live), timeout=_LONG_MS)
    assert window.current_view() is window.run_page
    assert f"port {window.run_page.ground_link.port_spin.value()}, TCP" in live.view.state_label.text()
    live.view.start_button.click()
    qtbot.waitUntil(lambda: window.ground_link_results.view.report is not None, timeout=_LONG_MS)
    assert window.ground_link_results.view.report.packets_sent == 0
    assert not window.run_problems


def test_cancel_ends_the_wait(window, qtbot):
    """Cancel stops a run that waits, and the window is ready for the next one."""
    live = window.run_page.ground_live
    window.run_action.trigger()
    qtbot.waitUntil(lambda: live.view.start_button.isVisibleTo(live), timeout=_LONG_MS)
    window.abort_action.trigger()
    qtbot.waitUntil(lambda: window.run_action.isEnabled(), timeout=_LONG_MS)
    assert live.session is None


def test_a_port_in_use_refuses_the_run_with_the_reason(window, qtbot):
    """Another program on the port: the run fails with that reason, and no simulation runs."""
    import socket

    with socket.socket() as other:
        other.bind(("127.0.0.1", window.run_page.ground_link.port_spin.value()))
        other.listen()
        window.run_action.trigger()
        qtbot.waitUntil(lambda: window.run_action.isEnabled() and bool(window.run_problems), timeout=_LONG_MS)
    assert "port" in window.run_problems[-1]


def test_the_files_for_a_tool_are_written_in_a_child_process(window, qtbot, tmp_path):
    """The section says that they fit, and after a change of the scenario that they do not."""
    section, folder = window.run_page.ground_link, tmp_path / "files"
    folder.mkdir()
    window.show_view(window.run_page)
    section.write_files(str(folder))
    qtbot.waitUntil(lambda: section._worker is None, timeout=_LONG_MS)
    assert "They fit this scenario" in section.files_label.text(), section.files_label.text()
    assert list(folder.rglob("*.xml"))
    section.port_spin.setValue(section.port_spin.value() - 5)
    assert "other settings of the link" in section.files_label.text()


def test_a_run_with_a_pace_gives_time_for_a_command(window, qtbot):
    """As the how-to says: a pace holds the run back, and the link sends all the same."""
    page = window.run_page
    page.live_view_check.setChecked(True)
    page.pacing_combo.setCurrentIndex(page.pacing_combo.findData(100.0))
    GroundTool(page.ground_link.port_spin.value())
    _run(window, qtbot)
    assert window.last_run_seconds >= 4.0  # [s] 400 s of the simulation at 100 times real time
    assert window.ground_link_results.view.report.packets_not_sent == 0


def test_the_how_to_opens_in_the_app(window, qtbot):
    """The button shows the bundled page."""
    window.run_page.ground_link.how_to_button.click()
    assert window._model_dialog.windowTitle() == "How-to" and window._model_dialog.path.name == "ground-link.md"


def test_a_tool_that_leaves_is_named_while_the_run_goes_on(window, qtbot):
    """A ground tool that closes the connection leaves a note with the time, and the run ends as usual."""
    tool = GroundTool(window.run_page.ground_link.port_spin.value(), then=lambda connection: connection.recv(1000), reads=False)
    tool.leave.set()  # once it has read this much
    _run(window, qtbot)
    assert window.ground_link_results.view.report.packets_sent > 0
