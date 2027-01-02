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
"""The New Firmware Test wizard's model (slice FIL-10, decisions FW-1 to
FW-7): what a scenario offers, starter files that never overwrite and
that build with the system compiler, and the new project with an id of
its own, checked as the scenario checks it."""

import json
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix: str):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The app's firmware folder in the test's folder (short on Windows: FB-11)."""
    root = Path(tempfile.mkdtemp(prefix="smsw")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    return root


def test_the_choices_are_the_attitude_flight_software_and_each_wheel():
    """Template 07: sat-1's attitude flight software, empty and complete in
    C, its control law, its wheels together and each wheel; a spacecraft without wheels or exportable flight
    software offers nothing."""
    from spacemissionstudio.fil.starter import choices

    scenario = _template("07")
    wheels = [a.name for a in scenario.spacecraft[0].actuators if a.kind == "reaction_wheel"]
    found = choices(scenario)
    assert found[0].is_attitude and found[0].spacecraft == "sat-1" and found[0].devices == ()
    assert found[1].kind == found[0].kind and found[1].starter == "complete"
    assert found[2].is_control_law and found[2].label == "sat-1: control law in C"
    assert found[3].label == f"sat-1: Reaction wheel, version 1, all {len(wheels)} wheels"
    assert [c.devices for c in found[4:] if c.kind == "reaction_wheel"] == [(name,) for name in wheels]
    assert choices(_template("01")) == []


def test_the_starter_files_never_overwrite_and_name_what_they_kept(tmp_path):
    """The header, the stub and the README; a second write keeps every file
    and changes none."""
    from spacemissionstudio.fil.starter import choices, starter_files, write_starter

    choice = choices(_template("07"))[3]
    files = starter_files(choice)
    assert sorted(files) == ["README.md", "fil_reaction_wheel_stub.c", "fil_reaction_wheel_v1.h"]
    assert "Build only code that you trust" in files["README.md"]
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "README.md").write_text("mine", encoding="utf-8")
    written, kept = write_starter(tmp_path / "fw", files)
    assert sorted(written) == ["fil_reaction_wheel_stub.c", "fil_reaction_wheel_v1.h"] and kept == ["README.md"]
    assert (tmp_path / "fw" / "README.md").read_text(encoding="utf-8") == "mine"
    assert write_starter(tmp_path / "fw", files) == ([], sorted(files, key=list(files).index))


def test_the_new_project_gets_its_own_id_a_relative_folder_and_is_checked(tmp_path):
    """Two projects for the same wheel get two ids; the folder next to the
    scenario is written relative; an entry name that is no C name is
    refused with the scenario's reason."""
    from spacemissionstudio.fil.starter import choices, new_project
    from spacemissionstudio.schema.scenario import ScenarioValidationError

    scenario = _template("07")
    path = tmp_path / "s.json"
    choice = choices(scenario)[3]
    section, first = new_project(scenario, path, choice, tmp_path / "fw")
    assert first.source.folder == "fw" and first.devices == list(choice.devices)
    scenario.firmware = section
    section, second = new_project(scenario, path, choice, tmp_path / "fw2", name="Second")
    assert second.id != first.id and second.name == "Second" and len(section.projects) == 2
    with pytest.raises(ScenarioValidationError, match="C function name"):
        new_project(scenario, path, choice, tmp_path / "fw", entry=("not a name", "", ""))


@pytest.mark.requires_c_toolchain
def test_the_wheel_starter_builds_with_the_system_compiler(home, tmp_path):
    """The starter files of a wheel project build into fil_host as they are."""
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.interfaces import get
    from spacemissionstudio.fil.project import build_project, target
    from spacemissionstudio.fil.starter import choices, new_project, starter_files, write_starter

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    scenario = _template("07")
    path = tmp_path / "s.json"
    path.write_text(json.dumps(scenario.to_dict()), encoding="utf-8")
    choice = choices(scenario)[3]
    write_starter(tmp_path / "fw", starter_files(choice))
    section, project = new_project(scenario, path, choice, tmp_path / "fw")
    scenario.firmware = section
    result = build_project(target(scenario, project), path, get("reaction_wheel", 1), finding.selected)
    assert result.succeeded, result.error
    assert [f.severity for f in result.findings if f.severity in ("warning", "error")] == []


@pytest.mark.requires_basilisk
@pytest.mark.requires_c_toolchain
def test_the_attitude_starter_is_the_exports_adapter_and_builds(home, tmp_path):
    """The attitude flight software's starter is the export's
    fsw_adapter.c for the spacecraft's ports, and it builds."""
    from spacemissionstudio.fil.attitude import build_attitude, ports
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.starter import choices, new_project, starter_files, write_starter

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    scenario = _template("06")
    choice = choices(scenario)[0]
    capture = ports(scenario, "sat-1")
    files = starter_files(choice, capture)
    assert sorted(files) == ["README.md", "fsw_adapter.c"] and "fsw_step" in files["fsw_adapter.c"]
    write_starter(tmp_path / "fsw", files)
    section, project = new_project(scenario, tmp_path / "s.json", choice, tmp_path / "fsw")
    result = build_attitude(scenario, project, tmp_path / "s.json", finding.selected, capture=capture)
    assert result.succeeded, result.error
