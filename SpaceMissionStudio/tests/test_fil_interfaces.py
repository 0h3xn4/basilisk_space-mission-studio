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
"""The device interface framework and the reaction-wheel interface,
version 1 (slices FIL-12 and FIL-13, decisions FIL-3 to FIL-5, design
sections 7 and 8.2). The rules refuse padding, loose types and missing
units. A test interface and the wheel interface give headers that
compile with ``-Werror -pedantic``, structs whose offsets in C equal the
layout, layout hashes equal to ``fsw_export.model.layout_hash`` of the
aligned layout, and an ICD with each signal and its unit. The wheel's
structs have no padding on 32-bit and 64-bit targets, its generated files
stay as kept (golden text), and a firmware built in the test serves a
session over the pipe: the stub writes every output, a firmware that
writes none is reported as not written, and own entry names work."""

import os
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import Interface, InterfaceError, Signal, get
from spacemissionstudio.fsw_export.model import layout_hash, layout_of

_GOLDEN = Path(__file__).resolve().parent / "data" / "fil" / "reaction_wheel_v1"
_WINDOWS = sys.platform == "win32"
RW = get("reaction_wheel", 1)
MTB = get("magnetorquer", 1)
THR = get("thruster_valve", 1)
CSS = get("sun_sensor", 1)
TAM = get("magnetometer", 1)
IMU = get("imu", 1)
ST = get("star_tracker", 1)
PCU = get("power", 1)
HTR = get("heater", 1)
DHS = get("data_handling", 1)

TEST = Interface(
    kind="test_device", version=3, title="Test device, version 3", prefix="td", description="A device for tests.",
    default_rate_hz=50.0, min_rate_hz=1.0, max_rate_hz=1000.0,  # [Hz]
    config=(Signal("gain", "double", "[-]", "A gain"), Signal("mode", "uint32_t", "[-]", "A mode"),
            Signal("flags", "uint8_t", "[-]", "Flags", count=4)),
    inputs=(Signal("time_ns", "uint64_t", "[ns]", "Time"), Signal("value_m", "float", "[m]", "A value"),
            Signal("offset_m", "int32_t", "[m]", "An offset")),
    outputs=(Signal("command_N", "float", "[N]", "A command"), Signal("state", "uint32_t", "[-]", "A state")),
)


def _rules(**changes) -> Interface:
    fields = dict(kind="x", version=1, title="X", prefix="x", description="", default_rate_hz=10.0,
                  min_rate_hz=1.0, max_rate_hz=100.0, outputs=(Signal("a_N", "float", "[N]", "a"),))
    fields.update(changes)
    return Interface(**fields)


@pytest.mark.parametrize("changes, reason", [
    ({"outputs": (Signal("a", "float", "[N]", ""), Signal("b", "double", "[N]", ""))}, "padding before it"),
    ({"outputs": (Signal("a", "double", "[N]", ""), Signal("b", "float", "[N]", ""))}, "padding at the end"),
    ({"outputs": (Signal("a", "int", "[N]", ""),)}, "fixed-width types only"),
    ({"outputs": (Signal("a", "float", "N", ""),)}, "must be in brackets"),
    ({"outputs": (Signal("a", "float", "[N]", ""), Signal("a", "float", "[N]", ""))}, "there twice"),
    ({"outputs": ()}, "at least one output"),
    ({"default_rate_hz": 1000.0}, "0 < minimum <= default <= maximum"),
    ({"kind": "Bad Kind"}, "lower-case C names"),
])
def test_the_rules_refuse_a_definition_that_breaks_them(changes, reason):
    """Padding inside or at the end, a type of varying size, a unit
    without brackets, a name twice, no output, a default rate outside the
    range and a kind that is no C name are refused with the reason."""
    with pytest.raises(InterfaceError, match=reason):
        _rules(**changes)


@pytest.mark.parametrize("interface", [TEST, RW, MTB, THR, CSS, TAM, IMU, ST, PCU, HTR, DHS],
                         ids=["test", "reaction_wheel", "magnetorquer", "thruster_valve", "sun_sensor", "magnetometer",
                              "imu", "star_tracker", "power", "heater", "data_handling"])
