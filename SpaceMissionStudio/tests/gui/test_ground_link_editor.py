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
"""Scenario › Ground link: the intervals of the packets and the numbers of
the flight software program's commands, checked on Apply and put into the
scenario in one Undo step."""

from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.ground_link import (CommandArgumentConfig, GroundLinkConfig, LinkPacketConfig,
                                                   ProgramCommandConfig)

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_WHEELS = next(_TEMPLATES.glob("07_*.json"))
_TWO = next(_TEMPLATES.glob("49_*.json"))


def _editor(qtbot, template=_WHEELS):
    from spacemissionstudio.gui.ground_link_editor import GroundLinkEditor

    scenario = load_scenario(template)
    page = GroundLinkEditor()
    qtbot.addWidget(page)
    page.set_scenario(scenario)
    applied = []
    page.section_changed.connect(lambda name, section: applied.append((name, section)))
    return page, scenario, applied


def _type(table, row: int, **cells) -> None:
    for name, text in cells.items():
        table.set_cell(row, table.column(name), text)


def test_intervals_packets_and_commands_are_edited_and_applied(qtbot):
    """Apply hands on what the run and the files read; the defaults again are no section."""
    page, scenario, applied = _editor(qtbot)
    page.interval.setValue(10.0)
    page.packets.add_button.click()
    page.packets.add_button.click()
    _type(page.packets.table, 0, packet="WHEELS", interval_s="0.5")
    _type(page.packets.table, 1, packet="SUN", sent="no")
    for _ in range(3):
        page.arguments.add_button.click()
    _type(page.arguments.table, 0, command="SET_GAIN", name="KP", unit="N*m", minimum="0", maximum="2")
    _type(page.arguments.table, 1, command="SET_GAIN", name="KD")
    _type(page.arguments.table, 2, command="SET_MODE", name="MODE", unit="")
    assert page.apply(), page.bar.message.text()
    assert applied == [(scenario.spacecraft[0].name, GroundLinkConfig(
        10.0, [LinkPacketConfig("WHEELS", 0.5, True), LinkPacketConfig("SUN", 10.0, False)],
        [ProgramCommandConfig("SET_GAIN", [CommandArgumentConfig("KP", "N*m", 0.0, 2.0), CommandArgumentConfig("KD")]),
         ProgramCommandConfig("SET_MODE", [CommandArgumentConfig("MODE")])]))]
    assert not page.apply() and page.bar.message.text() == "No change to apply."
    page.interval.setValue(1.0)
    for records in (page.packets, page.arguments):
        while records.table.row_count():
            records.table.selectRow(0)
            records.remove_button.click()
    assert page.apply() and applied[-1][1] is None


def test_values_that_do_not_fit_are_refused_with_their_place(qtbot):
    """A word in a number, a packet twice and a range the wrong way round: each is named and nothing changes."""
    page, _scenario, applied = _editor(qtbot)
    page.packets.add_button.click()
    _type(page.packets.table, 0, interval_s="often")
    assert not page.apply() and "ground_link.packets[0].interval_s" in page.bar.message.text()
    _type(page.packets.table, 0, interval_s="1")
    page.packets.add_button.click()
    _type(page.packets.table, 1, packet="WHEELS")
    assert not page.apply() and "WHEELS is there more than once" in page.bar.message.text()
    page.revert()
    page.arguments.add_button.click()
    _type(page.arguments.table, 0, minimum="2", maximum="1")
    assert not page.apply() and "minimum 2.0 is over maximum 1.0" in page.bar.message.text()
    assert applied == []


def test_each_spacecraft_keeps_its_edits_while_another_is_shown(qtbot):
    """The edits of the first spacecraft are there again after a look at the second."""
    page, scenario, applied = _editor(qtbot, _TWO)
    first, second = (sc.name for sc in scenario.spacecraft[:2])
    page.interval.setValue(5.0)
    page.spacecraft.setCurrentText(second)
    assert page.interval.value() == 1.0
    page.spacecraft.setCurrentText(first)
    assert page.interval.value() == 5.0
    assert page.apply() and applied == [(first, GroundLinkConfig(5.0))]


def test_a_problem_opens_the_page_at_its_spacecraft(qtbot):
    """The Problems panel's row about a spacecraft's ground link: this page, that spacecraft and the reason."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor, scenario = ScenarioEditorWidget(), load_scenario(_TWO)
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)
    editor.ground_link_editor.set_scenario(scenario)
    name = scenario.spacecraft[1].name
    message = f"{name}: ground_link.interval_s must be 0 or more"
    editor.show_spacecraft_problem(name, "ground_link.interval_s", message)
    assert editor.page_tree.tree.currentItem() is editor.ground_link_item
    assert editor.ground_link_editor.spacecraft.currentText() == name
    assert editor.ground_link_editor.bar.message.text() == message


def test_the_packets_of_the_scenario_are_listed_for_the_table(qtbot):
    """A child process builds the scenario; the column then offers each packet, and a row says what it is."""
    page, _scenario, _applied = _editor(qtbot)
    page.list_button.click()
    assert page.list_button.text() == "Cancel"
    qtbot.waitUntil(lambda: page._worker is None, timeout=120_000)
    assert "ORBIT_AND_ATTITUDE" in page._packet_names(), page.bar.message.text()
    page.packets.add_button.click()
    page.packets.table.selectRow(0)
    assert "APID 0x" in page.packet_note.text()
    _type(page.packets.table, 0, packet="WHEELZ")
    assert page.packet_note.text() == "This scenario has no packet WHEELZ."


def test_the_window_puts_the_values_into_the_scenario_and_undo_takes_them_back(qtbot, monkeypatch):
    """Apply on the page: the scenario has the values, and Undo takes them back."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_WHEELS)
    editor = window.scenario_editor
    editor.page_tree.tree.setCurrentItem(editor.ground_link_item)
    assert window.current_view() is editor
    editor.ground_link_editor.interval.setValue(2.0)
    assert editor.ground_link_editor.apply()

    def section():
        return editor.to_scenario().spacecraft[0].ground_link

    assert section() == GroundLinkConfig(2.0)
    window.on_undo()
    qtbot.waitUntil(lambda: section() is None, timeout=5000)
    assert editor.ground_link_editor.interval.value() == 1.0
