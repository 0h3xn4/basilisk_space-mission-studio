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
"""The pipe link of the SIL contract (slice FIL-06, decision FIL-3,
``SIL_CONTRACT.md`` section 2): the address ``pipe:<read>,<write>`` on
both sides. A C program built in the test from the export's own harness
(``fsw_sil.c``, ``fsw_transport_pipe.c``, ``fsw_transport_socket.c``)
serves a whole session over two inherited pipes while it prints to its
standard output, and the same program still runs over a socket. A wrong
pipe address is refused with the reason. Without a program: the
transport's time limits and a closed link."""

import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from spacemissionstudio.sil.contract import SESSION_VARIABLE, UNKNOWN_DIGEST, PortSpec, SilError
from spacemissionstudio.sil.session import Expected, SimulationSide, Timeouts
from spacemissionstudio.sil.transport import Listener, PipeLink, PipeTransport, SilLinkClosed, SilTimeout

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "fsw_export" / "templates"
_HARNESS = ("fsw_sil.c", "fsw_sil.h", "fsw_transport.h", "fsw_transport_socket.c", "fsw_transport_pipe.c",
            "fsw_ports.h", "fsw_scheduler.h")
_RATE_NS = 100_000_000  # [ns]
_HASH = "0123456789abcdef"
_PORTS = ("in", "out")
# One double in, twice that out; each step prints about 20 kB, more than a pipe holds, to its standard output.
_PROGRAM = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "fsw_ports.h"
#include "fsw_scheduler.h"
#include "fsw_sil.h"
#include "fsw_transport.h"

static double input_value;
static double output_value;
static int written;

static void write_in(const void *payload, uint64_t timeNs) { (void)timeNs; memcpy(&input_value, payload, 8); }
static int read_out(void *payload) { memcpy(payload, &output_value, 8); return written; }
static const FswLeaf leaf[] = {{0, 1, FSW_LEAF_F64, "value"}};

const FswPort fsw_input_ports[] = {{"in", "Value", 8, "0123456789abcdef", leaf, 1, write_in, NULL, 0u}};
const size_t fsw_input_port_count = 1;
const FswPort fsw_output_ports[] = {{"out", "Value", 8, "0123456789abcdef", leaf, 1, NULL, read_out, 0u}};
const size_t fsw_output_port_count = 1;
const FswPort fsw_telemetry_ports[] = {{"unused", "Value", 8, "0123456789abcdef", leaf, 1, NULL, NULL, 0u}};
const size_t fsw_telemetry_port_count = 0;
const char fsw_config_digest[] = "0000000000000000000000000000000000000000000000000000000000000000";
const char fsw_spacecraft_name[] = "pipe-test";
const uint64_t fsw_rate_ns = 100000000u;

void fsw_init(void) { written = 0; }
void fsw_reset(uint64_t timeNs) { (void)timeNs; written = 0; }
void fsw_step(uint64_t timeNs)
{
    int i;
    for (i = 0; i < 400; ++i) {
        printf("step %llu line %d: what the flight software prints goes to its log, not into the frames\n",
               (unsigned long long)timeNs, i);
    }
    fflush(stdout);
    output_value = 2.0 * input_value;
    written = 1;
}

