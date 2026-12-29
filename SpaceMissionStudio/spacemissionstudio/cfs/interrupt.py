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

"""``Ctrl+C`` during a run at real time.

Python calls the handler of a signal between two of its own instructions. A
run is one call into Basilisk, so ``Ctrl+C`` would wait for its end: 15
minutes for 15 simulated ones. The part of Python in C writes the number of
the signal into a pipe at once (``signal.set_wakeup_fd``). A thread waits for
it there and ends the run at its next step.

The end of the run is an error that Basilisk hands from C++ to Python. When a
``KeyboardInterrupt`` comes in the middle of that, the program crashes. So the
handler only writes the signal down, and :meth:`Interrupt.close` raises it.
"""

from __future__ import annotations

import os
import signal
import threading
from collections.abc import Callable

_CLOSE = b"\0"  # no signal has this number


class Interrupt:
    """Calls ``stop()`` from a thread of its own when the user types ``Ctrl+C``, from :meth:`listen` to :meth:`close`."""

    def __init__(self, stop: Callable[[], None]):
        self._stop = stop
        self._thread: threading.Thread | None = None
        self._read = self._write = -1
        self._typed = False

    def listen(self) -> None:
        """Only in the main thread, which is the one that gets signals, and only when nobody else has taken them."""
        if (threading.current_thread() is not threading.main_thread()
                or signal.getsignal(signal.SIGINT) is not signal.default_int_handler):
            return
        self._read, self._write = os.pipe()
        if os.name == "posix":
            os.set_blocking(self._write, False)
        before = signal.set_wakeup_fd(self._write)
        if before != -1:
            signal.set_wakeup_fd(before)
            self._close_pipe()
            return
        signal.signal(signal.SIGINT, self._note)
        self._thread = threading.Thread(target=self._wait, name="cfs-interrupt", daemon=True)
        self._thread.start()

    def _note(self, _number, _frame) -> None:
        self._typed = True

    def _wait(self) -> None:
        while (found := os.read(self._read, 1)) not in (_CLOSE, b""):
            if found[0] == signal.SIGINT:
                self._stop()

    def close(self) -> None:
        """After the run. Raises ``KeyboardInterrupt`` when the user typed ``Ctrl+C``."""
        if self._thread is None:
            return
        signal.signal(signal.SIGINT, signal.default_int_handler)
        signal.set_wakeup_fd(-1)
        os.write(self._write, _CLOSE)
        self._thread.join()
        self._thread = None
        self._close_pipe()
        if self._typed:
            raise KeyboardInterrupt

    def _close_pipe(self) -> None:
        os.close(self._read)
        os.close(self._write)
