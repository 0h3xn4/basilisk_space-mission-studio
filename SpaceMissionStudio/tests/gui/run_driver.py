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
"""Start a run or a Monte Carlo batch as a user does, without its thread
(audit CQ-10). The test then emits the worker's signals as the thread
would (``finished_ok``, ``failed``, ``cancelled``, ``progress``), so the
window's connections are tested too, not only its handlers.

Use :func:`start_run` and :func:`start_batch` from a helper; a test can
take the fixtures of the same names (``conftest.py``)."""

from contextlib import contextmanager
from unittest import mock


@contextmanager
def unstarted_runs():
    """While in this block, a run the window starts gets a real
    ``RunWorker`` whose thread does not start (also when the test replaced
    the window's worker class); yields the list of those workers."""
    from spacemissionstudio.gui import main_window_run
    from spacemissionstudio.gui.run_worker import RunWorker

    started = []

    class Unstarted(RunWorker):
        def start(self, *args):
            started.append(self)

    with mock.patch.object(main_window_run, "RunWorker", Unstarted):
        yield started


def start_run(window):
    """Press Run and give the run's worker (see :func:`unstarted_runs`).
    The scenario in the editor must be one that can run."""
    with unstarted_runs() as started:
        window.run_action.trigger()
    assert len(started) == 1, "Run started no run: the scenario in the editor cannot run"
    return started[0]


def start_batch(window, folder):
    """Pick the Monte Carlo run mode, press Run with the batch folder
    ``folder`` and give the batch's worker (not started). Monte Carlo must
    be turned on in the scenario."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.run_worker import MonteCarloWorker

    started = []
    with mock.patch.object(MonteCarloWorker, "start", lambda self: started.append(self)), \
            mock.patch.object(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(folder))):
        window.monte_carlo_action.trigger()
        window.run_action.trigger()
    assert len(started) == 1, "Monte Carlo started no batch"
    return started[0]
