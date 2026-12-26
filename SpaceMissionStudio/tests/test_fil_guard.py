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
"""The process guard of firmware in the loop (slice FIL-07, decision
FIL-12, design section 12.2). Small C programs built in the test, each
with the harness's own ``fsw_guard.h``, misbehave on purpose: one
crashes, one spins, one sleeps for ever, one allocates without end, one
writes 100 MB of output. Each ends as an error with the right reason,
and this test process lives on. The environment is clean, and the
network is blocked where the system allows a namespace; the measures in
force are listed either way."""

import os
import shutil
import socket
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.fil import guard
from spacemissionstudio.fil.guard import Guarded, Limits

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "fsw_export" / "templates"
_WINDOWS = sys.platform == "win32"
_PROGRAM = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "fsw_guard.h"
#ifdef _WIN32
#include <windows.h>
#else
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
#endif

static void network(const char *port)
{
#ifdef _WIN32
    (void)port;
    puts("not tried");
#else
    struct sockaddr_in where;
    int s = socket(AF_INET, SOCK_STREAM, 0);
    memset(&where, 0, sizeof where);
    where.sin_family = AF_INET;
    where.sin_port = htons((unsigned short)atoi(port));
    where.sin_addr.s_addr = htonl(0x7F000001UL);
    puts(s >= 0 && connect(s, (struct sockaddr *)&where, sizeof where) == 0 ? "connected" : "no network");
#endif
}