int main(int argc, char **argv)
{
    FswTransport transport;
    char error[512];
    int status;
    if (argc != 3 || strcmp(argv[1], "sil") != 0) {
        return 2;
    }
    if (fsw_transport_connect(&transport, argv[2], error, sizeof error) != 0) {
        fprintf(stderr, "pipe test: %s\n", error);
        return FSW_SIL_LINK_FAILED;
    }
    status = fsw_sil_serve(&transport, getenv(FSW_SIL_TOKEN_ENV), error, sizeof error);
    transport.close(&transport);
    if (status != FSW_SIL_DONE) {
        fprintf(stderr, "pipe test: %s\n", error);
    }
    return status;
}
"""


@pytest.fixture(scope="module")
def program(tmp_path_factory):
    """The test program, built with the system compiler (or skip)."""
    from spacemissionstudio.fil.build import BuildSpec, Target, build
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.flags import FlagOptions

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    root = Path(tempfile_folder(tmp_path_factory))
    source = root / "src"
    source.mkdir()
    for name in _HARNESS:
        shutil.copy(_TEMPLATES / name, source / name)
    (source / "pipe_test.c").write_text(_PROGRAM)
    windows = sys.platform == "win32"
    sources = ("pipe_test.c", "fsw_sil.c", "fsw_transport_socket.c", "fsw_transport_pipe.c")
    options = FlagOptions(standard="gnu99", warnings="minimal", defines=("_CRT_SECURE_NO_WARNINGS",) if windows else (),
                          libraries=("ws2_32",) if windows else ())
    result = build(BuildSpec(source, (Target("pipe_test", sources),), options), finding.selected, root / "builds")
    assert result.succeeded, result.error
    return result.programs["pipe_test"]


# Contract version 2 (slice FIL-43): a variable input of at most 16 bytes, answered reversed on a variable output.
_VARIABLE = _PROGRAM.split("static double input_value;")[0] + r"""
static uint8_t input_bytes[4 + 16];
static uint8_t output_bytes[4 + 16];
static int written;

static void write_in(const void *payload, uint64_t timeNs) { (void)timeNs; memcpy(input_bytes, payload, 20); }
static int read_out(void *payload) { memcpy(payload, output_bytes, 20); return written; }
static const FswLeaf leaf[] = {{0, 1, FSW_LEAF_U32, "length"}, {4, 16, FSW_LEAF_U8, "bytes"}};

const FswPort fsw_input_ports[] = {{"in", "Bytes", 16, "0123456789abcdef", leaf, 2, write_in, NULL, 1u}};
const size_t fsw_input_port_count = 1;
const FswPort fsw_output_ports[] = {{"out", "Bytes", 16, "0123456789abcdef", leaf, 2, NULL, read_out, 1u}};
const size_t fsw_output_port_count = 1;
const FswPort fsw_telemetry_ports[] = {{"unused", "Bytes", 16, "0123456789abcdef", leaf, 2, NULL, NULL, 0u}};
const size_t fsw_telemetry_port_count = 0;
const char fsw_config_digest[] = "0000000000000000000000000000000000000000000000000000000000000000";
const char fsw_spacecraft_name[] = "pipe-test";
const uint64_t fsw_rate_ns = 100000000u;

