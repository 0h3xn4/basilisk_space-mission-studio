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

"""A scenario opens from the file manager (audit 2026-12 X-01):
``spacemissionstudio gui my.json`` opens the file once the window is up,
the Linux desktop entries pass the file (``%f``) and offer the app for
JSON files, and the Windows setup adds "Open with" for ``.json``."""

import types
from pathlib import Path

import pytest

from spacemissionstudio import cli

pytestmark = pytest.mark.requires_gui

_PACKAGING_DIR = Path(__file__).resolve().parents[2] / "packaging"
_DESKTOP_FILES = (_PACKAGING_DIR / "spacemissionstudio.desktop.in",
                  _PACKAGING_DIR / "deb" / "usr" / "share" / "applications" / "spacemissionstudio.desktop")


def _gui_main_calls(monkeypatch):
    from spacemissionstudio.gui import app

    calls = []
    monkeypatch.setattr(app, "main", lambda argv, scenario=None: calls.append(scenario) or 0)
    return calls


def test_gui_takes_a_scenario_file(monkeypatch, tmp_path):
    """The file given on the command line reaches the app, as a path."""
    calls = _gui_main_calls(monkeypatch)
    scenario = tmp_path / "my study.json"
    scenario.write_text("{}", encoding="utf-8")
    assert cli.main(["gui", str(scenario)]) == 0
    assert calls == [scenario]


def test_gui_without_a_file_starts_as_before(monkeypatch):
    """`gui` with no file still opens the app with no scenario (X-01)."""
    calls = _gui_main_calls(monkeypatch)
    assert cli.main(["gui"]) == 0
    assert calls == [None]


def test_gui_refuses_a_file_that_is_not_there(monkeypatch, tmp_path, capsys):
    """A wrong path is said on the terminal (status 1 and the wording of
    every command that reads a scenario file), before the window starts."""
    calls = _gui_main_calls(monkeypatch)
    assert cli.main(["gui", str(tmp_path / "missing.json")]) == 1
    assert calls == []
    err = capsys.readouterr().err
    assert "missing.json" in err and "could not read file" in err


def test_main_opens_the_scenario_once_the_window_is_shown(monkeypatch, tmp_path):
    """``gui.app.main(scenario=...)`` opens the file in the window, the
    same way File > Open does (``MainWindow.open_path``), after show()."""
    from spacemissionstudio import network
    from spacemissionstudio.gui import app

    events = []

    class FakeApplication:
        def __init__(self, argv):
            pass

        def exec(self):
            events.append("exec")
            return 0

        def __getattr__(self, name):
            return lambda *args, **kwargs: None

    class FakeWindow:
        def show(self):
            events.append("show")

        def open_path(self, path):
            events.append(("open_path", path))
            return True

        def setWindowIcon(self, icon):
            pass

    for name, value in {"configure_logging": lambda: None, "apply_ui_scale": lambda *a, **k: None,
                        "remove_left_behind_folders": lambda: None, "set_windows_app_id": lambda *a: False,
                        "QApplication": FakeApplication, "apply_theme": lambda application: None,
                        "app_icon": lambda: None, "MainWindow": FakeWindow,
                        "freeze_start_up_objects": lambda: None,
                        "feedback": types.SimpleNamespace(install_uncaught_report=lambda: None),
                        "background_threads": types.SimpleNamespace(install=lambda application: None),
                        }.items():
        monkeypatch.setattr(app, name, value)
    monkeypatch.setattr(network, "install_guard", lambda: None)
    scenario = tmp_path / "s.json"
    assert app.main([], scenario=scenario) == 0
    assert events == ["show", ("open_path", scenario), "exec"]


@pytest.mark.parametrize("desktop_file", _DESKTOP_FILES, ids=lambda p: p.name)
def test_the_desktop_entries_pass_the_file_and_offer_the_app_for_json(desktop_file):
    """The .desktop entries pass the chosen file (%f) and list the app for JSON files (X-01)."""
    lines = desktop_file.read_text(encoding="utf-8").splitlines()
    exec_line = next(line for line in lines if line.startswith("Exec="))
    assert exec_line.endswith(" gui %f")
    assert "MimeType=application/json;" in lines


def test_the_windows_setup_offers_open_with_for_json_files():
    """Explorer's "Open with" lists the app for ``.json`` (OpenWithProgids,
    for this user, removed on uninstall); the app is not made the default."""
    text = (_PACKAGING_DIR / "windows" / "spacemissionstudio.iss").read_text(encoding="utf-8")
    assert r'Subkey: "Software\Classes\.json\OpenWithProgids"; ValueType: string; ' \
           r'ValueName: "SpaceMissionStudio.Scenario"' in text
    assert r'-I -m spacemissionstudio.cli gui ""%1"""' in text
    assert "ChangesAssociations=yes" in text
    assert r'Subkey: "Software\Classes\.json"; ValueType: string; ValueName: ""' not in text  # not the default