int main(int argc, char **argv)
{
    char error[256];
    const char *mode = argc > 1 ? argv[1] : "ok";
    if (fsw_guard_apply(error, sizeof error) != 0) {
        fprintf(stderr, "guard: %s\n", error);
        return 3;
    }
    if (strcmp(mode, "crash") == 0) {
        volatile int *nowhere = NULL;
        puts("about to crash");
        fflush(stdout);
        *nowhere = 1;
    } else if (strcmp(mode, "spin") == 0) {
        volatile unsigned long long count = 0;
        for (;;) {
            ++count;
        }
    } else if (strcmp(mode, "sleep") == 0) {
        for (;;) {
#ifdef _WIN32
            Sleep(1000);
#else
            sleep(1);
#endif
        }
    } else if (strcmp(mode, "eat") == 0) {
        for (;;) {
            char *block = (char *)malloc(16u * 1024u * 1024u);
            if (block == NULL) {
                puts("out of memory");
                fflush(stdout);
                abort();
            }
            memset(block, 1, 16u * 1024u * 1024u);
        }
    } else if (strcmp(mode, "flood") == 0) {
        static char line[65536];
        int i;
        memset(line, 'x', sizeof line);
        for (i = 0; i < 1600; ++i) {
            fwrite(line, 1, sizeof line, stdout);
        }
    } else if (strcmp(mode, "env") == 0) {
        const char *secret = getenv("SMS_TEST_SECRET");
        const char *temporary = getenv("TMPDIR");
        printf("secret=%s\ntmpdir=%s\n", secret ? secret : "(none)", temporary ? temporary : "(none)");
    } else if (strcmp(mode, "net") == 0 && argc > 2) {
        network(argv[2]);
    }
    puts("done");
    return 0;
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
    root = Path(tempfile.mkdtemp(prefix="smsg")) if _WINDOWS else tmp_path_factory.mktemp("guard")
    source = root / "src"
    source.mkdir()
    shutil.copy(_TEMPLATES / "fsw_guard.h", source / "fsw_guard.h")
    (source / "misbehave.c").write_text(_PROGRAM)
    options = FlagOptions(standard="gnu99", warnings="minimal",
                          defines=("_CRT_SECURE_NO_WARNINGS",) if _WINDOWS else (),
                          libraries=("ws2_32",) if _WINDOWS else ())
    result = build(BuildSpec(source, (Target("misbehave", ("misbehave.c",)),), options), finding.selected,
                   root / "builds")
    assert result.succeeded, result.error
    return result.programs["misbehave"]


def _run(program: Path, tmp_path: Path, mode: str, *extra: str, **limits) -> Guarded:
    guarded = Guarded([str(program), mode, *extra], tmp_path / mode, Limits(**limits))
    guarded.wait()
    guarded.close()
    return guarded


def test_a_crash_is_an_error_named_with_its_signal(program, tmp_path):
    """A write through a null pointer: the reason names the crash and the
    last line the program printed."""
    guarded = _run(program, tmp_path, "crash", wall_s=60.0)
    reason = guarded.exit_reason()
    assert ("access violation" if _WINDOWS else "segmentation fault") in reason, reason
    assert "(about to crash)" in reason


def test_a_spinning_program_meets_its_processor_time_limit(program, tmp_path):
    """An endless loop: the processor time limit (a resource limit, or the
    Job Object's) ends it, and the reason says so."""
    guarded = _run(program, tmp_path, "spin", cpu_s=1, wall_s=60.0)
    assert guarded.stopped_reason == ""
    assert "processor time limit exceeded" in guarded.exit_reason()
    assert "Processor time limit: 1 s" in " ".join(guarded.measures)


def test_a_program_that_never_ends_is_stopped_by_the_guard(program, tmp_path):
    """A program asleep for ever: the guard stops it after its time and
    says why."""
    guarded = _run(program, tmp_path, "sleep", wall_s=1.0)
    assert guarded.exit_reason() == "the program did not end within 1 s; the guard stopped it"


def test_endless_allocation_fails_at_the_memory_limit(program, tmp_path):
    """Allocation without end: at the memory limit the allocation fails;
    this program then aborts, and the reason names the limit."""
    guarded = _run(program, tmp_path, "eat", memory_bytes=256 * 1024 ** 2, wall_s=120.0)
    reason = guarded.exit_reason()
    assert "(out of memory)" in reason and "the memory limit was 256 MiB" in reason, reason
    assert "abort" in reason, reason


def test_a_flood_of_output_is_cut_and_the_program_stopped(program, tmp_path):
    """100 MB of output against a limit of 1 MiB: the log holds 1 MiB, the
    guard stops the program, the reason says why, and only the tail is
    kept for a report."""
    guarded = _run(program, tmp_path, "flood", output_bytes=1024 ** 2, wall_s=120.0)
    assert guarded.exit_reason() == "the program wrote more than 1 MiB of output; the guard stopped it"
    assert guarded.log_path.stat().st_size == 1024 ** 2
    assert len(guarded.log_tail()) == guard.LOG_TAIL


def test_the_environment_is_clean_and_the_run_folder_is_the_temporary_folder(program, tmp_path, monkeypatch):
    """A variable of the app's environment does not reach the program;
    its temporary folder is the run folder; a normal end has no hint."""
    monkeypatch.setenv("SMS_TEST_SECRET", "do-not-pass")
    guarded = _run(program, tmp_path, "env", wall_s=60.0)
    text = guarded.log_path.read_text()
    assert "secret=(none)" in text and f"tmpdir={tmp_path / 'env'}" in text
    assert guarded.exit_reason() == "the program exited with status 0 (done)"
    assert guard.clean_environment(tmp_path, {"SMS_SIL_TOKEN": "t"}, {"SECRET": "x", "LANG": "C"}).keys() >= \
        {"PATH", "TMPDIR", "TEMP", "TMP", "LANG", "SMS_SIL_TOKEN"}
    assert "SECRET" not in guard.clean_environment(tmp_path, None, {"SECRET": "x"})


@pytest.mark.skipif(_WINDOWS, reason="Windows has no per-process network block without administrator rights")
def test_the_network_is_blocked_where_the_system_allows_a_namespace(program, tmp_path):
    """A program connects to a port this test listens on. In its own
    network namespace it cannot; where the system refuses namespaces the
    measures say the network is not blocked, and it connects."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    try:
        guarded = _run(program, tmp_path, "net", str(server.getsockname()[1]), wall_s=60.0)
    finally:
        server.close()
    text = guarded.log_path.read_text()
    if guard.network_namespace_command() is not None:
        assert "Network: blocked (own network namespace)" in guarded.measures
        assert "no network" in text
    else:
        assert any(m.startswith("Network: not blocked") for m in guarded.measures)
        assert "connected" in text
    assert guarded.measures[-1] == "File system: not restricted"
    allowed = _run(program, tmp_path / "allowed", "env", wall_s=60.0, network="allow")
    assert "Network: not blocked (not asked for)" in allowed.measures


def test_the_limits_reach_the_harness_in_one_variable():
    """The variable that fsw_guard.h reads: the address space, the
    processor time and the open files that are set."""
    assert guard.limits_variable(Limits()) == f"as={1024 ** 3};nofile=64"
    assert guard.limits_variable(Limits(memory_bytes=None, cpu_s=5, open_files=None)) == "cpu=5"


def test_a_wrong_limit_stops_the_harness_before_user_code(program, tmp_path, monkeypatch):
    """fsw_guard.h refuses a variable it cannot read, before any user
    code runs (POSIX; Windows uses the Job Object)."""
    if _WINDOWS:
        pytest.skip("fsw_guard.h sets no limit on Windows")
    import subprocess

    done = subprocess.run([str(program), "env"], capture_output=True, text=True, timeout=30,  # noqa: S603
                          env={**os.environ, guard.LIMITS_VARIABLE: "as=1;bogus=2"})
    assert done.returncode == 3 and 'unknown limit "bogus"' in done.stderr
