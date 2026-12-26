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
"""Bus frames (slice FIL-43, decisions FR-1 to FR-8): CAN with ISO-TP,
UART with a CRC and CCSDS space packets, in Python and in the generated C
decoder; the bus_in port over SIL contract version 2; a project with a
bus, its own parser, and its checks."""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.fil import codegen, frames
from spacemissionstudio.fil.frames import Bus, BusInterface, FrameError
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.sil import contract

PCU = get("power", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 100_000_000  # [ns] 10 Hz
_DATA = Path(__file__).resolve().parent / "data" / "fil" / "sensor_reference"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
BUSES = {"can": Bus("can", can_id=0x321), "can_extended": Bus("can", can_id=0x1ABCDEF, extended=True),
         "uart": Bus("uart"), "space_packet": Bus("space_packet", apid=0x55)}

# Decodes the frame in the file argv[1] with the generated decoder: "<result> <length> <payload in hex>".
_DECODER_MAIN = r"""
#include <stdio.h>
#include <stdint.h>
#include "fil_frames.h"

int main(int argc, char **argv)
{
    static uint8_t frame[8192];
    static uint8_t payload[4096];
    uint32_t length, got = 0u, i;
    int result;
    FILE *file;
    if (argc != 2 || (file = fopen(argv[1], "rb")) == NULL) {
        return 2;
    }
    length = (uint32_t)fread(frame, 1, sizeof frame, file);
    fclose(file);
    result = fil_frame_decode(frame, length, payload, (uint32_t)sizeof payload, &got);
    printf("%d %u ", result, (unsigned)got);
    for (i = 0u; result == 0 && i < got; ++i) {
        printf("%02x", payload[i]);
    }
    printf("\n");
    return 0;
}
"""

# The user's own parser: the generated decoder, then a copy into the inputs.
_PARSER = r"""
#include <string.h>
#include "fil_power_v1.h"
#include "fil_frames.h"

int my_parse(const uint8_t *frame, uint32_t length, FilPcuInputs *inputs);
int refuse_all(const uint8_t *frame, uint32_t length, FilPcuInputs *inputs);

int my_parse(const uint8_t *frame, uint32_t length, FilPcuInputs *inputs)
{
    uint8_t payload[sizeof *inputs];
    uint32_t got = 0u;
    if (fil_frame_decode(frame, length, payload, (uint32_t)sizeof payload, &got) != FIL_FRAME_OK
        || got != sizeof *inputs) {
        return -1;
    }
    memcpy(inputs, payload, sizeof *inputs);
    return 0;
}

int refuse_all(const uint8_t *frame, uint32_t length, FilPcuInputs *inputs)
{
    (void)frame;
    (void)length;
    (void)inputs;
    return -1;
}
"""


def _compiler():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


def _root(factory, name: str) -> Path:
    return Path(tempfile.mkdtemp(prefix="smsf")) if _WINDOWS else factory.mktemp(name)


@pytest.fixture(scope="module")
def decoders(tmp_path_factory):
    """The generated decoder of each bus in BUSES, built with a small main."""
    from spacemissionstudio.fil.build import BuildSpec, Target, build
    from spacemissionstudio.fil.flags import FlagOptions

    compiler = _compiler()
    programs = {}
    for name, bus in BUSES.items():
        root = _root(tmp_path_factory, name)
        source = root / "src"
        source.mkdir()
        (source / "fil_frames.h").write_text(frames.c_header(bus), encoding="utf-8")
        (source / "fil_frames.c").write_text(frames.c_source(bus), encoding="utf-8")
        (source / "main.c").write_text(_DECODER_MAIN, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True,
                              defines=("_CRT_SECURE_NO_WARNINGS",) if _WINDOWS else ())
        result = build(BuildSpec(source, (Target("decode", ("main.c", "fil_frames.c")),), options), compiler,
                       root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        programs[name] = (result.programs["decode"], root)
    return programs


def _c_decode(decoders, name: str, frame: bytes) -> tuple[int, bytes]:
    program, root = decoders[name]
    path = root / "frame.bin"
    path.write_bytes(frame)
    done = subprocess.run([str(program), str(path)], capture_output=True, text=True, timeout=30,  # noqa: S603
                          check=True)
    result, length, *payload = done.stdout.split()
    data = bytes.fromhex(payload[0]) if payload else b""
    assert result != "0" or len(data) == int(length)
    return int(result), data


def test_frames_round_trip_and_have_the_layout_of_their_standards():
    """Every bus carries 1 to 88 bytes and back, in the frame size it
    says; the CRC is CRC-16/CCITT-FALSE and the headers are byte-exact."""
    for bus in BUSES.values():
        for size in (1, 6, 7, 8, 13, 14, 64, 88):
            payload = os.urandom(size)
            frame = frames.encode(bus, payload, sequence=5)
            assert frames.decode(bus, frame) == payload and len(frame) == frames.max_frame_size(bus, size)
    assert frames.crc16(b"123456789") == 0x29B1  # the check value of CRC-16/CCITT-FALSE
    uart = frames.encode(BUSES["uart"], b"\x01\x02")
    assert uart == b"\xeb\x90\x02\x00\x01\x02" + frames.crc16(b"\x02\x00\x01\x02").to_bytes(2, "little")
    packet = frames.encode(BUSES["space_packet"], b"abc", sequence=16389)
    assert packet[:6] == bytes([0x10, 0x55, 0xC0, 0x05, 0x00, 0x04])  # TC, APID 0x55, unsegmented, count 5
    can = frames.encode(BUSES["can"], bytes(range(13)))
    assert len(can) == 32 and can[:4] == (0x321).to_bytes(4, "little") and can[4] == 8
    assert can[8:16] == bytes([0x10, 13, 0, 1, 2, 3, 4, 5]) and can[24:32] == bytes([0x21, 6, 7, 8, 9, 10, 11, 12])
    extended = frames.encode(BUSES["can_extended"], b"\x07")
    assert extended[:4] == (0x8000_0000 | 0x1ABCDEF).to_bytes(4, "little") and extended[8:10] == b"\x01\x07"


def _broken() -> list[tuple[str, bytes, str]]:
    """(bus, frame, reason): one broken frame per rule."""
    uart = frames.encode(BUSES["uart"], b"hello")
    packet = frames.encode(BUSES["space_packet"], b"hello")
    other_apid = frames.encode(Bus("space_packet", apid=0x56), b"hello")
    can = frames.encode(BUSES["can"], bytes(20))
    swapped = can[:16] + can[32:48] + can[16:32]
    return [("uart", b"\xeb\x91" + uart[2:], "sync"), ("uart", uart[:-1], "says 5 bytes"),
            ("uart", uart[:4] + b"J" + uart[5:], "CRC"), ("space_packet", other_apid, "APID 0x55"),
            ("space_packet", packet[:2] + bytes([0x40]) + packet[3:], "sequence flags"),
            ("space_packet", packet[:-2] + bytes(2), "CRC"), ("space_packet", packet + b"\x00", "says 7"),
            ("can", can[:-1], "16-byte records"), ("can", frames.encode(Bus("can", can_id=0x322), b"x"), "no CAN"),
            ("can", swapped, "out of order"), ("can", can[:32], "in 2 CAN frames")]


@pytest.mark.parametrize("bus, frame, reason", _broken())
def test_a_broken_frame_is_refused_with_the_rule_it_breaks(bus, frame, reason):
    """Sync bytes, lengths, CRCs, the APID, the sequence flags, the CAN
    identifier and the order of ISO-TP frames are each checked."""
    with pytest.raises(FrameError, match=re.escape(reason)):
        frames.decode(BUSES[bus], frame)


def test_another_nodes_can_frames_are_left_out():
    """A CAN frame with another identifier between ours is another node's:
    the message still decodes."""
    ours = frames.encode(BUSES["can"], bytes(range(20)))
    other = frames.encode(Bus("can", can_id=0x10), b"\xff" * 3)
    assert frames.decode(BUSES["can"], ours[:16] + other + ours[16:]) == bytes(range(20))


def test_the_generated_c_decoder_agrees_with_the_python_one(decoders):
    """The C decoder of each bus decodes what Python encodes, including a
    CAN message with another node's frame between its frames, and refuses
    every broken frame that Python refuses."""
    for name, bus in BUSES.items():
        for size in (1, 7, 8, 20, 88):
            payload = os.urandom(size)
            assert _c_decode(decoders, name, frames.encode(bus, payload, 3)) == (0, payload)
    ours = frames.encode(BUSES["can"], bytes(range(20)))
    other = frames.encode(Bus("can", can_id=0x10), b"\xff" * 3)
    assert _c_decode(decoders, "can", ours[:16] + other + ours[16:]) == (0, bytes(range(20)))
    for bus, frame, _ in _broken():
        assert _c_decode(decoders, bus, frame)[0] != 0, (bus, frame.hex())


def test_a_bus_interface_carries_the_inputs_in_a_variable_port():
    """The inputs port becomes bus_in, variable-length, as large as the
    largest frame; the configuration port stays; the HELLO needs contract
    version 2; packing bus_in gives one frame of the inputs."""
    wrapped = BusInterface(PCU, BUSES["space_packet"])
    specs = wrapped.port_specs()
    names = [p.name for p in specs["inputs"]]
    assert names == ["config", "bus_in"] and specs["outputs"] == PCU.port_specs()["outputs"]
    bus_in = specs["inputs"][1]
    assert bus_in.variable and bus_in.size == PCU.size("inputs") + 8 and bus_in.message_type == "fil.power.v1.BusIn"
    assert contract.needed_version(specs["inputs"]) == 2 and contract.needed_version(PCU.port_specs()["inputs"]) == 1
    values = {"bus_voltage_V": 28.0}
    frame = wrapped.pack("bus_in", values)
    assert frames.decode(wrapped.bus, frame) == PCU.pack("inputs", values)
    assert wrapped.pack("config", {}) == PCU.pack("config", {}) and wrapped.kind == "power"
    assert BusInterface(PCU, BUSES["uart"]).port_hash() != wrapped.port_hash()
    with pytest.raises(FrameError, match="11-bit CAN identifier"):
        BusInterface(PCU, Bus("can", can_id=0x800))
    glue = codegen.glue(wrapped, device="pcu1")
    assert '#include "fil_frames.h"' in glue and "fil_frame_decode(port + 4" in glue
    assert f'"bus_in", "fil.power.v1.BusIn", {bus_in.size}u' in glue and "fil_write_inputs" not in glue
    files = dict(codegen.device_files(wrapped))
    assert "fil_gen/fil_frames.c" in files and "fil_gen/fil_frames.c" in codegen.device_sources(wrapped)
    assert "fil_gen/fil_frames.c" not in dict(codegen.device_files(PCU))


@pytest.fixture(scope="module")
def programs(tmp_path_factory):
    """The power reference firmware over each bus (the generated decoder),
    over a UART bus with the user's parser, and with a parser that refuses
    every frame."""
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.codegen import EntryPoints
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    compiler = _compiler()
    default = EntryPoints.default(PCU)
    plan = {name: (bus, default) for name, bus in BUSES.items()}
    plan["parser"] = (BUSES["uart"], EntryPoints(default.init, default.reset, default.step, "my_parse"))
    plan["refused"] = (BUSES["uart"], EntryPoints(default.init, default.reset, default.step, "refuse_all"))
    built = {}
    for name, (bus, entry) in plan.items():
        root = _root(tmp_path_factory, name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text((_DATA / "power_firmware.c").read_text(encoding="utf-8"), encoding="utf-8")
        (source / "parse.c").write_text(_PARSER, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True, libraries=() if _WINDOWS else ("m",))
        spec = device_spec(source, BusInterface(PCU, bus), ("fw.c", "parse.c"), entry=entry, options=options,
                           device="pcu1", rate_ns=_RATE_NS)
        result = build(spec, compiler, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = (result.programs["fil_host"], bus)
    return built


def _power():
    from spacemissionstudio.fil.plants.power_bus import power_of
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(_data()), "test")
    scenario.validate()
    return power_of(scenario.spacecraft[0].power)


def _run(name: str, programs, case_id: str, tmp_path: Path):
    from spacemissionstudio.fil.library.power import standard_cases
    from spacemissionstudio.fil.sensor_cases import run_sensor_case
    from spacemissionstudio.schema.firmware import PowerParameters

    program, bus = programs[name]
    case = next(c for c in standard_cases() if c.id == case_id)
    return run_sensor_case(case, program, BusInterface(PCU, bus), _power(), "pcu1", _RATE_NS, PowerParameters(),
                           run_dir=tmp_path / name)


@pytest.mark.parametrize("name", [*BUSES, "parser"])
def test_the_power_firmware_passes_its_cases_with_its_inputs_in_bus_frames(name, programs, tmp_path):
    """Over each bus, with the generated decoder or the user's own parser,
    the reference firmware passes PWR-04 as it does with the inputs as a
    struct: the frames carry the same inputs."""
    result = _run(name, programs, "PWR-04", tmp_path)
    assert result.error is None and [c.verdict for c in result.criteria] == ["passed", "passed"]


def test_a_frame_the_parser_refuses_leaves_the_inputs_as_they_were(programs, tmp_path):
    """A parser that refuses every frame leaves the inputs at zero: the
    firmware never sees the battery, so it reads an empty bus."""
    result = _run("refused", programs, "PWR-04", tmp_path)
    assert result.error is None and "failed" in [c.verdict for c in result.criteria]


def _data(**project) -> dict:
    data = json.loads(next(_TEMPLATES.glob("23_*.json")).read_text(encoding="utf-8"))
    entry = {"id": "pcu-fw", "name": "Power", "interface": {"kind": "power", "version": 1},
             "spacecraft": "smallsat-1", "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def test_a_project_bus_is_checked_and_saved_without_its_defaults():
    """The bus kind, the CAN identifier's width, the APID and a parser
    without a bus are checked; the saved project keeps only what differs
    from the defaults, and project_interface wraps the interface."""
    from spacemissionstudio.schema.base import ScenarioValidationError
    from spacemissionstudio.schema.scenario import scenario_text

    scenario = _check(_data(bus={"kind": "can", "can_id": 0x1ABCDEF, "extended": True},
                            source={"folder": "fw", "entry": {"parse": "my_parse"}}))
    project = scenario.firmware.projects[0]
    assert project.bus.kind == "can" and project.source.entry.parse == "my_parse"
    saved = json.loads(scenario_text(scenario))["firmware"]["projects"][0]
    assert saved["bus"] == {"kind": "can", "can_id": 0x1ABCDEF, "extended": True}
    assert saved["source"]["entry"] == {"parse": "my_parse"}
    assert "bus" not in json.loads(scenario_text(_check(_data())))["firmware"]["projects"][0]
    wrapped = frames.project_interface(project, PCU)
    assert isinstance(wrapped, BusInterface) and wrapped.bus == Bus("can", 0x1ABCDEF, True)
    assert frames.project_interface(_check(_data()).firmware.projects[0], PCU) is PCU
    refused = [
        (_data(bus={"kind": "spi"}), "bus.kind must be one of can, uart, space_packet"),
        (_data(bus={"kind": "can", "can_id": 0x800}), "bus.can_id must be 0 to 2047"),
        (_data(bus={"kind": "space_packet", "apid": 2047}), "bus.apid must be 0 to 2046"),
        (_data(source={"folder": "fw", "entry": {"parse": "my_parse"}}), "source.entry.parse needs a bus"),
        (_data(bus={"kind": "uart"}, source={"folder": "fw", "entry": {"parse": "1x"}}), "must be a C function"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)


def test_fil_test_runs_a_project_whose_inputs_arrive_as_space_packets(tmp_path, monkeypatch, capsys):
    """``fil test`` on a power project with a space packet bus builds the
    decoder with the firmware and passes PWR-05."""
    from spacemissionstudio import cli

    _compiler()
    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "power_firmware.c").write_text((_DATA / "power_firmware.c").read_text(encoding="utf-8"),
                                                      encoding="utf-8")
    scenario = tmp_path / "pcu.json"
    scenario.write_text(json.dumps(_data(bus={"kind": "space_packet", "apid": 0x42})), encoding="utf-8")
    status = cli.main(["fil", "test", str(scenario), "--case", "PWR-05"])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "PWR-05   PASSED" in out
