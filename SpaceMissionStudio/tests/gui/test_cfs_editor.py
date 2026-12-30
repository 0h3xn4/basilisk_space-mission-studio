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
"""Scenario › NASA cFS: the interval, the message IDs and the time of cFS,
checked on Apply and put into the scenario in one Undo step."""

from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.cfs import CfsConfig, CfsLimitsConfig, CfsMessageConfig, CfsMissionConfig

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_WHEELS = next(_TEMPLATES.glob("07_*.json"))
_TWO = next(_TEMPLATES.glob("49_*.json"))
_MODES = next(_TEMPLATES.glob("56_*.json"))
_SPEEDS = "reactionWheels_rwSpeedOutMsg"


def _editor(qtbot, template=_WHEELS):
    from spacemissionstudio.gui.cfs_editor import CfsEditor

    scenario = load_scenario(template)
    page = CfsEditor()
    qtbot.addWidget(page)
    page.set_scenario(scenario)
    applied = []
    page.section_changed.connect(lambda name, section: applied.append((name, section)))
    return page, scenario, applied


def _type(table, row: int, **cells) -> None:
    for name, text in cells.items():
        table.set_cell(row, table.column(name), text)


def test_each_value_is_edited_and_applied(qtbot):
    """Apply hands on what the run and the files read; the defaults again are no section."""
    page, scenario, applied = _editor(qtbot)
    page.interval.setValue(0.5)
    page.telemetry_base.setText("0x0B00")
    page.command_base.setText(" 0x1B00 ")
    page.messages.add_button.click()
    page.messages.add_button.click()
    _type(page.messages.table, 0, message=_SPEEDS, id="0x0B42", interval_s="0.1")
    _type(page.messages.table, 1, message="simpleNav_attOutMsg", interval_s="", sent="no")
    page.epoch.setText("2000-01-01T00:00:00")
    page.leaps.setValue(32)
    page.scale.setCurrentText("UTC")
    page.sample.setValue(0.5)
    page.sequences.setValue(20)
    assert not page.leaps.isEnabled(), "the seconds of a UTC clock have the leap seconds in them"
    assert page.apply(), page.bar.message.text()
    expected = CfsConfig(0.5, "0x0B00", "0x1B00", CfsMissionConfig("2000-01-01T00:00:00", "UTC", 32),
                         [CfsMessageConfig(_SPEEDS, "0x0B42", 0.1), CfsMessageConfig("simpleNav_attOutMsg", None, None, False)],
                         CfsLimitsConfig("app", 0.5, 20))
    assert applied == [(scenario.spacecraft[0].name, expected)]
    assert not page.apply() and page.bar.message.text() == "No change to apply."

    scenario.spacecraft[0].cfs = expected
    again, _scenario, _applied = _editor(qtbot)
    again.set_scenario(scenario)
    assert again.edited_section() == expected, "the page shows a section as it is"

    default = CfsConfig()
    page.interval.setValue(default.interval_s)
    page.telemetry_base.setText(default.telemetry_base)
    page.command_base.setText(default.command_base)
    page.epoch.setText(default.mission.epoch)
    page.scale.setCurrentText(default.mission.time_scale)
    page.leaps.setValue(default.mission.leap_seconds)
    page.sample.setValue(default.limits.sample_s)
    page.sequences.setValue(default.limits.sequences)
    while page.messages.table.row_count():
        page.messages.table.selectRow(0)
        page.messages.remove_button.click()
    assert page.apply() and applied[-1][1] is None


