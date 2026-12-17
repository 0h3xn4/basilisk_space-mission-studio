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
"""The release workflow's GUI smoke script (``packaging/gui_smoke.py``,
decision F12-22), run against this environment's Python in place of an
installed package's: its child opens the main window, prints the marker
and is stopped; a child that fails a check before the marker fails the
script with its standard error."""

import importlib.util
import sys
from pathlib import Path

import pytest

import spacemissionstudio

pytestmark = pytest.mark.requires_gui

ROOT = Path(__file__).resolve().parents[2]


def _gui_smoke():
    spec = importlib.util.spec_from_file_location("gui_smoke", ROOT / "packaging" / "gui_smoke.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def child_env(tmp_path, monkeypatch):
    """The child inherits the environment: offscreen, with an own home."""
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.chdir(tmp_path)


def test_the_smoke_test_passes_and_stops_its_child(child_env, capsys):
    """The child opens the main window with the Inter font and prints the
    marker; the script stops it and exits 0."""
    assert _gui_smoke().main([sys.executable, spacemissionstudio.__version__]) == 0, capsys.readouterr()
    out = capsys.readouterr().out
    assert "GUI started:" in out
    assert "font Inter" in out
    assert "GUI smoke test passed in " in out


def test_a_failed_check_before_the_marker_fails_the_smoke_test(child_env, capsys):
    """A wrong version fails the child's check before its marker: the
    script exits 1 and shows how the child ended and its standard error."""
    assert _gui_smoke().main([sys.executable, "0.0.0"]) == 1
    err = capsys.readouterr().err
    assert "GUI smoke test failed: the child ended with exit code 1" in err
    assert "before its marker" in err
    assert "AssertionError" in err
