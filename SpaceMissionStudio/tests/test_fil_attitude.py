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
"""Your own attitude flight software, built in the app (slice FIL-08,
decisions FA8-1 to FA8-6): template 06 with a user folder that wraps the
exported modules behind the adapter's ports, built by the app as
``fsw_adapter_host``, flies the spacecraft in a SIL run with zero
residuals; the user's folder is never written to, the adapter part is the
export's, and what the build cannot honour is refused."""

import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario

pytestmark = [pytest.mark.requires_basilisk]

_TEMPLATE = next((Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates")
                 .glob("06_*.json"))
# The export's own harness and ports: the app writes its adapter part instead.
_NOT_WRAPPED = ("fsw_ports.c", "fsw_layout_check.c", "fsw_leaves.c", "fsw_compare.c", "fsw_trace.c",
                "fsw_transport_socket.c", "fsw_transport_pipe.c", "fsw_sil.c")


@pytest.fixture(scope="module")
def compiler():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The app's firmware folder in the test's folder (short on Windows: FB-11)."""
    root = Path(tempfile.mkdtemp(prefix="smsa")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    return root


def _wrapper(capture) -> str:
    """``fsw_adapter.c`` that runs the exported modules: each written input
    goes into the export's input message, each output and telemetry
    payload comes from the module that writes it."""
    lines = ["#include <string.h>", '#include "fsw_adapter.h"', '#include "fsw_config.h"', '#include "fsw_ports.h"',
             "", 'const char fsw_spacecraft_name[] = "wrapped export";',
             f'const char fsw_config_digest[] = "{"0" * 64}";', f"const uint64_t fsw_rate_ns = {capture.rate_ns}ULL;",
             "", "void exported_fsw_init(void);", "void exported_fsw_reset(uint64_t timeNs);",
             "void exported_fsw_step(uint64_t timeNs);", "", "static void pass_inputs(uint64_t timeNs)", "{"]
    for port in capture.inputs:
        lines += [f"    if (fsw_adapter_inputs_written.{port.name}) {{",
                  f"        {port.message_type}MsgPayload value = fsw_adapter_inputs.{port.name};",
                  f"        {port.message_type}Msg_C_write(&value, &fsw_inputs.{port.name}, 0, timeNs);", "    }"]
    lines += ["    (void)timeNs;", "}", "", "static void take_outputs(void)", "{"]
    for group, ports in (("outputs", capture.outputs), ("telemetry", capture.telemetry)):
        for port in ports:
            module, field = port.producer.split(".")
            lines += [f"    memcpy(&fsw_adapter_{group}.{port.name}, FSW_OUTPUT_PAYLOAD(fsw_modules.{module}.{field}), "
                      f"sizeof fsw_adapter_{group}.{port.name});", f"    fsw_adapter_{group}_written.{port.name} = 1;"]
    lines += ["}", "", "void fsw_init(void)", "{", "    fsw_adapter_clear();", "    exported_fsw_init();",
              "    take_outputs();", "}", "", "void fsw_reset(uint64_t timeNs)", "{", "    pass_inputs(timeNs);",
              "    exported_fsw_reset(timeNs);", "    take_outputs();", "}", "", "void fsw_step(uint64_t timeNs)", "{",
              "    pass_inputs(timeNs);", "    exported_fsw_step(timeNs);", "    take_outputs();", "}", ""]
    return "\n".join(lines)


def _user_folder(export: Path, folder: Path, capture) -> None:
    """The exported modules under ``exported/``, their scheduler's entry
    points renamed, and the wrapper in ``wrap/fsw_adapter.c``."""
    for part in ("basilisk", "generated"):
        shutil.copytree(export / part, folder / "exported" / part)
    scheduler = folder / "exported" / "generated" / "fsw_scheduler.c"
    text = scheduler.read_text(encoding="utf-8")
    for name in ("fsw_init", "fsw_reset", "fsw_step", "fsw_rate_ns"):
        text = re.sub(rf"\b{name}\b", f"exported_{name}", text)
    scheduler.write_text(text, encoding="utf-8")
    (folder / "wrap").mkdir()
    (folder / "wrap" / "fsw_adapter.c").write_text(_wrapper(capture), encoding="utf-8")


def _scenario(tmp_path: Path, minutes: float, source: dict):
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [
        {"id": "att", "name": "Attitude FSW", "interface": {"kind": "attitude_fsw", "version": 1},
         "spacecraft": "sat-1", "source": source}]}
    path = tmp_path / "attitude.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    scenario = load_scenario(path)
    scenario.sim_settings.duration_days = minutes / 1440.0  # [day]
    return path, scenario


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    """Template 06's export and its capture."""
    from spacemissionstudio.fsw_export.model import FswCapture
    from spacemissionstudio.fsw_export.records import export_flight_software

    folder = tmp_path_factory.mktemp("att06") / "export"
    export_flight_software(load_scenario(_TEMPLATE), "sat-1", folder, steps=10)
    return folder, FswCapture.from_json((folder / "capture.json").read_text(encoding="utf-8"))


def _wrapped_source() -> dict:
    return {"folder": "fsw", "include": ["exported/**/*.c", "wrap/*.c"],
            "exclude": [f"exported/generated/{name}" for name in _NOT_WRAPPED],
            "include_dirs": ["exported/basilisk", "exported/generated"], "c_standard": "gnu99",
            "warnings": "minimal"}


@pytest.mark.requires_c_toolchain
def test_the_wrapped_export_built_in_the_app_flies_template_06_with_zero_residuals(exported, compiler, home,
                                                                                   tmp_path):
    """The app builds fsw_adapter_host from the user's folder and the
    adapter part; in a SIL run every residual is zero, every signal is
    written, and the user's folder is left as it was."""
    from spacemissionstudio.fil.attitude import PROGRAM, build_attitude
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    export, capture = exported
    _user_folder(export, tmp_path / "fsw", capture)
    before = sorted(p.relative_to(tmp_path / "fsw") for p in (tmp_path / "fsw").rglob("*"))
    path, scenario = _scenario(tmp_path, 5, _wrapped_source())
    project = scenario.firmware.projects[0]
    result = build_attitude(scenario, project, path, compiler)
    assert result.succeeded, result.error
    assert not [f for f in result.findings if f.where().startswith("fil_gen/")]
    assert sorted(p.relative_to(tmp_path / "fsw") for p in (tmp_path / "fsw").rglob("*")) == before
    assert result.record["interface"]["kind"] == "attitude_fsw"
    assert build_attitude(scenario, project, path, compiler, capture=capture).reused
    _, report = run_sil(scenario, "sat-1", SilOptions(str(result.programs[PROGRAM]), transport="pipe"))
    assert report.completed and report.fsw_name == "wrapped export" and report.dropped_steps == 0
    assert report.max_abs_error == 0.0 and report.signals_missing == 0
    assert any("not exported from SpaceMissionStudio" in w for w in report.warnings)


def test_the_adapter_part_is_the_exports_own(exported):
    """Each file of the adapter part is byte for byte the export's file of
    the same path, and the user's file (adapter/fsw_adapter.c) is not
    among them."""
    from spacemissionstudio.fsw_export.generate import ADAPTER_PART_SOURCES, adapter_part

    export, capture = exported
    part = adapter_part(capture)
    assert "adapter/fsw_adapter.c" not in part and set(ADAPTER_PART_SOURCES) <= set(part)
    for relative, text in part.items():
        assert (export / relative).read_text(encoding="utf-8") == text, relative


def test_entry_names_and_device_projects_are_refused(exported, tmp_path):
    """The attitude flight software defines fsw_init, fsw_reset and fsw_step
    itself: entry names are refused, as is a device project."""
    from spacemissionstudio.fil.attitude import check_project
    from spacemissionstudio.fil.project import ProjectError

    _, scenario = _scenario(tmp_path, 1, {"folder": "fsw", "entry": {"step": "my_step"}})
    with pytest.raises(ProjectError, match="leave source.entry empty"):
        check_project(scenario.firmware.projects[0])
    scenario.firmware.projects[0].interface.kind = "reaction_wheel"
    with pytest.raises(ProjectError, match="not the attitude flight software"):
        check_project(scenario.firmware.projects[0])


@pytest.mark.requires_c_toolchain
def test_the_exports_adapter_template_builds_with_the_default_flags_and_writes_nothing(exported, compiler, home,
                                                                                      tmp_path):
    """The export's adapter/fsw_adapter.c alone, with a project's default
    flags (C11, the embedded warnings): the app's files give no finding,
    and in a SIL run the program answers every step without a command."""
    from spacemissionstudio.fil.attitude import PROGRAM, build_attitude
    from spacemissionstudio.sil.runner import SilOptions, run_sil

    export, capture = exported
    (tmp_path / "fsw").mkdir()
    shutil.copy(export / "adapter" / "fsw_adapter.c", tmp_path / "fsw" / "fsw_adapter.c")
    path, scenario = _scenario(tmp_path, 1, {"folder": "fsw"})
    result = build_attitude(scenario, scenario.firmware.projects[0], path, compiler, capture=capture)
    assert result.succeeded, result.error
    assert [f.where() for f in result.findings if f.where().startswith("fil_gen/")] == []
    _, report = run_sil(scenario, "sat-1", SilOptions(str(result.programs[PROGRAM]), transport="pipe"))
    assert report.completed and report.fsw_name == "adapter template"
    assert report.signals_missing == len(report.signals) > 0


@pytest.mark.requires_c_toolchain
def test_fil_build_builds_the_attitude_project_and_says_how_to_fly_it(exported, compiler, home, tmp_path, capsys):
    """fil build prints the key, the program, its SHA-256 and the sil
    command; fil test and --device are refused for the attitude project."""
    from spacemissionstudio import cli

    export, _ = exported
    (tmp_path / "fsw").mkdir()
    shutil.copy(export / "adapter" / "fsw_adapter.c", tmp_path / "fsw" / "fsw_adapter.c")
    path, _ = _scenario(tmp_path, 1, {"folder": "fsw"})
    assert cli.main(["fil", "build", str(path)]) == 0
    out = capsys.readouterr().out
    assert "built att for sat-1: build key " in out and "SHA-256 " in out
    assert f"fly it: spacemissionstudio sil {path} --spacecraft sat-1 --binary " in out
    assert "fsw_adapter_host" in out
    assert cli.main(["fil", "test", str(path)]) == 1
    assert "closed-loop cases come with slice FIL-19" in capsys.readouterr().err
    assert cli.main(["fil", "build", str(path), "--device", "rw-1"]) == 1
    assert "--device names a wheel" in capsys.readouterr().err
