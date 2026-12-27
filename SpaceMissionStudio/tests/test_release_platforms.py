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

"""The releases without a Windows setup program (packaging/release_platforms.py,
decision WIN-1) and the release workflow's use of the list."""

import importlib.util
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("release_platforms", _ROOT / "packaging" / "release_platforms.py")
release_platforms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release_platforms)


def _listed(tmp_path, text):
    (tmp_path / "packaging").mkdir()
    (tmp_path / release_platforms.WITHOUT_WINDOWS).write_text(text, encoding="utf-8")
    return tmp_path


def test_the_list_gives_each_version_its_reason(tmp_path):
    """Comments and empty lines are skipped."""
    root = _listed(tmp_path, "# why\n\n9.9.9  Later.  # note\n")
    assert release_platforms.without_windows(root) == {"9.9.9": "Later."}


@pytest.mark.parametrize("line", ["9.9  Later.", "9.9.9"])
def test_a_wrong_line_is_refused(tmp_path, line):
    """No version X.Y.Z, or no reason: the workflow stops."""
    with pytest.raises(ValueError, match="line 1"):
        release_platforms.without_windows(_listed(tmp_path, line + "\n"))


def test_the_command_prints_the_job_output(capsys, monkeypatch):
    """windows=false for a listed version, windows=true for every other."""
    monkeypatch.setattr(release_platforms, "without_windows", lambda: {"9.9.9": "Later."})
    assert release_platforms.main(["9.9.9"]) == 0
    assert capsys.readouterr().out == "windows=false\n"
    assert release_platforms.main(["9.9.8"]) == 0
    assert capsys.readouterr().out == "windows=true\n"
    assert release_platforms.main([]) == 2


def test_each_listed_version_is_a_release_of_the_changelog():
    """The list in this checkout parses and names real releases."""
    changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    for version in release_platforms.without_windows():
        assert f"\n## {version} (" in changelog


def test_the_workflow_skips_windows_only_for_a_listed_version():
    """The Linux job asks release_platforms.py. The attach job accepts a
    skipped Windows job only when the answer was false, and a failed or
    cancelled one never."""
    workflow = _ROOT.parent / ".github" / "workflows" / "spacemissionstudio-release.yml"
    jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
    assert jobs["linux"]["outputs"]["windows"] == "${{ steps.version.outputs.windows }}"
    assert any("release_platforms.py" in step.get("run", "") for step in jobs["linux"]["steps"])
    assert jobs["windows"]["if"] == "needs.linux.outputs.windows == 'true'"
    condition = " ".join(jobs["attach"]["if"].split())
    assert "!cancelled()" in condition
    assert "needs.linux.result == 'success' && needs.tests.result == 'success'" in condition
    assert ("(needs.windows.result == 'success' || (needs.windows.result == 'skipped' && "
            "needs.linux.outputs.windows == 'false'))") in condition
    assert jobs["attach"]["env"]["WINDOWS"] == "${{ needs.linux.outputs.windows }}"
