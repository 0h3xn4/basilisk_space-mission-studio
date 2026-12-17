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

"""The earlier sessions' runs are read in a worker (``RunHistory`` with
``background=True``). A wait for them (``wait_loaded``: a run kept, the
window closing) lists them once and says so once, also when the worker
had already sent its result and the event loop had not yet delivered it
(Windows CI, 2026-12-16 and 2026-12-17)."""

from datetime import datetime

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui


def _result():
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet("demo")
    t = np.array([0.0, 60.0])  # [s]
    result.add(TimeSeries("sat.position_N", t, ("x", "y", "z"), np.zeros((t.size, 3)), "m"))
    return result


def _saved_runs(root, count):
    from spacemissionstudio.gui.run_history import RunHistory

    earlier = RunHistory(store_root=root)
    for minute in range(count):
        earlier.add({"name": "demo"}, _result(), "", finished=datetime(2026, 12, 17, 6, minute))


def test_a_wait_after_the_worker_sent_its_result_lists_the_runs_once(qapp, tmp_path):
    """The worker has read the store and sent its result, which waits in
    the event queue, when something waits for the runs: they are listed
    once, ``loaded`` is sent once, and the queued result that the event
    loop delivers afterwards changes nothing (it listed every run twice
    and sent ``loaded`` again, into a test's stand-in run)."""
    from spacemissionstudio.gui.run_history import RunHistory

    _saved_runs(tmp_path, 2)
    history = RunHistory(store_root=tmp_path, background=True)
    said = []
    history.loaded.connect(lambda: said.append(len(history.runs)))
    history._loader.wait()  # its done() is sent and queued, not yet delivered
    history.wait_loaded()
    assert said == [2] and [run.number for run in history.runs] == [1, 2]
    qapp.processEvents()
    assert said == [2] and [run.number for run in history.runs] == [1, 2]
    assert not history.loading


def test_a_wait_before_the_worker_ends_lists_the_runs_once(qapp, tmp_path):
    """A wait while the worker still reads lists the runs once and sends
    ``loaded`` once; so does the event loop on its own, with no wait."""
    from spacemissionstudio.gui.run_history import RunHistory

    _saved_runs(tmp_path, 3)
    waited = RunHistory(store_root=tmp_path, background=True)
    said = []
    waited.loaded.connect(lambda: said.append(len(waited.runs)))
    waited.wait_loaded()
    qapp.processEvents()
    assert said == [3] and [run.number for run in waited.runs] == [1, 2, 3]

    unwaited = RunHistory(store_root=tmp_path, background=True)
    heard = []
    unwaited.loaded.connect(lambda: heard.append(len(unwaited.runs)))
    unwaited._loader.wait()
    qapp.processEvents()
    assert heard == [3] and [run.number for run in unwaited.runs] == [1, 2, 3] and not unwaited.loading