void fsw_init(void) { written = 0; }
void fsw_reset(uint64_t timeNs) { (void)timeNs; written = 0; }
void fsw_step(uint64_t timeNs)
{
    uint32_t length = (uint32_t)input_bytes[0], i;
    (void)timeNs;
    memset(output_bytes, 0, sizeof output_bytes);
    output_bytes[0] = (uint8_t)length;
    for (i = 0; i < length; ++i) {
        output_bytes[4 + i] = input_bytes[4 + length - 1 - i];
    }
    written = 1;
}
""" + "int main(" + _PROGRAM.split("int main(")[1]


def _build_program(tmp_path_factory, name: str, text: str) -> Path:
    from spacemissionstudio.fil.build import BuildSpec, Target, build
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.flags import FlagOptions

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    root = Path(tempfile_folder(tmp_path_factory))
    source = root / "src"
    source.mkdir()
    for harness in _HARNESS:
        shutil.copy(_TEMPLATES / harness, source / harness)
    (source / f"{name}.c").write_text(text)
    windows = sys.platform == "win32"
    sources = (f"{name}.c", "fsw_sil.c", "fsw_transport_socket.c", "fsw_transport_pipe.c")
    options = FlagOptions(standard="gnu99", warnings="minimal", defines=("_CRT_SECURE_NO_WARNINGS",) if windows else (),
                          libraries=("ws2_32",) if windows else ())
    result = build(BuildSpec(source, (Target(name, sources),), options), finding.selected, root / "builds")
    assert result.succeeded, result.error
    return result.programs[name]


@pytest.fixture(scope="module")
def variable_program(tmp_path_factory):
    """The version 2 test program, built with the system compiler (or skip)."""
    return _build_program(tmp_path_factory, "variable_test", _VARIABLE)


def test_a_program_with_variable_ports_speaks_version_2_and_moves_their_lengths(variable_program, tmp_path):
    """The harness says HELLO in contract version 2 when a port is
    variable; each step's input arrives with its own length (0 to 16
    bytes) and the output goes back with the length the program wrote."""
    from spacemissionstudio.sil.contract import VARIABLE_VERSION

    link = PipeLink()
    process, token = _start(variable_program, link, tmp_path / "variable.log")
    port = {name: PortSpec(name, "Bytes", 16, _HASH, variable=True) for name in _PORTS}
    try:
        side = SimulationSide(link.accept(10.0), token, Expected([port["in"]], [port["out"]], [], _RATE_NS),
                              Timeouts(handshake_s=20.0, step_s=20.0), lambda: f"status {process.poll()}")
        hello = side.handshake()
        assert side.version == VARIABLE_VERSION and hello.inputs[0].variable and hello.outputs[0].variable
        side.reset(0, [None])
        for step, data in enumerate((b"", b"a", b"bus frame", bytes(range(16))), start=1):
            assert side.step(step * _RATE_NS, [data]).outputs == [data[::-1]]
        assert side.bye()
        side.transport.close()
        assert process.wait(timeout=20) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        link.close()


def test_a_version_1_simulation_side_refuses_the_version_2_program(variable_program, tmp_path):
    """A simulation that expects fixed ports names the difference: the
    program's ports are variable-length."""
    from spacemissionstudio.sil.contract import ContractError

    link = PipeLink()
    process, token = _start(variable_program, link, tmp_path / "fixed.log")
    port = {name: PortSpec(name, "Bytes", 16, _HASH) for name in _PORTS}
    try:
        side = SimulationSide(link.accept(10.0), token, Expected([port["in"]], [port["out"]], [], _RATE_NS),
                              Timeouts(handshake_s=20.0, step_s=20.0), lambda: f"status {process.poll()}")
        with pytest.raises(ContractError, match="a variable-length port; the simulation's is fixed-length"):
            side.handshake()
        side.transport.close()
        process.wait(timeout=20)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        link.close()


def tempfile_folder(factory) -> str:
    """A short folder on Windows (MSVC's 260-character path limit, decision FB-11)."""
    if sys.platform == "win32":
        import tempfile

        return tempfile.mkdtemp(prefix="smsp")
    return str(factory.mktemp("pipe"))


def _expected() -> Expected:
    port = {name: PortSpec(name, "Value", 8, _HASH) for name in _PORTS}
    return Expected([port["in"]], [port["out"]], [], _RATE_NS)


def _start(program: Path, link, log: Path) -> tuple[subprocess.Popen, str]:
    token = secrets.token_hex(16)
    env = dict(os.environ)
    env[SESSION_VARIABLE] = token
    with log.open("wb") as out:
        process = subprocess.Popen([str(program), "sil", link.address], stdin=subprocess.DEVNULL,  # noqa: S603
                                   stdout=out, stderr=subprocess.STDOUT, env=env, **link.popen_options())
    link.started()
    return process, token


def _session(program: Path, link, log: Path) -> list[float]:
    """A whole session: handshake, reset, ten steps, bye; the outputs."""
    import struct

    process, token = _start(program, link, log)
    try:
        transport = link.accept(10.0)
        side = SimulationSide(transport, token, _expected(), Timeouts(handshake_s=20.0, step_s=20.0),
                              lambda: f"status {process.poll()}")
        hello = side.handshake()
        assert hello.name == "pipe-test" and hello.config_digest == UNKNOWN_DIGEST
        side.reset(0, [struct.pack("<d", 0.0)])
        outputs = []
        for step in range(1, 11):
            reply = side.step(step * _RATE_NS, [struct.pack("<d", 1.5 * step)])
            outputs.append(struct.unpack("<d", reply.outputs[0])[0])
        assert side.bye()
        transport.close()
        assert process.wait(timeout=20) == 0
        return outputs
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        link.close()


