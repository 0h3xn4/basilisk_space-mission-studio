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
"""A test's child process that is done when it prints a marker, and is
then stopped by the test (decision F12-21).

A child that built a ``MainWindow`` can crash at interpreter exit on
Windows: Qt WebEngine's teardown (DLL detach, on the ``CrBrowserMain``
thread, no Python frame). F12-13 had such a child end itself with
``TerminateProcess`` on its own process. On Windows CI on 2026-12-16 that
call itself went wrong after the child had printed its result: one child
hung until the 300 s limit (develop, run 49775130863) and another stopped
with an access violation at that very line (PR #470, run 49777652313).

So the child no longer ends itself. It prints a marker when its check
has passed, then waits for its standard input to close. The test reads
the child's output, and on the marker it stops the child from outside
(``Popen.kill``, which is ``TerminateProcess`` from another process on
Windows). How the child would have exited is not part of any check. A
child that ends, or crashes, before its marker is reported with its exit
code and its standard error, as before.

A child script ends with :data:`WAIT_TO_BE_STOPPED` after printing the
marker."""

from __future__ import annotations

import subprocess
import threading
import time
from dataclasses import dataclass

# The last lines of a child script, after it printed its marker: wait
# until the test stops this process. If the test's process is gone
# instead, standard input closes and the child leaves at once, without
# the exit teardown.
WAIT_TO_BE_STOPPED = """
sys.stdin.read()
os._exit(0)
"""

_STOP_WAIT_S = 30.0  # [s] how long a stopped child may take to be gone
_READER_JOIN_S = 10.0  # [s] how long to wait for the rest of the output


@dataclass(frozen=True)
class MarkerRun:
    """What a child printed, and how it ended."""

    stdout: str
    stderr: str
    marker_seen: bool  # the marker was printed (the child's check passed)
    returncode: int | None  # the child's own exit code if it ended before the marker, else None
    timed_out: bool  # neither the marker nor an exit came within the time limit
    elapsed_s: float  # [s] from the start to the marker, the exit or the time limit
    stop_note: str  # empty, or why the stopped child was not seen to be gone

    def describe(self) -> str:
        """One text for an assertion message: how the child ended, then
        the end of its standard error."""
        if self.marker_seen:
            how = f"printed its marker after {self.elapsed_s:.1f} s and was stopped"
        elif self.timed_out:
            how = f"printed no marker and did not end within {self.elapsed_s:.0f} s"
        else:
            how = f"ended with exit code {self.returncode} (0x{(self.returncode or 0) & 0xFFFFFFFF:08X}) before its marker"
        note = f"; {self.stop_note}" if self.stop_note else ""
        return f"the child {how}{note}; it printed {self.stdout[-2000:]!r}; its standard error:\n{self.stderr[-6000:]}"


def run_until_marker(args: list[str], marker: str, *, timeout: float, **popen_kwargs) -> MarkerRun:
    """Start ``args``, read its output until a line of its standard output
    holds ``marker``, the child ends, or ``timeout`` seconds pass. The
    child is then stopped if it still runs. Never waits on the child for
    longer than ``timeout`` plus a few seconds, even when a stopped child
    is slow to go."""
    started = time.monotonic()
    process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,  # noqa: S603
                               stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                               **popen_kwargs)
    out: list[str] = []
    err: list[str] = []
    seen = threading.Event()

    def read_out() -> None:
        for line in process.stdout:
            out.append(line)
            if marker in line:
                seen.set()

    def read_err() -> None:
        for chunk in iter(lambda: process.stderr.read(4096), ""):
            err.append(chunk)

    readers = [threading.Thread(target=read, daemon=True) for read in (read_out, read_err)]
    for reader in readers:
        reader.start()
    while not seen.is_set() and process.poll() is None and time.monotonic() - started < timeout:
        seen.wait(0.1)  # [s]
    elapsed = time.monotonic() - started
    returncode = process.poll()
    ended_by_itself = returncode is not None and not seen.is_set()
    if ended_by_itself:
        readers[0].join(_READER_JOIN_S)  # the marker may still be in the pipe
    marker_seen = seen.is_set()
    stop_note = "" if returncode is not None else _stop(process)
    for reader in readers:
        reader.join(_READER_JOIN_S)
    return MarkerRun(stdout="".join(out), stderr="".join(err), marker_seen=marker_seen,
                     returncode=returncode if not marker_seen else None,
                     timed_out=not marker_seen and returncode is None, elapsed_s=elapsed, stop_note=stop_note)


def _stop(process: subprocess.Popen) -> str:
    """Stop a running child; an empty text once it is gone, else why it
    was not seen to go (a process can hang in its own termination on
    Windows; the test's result does not depend on it)."""
    process.kill()
    try:
        process.wait(_STOP_WAIT_S)
    except subprocess.TimeoutExpired:
        return f"it was still there {_STOP_WAIT_S:g} s after it was stopped"
    finally:
        try:
            process.stdin.close()
        except OSError:
            pass
    return ""
