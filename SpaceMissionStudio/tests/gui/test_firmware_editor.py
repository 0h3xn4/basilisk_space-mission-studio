#
#  ISC License
#
#  Copyright (c) 2026, Autonomous Vehicle Systems Lab, University of Colorado at Boulder
#
#  Permission to use, copy, modify, and/or distribute this software for any
#  purpose with or without fee is hereby granted, provided that the above
#  copyright notice and this permission notice appear in all copies.
#
#  THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
#  WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
#  MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
#  ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
#  WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
#  ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
#  OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
#
"""The firmware section's forms (decisions FE-1 to FE-6): Software ›
Firmware › Setup edits a project's build settings, bus, plant values and
own cases with their criteria, faults, profile and dispersions; Software ›
SIL criteria edits each spacecraft's SIL criteria and faults. Apply checks
the section as Validate does and hands it on; a refused value is shown
with its place and nothing changes; an edit elsewhere keeps the edits not
applied; and the window puts the section into the scenario (Undo takes it
back). These values could only be edited in the file before."""

import json
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.schema import firmware as fw
from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATE = next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                 .glob("07_*.json"))
_WHEEL = {"id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
          "spacecraft": "sat-1", "devices": ["rw-1"], "source": {"folder": "fw"}}


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The app's firmware folder in the test's folder (short on Windows: FB-11)."""
    root = Path(tempfile.mkdtemp(prefix="smsp")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    monkeypatch.setattr("spacemissionstudio.fil.compilers.data_dir", lambda: root)
    return root


def _data(project: dict | None = None) -> dict:
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [project or _WHEEL]}
    return data


def _scenario(tmp_path: Path, data: dict):
    (tmp_path / "fw").mkdir(exist_ok=True)
    path = tmp_path / "wheel.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path, load_scenario(path)


def _setup(qtbot, tmp_path, data: dict | None = None):
    """Software › Firmware on the scenario, its Setup tab and what Apply hands on."""
    from spacemissionstudio.gui.firmware_page import SETUP_TAB, FirmwarePage

    path, scenario = _scenario(tmp_path, data or _data())
    page = FirmwarePage()
    qtbot.addWidget(page)
    page.set_scenario(scenario, path)
    page.refresh()
    page.wait()
    page.tabs.setCurrentIndex([page.tabs.tabText(k) for k in range(page.tabs.count())].index(SETUP_TAB))
    applied = []
    page.section_changed.connect(applied.append)
    return page, page.setup, scenario, applied


def _cell(table, row: int, name: str, text: str) -> None:
    table.set_cell(row, table.column(name), text)


def test_setup_edits_the_build_bus_plant_and_a_case_with_its_lists(qtbot, home, tmp_path):
    """Each value the file held alone is set on Setup: the rate, the file
    patterns, a frame parser, the defines, include folders, extra flags and
    warnings as errors, the bus, a plant value and a new case with a
    criterion, a fault, a profile segment and a dispersion. Apply hands on
    a section that validates with them."""
    page, setup, scenario, applied = _setup(qtbot, tmp_path)
    assert page.project().id == "wheel-fw" and setup.project().id == "wheel-fw"
    setup.name.setText("Wheel controller")
    setup.rate.setText("200")
    setup.include.setText("src/**/*.c, include/**/*.h")
    setup.exclude.setText("tests/**")
    setup.entry["parse"].setText("my_parse")
    setup.warnings_as_errors.setChecked(True)
    setup.defines.setText("SIMULATION=1, FAST")
    setup.include_dirs.setText("include, lib/include")
    setup.extra_flags.setText("-DEXTRA=2 -fno-common")
    setup.bus_kind.setCurrentText("can")
    setup.can_id.setValue(0x123)
    row = setup._plant_names.index("kt_Nm_per_A")
    _cell(setup.plant, row, "value", "0.031")
    setup.add_case()
    cases = setup.cases.table
    _cell(cases, 0, "id", "RW-90")
    _cell(cases, 0, "duration_s", "2")
    _cell(cases, 0, "runs", "3")
    _cell(cases, 0, "seed", "7")
    for key, cells in (("criteria", {"metric": "max_abs", "signal": "motor_torque_Nm", "limit": "0.2",
                                     "window": "0.5, 1.5", "options": ""}),
                       ("faults", {"kind": "friction", "start_s": "1", "end_s": "1.5", "value": "0.001"}),
                       ("profile", {"signal": "cmd_torque_Nm", "kind": "ramp", "start_value": "0.1", "value": "0.5", "end_s": "1",
                                    "scale": "torque_max"}),
                       ("dispersions", {"parameter": "kt_Nm_per_A", "std_deviation": "0.001"})):
        setup.lists[key].add_button.click()
        for name, text in cells.items():
            _cell(setup.lists[key].table, 0, name, text)
    assert setup.apply(), setup.bar.message.text()
    project = applied[-1].project("wheel-fw")
    assert (project.name, project.rate_hz, project.source.entry.parse) == ("Wheel controller", 200.0, "my_parse")
    assert project.source.include == ["src/**/*.c", "include/**/*.h"] and project.source.exclude == ["tests/**"]
    assert project.source.defines == {"SIMULATION": "1", "FAST": ""}
    assert project.source.include_dirs == ["include", "lib/include"]
    assert project.source.extra_flags == ["-DEXTRA=2", "-fno-common"] and project.source.warnings_as_errors
    assert project.bus == fw.BusConfig(kind="can", can_id=0x123)
    assert project.plant == {"kt_Nm_per_A": 0.031}
    (case,) = project.cases
    assert (case.id, case.duration_s, case.runs, case.seed) == ("RW-90", 2.0, 3, 7)
    assert case.criteria[0].window == [0.5, 1.5] and case.criteria[0].signal == "motor_torque_Nm"
    assert case.faults == [fw.BenchFault(kind="friction", start_s=1.0, end_s=1.5, value=0.001)]
    assert case.profile[0].kind == "ramp" and case.profile[0].start_value == 0.1
    assert case.dispersions == [fw.DispersionSpec(parameter="kt_Nm_per_A", kind="normal", std_deviation=0.001)]
    fw.validate_section(applied[-1], scenario)


def test_a_refused_value_is_shown_with_its_place_and_nothing_changes(qtbot, home, tmp_path):
    """A case with no criterion, a word in a number cell and a plant value
    the drive refuses: Apply says why and where, and hands nothing on."""
    _page, setup, _scenario, applied = _setup(qtbot, tmp_path)
    setup.add_case()
    assert not setup.apply()
    assert "cases[0]" in setup.bar.message.text() and "criterion" in setup.bar.message.text()
    setup.lists["criteria"].add_button.click()
    _cell(setup.cases.table, 0, "duration_s", "long")
    assert not setup.apply() and "duration_s" in setup.bar.message.text()
    _cell(setup.cases.table, 0, "duration_s", "1")
    _cell(setup.plant, setup._plant_names.index("kt_Nm_per_A"), "value", "-1")
    assert not setup.apply() and "plant" in setup.bar.message.text()
    assert applied == []


def test_cases_keep_their_own_lists_and_an_edit_elsewhere_keeps_them(qtbot, home, tmp_path):
    """Two cases each keep their criteria while the other is shown, and the
    page refreshing on an edit elsewhere (the same project) keeps the edits
    not applied; Revert shows the scenario's values again."""
    page, setup, scenario, _applied = _setup(qtbot, tmp_path)
    setup.add_case()
    setup.lists["criteria"].add_button.click()
    _cell(setup.lists["criteria"].table, 0, "limit", "4")
    setup.add_case()
    assert setup.lists["criteria"].table.row_count() == 0
    setup.cases.table.set_current_row(0)
    assert setup.lists["criteria"].table.cell(0, setup.lists["criteria"].table.column("limit")) == "4"
    page.set_scenario(scenario, None)
    page.refresh()
    assert setup.cases.table.row_count() == 2
    setup.revert()
    assert setup.cases.table.row_count() == 0 and setup.copy_button.isEnabled()


