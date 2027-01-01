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
"""The engine host: a process that runs scenarios in Basilisk for a window
written in C++ (decisions CPP-2 to CPP-4, ``cpp/README.md``).

Basilisk's developers mean its runs to be set up in Python, so this module
does that, with the same :class:`engine.service.SimulationService` and
:class:`engine.mission_engine.MissionEngine` as the app and the command
line. The window starts ``python -m spacemissionstudio.engine_host`` and
speaks with it over the process's own standard input and output: no
network, no port. A run cannot hold up the window, because it shares no
thread, no interpreter and no memory with it.

**A message** in either direction is a frame: the length of the head [byte]
and the length of the body [byte], each an unsigned 64-bit little-endian
integer, then the head (a JSON object in UTF-8), then the body (raw bytes,
often none). The window sends these heads (``op``):

- ``run``: ``id``, ``path`` (a scenario file) or ``scenario`` (its
  dictionary) with ``base_dir`` (where its relative files are), ``live``
  (the names of the series to send as they grow; none by default),
  ``allow_scripts`` (the user agreed to the scenario's script blocks) and
  ``cfs`` (the fields of ``cfs.session.CfsLink``: the run is on the
  Software Bus of a NASA cFS. It has this process of its own, so nothing
  that the window computes can hold it up);
- ``cancel``: ends the run at its next checkpoint, as in the app;
- ``exit``: ends the process, as does the end of the input. A run still
  going then is dropped: a host never outlives its window.

The host answers with these heads (``event``), a run's with its ``id``:

- ``ready``: ``protocol``, ``app`` (this version);
- ``phase``: ``text``, what the run is doing;
- ``progress``: ``fraction`` in [0, 1], and in the body the new samples of
  the ``live`` series;
- ``finished``: ``cancelled``, ``warnings``, ``cfs`` (what the link to cFS
  did, ``cfs.report.CfsReport``; absent without one), and in the body every
  series in full;
- ``failed``: ``message``.

``series`` in a head lists what the body holds, in order: ``name``,
``units``, ``columns``, ``from`` (the index of the first sample sent) and
``rows``. Each is ``rows`` times [s], then ``rows`` x columns values row by
row, all little-endian 64-bit floats: the numbers of the run, bit for bit.

Whatever Basilisk or a library prints goes to standard error: it would
break the frames.
"""

from __future__ import annotations

import json
import os
import queue
import struct
import sys
import threading
from pathlib import Path
from typing import BinaryIO

PROTOCOL = 1
_LENGTHS = struct.Struct("<QQ")  # the head's and the body's length [byte]
MAX_HEAD_BYTES = 256 * 1024 ** 2  # [byte] a longer head is not one of ours


class ProtocolError(ValueError):
    """The bytes received are not a frame of this protocol."""


def read_frame(stream: BinaryIO) -> tuple[dict, bytes] | None:
    """The next frame as ``(head, body)``; None at the end of the stream."""
    lengths = stream.read(_LENGTHS.size)
    if not lengths:
        return None
    if len(lengths) < _LENGTHS.size:
        raise ProtocolError("the stream ended inside a frame")
    head_bytes, body_bytes = _LENGTHS.unpack(lengths)
    if head_bytes > MAX_HEAD_BYTES:
        raise ProtocolError(f"a head of {head_bytes} bytes is not a message")
    head = stream.read(head_bytes)
    body = stream.read(body_bytes)
    if len(head) < head_bytes or len(body) < body_bytes:
        raise ProtocolError("the stream ended inside a frame")
    try:
        message = json.loads(head)
    except ValueError as exc:
        raise ProtocolError(f"a head is not JSON: {exc}") from exc
    if not isinstance(message, dict):
        raise ProtocolError("a head is not a JSON object")
    return message, body


def write_frame(stream: BinaryIO, head: dict, body: list[bytes] | None = None) -> None:
    """Write one frame and flush it."""
    text = json.dumps(head, allow_nan=False).encode("utf-8")
    parts = body or []
    stream.write(_LENGTHS.pack(len(text), sum(len(part) for part in parts)))
    stream.write(text)
    for part in parts:
        stream.write(part)
    stream.flush()


def series_parts(result, first: dict[str, int] | None = None, names=None) -> tuple[list[dict], list[bytes]]:
    """The ``series`` of a head and the parts of its body: every series of
    ``result`` (or those in ``names``), from the sample ``first`` names."""
    import numpy as np

    listed, parts = [], []
    for name, series in result.series.items():
        if names is not None and name not in names:
            continue
        start = (first or {}).get(name, 0)
        time_s = np.asarray(series.time_s, dtype="<f8")[start:]
        data = np.asarray(series.data, dtype="<f8")[start:]
        listed.append({"name": name, "units": series.units, "columns": [str(c) for c in series.columns],
                       "from": start, "rows": len(time_s)})
        parts += [time_s.tobytes(), data.tobytes()]  # tobytes: in row order, however the array is stored
    return listed, parts


