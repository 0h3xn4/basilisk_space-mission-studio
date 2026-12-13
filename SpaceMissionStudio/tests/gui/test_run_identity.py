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
"""Audit HF-06: runs are listed with the scenario file they ran from, by
its scenario ID and its file, not by the scenario's name. Two studies made
from one template no longer list each other's runs."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from spacemissionstudio.engine import run_store
from spacemissionstudio.engine.results import ResultSet
from spacemissionstudio.gui.run_history import RunHistory, RunRecord, belongs_to

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_T22 = _TEMPLATES / "22_starter_first_leo_satellite.json"


def _record(scenario_id="", path: str | None = "", name="study"):
    scenario = {"name": name} | ({"scenario_id": scenario_id} if scenario_id else {})
    return RunRecord(1, scenario, None, "", datetime(2026, 12, 1), scenario_path=path)


def test_a_run_belongs_by_id_then_by_file_then_by_name_for_old_runs(tmp_path):
    """The rules of gui.run_history.belongs_to."""
    a = tmp_path / "a.json"
    assert belongs_to(_record("X"), {"X"}, a, True, "study")
    assert not belongs_to(_record("Y", str(a)), {"X"}, a, True, "study")  # another study saved over the file
    assert belongs_to(_record("Y", str(a)), {"X"}, a, False, "study")  # the file holds no ID yet: its file counts
    assert belongs_to(_record("", str(a)), {"X"}, a, True, "study")  # run before the file had its ID
    assert not belongs_to(_record("", str(tmp_path / "b.json")), {"X"}, a, True, "study")
    assert not belongs_to(_record("", ""), {"X"}, a, True, "study")  # a new scenario's run: not by its name
    assert belongs_to(_record("", None), {"X"}, a, True, "study")  # a run of 2.25.0 or earlier: by its name
    assert not belongs_to(_record("", None, name="other"), {"X"}, a, True, "study")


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
    qtbot.waitUntil(lambda: not w.run_history.loading, timeout=10000)
    return w


def _finish_a_run(window, qtbot):
    window._last_run_scenario = window.scenario_editor.to_scenario()
    window._last_run_path = window._current_path
    window._start_busy("Running")
    window._on_run_finished(ResultSet(scenario_name=window._last_run_scenario.name))
    window.finish_run_end()
    qtbot.waitUntil(lambda: not window.run_history.saving, timeout=10000)


def test_two_studies_from_one_template_keep_their_own_runs(window, qtbot, tmp_path):
    """The audit's case: study_A.json and study_B.json saved from template
    22, one run each. Opening A lists only A's run; each file has an ID of
    its own, and the scenario is named after its file."""
    for name in ("study_A", "study_B"):
        assert window.open_path(_T22)
        window._save_to(tmp_path / f"{name}.json")
        _finish_a_run(window, qtbot)
    first, second = (json.loads((tmp_path / f"study_{x}.json").read_text()) for x in "AB")
    assert first["scenario_id"] and second["scenario_id"] and first["scenario_id"] != second["scenario_id"]
    assert (first["name"], second["name"]) == ("study_A", "study_B")
    assert window.open_path(tmp_path / "study_A.json")
    listed = window._listed_runs()
    assert [r.number for r in listed] == [1] and listed[0].scenario_id == first["scenario_id"]
    assert listed[0].scenario_path == str((tmp_path / "study_A.json").resolve())
    assert listed[0].file_text.startswith("study_A.json in ")
    assert window.open_path(tmp_path / "study_B.json")
    assert [r.number for r in window._listed_runs()] == [2]


def test_runs_before_the_first_save_follow_the_scenario(window, qtbot, tmp_path):
    """A run of a template before Save As carries the ID the save writes, so
    the saved file lists it; Save As of a saved study gives the copy a new
    ID, and the copy does not list the original's runs."""
    assert window.open_path(_T22)
    _finish_a_run(window, qtbot)  # run 1, before any save
    window._save_to(tmp_path / "mine.json")
    _finish_a_run(window, qtbot)  # run 2
    window._save_to(tmp_path / "copy.json")  # a copy of a study: a study of its own
    mine, copy = (json.loads((tmp_path / f"{x}.json").read_text())["scenario_id"] for x in ("mine", "copy"))
    assert mine != copy
    assert window.open_path(tmp_path / "mine.json")
    assert [r.number for r in window._listed_runs()] == [1, 2]
    assert window.open_path(tmp_path / "copy.json")
    assert window._listed_runs() == []


def test_a_file_without_an_id_lists_its_runs_by_the_file_until_saved(window, qtbot, tmp_path):
    """A version 9 file (no ID) opens clean and unchanged: its runs are
    found by its file, and its next save gives it an ID, after which the
    runs from before are still its."""
    data = json.loads(_T22.read_text())
    data["schema_version"] = 9
    path = tmp_path / "old.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert window.open_path(path)
    assert window.scenario_editor.scenario_id == "" and "scenario_id" not in json.loads(path.read_text())
    _finish_a_run(window, qtbot)
    assert window.open_path(path)  # the run is found by the file
    assert [r.number for r in window._listed_runs()] == [1]
    window._save_to(path)
    assert json.loads(path.read_text())["scenario_id"] == window.scenario_editor.scenario_id != ""
    _finish_a_run(window, qtbot)  # run 2 carries the ID
    assert window.open_path(path)
    assert [r.number for r in window._listed_runs()] == [1, 2]


def test_runs_of_an_older_version_are_still_listed_by_name(window, qtbot, tmp_path):
    """A run saved by 2.25.0 or earlier has no ID and no file: it is listed
    with a scenario of its name, as before."""
    store = run_store.default_root()
    RunHistory(store_root=store).add({"name": "legacy"}, ResultSet(scenario_name="legacy"), "",
                                     finished=datetime(2026, 10, 13, 17, 0))
    for run_json in store.glob("run-*/run.json"):
        record = json.loads(run_json.read_text())
        record.pop("scenario_path")  # as 2.25.0 wrote it
        run_json.write_text(json.dumps(record), encoding="utf-8")
    window.run_history = RunHistory(store_root=store)
    data = json.loads(_T22.read_text()) | {"name": "legacy"}
    (tmp_path / "legacy.json").write_text(json.dumps(data), encoding="utf-8")
    assert window.open_path(tmp_path / "legacy.json")
    listed = window._listed_runs()
    assert len(listed) == 1 and listed[0].scenario_path is None
    assert "not recorded" in listed[0].file_text


def test_undo_never_changes_the_scenario_id(window, qtbot, tmp_path):
    """The ID is not an edit: Undo after Save As keeps the copy's ID."""
    assert window.open_path(_T22)
    window._save_to(tmp_path / "a.json")
    saved_id = window.scenario_editor.scenario_id
    window.scenario_editor.name_edit.setText("renamed")
    window._history_timer.stop()
    window._record_history()
    window.on_undo()
    assert window.scenario_editor.scenario_id == saved_id
