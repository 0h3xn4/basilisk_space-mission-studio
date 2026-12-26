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
"""Software › Modules and modes (slice SW-22): the modules, the pointing
modes and the changes between them of one spacecraft, checked on Apply and
put into the scenario in one Undo step."""

from pathlib import Path

import pytest

from spacemissionstudio.gui.record_table import _named_text, _named_values
from spacemissionstudio.schema import flight_software as fs
from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATE = next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                 .glob("07_*.json"))


def _editor(qtbot):
    from spacemissionstudio.gui.flight_software_editor import FlightSoftwareEditor

    scenario = load_scenario(_TEMPLATE)
    page = FlightSoftwareEditor()
    qtbot.addWidget(page)
    page.set_scenario(scenario)
    applied = []
    page.section_changed.connect(lambda name, section: applied.append((name, section)))
    return page, scenario, applied


def _type(table, row: int, **cells) -> None:
    for name, text in cells.items():
        table.set_cell(row, table.column(name), text)


def test_modules_modes_and_changes_are_edited_and_applied(qtbot):
    """A steering law with a servo, a safe mode and the change to it: Apply
    hands on the section that the run reads."""
    page, scenario, applied = _editor(qtbot)
    page.modules.add_button.click()
    page.modules.add_button.click()
    _type(page.modules.table, 0, params="K1=0.04, omega_max=0.01")
    _type(page.modules.table, 1, module="rateServoFullNonlinear", params="P=2.5, knownTorquePntB_B=0 0 0.001")
    page.modes.add_button.click()
    _type(page.modes.table, 0, fsw_params="sHatBdyCmd=1 0 0")
    page.transitions.add_button.click()
    _type(page.transitions.table, 0, signal="body_rate_deg_s", value="2", hold_s="30")
    assert page.apply(), page.bar.message.text()
    (name, section), = applied
    assert name == scenario.spacecraft[0].name
    assert section == fs.FlightSoftwareConfig(
        chain=[fs.FswModuleConfig("mrpSteering", {"K1": 0.04, "omega_max": 0.01}),
               fs.FswModuleConfig("rateServoFullNonlinear", {"P": 2.5, "knownTorquePntB_B": [0.0, 0.0, 0.001]})],
        modes=[fs.FswModeConfig("safe", "sunSafePoint", {"sHatBdyCmd": [1.0, 0.0, 0.0]})],
        transitions=[fs.ModeTransitionConfig("nominal", "safe", "body_rate_deg_s", "above", 2.0, 30.0)])
    page.modules.table.selectRow(0)
    assert "omega_max [rad/s]" in page.module_note.text()


def test_a_chain_that_cannot_connect_is_refused_with_its_reason(qtbot):
    """A steering law without a servo, a word in a number cell and an
    unknown value are each named; nothing is handed on."""
    page, _scenario, applied = _editor(qtbot)
    page.modules.add_button.click()
    assert not page.apply() and "put rateServoFullNonlinear after it" in page.bar.message.text()
    _type(page.modules.table, 0, module="mrpPD", params="gain=3")
    assert not page.apply() and "has no parameter 'gain'" in page.bar.message.text()
    _type(page.modules.table, 0, params="K")
    assert not page.apply() and "flight_software.chain[0].params" in page.bar.message.text()
    page.revert()
    assert page.modules.table.row_count() == 0 and applied == []


@pytest.mark.parametrize("values", [
    {"K": 0.1 + 0.2, "axis": [0.0, 1e-9, -1.0]}, {"target_ground_station": "Svalbard, north", "damp": True},
    {"target_ground_station": "12"}, {"target_body": "moon", "n": 3.0}, {}])
def test_the_values_of_a_cell_read_back_exactly(values):
    """Numbers, vectors, names with a comma and names that look like numbers."""
    text = _named_text(values)
    assert (_named_values(text) if text else {}) == values


def test_the_window_puts_the_section_into_the_scenario_and_undo_takes_it_back(qtbot, monkeypatch):
    """Apply in the window: the Scenario editor has the section, an edit of
    the spacecraft's form keeps it, and Undo takes it back."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATE)
    page = window.software_workspace.modules_page
    page.modules.add_button.click()
    _type(page.modules.table, 0, module="mrpPD")
    assert page.apply(), page.bar.message.text()

    def chain():
        section = window.scenario_editor.to_scenario().spacecraft[0].flight_software
        return section.chain if section is not None else None

    assert chain() == [fs.FswModuleConfig("mrpPD")]
    window.on_undo()
    qtbot.waitUntil(lambda: chain() is None, timeout=5000)