class Host:
    """The runs of one window, one at a time, on the process's main thread
    (Basilisk is not thread-safe); a second thread only reads the requests,
    so that ``cancel`` and the end of the input are seen during a run."""

    def __init__(self, source: BinaryIO, sink: BinaryIO) -> None:
        self._source = source
        self._sink = sink
        self._requests: queue.SimpleQueue = queue.SimpleQueue()
        self._cancel = threading.Event()
        self._flying = 0  # runs asked for and not ended yet
        self._lock = threading.Lock()

    def serve(self) -> int:
        """Answer requests until ``exit``; the process's exit code."""
        from . import __version__

        threading.Thread(target=self._read, name="requests", daemon=True).start()
        self._send({"event": "ready", "protocol": PROTOCOL, "app": __version__})
        while (request := self._requests.get()) is not None:
            self._cancel.clear()
            try:
                self._run(request)
            finally:
                with self._lock:
                    self._flying -= 1
        return 0

    def _read(self) -> None:
        """The reading thread. At the end of the input the window is gone:
        a run still going is dropped, and the process ends at once."""
        try:
            while (frame := read_frame(self._source)) is not None:
                head, _body = frame
                op = head.get("op")
                if op == "run":
                    with self._lock:
                        self._flying += 1
                    self._requests.put(head)
                elif op == "cancel":
                    self._cancel.set()
                elif op == "exit":
                    break
                else:
                    print(f"engine host: unknown request {op!r}", file=sys.stderr)
        except ProtocolError as exc:
            print(f"engine host: {exc}", file=sys.stderr)
            os._exit(2)
        with self._lock:
            if self._flying:
                os._exit(0)  # Basilisk cannot be stopped inside a step
        self._requests.put(None)

    def _send(self, head: dict, body: list[bytes] | None = None) -> None:
        write_frame(self._sink, head, body)

    def _run(self, request: dict) -> None:
        run_id = request.get("id")
        try:
            result, cancelled = self._fly(request)
            listed, parts = series_parts(result)
            head = {"event": "finished", "id": run_id, "cancelled": cancelled,
                    "warnings": [str(w) for w in result.warnings], "series": listed}
            if result.cfs is not None:
                head["cfs"] = result.cfs.to_dict()
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- any failure is the window's to show, never the host's end
            import traceback

            traceback.print_exc(file=sys.stderr)
            self._send({"event": "failed", "id": run_id, "message": str(exc) or type(exc).__name__})
            return
        self._send(head, parts)

    def _fly(self, request: dict) -> tuple[object, bool]:
        """Fly the requested scenario: its results, and whether it was
        cancelled (the results up to there)."""
        from .engine.service import SimulationService
        from .schema import load_scenario
        from .schema.scenario import Scenario

        run_id = request.get("id")
        if request.get("scenario") is not None:
            scenario = Scenario.from_dict(request["scenario"])
            scenario.validate()
            base_dir = request.get("base_dir")
        else:
            path = Path(request["path"]).resolve()
            scenario = load_scenario(path)
            base_dir = str(path.parent)
        live = set(request.get("live") or ())
        sent: dict[str, int] = {}

        def on_progress(partial, fraction: float) -> None:
            listed, parts = series_parts(partial, sent, live) if partial is not None else ([], [])
            for entry in listed:
                sent[entry["name"]] = entry["from"] + entry["rows"]
            self._send({"event": "progress", "id": run_id, "fraction": float(fraction), "series": listed}, parts)

        def on_step(number: int, total: int, _command) -> None:
            self._send({"event": "phase", "id": run_id, "text": f"Step {number} of {total}"})
            self._send({"event": "progress", "id": run_id, "fraction": (number - 1) / total, "series": []})

        self._send({"event": "phase", "id": run_id, "text": "Building the simulation in Basilisk"})
        service = SimulationService(scenario, model_base_dir=base_dir)
        with _cfs_session(request.get("cfs"), scenario) as service.cfs:
            return self._results(service, scenario, request, on_progress, on_step)

    def _results(self, service, scenario, request: dict, on_progress, on_step) -> tuple[object, bool]:
        from .engine.mission_engine import MissionEngine, MissionEngineCancelled
        from .engine import long_run
        from .engine.service import SimulationCancelled
        from .schema.command import runs_sequence

        try:
            if runs_sequence(scenario.mission_sequence):
                result, _summary = MissionEngine(scenario, service=service, should_cancel=self._cancel.is_set,
                                                 allow_scripts=bool(request.get("allow_scripts")),
                                                 on_step=on_step).run()
            else:
                service.partials = long_run.PARTIALS_EVERY if request.get("live") else long_run.PARTIALS_NONE
                result = service.run_live(on_progress, should_cancel=self._cancel.is_set)
        except (SimulationCancelled, MissionEngineCancelled) as exc:
            return exc.partial_result, True
        return result, False


def _cfs_session(settings: dict | None, scenario):
    """The run's link to cFS, or None."""
    import contextlib

    if settings is None:
        return contextlib.nullcontext()
    from .cfs.session import CfsLink, CfsSession

    return CfsSession(CfsLink(**settings), scenario)


def main() -> int:
    """Take the process's input and output for the frames, and send all
    that is printed (by Python or by Basilisk's C++) to standard error.

    The standard input itself becomes an empty one. On Windows every call
    on a pipe waits while a thread reads from it, and the C runtime of each
    library that is loaded asks for the kind of the standard input: with the
    window's pipe there, the first import of a run would never end."""
    source = os.fdopen(os.dup(0), "rb")
    empty = os.open(os.devnull, os.O_RDONLY)
    os.dup2(empty, 0)
    os.close(empty)
    sink = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    return Host(source, sink).serve()


if __name__ == "__main__":
    sys.exit(main())
