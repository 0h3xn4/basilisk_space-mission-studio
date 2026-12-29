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
"""Run › Run, the section "Ground link": its settings of the run, what it
remembers, the files for the ground tool, and the commands to repeat. The
runs themselves are in test_ground_link_window.py, which needs the C++ part."""

from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATE = next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                 .glob("07_*.json"))


@pytest.fixture
def new_section(qtbot, monkeypatch, tmp_path):
    """Makes a section, as the app does at its start; each with the same settings file."""
    from PySide6.QtCore import QSettings

    from spacemissionstudio.gui import ground_link_section as module

    monkeypatch.setattr(module, "_settings", lambda: QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat))
    monkeypatch.setattr(module.extension, "installed", lambda: True)

    def make():
        found = module.GroundLinkSection()
        qtbot.addWidget(found)
        found.set_run_provider(lambda: module.LinkRun(load_scenario(_TEMPLATE), str(_TEMPLATE.parent), {}, "key"))
        found.show()
        return found
    return make


def _choose(combo, data) -> None:
    combo.setCurrentIndex(combo.findData(data))


def test_the_choices_give_the_settings_of_the_run(new_section):
    """TCP with commands and a wait; over UDP a port for the commands and no wait to choose."""
    section = new_section()
    assert not section.wanted and not section.options.isVisible()
    section.on_check.setChecked(True)
    section.port_spin.setValue(12000)
    settings = section.settings("folder")
    assert (settings.port, settings.transport, settings.wait_s, settings.commands, settings.record_dir) == (
        12000, "tcp", 60.0, False, None)
    section.commands_check.setChecked(True)
    section.wait_check.setChecked(False)
    settings = section.settings("folder")
    assert (settings.wait_s, settings.commands, settings.record_dir, settings.command_port) == (0.0, True, "folder", None)
    assert not section.command_port_spin.isVisible() and section.wait_row.isVisible()
    _choose(section.transport_combo, "udp")
    section.command_port_spin.setValue(12100)
    assert section.command_port_spin.isVisible() and not section.wait_row.isVisible()
    assert section.settings("folder").command_port == 12100


def test_the_choices_are_remembered_but_not_that_the_link_is_on(new_section):
    """The next start of the app has the port and the transport, and opens no port (decision GL-8)."""
    section = new_section()
    section.on_check.setChecked(True)
    section.port_spin.setValue(12345)
    _choose(section.transport_combo, "udp")
    _choose(section.tool_combo, "")
    section.commands_check.setChecked(True)
    section.remember()
    again = new_section()
    assert (again.port_spin.value(), again.transport_combo.currentData(), again.tool_combo.currentData(),
            again.commands_check.isChecked()) == (12345, "udp", "", True)
    assert not again.on_check.isChecked() and not again.wanted


def test_commands_to_repeat_stand_in_for_those_of_a_ground_tool(new_section):
    """While a record is repeated no other command is taken, and the user can go back."""
    section = new_section()
    section.on_check.setChecked(True)
    section.commands_check.setChecked(True)
    section.set_repeat([("sat-1", "100 SET_MODE 1 2\n200 SET_MODE 1 1\n")], "Run 3")
    assert section.repeat_label.text() == "The next run repeats 2 commands of Run 3, each at its step."
    settings = section.settings("folder")
    assert (settings.commands, settings.record_dir, len(settings.repeat)) == (False, None, 1)
    assert not section.commands_check.isEnabled()
    section.on_check.setChecked(False)
    assert section.wanted and section.settings().port is None
    section.forget_button.click()
    assert not section.wanted and section.commands_check.isEnabled() and not section.repeat_part.isVisible()


def test_an_installation_without_the_c_part_says_so(qtbot, monkeypatch):
    """The box is off, with the reason; the files can still be written, for a run on another computer."""
    from spacemissionstudio.gui import ground_link_section as module

    monkeypatch.setattr(module.extension, "installed", lambda: False)
    section = module.GroundLinkSection()
    qtbot.addWidget(section)
    assert not section.on_check.isEnabled() and "C++" in section.on_check.toolTip()
    assert section.write_button.isEnabled()


def test_files_are_written_and_a_failure_is_said(new_section, qtbot, tmp_path):
    """The files of a tool in a child process; a folder that cannot be is refused with its reason."""
    section = new_section()
    _choose(section.tool_combo, "")
    folder = tmp_path / "files"
    folder.mkdir()
    section.write_files(str(folder))
    assert section.cancel_button.isVisible() and not section.write_button.isEnabled()
    qtbot.waitUntil(lambda: section._worker is None, timeout=120_000)
    assert "They fit this scenario" in section.files_label.text(), section.files_label.text()
    assert list(folder.rglob("*.xml")) and section.folder_button.isVisible()
    section.port_spin.setValue(20000)
    assert "other settings of the link" in section.files_label.text()
    file = tmp_path / "a_file"
    file.write_text("x")
    section.write_files(str(file))
    qtbot.waitUntil(lambda: section._worker is None, timeout=120_000)
    assert section.files_label.text().startswith("Not written")


def test_cancel_ends_the_writing(new_section, qtbot, tmp_path):
    """Cancel gives the button back at once."""
    section = new_section()
    worker_of = section
    section.write_files(str(tmp_path))
    worker = worker_of._worker
    section.cancel_button.click()
    assert section._worker is None and section.write_button.isEnabled()
    qtbot.waitUntil(worker.isFinished, timeout=30_000)


def test_only_runs_with_a_link_show_the_section(qtbot):
    """A batch, a sweep, a solve and a debug run have no ground link."""
    from spacemissionstudio.gui.run_page import RunPage

    page = RunPage()
    qtbot.addWidget(page)
    shown = set()
    for mode in page.pages:
        page.show_mode(mode)
        if page.ground_link.isVisibleTo(page):
            shown.add(mode)
    assert shown == {"single", "sil"}
