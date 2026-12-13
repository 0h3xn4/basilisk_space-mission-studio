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

"""The reference data inventory read in a child process (UI overhaul M9).

:func:`engine.reference_data.inventory` imports Basilisk and parses the
space-weather file: about 1.5 s. In the GUI process, even on a worker
thread, it held the interpreter for most of that time (importing compiled
modules does not let other threads run), so the window stalled for up to
0.7 s at a time just after it appeared. :class:`InventoryReader` runs it
in a spawned process instead, which shares nothing with the window.
Importing this module imports no Qt and no Basilisk.
"""

from __future__ import annotations

import multiprocessing
import queue

_POLL_S = 0.1  # [s] how often the waiting thread checks for a result or a stop
_EXIT_WAIT_S = 2.0  # [s] how long a child that sent its result has to end by itself before it is ended


class InventoryReadError(Exception):
    """The read failed: the child raised (its message), or ended without a
    result (audit G10: the panel then kept "Reading..." for good)."""


def _child(result_queue) -> None:
    try:
        from .. import dependencies
        from ..engine import reference_data

        # The Basilisk version too: asking for it imports Basilisk, which on
        # the GUI thread took 0.7 s once the files had arrived.
        result_queue.put((reference_data.inventory(), dependencies.basilisk_version()))
    except Exception as exc:  # noqa: BLE001 -- any failure is the panel's to report
        result_queue.put(InventoryReadError(f"{type(exc).__name__}: {exc}"))


class InventoryReader:
    """One read of the inventory in a child process: :meth:`read` blocks
    (call it from a worker thread) until (the files, the Basilisk version)
    arrive, or :meth:`stop` ends it (None then); it raises
    :class:`InventoryReadError` when the read fails."""

    def __init__(self) -> None:
        self._context = multiprocessing.get_context("spawn")  # a fresh interpreter: no Qt state in it
        self._process = None
        self._stopped = False

    def read(self) -> tuple | None:
        result_queue = self._context.Queue()
        self._process = self._context.Process(target=_child, name="spacemissionstudio-reference-data",
                                              args=(result_queue,), daemon=True)
        self._process.start()
        received = False
        try:
            while not self._stopped:
                try:
                    item = result_queue.get(timeout=_POLL_S)
                    received = True
                    return _result(item)
                except queue.Empty:
                    if not self._process.is_alive():
                        try:  # the result can arrive just after the child exits
                            return _result(result_queue.get(timeout=1.0))
                        except queue.Empty:
                            if self._stopped:
                                return None
                            raise InventoryReadError(
                                f"the reading process ended without a result (exit code {self._process.exitcode})"
                            ) from None
            return None
        finally:
            if received:  # it sent its result: let it end by itself (its exit handlers run; audit CQ-13)
                self._process.join(_EXIT_WAIT_S)
            if self._process.is_alive():
                self._process.terminate()  # it only reads files: nothing is left half-written
            self._process.join()

    def stop(self) -> None:
        """End the read (the window is closing)."""
        self._stopped = True


def _result(item):
    """The child's (files, version), or its failure raised here."""
    if isinstance(item, InventoryReadError):
        raise item
    return item