def test_the_layout_and_its_hash_are_the_aligned_c_layout(interface):
    """Each group's layout equals numpy's aligned struct of the same
    fields, so its hash is fsw_export.model.layout_hash of that layout."""
    from spacemissionstudio.fil.interfaces import CTYPES

    for group in ("config", "inputs", "outputs", "telemetry"):
        signals = interface.signals(group)
        if not signals:
            continue
        dtype = np.dtype([(s.name, CTYPES[s.ctype][0], (s.count,)) if s.count > 1 else (s.name, CTYPES[s.ctype][0])
                          for s in signals], align=True)
        assert interface.layout(group) == layout_of(dtype)
        assert interface.layout_hash(group) == layout_hash(interface.message_type(group), layout_of(dtype))
        payload = interface.pack(group, {})
        assert len(payload) == dtype.itemsize == interface.size(group)
        assert interface.unpack(group, payload) == {s.name: ([0] * s.count if s.count > 1 else 0) for s in signals}


@pytest.mark.parametrize("interface", [TEST, RW, MTB, THR, CSS, TAM, IMU, ST, PCU, HTR, DHS],
                         ids=["test", "reaction_wheel", "magnetorquer", "thruster_valve", "sun_sensor", "magnetometer",
                              "imu", "star_tracker", "power", "heater", "data_handling"])
def test_the_icd_lists_each_signal_with_its_unit(interface):
    """The generated interface ICD lists every signal of every group with its unit."""
    text = codegen.icd(interface)
    for group in ("config", "inputs", "outputs", "telemetry"):
        for signal in interface.signals(group):
            assert f"| `{signal.name}` |" in text and f" | {signal.unit} | " in text
        if interface.signals(group):
            assert interface.layout_hash(group) in text and interface.message_type(group) in text


def test_the_wheel_interface_has_the_signals_of_the_design():
    """Design section 8.2, with one spare field that keeps the inputs free
    of padding."""
    assert RW.message_type("inputs") == "fil.reaction_wheel.v1.Inputs"
    assert [s.name for s in RW.outputs] == ["drive_mode", "current_cmd_A", "voltage_cmd_V", "status_flags"]
    assert {s.name for s in RW.config} >= {"rate_ns", "kt_Nm_per_A", "ke_V_s_per_rad", "torque_max_Nm",
                                          "encoder_counts_per_rev", "wheel_index"}
    assert {s.name for s in RW.inputs} >= {"time_ns", "cmd_mode", "cmd_seq", "cmd_torque_Nm", "speed_meas_rad_s",
                                          "encoder_count", "current_meas_A", "bus_voltage_V", "temperature_degC"}
    assert (RW.size("config"), RW.size("inputs"), RW.size("outputs"), RW.size("telemetry")) == (48, 48, 16, 44)


@pytest.mark.parametrize("name", ["header", "glue", "host", "icd", "stub"])
def test_the_generated_wheel_files_stay_as_kept(name):
    """The wheel's generated files are golden text: a change of them is
    deliberate (regenerate with ``python tests/test_fil_interfaces.py``)."""
    text = _generated()[name]
    assert text == (_GOLDEN / f"{name}.txt").read_text(encoding="utf-8")


def _generated() -> dict[str, str]:
    return {"header": codegen.header(RW), "glue": codegen.glue(RW, device="rw1"), "host": codegen.host(RW),
            "icd": codegen.icd(RW), "stub": codegen.stub(RW)}


@pytest.mark.parametrize("target", [["-m32"], ["-m64"], ["--target=arm-none-eabi", "-mcpu=cortex-m4"]],
                         ids=["m32", "m64", "cortex-m4"])
def test_the_device_structs_have_no_padding_on_32_and_64_bit_targets(tmp_path, target):
    """The headers' own size checks hold for a 32-bit x86, a 64-bit x86 and
    a Cortex-M4 target (freestanding, so no C library is needed), for the
    wheel, the magnetorquer, the thruster valves, the sensors, the power
    control, the heater control and the data handling."""
    candidates = ["clang", "gcc"] if target[0] in ("-m32", "-m64") else ["clang"]
    compiler = next((c for c in candidates if shutil.which(c)), None)
    if compiler is None:
        pytest.skip(f"no compiler for {' '.join(target)}")
    for interface in (RW, MTB, THR, CSS, TAM, IMU, ST, PCU, HTR, DHS):
        (tmp_path / interface.header_name).write_text(codegen.header(interface))
    includes = "".join(f'#include "{i.header_name}"\n' for i in (RW, MTB, THR, CSS, TAM, IMU, ST, PCU, HTR, DHS))
    (tmp_path / "check.c").write_text(f"{includes}int fil_check;\n")
    done = subprocess.run([compiler, *target, "-ffreestanding", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
                           "-fsyntax-only", str(tmp_path / "check.c")], capture_output=True, text=True, timeout=60)
    if done.returncode != 0 and "size_check" not in done.stderr:
        pytest.skip(f"{compiler} cannot compile for {' '.join(target)}: {done.stderr.strip()[:200]}")
    assert done.returncode == 0, done.stderr


