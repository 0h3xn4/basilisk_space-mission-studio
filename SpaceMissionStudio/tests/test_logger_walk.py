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
"""pytest's walk over the loggers at the start of a test phase survives a
thread that adds loggers meanwhile (decision CI-13)."""

import logging
import sys
import threading

from _pytest.logging import LogCaptureHandler, catching_logs


def test_the_walk_over_the_loggers_survives_a_thread_that_adds_loggers():
    """A thread adds 1,000 loggers while the main thread enters pytest's
    ``catching_logs`` over and over, as the start of each test phase does.
    Without the copy in ``values()`` this failed with "dictionary changed
    size during iteration" in every run."""
    done = threading.Event()

    def add_loggers():
        for number in range(1000):
            logging.getLogger(f"test_logger_walk.{number}")
        done.set()

    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)  # [s] switch threads as often as possible
    try:
        adder = threading.Thread(target=add_loggers, name="adds-loggers", daemon=True)
        adder.start()
        while True:
            with catching_logs(LogCaptureHandler()):
                pass
            if done.is_set():
                break
        adder.join(timeout=60)
    finally:
        sys.setswitchinterval(interval)
    # tests/conftest.py's dict gives a copy (by name: "conftest" may be
    # another folder's conftest module here).
    assert type(logging.Logger.manager.loggerDict).__name__ == "_LoggerDictWithSnapshotValues"
    assert isinstance(logging.Logger.manager.loggerDict.values(), list)
