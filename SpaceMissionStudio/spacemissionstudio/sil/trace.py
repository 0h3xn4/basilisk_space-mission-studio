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

"""The trace record of a SIL run (review FSW-UX-11, slice SW-08).

A recorded run is a folder with the run's traces in the export's trace
format (``fsw_trace.h``, "SMSFTRC1"), so that the program can replay it
offline, under a debugger, without the simulation:

- ``inputs.trace``: what the program received (kind 1; the first record
  is the state at Reset, then one record per step);
- ``outputs.trace``: what the program answered (kind 2; a dropped step,
  whose answer missed the deadline, has no port written);
- ``reference.trace``: what the modules of the simulation computed for
  the same steps (kind 2);
- ``report.json``: the run's report (:meth:`.report.SilReport.to_json`);
- ``fsw.log``: the program's whole output (not with a wrapper, which
  gets the terminal).

``<program> replay inputs.trace replayed.trace --expect outputs.trace``
then runs the same steps again (``fsw_host`` and ``fsw_adapter_host`` of
an export; SIL_CONTRACT.md). The app keeps the newest :data:`KEEP_RUNS`
GUI runs in :func:`runs_folder`; the command line records only with
``--trace-dir``.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import struct
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .commands import FILE as COMMANDS_FILE
from .program import program_command

MAGIC = b"SMSFTRC1"
KIND_INPUTS = 1
KIND_OUTPUTS = 2
COUNT_OFFSET = 16  # [bytes] magic (8), kind (4), port count (4), then the record count
KEEP_RUNS = 10  # GUI runs kept in runs_folder(), newest first (decision SW08-2)
FILES = ("inputs.trace", "outputs.trace", "reference.trace", "report.json", "fsw.log")


def runs_folder() -> Path:
    """Where the app keeps the newest GUI SIL runs."""
    return Path.home() / ".spacemissionstudio" / "sil-runs"


class TraceWriter:
    """One trace file: the header with ``ports`` ((size, 16-character
    layout hash) each), then one record per :meth:`write`. :meth:`close`
    writes the record count into the header, so a file of a run that
    failed is still complete up to its last record."""

    def __init__(self, path: Path, kind: int, ports: Sequence[tuple[int, str]]):
        self.sizes = [size for size, _ in ports]
        self.count = 0
        self.path = path
        self._handed_over = False
        self._file = path.open("wb")
        header = bytearray(MAGIC) + struct.pack("<III", kind, len(ports), 0)
        for size, layout_hash in ports:
            name = layout_hash.encode("ascii")
            if len(name) != 16:
                raise ValueError(f"a layout hash has 16 characters, not {len(name)}: {layout_hash!r}")
            header += struct.pack("<I", size) + name
        self._file.write(header)
        self._header_octets = len(header)

    def hand_over(self) -> None:
        """Another writer adds the records from now on; :meth:`close` counts them."""
        self._file.close()
        self._handed_over = True

    def write(self, time_ns: int, payloads: Sequence[bytes | None]) -> None:
        """One record; None where the port was not written (zeros in the file)."""
        record = bytearray(struct.pack("<Q", time_ns))
        record += bytes(0 if p is None else 1 for p in payloads)
        for size, payload in zip(self.sizes, payloads):
            record += bytes(size) if payload is None else payload[:size].ljust(size, b"\0")
        self._file.write(record)
        self.count += 1

    def close(self) -> None:
        if self._handed_over:
            self._handed_over = False
            self._file = self.path.open("r+b")
            record = 8 + len(self.sizes) + sum(self.sizes)  # [bytes]
            self.count = (self.path.stat().st_size - self._header_octets) // record
        if self._file.closed:
            return
        self._file.seek(COUNT_OFFSET)
        self._file.write(struct.pack("<I", self.count))
        self._file.close()


def read_trace(path: Path) -> tuple[int, list[tuple[int, str]], list[tuple[int, list[bytes | None]]]]:
    """``(kind, ports, records)`` of a trace file, for tests and tools."""
    data = Path(path).read_bytes()
    if data[:8] != MAGIC:
        raise ValueError(f"{path} is not a trace file")
    kind, port_count, record_count = struct.unpack_from("<III", data, 8)
    offset = 20
    ports = []
    for _ in range(port_count):
        (size,) = struct.unpack_from("<I", data, offset)
        ports.append((size, data[offset + 4:offset + 20].decode("ascii")))
        offset += 20
    records = []
    for _ in range(record_count):
        (time_ns,) = struct.unpack_from("<Q", data, offset)
        written = data[offset + 8:offset + 8 + port_count]
        offset += 8 + port_count
        payloads: list[bytes | None] = []
        for (size, _), flag in zip(ports, written):
            payloads.append(data[offset:offset + size] if flag else None)
            offset += size
        records.append((time_ns, payloads))
    return kind, ports, records


class NoRecorder:
    """A run that is not recorded: every call does nothing."""

    folder: Path | None = None

    def join(self, exchange) -> None:
        """Before the first step of a run whose bridge is in C++ (``exchange``): it writes the record then."""

    def reset(self, time_ns: int, payloads: Sequence[bytes | None]) -> None:
        pass

    def step(self, time_ns: int, inputs: Sequence[bytes], reply, reference: Sequence[bytes]) -> None:
        pass

    def close(self, report) -> None:
        pass


class RunRecorder(NoRecorder):
    """Writes the traces of one SIL run into ``folder`` (created, only for
    this user): the inputs, the program's answers and the reference."""

    def __init__(self, folder: Path, inputs: Sequence, outputs: Sequence):
        self._exchange = None
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        _private(self.folder)
        input_ports = [(p.size, p.layout_hash) for p in inputs]
        output_ports = [(p.size, p.layout_hash) for p in outputs]
        self.inputs = TraceWriter(self.folder / "inputs.trace", KIND_INPUTS, input_ports)
        self.outputs = TraceWriter(self.folder / "outputs.trace", KIND_OUTPUTS, output_ports)
        self.reference = TraceWriter(self.folder / "reference.trace", KIND_OUTPUTS, output_ports)

    def reset(self, time_ns: int, payloads: Sequence[bytes | None]) -> None:
        self.inputs.write(time_ns, payloads)

    def step(self, time_ns: int, inputs: Sequence[bytes], reply, reference: Sequence[bytes]) -> None:
        """One step; ``reply`` None for a dropped step (its answer missed the deadline)."""
        self.inputs.write(time_ns, inputs)
        self.reference.write(time_ns, reference)
        self.outputs.write(time_ns, [None] * len(reference) if reply is None else reply.outputs + reply.telemetry)

    def join(self, exchange) -> None:
        writers = (self.inputs, self.outputs, self.reference)
        for writer in writers:
            writer.hand_over()
        self._exchange = exchange
        exchange.setTraces(*(str(writer.path) for writer in writers))

    def close(self, report) -> None:
        """Closes the traces and writes ``report.json``."""
        if self._exchange is not None:
            self._exchange.closeTraces()
            self._exchange = None
        for writer in (self.inputs, self.outputs, self.reference):
            writer.close()
        if report is not None:
            (self.folder / "report.json").write_text(report.to_json() + "\n", encoding="utf-8")


