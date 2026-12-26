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

"""Overrides in the app (schema 29, decisions OV-13 and OV-16): the
Scenario editor keeps a file's overrides, a rename follows them, and Run
asks before a plugin's code takes a module's place."""

from __future__ import annotations

from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.overrides import OverrideConfig

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _template_06():
    return load_scenario(next(_TEMPLATES.glob("06_*.json")))


@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.on_new()
    return w


def test_the_editor_keeps_the_overrides_and_a_rename_follows_them(qtbot):
    """A scenario's overrides come back from the editor as loaded (they
    have no form yet), and renaming the spacecraft renames their targets."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    scenario = _template_06()
    scenario.overrides = [OverrideConfig("value", "sat-1_mrpFeedback.K", "a softer loop", value=0.5),
                          OverrideConfig("module", "sat-1_hillPoint", "hold inertial", plugin="acme:inertial")]
    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)
    assert editor.draft_scenario().overrides == scenario.overrides
    editor._overrides[0].reason = "changed here"  # a copy: the scenario given is not changed
    assert scenario.overrides[0].reason == "a softer loop"
    from spacemissionstudio.schema import overrides as overrides_schema

    overrides_schema.rename(editor._overrides, "spacecraft", "sat-1", "alpha", ["sat-1"])
    assert [o.target for o in editor.draft_scenario().overrides] == ["alpha_mrpFeedback.K", "alpha_hillPoint"]


def test_run_asks_before_a_plugins_code_takes_a_modules_place(window, monkeypatch):
    """With a module override, Run asks first (default No); No starts
    nothing, Yes starts the run. A scenario without one is not asked."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.run_worker import RunWorker

    started = []
    monkeypatch.setattr(RunWorker, "start", lambda self: started.append(self))
    answers, asked = [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes], []

    def exec_box(box):
        asked.append((box.windowTitle(), box.detailedText(), box.defaultButton() is box.button(
            QMessageBox.StandardButton.No)))
        return answers.pop(0)

    monkeypatch.setattr(QMessageBox, "exec", exec_box)
    scenario = _template_06()
    window.scenario_editor.from_scenario(scenario)
    window.on_run()
    assert asked == [] and len(started) == 1
    scenario.overrides = [OverrideConfig("module", "sat-1_hillPoint", "hold inertial", plugin="acme:inertial")]
    window.scenario_editor.from_scenario(scenario)
    window._run_worker = None
    window.on_run()
    assert len(started) == 1
    title, details, default_no = asked[0]
    assert title == "Run a plugin's code in the simulation?" and default_no
    assert details == "overrides[0]: acme:inertial in place of sat-1_hillPoint (not loaded): hold inertial"
    window.on_run()
    assert len(started) == 2