def test_copy_the_standard_cases_makes_them_the_projects_own_unchanged(qtbot, home, tmp_path):
    """Copy the standard cases shows the cases that run now as the
    project's own; applied, they are the same cases (no result changes)."""
    _page, setup, _scenario, applied = _setup(qtbot, tmp_path)
    standard = setup._standard_cases()
    assert standard
    setup.copy_standard_cases()
    assert setup.cases.table.row_count() == len(standard)
    assert setup.apply(), setup.bar.message.text()
    assert applied[-1].project("wheel-fw").cases == standard


def test_an_unchanged_form_hands_nothing_on(qtbot, home, tmp_path):
    """A project with its own cases shown and applied unchanged: no new
    section (no Undo step, no file change)."""
    project = dict(_WHEEL, plant={"kt_Nm_per_A": 0.03}, bus={"kind": "space_packet", "apid": 5},
                   cases=[{"id": "RW-02", "kind": "bench", "duration_s": 3,
                           "profile": [{"signal": "cmd_mode", "kind": "hold", "value": 1}],
                           "criteria": [{"metric": "max_abs", "signal": "motor_torque_Nm", "comparator": "<=",
                                         "limit": 1, "options": {"band": 0.02}}],
                           "faults": [{"kind": "bit_flip", "signal": "cmd_mode", "bit": 3}]}])
    _page, setup, _scenario, applied = _setup(qtbot, tmp_path, _data(project))
    assert setup.bus_kind.currentText() == "space_packet" and setup.apid.value() == 5
    assert not setup.apply() and setup.bar.message.text() == "No change to apply."
    assert applied == []


