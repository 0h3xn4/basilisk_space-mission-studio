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

"""Exporting the flight software (SRS-F-18), with Basilisk: what the
capture reads out of a built simulation, what it refuses, and that every
attitude template's export builds with CMake and reproduces the
simulation's flight software (each module's unit test and the replay of
the recorded run pass)."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from spacemissionstudio.schema import ScenarioValidationError, load_scenario

pytestmark = pytest.mark.requires_basilisk

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _attitude_templates():
    cases = []
    for path in sorted(_TEMPLATES.glob("*.json")):
        scenario = load_scenario(path)
        for sc in scenario.spacecraft:
            if (scenario.simulation_mode != "orbit_only" and sc.fsw_mode is not None and sc.comms_pointing is None
                    and sc.detumble is None and not (sc.flight_software is not None and sc.flight_software.modes)
                    and not any(d.approach is not None and d.spacecraft_2 == sc.name for d in scenario.dockings)):
                cases.append((path.name, sc.name))
    return cases


def test_the_capture_reads_the_chain_basilisk_built():
    """Template 07: Sun-safe pointing on reaction wheels. The modules, in
    the task's order; navigation and wheel speeds in; wheel torques out to
    the wheels; the vehicle and wheel configuration as constants; the gains
    as engine.fsw set them, traced to the scenario."""
    from spacemissionstudio.fsw_export.capture import capture

    c = capture(_template("07"), "sat-1", steps=5)
    assert [m.name for m in c.modules] == ["sunSafePoint", "mrpFeedback", "rwMotorTorque"]
    assert [p.name for p in c.inputs] == ["simpleNav_attOutMsg", "reactionWheels_rwSpeedOutMsg"]
    assert [(p.name, p.consumers) for p in c.outputs] == [
        ("rwMotorTorque_rwMotorTorqueOutMsg", ["sat-1_reactionWheels.rwMotorCmdInMsg"])]
    assert sorted(k.message_type for k in c.constants) == ["RWArrayConfig", "VehicleConfig"]
    mrp = c.module("mrpFeedback")
    links = {link.field: (link.kind, link.ref) for link in mrp.inputs}
    assert links["guidInMsg"] == ("module", "sunSafePoint.attGuidanceOutMsg")
    assert links["rwSpeedsInMsg"] == ("input", "reactionWheels_rwSpeedOutMsg")
    assert links["rwAvailInMsg"][0] == "unlinked"
    k = next(p for p in mrp.params if p.name == "K")
    assert k.scenario_path == "control_params.K" and k.unit == "rad/sec" and k.value > 0.0
    assert len(c.times_ns) == 5 and c.times_ns[1] - c.times_ns[0] == c.rate_ns
    assert c.reset_inputs["reactionWheels_rwSpeedOutMsg"] is not None  # the wheels write their speeds in Reset


def test_momentum_dumping_is_exported_without_a_second_reset():
    """Template 12: the scheduler resets thrMomentumManagement once, in
    fsw_reset. Basilisk 2.12 needed a second reset after the first step."""
    from spacemissionstudio.fsw_export.capture import capture

    c = capture(_template("12"), "sat-1", steps=3)
    assert "thrMomentumManagement" in [m.name for m in c.modules]
    assert not hasattr(c, "priming_resets")


@pytest.mark.parametrize("prefix, name, reason", [
    ("19", "leo-comms-1", "comms pointing"),
    ("22", "my-sat", "no attitude flight software"),
    ("52", "sat-1", "detumble"),
    ("53", "client", "guided approach"),
])
def test_exports_that_cannot_reproduce_the_simulation_are_refused(prefix, name, reason):
    """Exports the flight software cannot reproduce (comms pointing, no
    attitude control, a detumble, a guided approach) are refused, as is a
    spacecraft the scenario does not have."""
    from spacemissionstudio.fsw_export.capture import CaptureError, capture

    with pytest.raises(CaptureError, match=reason):
        capture(_template(prefix), name, steps=3)
    with pytest.raises(CaptureError, match="no spacecraft named"):
        capture(_template(prefix), "nobody", steps=3)


def test_the_export_holds_basilisks_bytes_documents_and_a_complete_manifest(tmp_path):
    """Every Basilisk file is the vendored file byte for byte; the
    manifest's hashes match every file; the ICD lists every port with its
    layout hash; each traceability line points at the line of
    fsw_config.c that sets that symbol; one unit test per module; an
    earlier export is replaced only with overwrite, a foreign folder never."""
    from spacemissionstudio.fsw_export import sources
    from spacemissionstudio.fsw_export.generate import ExportError
    from spacemissionstudio.fsw_export.records import export_flight_software

    out = tmp_path / "fsw"
    result, record = export_flight_software(_template("13"), "sat-1", out, steps=20)
    manifest = json.loads((out / "manifest.json").read_text())
    from spacemissionstudio.fsw_export.model import FswCapture

    captured = (out / "capture.json").read_text()  # reads back into the same capture
    assert FswCapture.from_json(captured).to_json() + "\n" == captured
    for relative, digest in manifest["files"].items():
        assert hashlib.sha256((out / relative).read_bytes()).hexdigest() == digest, relative
    for path in (out / "basilisk").rglob("*"):
        if path.is_file():
            relative = path.relative_to(out / "basilisk").as_posix()
            assert path.read_bytes() == sources.read(relative), relative
    icd = (out / "ICD.md").read_text()
    for kind in ("inputs", "outputs", "telemetry"):
        for port in manifest["ports"][kind]:
            assert f"`{port['name']}`" in icd and port["layout_hash"] in icd
    config_lines = (out / "generated" / "fsw_config.c").read_text().splitlines()
    rows = re.findall(r"\| `fsw_modules\.(\w+)\.(\w+)` \| (\d+) \|", (out / "TRACEABILITY.md").read_text())
    assert rows
    for module, field, line in rows:
        assert f"config->{field}" in config_lines[int(line) - 1], (module, field, line)
    assert sorted(p.name for p in (out / "tests").glob("test_*.c")) == sorted(
        f"test_{m['name']}.c" for m in manifest["modules"])
    assert record.config_digest == manifest["config_digest"] and record.path == str(out)
    with pytest.raises(ExportError, match="earlier export"):
        export_flight_software(_template("13"), "sat-1", out, steps=5)
    export_flight_software(_template("13"), "sat-1", out, steps=5, overwrite=True)
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "notes.txt").write_text("mine")
    with pytest.raises(ExportError, match="holds no earlier export"):
        export_flight_software(_template("13"), "sat-1", foreign, steps=5)
    assert (foreign / "notes.txt").read_text() == "mine"



def test_the_cli_records_a_relative_export_folder_so_it_is_found_again(tmp_path, monkeypatch, capsys):
    """``export-fsw --out fsw --record`` typed in another folder than the
    scenario's: the record keeps the folder as an absolute path, so
    ``fsw-status`` finds the export (it read the relative path against the
    scenario's folder and reported it missing)."""
    from spacemissionstudio import cli

    (tmp_path / "scenarios").mkdir()
    scenario_path = tmp_path / "scenarios" / "s.json"
    shutil.copy(next(_TEMPLATES.glob("06_*.json")), scenario_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["export-fsw", "scenarios/s.json", "--spacecraft", "sat-1", "--out", "fswout", "--steps", "5",
                     "--record"]) == 0
    assert Path(load_scenario(scenario_path).fsw_exports[0].path) == tmp_path / "fswout"
    capsys.readouterr()
    assert cli.main(["fsw-status", "scenarios/s.json"]) == 0
    assert "CURRENT" in capsys.readouterr().out

def _cmake(*args, cwd=None):
    return subprocess.run(["cmake", *args], cwd=cwd, capture_output=True, text=True, timeout=1800)  # noqa: S603,S607


def _builds_and_reproduces(tmp_path, scenario, spacecraft):
    """Export, configure, build without a warning in the generated code, CTest passes."""
    from spacemissionstudio.fsw_export.records import export_flight_software

    out = tmp_path / "fsw"
    export_flight_software(scenario, spacecraft, out, steps=60)
    build = tmp_path / "build"
    flags = [] if sys.platform == "win32" else ["-DCMAKE_C_FLAGS=-Wall -Wextra"]
    configured = _cmake("-S", str(out), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release", *flags)
    assert configured.returncode == 0, configured.stdout + configured.stderr
    built = _cmake("--build", str(build), "--config", "Release", "-j", "4")
    assert built.returncode == 0, built.stdout + built.stderr
    ours = [line for line in (built.stdout + built.stderr).splitlines()
            if "warning" in line and re.search(r"[/\\](generated|host|tests|adapter)[/\\]", line)]
    assert not ours, "\n".join(ours)
    ctest = shutil.which("ctest")
    tested = subprocess.run([ctest, "--test-dir", str(build), "-C", "Release", "--output-on-failure"],  # noqa: S603
                            capture_output=True, text=True, timeout=1800)
    assert tested.returncode == 0, tested.stdout + tested.stderr
    assert "100% tests passed" in tested.stdout


@pytest.mark.requires_c_toolchain


@pytest.mark.requires_c_toolchain
@pytest.mark.parametrize("template, spacecraft", _attitude_templates(), ids=lambda v: str(v)[:24])
def test_every_attitude_template_exports_builds_and_reproduces_the_simulation(tmp_path, template, spacecraft):
    """The export of each attitude template configures and builds with
    CMake (the generated code without warnings under -Wall -Wextra on GCC
    and Clang), and CTest passes: each module's unit test and the replay
    of 60 recorded steps through the whole flight software."""
    _builds_and_reproduces(tmp_path, load_scenario(_TEMPLATES / template), spacecraft)


# Every module a chain can have, in chains that connect (schema.flight_software.CHAIN_MODULES).
_CHAINS = {
    "steering": [("eulerRotation", {"angleRates": [0.0, 0.0, 0.001]}), ("mrpSteering", {}),
                 ("rateServoFullNonlinear", {})],
    "prv": [("attRefCorrection", {"sigma_BcB": [0.0, 0.0, 0.1]}), ("prvSteering", {}),
            ("rateServoFullNonlinear", {})],
    "pd": [("mrpRotation", {"mrpSet": [0.0, 0.1, 0.0]}), ("mrpPD", {}),
           ("lowPassFilterTorqueCommand", {"wc": 0.5})],
}


@pytest.mark.requires_c_toolchain
@pytest.mark.parametrize("name", _CHAINS)
def test_a_spacecrafts_own_chain_exports_builds_and_reproduces_the_simulation(tmp_path, name):
    """SW-22: the modules a user adds go into the export as Basilisk's C,
    connected as in the run, and the replay gives the recorded outputs."""
    from spacemissionstudio.fsw_export.traceability import module_field_source
    from spacemissionstudio.schema import flight_software as fs

    scenario = _template("07")
    scenario.spacecraft[0].fsw_mode, scenario.spacecraft[0].fsw_params = "hillPoint", {}
    scenario.spacecraft[0].flight_software = fs.FlightSoftwareConfig(
        chain=[fs.FswModuleConfig(kind, dict(params)) for kind, params in _CHAINS[name]])
    scenario.validate()
    _builds_and_reproduces(tmp_path, scenario, scenario.spacecraft[0].name)
    table = (tmp_path / "fsw" / "TRACEABILITY.md").read_text(encoding="utf-8")
    for kind, _params in _CHAINS[name]:
        for parameter in fs.CHAIN_MODULES[kind].parameters:
            assert module_field_source(kind, parameter.name).gui == "Software > Modules and modes"
        assert f"flight_software.chain[module={kind}]" in table


def test_an_export_with_further_pointing_modes_is_refused():
    """The mode switch is a Python module: the export says so instead of
    leaving the switch out."""
    from spacemissionstudio.fsw_export.capture import CaptureError, capture
    from spacemissionstudio.schema import flight_software as fs

    scenario = _template("07")
    scenario.spacecraft[0].flight_software = fs.FlightSoftwareConfig(
        modes=[fs.FswModeConfig("safe", "sunSafePoint")],
        transitions=[fs.ModeTransitionConfig("any", "safe", "time_s", "above", 100.0)])
    with pytest.raises(CaptureError, match="further pointing modes"):
        capture(scenario, scenario.spacecraft[0].name, steps=3)


def test_names_from_a_shared_scenario_cannot_put_code_into_the_export(tmp_path):
    """A scenario named to start a CMake line, and a spacecraft named with
    the most hostile text a spacecraft name may still hold (quotes,
    semicolons, a CMake variable, a CMake comment): the export still builds,
    its tests pass, the name comes back intact from fsw_host, and the text
    appears only inside comments and the escaped name string (security
    analysis S-14). A name that would close a C comment or end a string is
    now refused when the scenario is validated (audit H3)."""
    from spacemissionstudio.fsw_export.records import export_flight_software

    scenario = _template("06")
    scenario.spacecraft[0].name = 'satx */ int injected = 1; /* "\\n'
    with pytest.raises(ScenarioValidationError, match="names become file names"):
        scenario.validate()
    scenario.name = "evil\nadd_custom_target(boom ALL COMMAND false)"
    scenario.spacecraft[0].name = "sat x'; int injected = 1; ${CMAKE_COMMAND} #\u00e9"
    scenario.validate()
    out = tmp_path / "fsw"
    export_flight_software(scenario, scenario.spacecraft[0].name, out, steps=5)
    for path in list((out / "generated").glob("*.[ch]")) + list((out / "tests").glob("*.c")) + [out / "CMakeLists.txt"]:
        text = path.read_text()
        for line in text.splitlines():
            if "int injected" in line:  # only in the name's escaped string literal or inside a comment
                before = line[:line.index("int injected")]
                in_comment = "/*" in before if path.suffix in (".c", ".h") else line.lstrip().startswith("#")
                assert line.startswith("const char fsw_spacecraft_name[]") or in_comment, (path, line)
            assert not line.lstrip().startswith("add_custom_target"), (path, line)
    build = tmp_path / "build"
    assert _cmake("-S", str(out), "-B", str(build)).returncode == 0
    built = _cmake("--build", str(build), "--config", "Release")
    assert built.returncode == 0, built.stdout + built.stderr
    host = next(p for p in build.rglob("fsw_host*") if p.is_file() and p.suffix in ("", ".exe"))
    info = subprocess.run([str(host), "info"], capture_output=True, timeout=600)  # noqa: S603
    assert scenario.spacecraft[0].name.encode() in info.stdout


def test_the_cli_exports_and_records(tmp_path, capsys):
    """``export-fsw --record`` writes the export and its record into the
    scenario; ``fsw-status`` then reports it current (exit 0), and stale
    after a gain change (exit 5, its check did not pass)."""
    from spacemissionstudio import cli

    scenario_path = tmp_path / "s.json"
    shutil.copy(next(_TEMPLATES.glob("06_*.json")), scenario_path)
    out = tmp_path / "fsw"
    assert cli.main(["export-fsw", str(scenario_path), "--spacecraft", "sat-1", "--out", str(out), "--steps", "5",
                     "--record"]) == 0
    assert load_scenario(scenario_path).fsw_exports[0].path == str(out)
    assert cli.main(["fsw-status", str(scenario_path)]) == 0
    assert "CURRENT" in capsys.readouterr().out
    data = json.loads(scenario_path.read_text())
    data["spacecraft"][0]["control_params"]["P"] = 12.0
    scenario_path.write_text(json.dumps(data))
    assert cli.main(["fsw-status", str(scenario_path)]) == cli.EXIT_CHECK_FAILED
    assert "STALE -- changed since the export: control_params" in capsys.readouterr().out


def test_a_failed_export_write_leaves_the_folder_reusable(tmp_path, monkeypatch):
    """Audit L22: a write failing part way left files without manifest.json,
    and the next export refused the folder as someone else's. The partial
    files are removed, and an earlier export is only replaced once the new
    one is ready to write."""
    from spacemissionstudio.fsw_export.generate import ExportError
    from spacemissionstudio.fsw_export.records import export_flight_software

    out = tmp_path / "fsw"
    calls = []
    real_write_bytes = Path.write_bytes

    def failing_write_bytes(self, data):
        calls.append(self)
        if len(calls) == 10:
            raise OSError(28, "No space left on device")
        return real_write_bytes(self, data)

    monkeypatch.setattr(Path, "write_bytes", failing_write_bytes)
    with pytest.raises(ExportError, match="could not write the export"):
        export_flight_software(_template("13"), "sat-1", out, steps=5)
    monkeypatch.undo()
    assert not [p for p in out.rglob("*") if p.is_file()]
    export_flight_software(_template("13"), "sat-1", out, steps=5)
    assert (out / "manifest.json").is_file()