@pytest.mark.parametrize("change, said", [
    (lambda page: page.telemetry_base.setText("0x1A00"), "cfs.telemetry_base '0x1A00' must be a message ID of cFS for telemetry"),
    (lambda page: page.command_base.setText("2560"), "cfs.command_base '2560' must be a message ID of cFS for commands"),
    (lambda page: page.epoch.setText("yesterday"), "cfs.mission.epoch 'yesterday' must be a date and time"),
    (lambda page: (page.messages.add_button.click(), _type(page.messages.table, 0, interval_s="often")),
     "cfs.messages[0].interval_s"),
    (lambda page: page.decided_by.setCurrentText("cFS"), "the flight software has no mode changes"),
    (lambda page: (page.messages.add_button.click(), page.messages.add_button.click()), "is there more than once"),
])
def test_a_value_that_does_not_fit_is_refused_with_its_place(qtbot, change, said):
    """Each is named, and nothing changes until it is right."""
    page, _scenario, applied = _editor(qtbot)
    change(page)
    assert not page.apply() and said in page.bar.message.text(), page.bar.message.text()
    page.revert()
    assert not page.apply() and page.bar.message.text() == "No change to apply." and applied == []


def test_cfs_can_decide_the_mode_changes(qtbot):
    """Template 56 has two, for which the four sequences of the sample mission are enough, and one is not."""
    page, _scenario, applied = _editor(qtbot, _MODES)
    page.decided_by.setCurrentText("cFS")
    assert "A run without one does not start" in page.limits_note.text()
    page.sequences.setValue(1)
    assert not page.apply() and "need 2 relative sequences" in page.bar.message.text()
    page.sequences.setValue(4)
    assert page.apply() and applied[-1][1].limits == CfsLimitsConfig("cfs")


def test_each_spacecraft_keeps_its_edits_while_another_is_shown(qtbot):
    """The edits of the first spacecraft are there again after a look at the second."""
    page, scenario, applied = _editor(qtbot, _TWO)
    first, second = (sc.name for sc in scenario.spacecraft[:2])
    page.interval.setValue(5.0)
    page.messages.add_button.click()
    page.spacecraft.setCurrentText(second)
    assert page.interval.value() == 1.0 and page.messages.table.row_count() == 0
    page.spacecraft.setCurrentText(first)
    assert page.interval.value() == 5.0 and page.messages.table.row_count() == 1
    assert page.apply() and [name for name, _ in applied] == [first]


def test_a_problem_opens_the_page_at_its_spacecraft(qtbot):
    """The Problems panel's row about a spacecraft's cFS: this page, that spacecraft and the reason."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor, scenario = ScenarioEditorWidget(), load_scenario(_TWO)
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)
    editor.cfs_editor.set_scenario(scenario)
    name = scenario.spacecraft[1].name
    message = f"{name}: cfs.interval_s must be in [0, 1e+07] s"
    editor.show_spacecraft_problem(name, "cfs.interval_s", message)
    assert editor.page_tree.tree.currentItem() is editor.cfs_item
    assert editor.cfs_editor.spacecraft.currentText() == name and editor.cfs_editor.bar.message.text() == message


def test_the_messages_of_the_flight_software_are_listed_for_the_table(qtbot):
    """A child process builds the scenario; the column then offers each message, and a row says what it is."""
    page, _scenario, _applied = _editor(qtbot)
    page.list_button.click()
    assert page.list_button.text() == "Cancel"
    qtbot.waitUntil(lambda: page._worker is None, timeout=120_000)
    assert _SPEEDS in page._names(), page.bar.message.text()
    page.messages.add_button.click()
    page.messages.table.selectRow(0)
    _type(page.messages.table, 0, message=_SPEEDS)
    assert page.message_note.text().startswith(f"{_SPEEDS}, 0x0A11: RWSpeed, 576 octets, input")
    _type(page.messages.table, 0, message="wheels")
    assert page.message_note.text() == "This flight software has no message wheels."


def test_the_window_puts_the_values_into_the_scenario_and_undo_takes_them_back(qtbot, monkeypatch):
    """Apply on the page: the scenario has the values, and Undo takes them back."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_WHEELS)
    editor = window.scenario_editor
    editor.page_tree.tree.setCurrentItem(editor.cfs_item)
    assert window.current_view() is editor
    editor.cfs_editor.interval.setValue(2.0)
    assert editor.cfs_editor.apply()

    def section():
        return editor.to_scenario().spacecraft[0].cfs

    assert section() == CfsConfig(2.0)
    window.on_undo()
    qtbot.waitUntil(lambda: section() is None, timeout=5000)
    assert editor.cfs_editor.interval.value() == 1.0