def test_the_sil_criteria_page_edits_criteria_and_faults(qtbot, tmp_path):
    """Software › SIL criteria: a criterion and a fault for the spacecraft
    and a requirement; Apply hands on the section with the entry, a
    refused fault says why, and removing both lists removes the entry."""
    from spacemissionstudio.gui.firmware_editor import SilEditor

    _path, scenario = _scenario(tmp_path, _data())
    page = SilEditor()
    qtbot.addWidget(page)
    page.set_scenario(scenario)
    applied = []
    page.section_changed.connect(applied.append)
    assert page.spacecraft.currentText() == "sat-1"
    page.requirement.setText("AOCS-REQ-7")
    page.criteria.add_button.click()
    _cell(page.criteria.table, 0, "limit", "0.5")
    page.faults.add_button.click()
    _cell(page.faults.table, 0, "kind", "noise")
    assert not page.apply() and "faults[0]" in page.bar.message.text()
    _cell(page.faults.table, 0, "signal", "NavAtt.sigma_BN[0]")
    _cell(page.faults.table, 0, "value", "0.01")
    page.commands.add_button.click()
    _cell(page.commands.table, 0, "time_s", "5")
    _cell(page.commands.table, 0, "name", "set_gain")
    _cell(page.commands.table, 0, "arguments", "0.4, twelve")
    assert not page.apply() and "commands[0].arguments" in page.bar.message.text()
    _cell(page.commands.table, 0, "arguments", "0.4, 12")
    assert page.apply(), page.bar.message.text()
    (entry,) = applied[-1].sil
    assert entry.commands == [fw.SilCommand(5.0, "set_gain", [0.4, 12.0])]
    assert entry.spacecraft == "sat-1" and entry.requirement == "AOCS-REQ-7"
    assert entry.criteria[0] == fw.CriterionConfig(metric="max_abs", signal="pointing_error_deg", comparator="<=",
                                                   limit=0.5, unit="deg")
    assert entry.faults[0].kind == "noise" and entry.faults[0].signal == "NavAtt.sigma_BN[0]"
    assert applied[-1].projects == scenario.firmware.projects
    scenario.firmware = applied[-1]
    page.set_scenario(scenario)
    page.criteria.table.set_current_row(0)
    page.criteria.table.remove_current()
    page.faults.table.set_current_row(0)
    page.faults.table.remove_current()
    assert page.apply() and [(e.criteria, e.faults, len(e.commands)) for e in applied[-1].sil] == [([], [], 1)]
    page.commands.table.set_current_row(0)
    page.commands.table.remove_current()
    assert page.apply() and applied[-1].sil == []


def test_the_window_applies_setup_and_undo_takes_it_back(qtbot, monkeypatch, tmp_path):
    """Setup's Apply in the window: the Scenario editor's section has the
    edit, the page shows it, and Undo takes it back."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    path, _scenario_read = _scenario(tmp_path, _data())
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(path)
    page = window.software_workspace.firmware_page
    page.refresh()
    assert page.setup.project() is not None
    page.setup.defines.setText("SIMULATION=1")
    assert page.setup.apply(), page.setup.bar.message.text()
    assert window.scenario_editor.firmware().projects[0].source.defines == {"SIMULATION": "1"}
    qtbot.waitUntil(lambda: page.project() is not None and page.project().source.defines == {"SIMULATION": "1"},
                    timeout=5000)
    window.on_undo()
    qtbot.waitUntil(lambda: window.scenario_editor.firmware().projects[0].source.defines == {}, timeout=5000)


def test_setup_edits_the_projects_own_build(qtbot, home, tmp_path):
    """One command per line and the program they make; both empty: the
    app's own build again. A program without commands is refused."""
    _page, setup, scenario, applied = _setup(qtbot, tmp_path)
    setup.build_commands.setPlainText("cmake -S . -B out\n\n  cmake --build out  \n")
    setup.build_program.setText("out/firmware")
    assert setup.apply(), setup.bar.message.text()
    build = applied[-1].project("wheel-fw").source.build
    assert build == fw.BuildCommands(["cmake -S . -B out", "cmake --build out"], "out/firmware")
    fw.validate_section(applied[-1], scenario)
    setup.build_commands.setPlainText("")
    assert not setup.apply() and "commands" in setup.bar.message.text()
    setup.build_program.setText("")
    assert setup.apply() and applied[-1].project("wheel-fw").source.build is None