# ---------------------------------------------------------------- built in the test

@pytest.fixture(scope="module")
def compiler():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


def _folder(tmp_path_factory, name: str) -> Path:
    return Path(tempfile.mkdtemp(prefix="smsi")) if _WINDOWS else tmp_path_factory.mktemp(name)


def _build(compiler, root: Path, interface: Interface, sources: dict[str, str], **spec):
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    source = root / "src"
    source.mkdir(parents=True)
    for name, text in sources.items():
        (source / name).write_text(text)
    options = FlagOptions(warnings="embedded", warnings_as_errors=True)
    result = build(device_spec(source, interface, tuple(sources), options=options, **spec), compiler, root / "builds")
    assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
    assert not result.findings, [f.text for f in result.findings]
    return result


def _offsets_program(interface: Interface) -> str:
    """A C file whose entry points are the stub's and that prints each
    field's offset when the program starts with ``FIL_OFFSETS`` set."""
    lines = ["#include <stddef.h>", "#include <stdio.h>", f'#include "{interface.header_name}"',
             "void fil_print_offsets(void);", "void fil_print_offsets(void)", "{"]
    for group in ("config", "inputs", "outputs", "telemetry"):
        for signal in interface.signals(group):
            lines.append(f'    printf("{group} {signal.name} %u\\n", (unsigned)offsetof({interface.struct_name(group)}, '
                         f"{signal.name}));")
    lines.append("}")
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("interface", [TEST, RW, MTB, THR, CSS, TAM, IMU, ST, PCU, HTR, DHS],
                         ids=["test", "reaction_wheel", "magnetorquer", "thruster_valve", "sun_sensor", "magnetometer",
                              "imu", "star_tracker", "power", "heater", "data_handling"])
def test_the_stub_builds_without_a_warning_and_its_offsets_are_the_layout(compiler, tmp_path_factory, interface):
    """The stub, the glue, the host and the harness build with every
    warning of the embedded profile as an error; ``fil_host info`` lists
    the ports with the layout hashes; a program built from the header
    puts each field at the layout's offset."""
    root = _folder(tmp_path_factory, interface.kind)
    offsets = _offsets_program(interface)
    main = ("#include <stdlib.h>\nvoid fil_print_offsets(void);\nint main(void)\n{\n    fil_print_offsets();\n"
            "    return 0;\n}\n")
    stub = codegen.stub(interface)
    result = _build(compiler, root, interface, {"stub.c": stub})
    info = subprocess.run([str(result.programs["fil_host"]), "info"], capture_output=True, text=True, timeout=30)
    assert info.returncode == 0
    for kind, specs in interface.port_specs().items():
        for spec in specs:
            row = f"{kind.rstrip('s') if kind != 'telemetry' else kind} {spec.name} {spec.message_type} {spec.size} {spec.layout_hash}"
            assert row in info.stdout, info.stdout
    from spacemissionstudio.fil.build import BuildSpec, Target, build
    from spacemissionstudio.fil.flags import FlagOptions

    check = root / "offsets"
    check.mkdir()
    (check / interface.header_name).write_text(codegen.header(interface))
    (check / "offsets.c").write_text(offsets)
    (check / "main.c").write_text(main)
    built = build(BuildSpec(check, (Target("offsets", ("offsets.c", "main.c")),),
                            FlagOptions(warnings="embedded", warnings_as_errors=True)), compiler, root / "builds2")
    assert built.succeeded, built.error
    printed = subprocess.run([str(built.programs["offsets"])], capture_output=True, text=True, timeout=30).stdout
    for group in ("config", "inputs", "outputs", "telemetry"):
        if interface.signals(group):
            for field in interface.layout(group)["fields"]:
                assert f"{group} {field['name']} {field['offset']}\n" in printed


