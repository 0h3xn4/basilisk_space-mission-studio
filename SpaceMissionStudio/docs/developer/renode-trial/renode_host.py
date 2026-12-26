#!/usr/bin/env python3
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
"""Run the firmware program of a wheel on a board that Renode emulates
(the trial of slice SW-23; README.md in this folder).

The bench starts it as it starts ``fil_host``::

    renode_host.py sil pipe:<read>,<write>

It starts Renode with the board and the program, waits for the serial
port's socket and passes the bytes on, both ways. The protocol, its checks
and the timeouts stay between the bench and the firmware. The bench gives
a program a clean environment, so ``renode_host.json`` beside this file
names the parts: ``renode`` (the Renode program), ``elf`` (the board's
program) and, if wanted, ``quantum_s``.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from functools import partial
from pathlib import Path

HERE = Path(__file__).resolve().parent
START_S = 60.0  # [s] Renode's start


def script(ports: tuple[int, int], elf: str, quantum_s: str) -> str:
    """The Renode commands: the board, the program and its two serial ports as sockets."""
    lines = ['mach create "board"', f"machine LoadPlatformDescription @{HERE / 'board.repl'}",
             f'emulation SetGlobalQuantum "{quantum_s}"', "emulation SetGlobalAdvanceImmediately true"]
    for number, port in enumerate(ports, start=1):
        lines += [f'emulation CreateServerSocketTerminal {port} "link{number}" false',
                  f"connector Connect sysbus.usart{number} link{number}"]
    return "\n".join((*lines, f"sysbus LoadELF @{elf}", "cpu VectorTableOffset 0x08000000", "start", ""))


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _connect(port: int, renode: subprocess.Popen) -> socket.socket:
    end = time.monotonic() + START_S
    while time.monotonic() < end and renode.poll() is None:
        try:
            link = socket.create_connection(("127.0.0.1", port), timeout=1.0)
        except OSError:
            time.sleep(0.05)
            continue
        link.settimeout(None)
        link.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return link
    raise SystemExit(f"renode_host: no serial port from Renode (exit status {renode.poll()})")


def _pass_on(source, sink) -> None:
    """Pass the bytes on until either side closes."""
    with contextlib.suppress(OSError):
        while data := source(65536):
            sink(data)


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] != "sil" or not argv[2].startswith("pipe:"):
        print("usage: renode_host.py sil pipe:<read>,<write>", file=sys.stderr)
        return 2
    read_fd, write_fd = (int(part) for part in argv[2][5:].split(","))
    ports = (_free_port(), _free_port())
    parts = json.loads((HERE / "renode_host.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as folder:
        commands = Path(folder) / "board.resc"
        commands.write_text(script(ports, parts["elf"], parts.get("quantum_s", "0.0001")), encoding="utf-8")
        renode = subprocess.Popen([parts["renode"], "--disable-xwt", "--console", "--plain",  # noqa: S603
                                   str(commands)],
                                  stdin=subprocess.PIPE, stdout=sys.stderr, stderr=sys.stderr,
                                  env={**os.environ, "HOME": folder})  # .NET and Renode keep files in it
        try:
            control = _connect(ports[1], renode)
            link = _connect(ports[0], renode)
            if control.recv(1) != b"R":  # the board drops what arrives before its port is on
                raise SystemExit("renode_host: the board did not say that it is ready")
            link.sendall(os.environ["SMS_SIL_TOKEN"].encode("ascii"))  # the board has no environment
            for source, sink in ((partial(os.read, read_fd), link.sendall), (link.recv, partial(os.write, write_fd))):
                threading.Thread(target=_pass_on, args=(source, sink), daemon=True).start()
            return int(control.recv(1) or b"1")
        finally:
            renode.kill()
            renode.wait(timeout=10)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