def recorder(options, expected, report) -> NoRecorder:
    """The recorder for ``options.trace_dir`` (a :class:`NoRecorder`
    without one); ``expected`` is the run's :class:`.session.Expected`.
    Sets ``report.trace_dir``."""
    if not options.trace_dir:
        return NoRecorder()
    report.trace_dir = str(Path(options.trace_dir))
    return RunRecorder(Path(options.trace_dir), expected.inputs, list(expected.outputs) + list(expected.telemetry))


def with_trace_log(options):
    """``options`` with the program's output written to ``fsw.log`` in its
    trace folder, unless it has a log path or a wrapper already."""
    if not options.trace_dir or options.log_path or options.wrapper:
        return options
    return replace(options, log_path=str(Path(options.trace_dir) / "fsw.log"))


def new_run_folder(spacecraft: str, now: datetime | None = None, root: Path | None = None,
                   keep: int = KEEP_RUNS) -> Path:
    """The folder for a new GUI run of ``spacecraft``:
    ``<root>/<UTC time>_<spacecraft>``. The recorder makes it once the
    program has started, so a run refused before that leaves no empty
    folder. Older runs beyond the newest ``keep`` (this one included) are
    deleted."""
    root = runs_folder() if root is None else Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _private(root)
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%S_%fZ")
    for old in recorded_runs(root)[max(0, keep - 1):]:
        shutil.rmtree(old, ignore_errors=True)
    return root / f"{stamp}_{folder_name(spacecraft)}"


def folder_name(spacecraft: str) -> str:
    """The spacecraft's name with only the characters every file system takes."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", spacecraft).strip("._") or "spacecraft"


def for_gui_run(options, spacecraft: str):
    """``options`` recorded in a new folder of :func:`runs_folder` (decision
    SW08-1: every GUI run is recorded); unchanged, with a warning in the
    log, when the runs folder cannot be made."""
    try:
        folder = new_run_folder(spacecraft)
    except OSError as exc:
        logging.getLogger(__name__).warning("SIL run not recorded: %s", exc)
        return options
    return replace(options, trace_dir=str(folder))


def recorded_runs(root: Path | None = None) -> list[Path]:
    """The recorded run folders in ``root``, newest first (their names
    start with the UTC time)."""
    root = runs_folder() if root is None else Path(root)
    if not root.is_dir():
        return []
    runs = [p for p in root.iterdir() if p.is_dir() and not p.is_symlink() and re.match(r"\d{8}T\d{6}_", p.name)]
    return sorted(runs, key=lambda p: p.name, reverse=True)


def replay_command(program: str, folder: Path) -> list[str]:
    """The command that replays the run in ``folder`` with ``program`` and
    compares it with what the program answered in the run."""
    folder = Path(folder)
    commands = folder / COMMANDS_FILE  # the commands of the run, sent at the same steps (slice SW-19)
    return [*program_command(program), "replay", str(folder / "inputs.trace"), str(folder / "replayed.trace"),
            "--expect", str(folder / "outputs.trace"), *(["--commands", str(commands)] if commands.is_file() else [])]


def _private(path: Path) -> None:
    """Only this user can read the folder (the traces hold the run's data)."""
    if os.name == "posix":
        path.chmod(0o700)