_LAZY = f"""#include "{RW.header_name}"
void my_init(void);
void my_reset(const FilRwConfig *config, const FilRwInputs *inputs);
void my_step(const FilRwInputs *inputs, FilRwOutputs *outputs, FilRwTelemetry *telemetry);
void my_init(void)
{{
}}
void my_reset(const FilRwConfig *config, const FilRwInputs *inputs)
{{
    (void)config;
    (void)inputs;
}}
void my_step(const FilRwInputs *inputs, FilRwOutputs *outputs, FilRwTelemetry *telemetry)
{{
    /* Writes the telemetry and the mode only: the other outputs keep the canary. */
    telemetry->speed_est_rad_s = inputs->speed_meas_rad_s;
    outputs->drive_mode = FIL_RW_DRIVE_OFF;
}}
"""


def _session(program: Path, steps: list[dict]) -> list:
    from spacemissionstudio.sil.contract import SESSION_VARIABLE
    from spacemissionstudio.sil.session import Expected, SimulationSide, Timeouts
    from spacemissionstudio.sil.transport import PipeLink

    specs = RW.port_specs()
    link = PipeLink()
    token = secrets.token_hex(16)
    process = subprocess.Popen([str(program), "sil", link.address], stdin=subprocess.DEVNULL,  # noqa: S603
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                               env={**os.environ, SESSION_VARIABLE: token}, **link.popen_options())
    link.started()
    try:
        side = SimulationSide(link.accept(10.0), token,
                              Expected(specs["inputs"], specs["outputs"], specs["telemetry"], 10_000_000),
                              Timeouts(handshake_s=20.0, step_s=20.0))
        hello = side.handshake()
        assert hello.name == "rw1"
        config = RW.pack("config", {"rate_ns": 10_000_000, "kt_Nm_per_A": 0.02})
        side.reset(0, [config, RW.pack("inputs", {})])
        replies = [side.step(10_000_000 * (k + 1), [None, RW.pack("inputs", values)]) for k, values in enumerate(steps)]
        assert side.bye()
        side.transport.close()
        assert process.wait(timeout=20) == 0
        return replies
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        link.close()


def test_a_firmware_serves_a_session_over_the_pipe_and_unwritten_outputs_are_named(compiler, tmp_path_factory):
    """The stub (as generated) answers each step with every output written
    as 0. A firmware with its own entry names that writes only some
    outputs: its outputs count as not written, its telemetry arrives."""
    root = _folder(tmp_path_factory, "session")
    stub = _build(compiler, root / "stub", RW, {"stub.c": codegen.stub(RW)}, device="rw1", rate_ns=10_000_000)
    replies = _session(stub.programs["fil_host"], [{"speed_meas_rad_s": 5.0}] * 3)
    assert all(r.outputs[0] == bytes(16) for r in replies)
    from spacemissionstudio.fil.codegen import EntryPoints

    lazy = _build(compiler, root / "lazy", RW, {"lazy.c": _LAZY}, device="rw1", rate_ns=10_000_000,
                  entry=EntryPoints("my_init", "my_reset", "my_step"))
    replies = _session(lazy.programs["fil_host"], [{"speed_meas_rad_s": 5.0}, {"speed_meas_rad_s": 7.5}])
    assert [r.outputs[0] for r in replies] == [None, None]
    assert [RW.unpack("telemetry", r.telemetry[0])["speed_est_rad_s"] for r in replies] == [5.0, 7.5]
    assert struct.unpack("<f", replies[0].telemetry[0][:4])[0] == 5.0


def test_a_firmware_program_refuses_a_socket_address(compiler, tmp_path_factory):
    """A device program holds no socket code: it names the pipe link."""
    root = _folder(tmp_path_factory, "socket")
    built = _build(compiler, root, RW, {"stub.c": codegen.stub(RW)})
    done = subprocess.run([str(built.programs["fil_host"]), "sil", "tcp:127.0.0.1:9"], capture_output=True, text=True,
                          timeout=30, env={**os.environ, "SMS_SIL_TOKEN": "0" * 32})
    assert done.returncode != 0 and "uses the pipe link only" in done.stderr


if __name__ == "__main__":  # regenerate the golden text
    _GOLDEN.mkdir(parents=True, exist_ok=True)
    for _name, _text in _generated().items():
        (_GOLDEN / f"{_name}.txt").write_text(_text, encoding="utf-8")
