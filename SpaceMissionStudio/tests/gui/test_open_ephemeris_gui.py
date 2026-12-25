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
"""File › Open ephemeris as run... (42 review I42-22, decisions VW-6 to
VW-9): an OEM and an AEM become a run of an unsaved scenario, shown in
Results, the 3D view and History, without simulating."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    """The main window in a home of its own, discarding unsaved changes."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(1280, 720)  # [px]
    w.show()
    return w


def test_an_ephemeris_opens_as_a_run_of_an_unsaved_scenario(window, qtbot, tmp_path):
    """The opened files' scenario is in the editor without a file, the run
    is kept with the file's series, the 3D view has its scene with the
    attitude, and the command is in the File menu."""
    from test_external_run import _files

    from spacemissionstudio.gui.menu_bar import MENUS

    assert "file.open_ephemeris" in dict(MENUS)["&File"]
    source, oem, aem = _files(tmp_path)
    name = source.spacecraft[0].name
    assert window.open_ephemeris_as_run(oem, aem)
    assert window._current_path is None
    assert window.scenario_editor.to_scenario().spacecraft[0].name == name
    qtbot.waitUntil(lambda: window.mission_view_widget._run is not None or window.mission_view_widget.scene
                    is not None, timeout=30000)
    record = window.run_history.runs[-1]
    assert f"{name}.attitude_sigma_BN" in record.result.series
    assert any(str(w).startswith("note: imported from track.oem") for w in record.result.warnings)


def test_a_file_that_is_not_an_ephemeris_is_reported(window, tmp_path, monkeypatch):
    """A file that is not an OEM is reported, and nothing is opened."""
    from spacemissionstudio.gui import main_window_exports

    said = []
    monkeypatch.setattr(main_window_exports, "report", lambda _w, message, **_k: said.append(message))
    bad = tmp_path / "notes.oem"
    bad.write_text("hello\n", encoding="utf-8")
    assert not window.open_ephemeris_as_run(bad)
    assert said and "notes.oem" in said[0]
