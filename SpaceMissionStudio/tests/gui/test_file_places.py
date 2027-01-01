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
"""gui.file_places: where a file dialog starts that names no folder."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def asked(monkeypatch):
    """The folders Qt is asked for; each dialog answers with the next of ``answers``."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui import file_places

    monkeypatch.setattr(file_places, "_last", None)
    seen, answers = [], []
    for name in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory"):
        def ask(_parent, _caption, dir, *_args, _name=name, **_kwargs):
            seen.append(Path(dir))
            return answers.pop(0) if answers else ("" if _name == "getExistingDirectory" else ("", ""))

        monkeypatch.setattr(QFileDialog, name, staticmethod(ask))
    file_places.install()
    return QFileDialog, seen, answers


def test_a_dialog_starts_in_the_folder_used_last(asked, tmp_path):
    """E2E-21: every dialog without a folder started in the process's
    current folder, which for the installed Windows app is the program's."""
    from spacemissionstudio.gui import file_places

    dialogs, seen, answers = asked
    mission = tmp_path / "mission"
    mission.mkdir()
    file_places.remember(mission)  # a scenario was opened there
    dialogs.getSaveFileName(None, "Save the TLE", "sat.tle", "TLE (*.tle)")
    dialogs.getExistingDirectory(None, "Sweep folder")
    other = tmp_path / "other"
    other.mkdir()
    answers.append((str(other / "plan.json"), ""))
    dialogs.getOpenFileName(None, "Open a plan", "", "Plan (*.json)")
    dialogs.getSaveFileName(None, "Save", "a.csv")
    dialogs.getSaveFileName(None, "Save", str(mission / "b.csv"))  # a caller's own folder stays
    assert seen == [mission / "sat.tle", mission, mission, other / "a.csv", mission / "b.csv"]


def test_a_dialog_never_starts_in_the_programs_folder(asked, tmp_path, monkeypatch):
    """E2E-21: the installed app starts in its own folder."""
    from spacemissionstudio.gui import file_places

    dialogs, seen, _answers = asked
    python = tmp_path / "app" / "python"
    python.mkdir(parents=True)
    monkeypatch.setattr(file_places.sys, "prefix", str(python))
    monkeypatch.chdir(tmp_path)
    dialogs.getExistingDirectory(None, "from a terminal")
    monkeypatch.chdir(tmp_path / "app")
    dialogs.getExistingDirectory(None, "from the start menu")
    assert seen[0] == tmp_path and (tmp_path / "app") not in (seen[1], *seen[1].parents)