def test_a_session_runs_over_a_pipe_while_the_program_prints(program, tmp_path):
    """The handshake, the reset, ten steps and the bye run over the two
    inherited pipes. The program prints about 20 kB a step; that goes to
    its log, and the frames are unharmed. The address names no socket."""
    link = PipeLink()
    assert link.kind == "pipe" and link.address.startswith("pipe:")
    log = tmp_path / "pipe.log"
    assert _session(program, link, log) == [3.0 * step for step in range(1, 11)]
    text = log.read_text(errors="replace")
    assert text.count("goes to its log, not into the frames") == 10 * 400


def test_the_same_program_still_runs_over_a_socket(program, tmp_path):
    """Old exports keep their socket: the same harness serves the session
    over the default link."""
    listener = Listener("auto")
    assert listener.address.split(":")[0] in ("unix", "tcp")
    assert _session(program, listener, tmp_path / "socket.log") == [3.0 * step for step in range(1, 11)]


@pytest.mark.parametrize("address", ["pipe:", "pipe:7", "pipe:1,2", "pipe:5,5", "pipe:9x,10", "pipe:900000,900001"])
def test_a_wrong_pipe_address_is_refused_with_the_reason(program, address):
    """No handle numbers, one only, standard input or output, the same
    number twice, a typing error, or handles that were never inherited:
    the program says why and exits with the link-failed status."""
    done = subprocess.run([str(program), "sil", address], capture_output=True, text=True, timeout=30,  # noqa: S603
                          env={**os.environ, SESSION_VARIABLE: "0" * 32})
    assert done.returncode != 0
    reason = "were not inherited" if address == "pipe:900000,900001" else "is not <read>,<write>"
    assert reason in done.stderr, done.stderr


def _pair() -> tuple[PipeTransport, int, int]:
    """A transport on two fresh pipes, and the far ends (read, write)."""
    to_far_read, to_far_write = os.pipe()
    from_far_read, from_far_write = os.pipe()
    return PipeTransport(from_far_read, to_far_write), to_far_read, from_far_write


def test_a_receive_that_runs_out_of_time_keeps_what_arrived():
    """Part of a frame within the time limit: SilTimeout, and the bytes
    that came are the start of the next receive."""
    transport, far_read, far_write = _pair()
    try:
        os.write(far_write, b"abc")
        with pytest.raises(SilTimeout):
            transport.receive(5, 0.2)
        os.write(far_write, b"de")
        assert transport.receive(5, 5.0) == b"abcde"
    finally:
        transport.close()
        os.close(far_write)
        os.close(far_read)


def test_a_send_nobody_reads_runs_out_of_time_and_a_reply_keeps_it_going():
    """A program that reads nothing: the send stops after its time limit
    with SilTimeout. Bytes the program sends while the simulation waits
    count as life and restart the limit, as on the socket."""
    transport, far_read, far_write = _pair()
    try:
        started = time.perf_counter()
        with pytest.raises(SilTimeout, match="took nothing"):
            transport.send(bytes(4 * 1024 * 1024), 0.3)
        assert time.perf_counter() - started < 5.0
    finally:
        transport.close()
        os.close(far_write)
        os.close(far_read)  # the blocked writer thread ends with a broken pipe

    transport, far_read, far_write = _pair()
    stop = threading.Event()

    def talk_then_read():
        for _ in range(6):
            os.write(far_write, b"x")
            time.sleep(0.1)
        while not stop.is_set():
            if not os.read(far_read, 65536):
                return

    helper = threading.Thread(target=talk_then_read, daemon=True)
    helper.start()
    try:
        transport.send(bytes(1024 * 1024), 0.3)  # 0.6 s of talk, then reading: no time-out
        assert transport.receive(6, 5.0) == b"xxxxxx"
    finally:
        stop.set()
        transport.close()
        os.close(far_write)
        helper.join(timeout=10)
        os.close(far_read)


def test_a_closed_pipe_is_a_closed_link():
    """The program's end closes: a receive says the link closed, and so
    does a send after the program has gone."""
    transport, far_read, far_write = _pair()
    os.close(far_write)
    with pytest.raises(SilLinkClosed, match="closed the link"):
        transport.receive(1, 5.0)
    os.close(far_read)
    with pytest.raises(SilError):
        for _ in range(3):  # the first write can still succeed before the reader's end is seen as gone
            transport.send(bytes(70000), 5.0)
    transport.close()
