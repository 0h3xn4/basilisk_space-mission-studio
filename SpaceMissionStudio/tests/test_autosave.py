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
"""Tests for gui.autosave -- the Qt-free half of design-philosophy
roadmap item M4 (crash-recovery autosave). No QApplication needed:
this module is plain functions operating on a Scenario/dict and a
filesystem path (see its own module docstring). Every test
monkeypatches ``autosave._AUTOSAVE_DIR``/``_RECOVERY_FILE`` to a
``tmp_path`` location -- this module must never touch a real user's
home directory from an automated test run.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from spacemissionstudio.gui import autosave
from spacemissionstudio.schema.scenario import OrbitIC, Scenario, SpacecraftConfig


def _stop_leftover_autosave_timers():
    """A main window an earlier GUI test left open in this worker keeps its
    30 s autosave timer. pytest-qt processes Qt events after every test's
    set-up, so an overdue tick would write that window's scenario into the
    recovery file patched in below (seen on Windows CI)."""
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        return
    app = QApplication.instance()
    if app is None:
        return
    for widget in app.topLevelWidgets():
        timer = getattr(widget, "_autosave_timer", None)
        if timer is not None:
            timer.stop()


@pytest.fixture(autouse=True)
def _isolated_recovery_file(tmp_path, monkeypatch):
    _stop_leftover_autosave_timers()
    recovery_dir = tmp_path / "autosave"
    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", recovery_dir)
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", recovery_dir / "recovery.json")


def _sample_scenario() -> Scenario:
    scenario = Scenario(name="recoverable", epoch_utc="2030-01-01T00:00:00Z")
    scenario.spacecraft = [
        SpacecraftConfig(name="sat-1", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0],
                                                      velocity_km_s=[0, 7.5, 0]))
    ]
    scenario.validate()
    return scenario


def test_read_with_no_recovery_file_returns_none():
    """Without a recovery file, there is nothing to recover."""
    assert autosave.read_recovery_file() is None


def test_write_then_read_round_trips_scenario_and_original_path(tmp_path):
    """A recovery file gives back the scenario, its original path and when it
    was saved."""
    scenario = _sample_scenario()
    original_path = tmp_path / "mission.json"

    autosave.write_recovery_file(scenario, original_path)
    info = autosave.read_recovery_file()

    assert info is not None
    assert info.scenario.to_dict() == scenario.to_dict()
    assert info.original_path == original_path
    assert info.saved_at_utc  # non-empty, real timestamp string


def test_write_with_no_original_path_round_trips_to_none():
    """A recovery file of a never-saved scenario has no original path."""
    autosave.write_recovery_file(_sample_scenario(), None)
    info = autosave.read_recovery_file()
    assert info is not None
    assert info.original_path is None


def test_clear_removes_the_file(tmp_path):
    """Clearing removes the recovery file."""
    autosave.write_recovery_file(_sample_scenario(), tmp_path / "mission.json")
    assert autosave._RECOVERY_FILE.exists()

    autosave.clear_recovery_file()

    assert not autosave._RECOVERY_FILE.exists()
    assert autosave.read_recovery_file() is None


def test_clear_with_no_file_present_is_a_no_op():
    """Clearing without a recovery file raises nothing."""
    autosave.clear_recovery_file()  # must not raise


def test_read_corrupt_json_returns_none_not_raise():
    """A recovery file that is not JSON is ignored."""
    autosave._AUTOSAVE_DIR.mkdir(parents=True, exist_ok=True)
    autosave._RECOVERY_FILE.write_text("{not valid json")
    assert autosave.read_recovery_file() is None


def test_read_malformed_envelope_missing_scenario_key_returns_none():
    """A recovery file without a scenario is ignored."""
    import json

    autosave._AUTOSAVE_DIR.mkdir(parents=True, exist_ok=True)
    autosave._RECOVERY_FILE.write_text(json.dumps({"original_path": None, "saved_at_utc": "now"}))
    assert autosave.read_recovery_file() is None


def test_read_non_dict_envelope_returns_none():
    """A recovery file holding a list is ignored."""
    autosave._AUTOSAVE_DIR.mkdir(parents=True, exist_ok=True)
    autosave._RECOVERY_FILE.write_text("[1, 2, 3]")
    assert autosave.read_recovery_file() is None


def test_read_invalid_scenario_dict_returns_none():
    """A recovery file whose embedded scenario fails validate() (e.g.
    hand-edited, or from a version whose own invariants changed) must
    not be offered for restore -- it would just fail again on
    Scenario.validate() inside the GUI's own restore path.
    """
    import json

    scenario_dict = _sample_scenario().to_dict()
    scenario_dict["spacecraft"][0]["dry_mass_kg"] = -5.0  # invalid: must be > 0
    autosave._AUTOSAVE_DIR.mkdir(parents=True, exist_ok=True)
    autosave._RECOVERY_FILE.write_text(json.dumps(
        {"original_path": None, "saved_at_utc": "now", "scenario": scenario_dict}
    ))
    assert autosave.read_recovery_file() is None


def test_write_failure_is_swallowed_not_raised(monkeypatch):
    """Best-effort per the module's own docstring -- a write failure
    (full disk, permissions) must never propagate out and interrupt
    whatever triggered the autosave tick.
    """
    from pathlib import Path

    def _raise(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", _raise)
    autosave.write_recovery_file(_sample_scenario(), None)  # must not raise


def test_clear_failure_is_swallowed_not_raised(tmp_path, monkeypatch):
    """A recovery file that cannot be deleted raises nothing."""
    from pathlib import Path

    autosave.write_recovery_file(_sample_scenario(), None)

    def _raise(*args, **kwargs):
        raise PermissionError("nope")

    monkeypatch.setattr(Path, "unlink", _raise)
    autosave.clear_recovery_file()  # must not raise


def test_read_a_recovery_file_that_is_not_text_returns_none():
    """Audit L13: a non-UTF-8 recovery file raised UnicodeDecodeError at
    start-up; it is ignored like a corrupt one."""
    autosave._RECOVERY_FILE.parent.mkdir(parents=True, exist_ok=True)
    autosave._RECOVERY_FILE.write_bytes(b"\xff\xfe\x00not text")
    assert autosave.read_recovery_file() is None


@pytest.mark.parametrize("case", ["spacecraft of strings", "scenario null", "too deep", "huge number"])
def test_a_recovery_file_the_loader_would_refuse_is_ignored_not_raised(case):
    """Audit R5: these raised ValueError, AttributeError or RecursionError
    inside the start-up slot, at every start, and recovery was never
    offered; each is now ignored like any malformed recovery file."""
    import json

    scenario = _sample_scenario().to_dict()
    if case == "spacecraft of strings":
        scenario["spacecraft"] = ["hi"]
        text = json.dumps({"scenario": scenario})
    elif case == "scenario null":
        text = json.dumps({"scenario": None})
    elif case == "too deep":
        text = "[" * 100000 + "]" * 100000
    else:
        text = '{"scenario": ' + "9" * 5000 + "}"
    autosave._RECOVERY_FILE.parent.mkdir(parents=True, exist_ok=True)
    autosave._RECOVERY_FILE.write_text(text, encoding="utf-8")
    assert autosave.read_recovery_file() is None


_SECOND_COPY = """
import sys
from pathlib import Path
from spacemissionstudio.gui import autosave
from spacemissionstudio.schema import load_scenario
folder = Path(sys.argv[1])
autosave._AUTOSAVE_DIR, autosave._RECOVERY_FILE = folder, folder / "recovery.json"
scenario = load_scenario(Path(sys.argv[2]))
scenario.name = "other copy"
autosave.write_recovery_file(scenario, None)
print("written", flush=True)
sys.stdin.read()
"""


def test_two_copies_of_the_app_keep_their_own_recovery_file():
    """E2E-19: with one file for all, a second copy of the app offered the
    first one's live edits as recovered work, and its next Save or Open
    deleted them. They are offered only once that copy has crashed."""
    template = next((Path(autosave.__file__).resolve().parents[1] / "scenarios" / "templates").glob("01_*.json"))
    with subprocess.Popen([sys.executable, "-c", _SECOND_COPY, str(autosave._AUTOSAVE_DIR), str(template)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as other:
        try:
            assert other.stdout.readline().strip() == "written"
            assert autosave.read_recovery_file() is None  # in use, not left behind
            autosave.write_recovery_file(_sample_scenario(), None)
            assert autosave.read_recovery_file().scenario.name == "recoverable"
            autosave.clear_recovery_file()  # a Save in this copy
            assert autosave.read_recovery_file() is None
        finally:
            other.kill()
    found = autosave.read_recovery_file()
    assert found.scenario.name == "other copy" and found.file == autosave._RECOVERY_FILE
    autosave.write_recovery_file(_sample_scenario(), None)
    autosave.clear_recovery_file(found.file)  # Discard
    assert autosave.read_recovery_file().scenario.name == "recoverable"


def test_a_crash_while_the_copy_is_written_leaves_the_last_one(monkeypatch):
    """E2E-19: the file was written in place, so a crash in the middle left half a file."""
    autosave.write_recovery_file(_sample_scenario(), None)
    monkeypatch.setattr(Path, "replace", lambda *_args: (_ for _ in ()).throw(OSError("cut off")))
    later = _sample_scenario()
    later.name = "later"
    autosave.write_recovery_file(later, None)
    assert autosave.read_recovery_file().scenario.name == "recoverable"
