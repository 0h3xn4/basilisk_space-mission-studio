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
"""A user can make template 58 (their own flight software in C) from an
empty scenario (Burki, 2026-12-30: each feature and setting of a template
or example must be recreatable by the user from scratch in a new scenario),
and the C code with it.

The test clicks and types in the window as a user does, then saves the
scenario, adds the project with the New Firmware Test wizard, which writes
the C files, and fills in Software › SIL criteria.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from field_probe import diff  # noqa: E402 -- the folder is on the path only now
from typed_scenario import (cells, choose_body, general_and_environment, new_window, show,  # noqa: E402
                            spacecraft, type_in)

from spacemissionstudio import api  # noqa: E402

pytestmark = [pytest.mark.requires_gui, pytest.mark.requires_basilisk]
_TEMPLATE = "58_flight_software_in_c"


def _unloading(form, want) -> None:
    form.magnetic_momentum_management_group.setChecked(True)
    for box, value in zip(form.mmm_wheel_speed_biases.boxes(), want.wheel_speed_biases_rad_s):
        type_in(box, value)
    type_in(form.mmm_c_gain, want.c_gain)


def _project(window, want, monkeypatch) -> None:
    """Software › Firmware, New Firmware Test...: the complete flight software in C, its files written."""
    def run(wizard) -> bool:
        wizard.choice_list.setCurrentRow(next(k for k, choice in enumerate(wizard.choices) if choice.starter))
        wizard.go(1)
        wizard.folder_edit.setText(want.source.folder)
        wizard.create_starter()
        wizard.wait()
        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()  # the worker's answer
        assert "flight_software.c" in wizard.starter_note.text(), wizard.starter_note.text()
        wizard.name_edit.setText(want.name)
        wizard.go(3)
        return wizard.create()

    monkeypatch.setattr(window, "exec_firmware_wizard", run)
    window.commands["software.new_firmware_test"].action.trigger()


def _criteria(page, want) -> None:
    """Software › SIL criteria: what the run is judged on, the fault and the commands."""
    page.requirement.setText(want.requirement)
    for each in want.criteria:
        page.criteria.add_button.click()
        table = page.criteria.table
        cells(table, table.row_count() - 1, metric=each.metric, signal=each.signal, comparator=each.comparator,
              limit=each.limit, unit=each.unit, window="" if each.window is None else f"{each.window[0]}, {each.window[1]}")
    for each in want.faults:
        page.faults.add_button.click()
        cells(page.faults.table, page.faults.table.row_count() - 1, kind=each.kind, signal=each.signal,
              start_s=each.start_s, end_s=each.end_s)
    for each in want.commands:
        page.commands.add_button.click()
        cells(page.commands.table, page.commands.table.row_count() - 1, time_s=each.time_s, name=each.name,
              arguments=", ".join(str(number) for number in each.arguments))
    assert page.apply(), page.bar.message.text()


def test_template_58_and_its_c_files_are_made_again_from_an_empty_scenario(qtbot, monkeypatch, tmp_path):
    """Each value of the template is there again, bit for bit, and the C
    files are next to the scenario, the same as the template's."""
    from spacemissionstudio.fil.attitude import ports
    from spacemissionstudio.fil.starter import choices_of, starter_files

    want, window = api.load(api.template(_TEMPLATE)), new_window(qtbot, monkeypatch)
    editor, craft = window.scenario_editor, want.spacecraft[0]
    general_and_environment(editor, want)
    show(editor, editor.spacecraft_item)
    editor.spacecraft_list.add_button.click()
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.build_sections()
    spacecraft(form, craft)
    _unloading(form, craft.magnetic_momentum_management)
    editor.flush_forms()
    choose_body(form, monkeypatch, "58")
    qtbot.waitUntil(lambda: editor.spacecraft_list.to_list()[0].dry_mass_kg == craft.dry_mass_kg, timeout=5000)
    window._save_to(tmp_path / "mine.json")
    project, [checks] = want.firmware.projects[0], want.firmware.sil
    _project(window, project, monkeypatch)
    window._show_page(window.software_workspace.sil_criteria_page)
    _criteria(window.software_workspace.sil_criteria_page, checks)
    made = editor.to_scenario()
    left = [(path, old, new) for _record, _field, path, old, new in diff(made, want)
            if path not in ("scenario_id", "presets")]  # what the app notes on its own
    assert left == []
    complete = next(choice for choice in choices_of(want, project) if choice.starter)
    for name, text in starter_files(complete, ports(want, "sat-1"), want).items():
        assert (tmp_path / project.source.folder / name).read_text(encoding="utf-8") == text, name
