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
"""The engine host (``spacemissionstudio.engine_host``, decisions CPP-2 to
CPP-4): a run in its process gives the numbers of a run in the app, bit
for bit. The C++ side of the protocol is tested in ``cpp/tests``."""

import io
import json
import pickle
import subprocess
import sys
import threading

import numpy as np
import pytest

from spacemissionstudio import api, engine_host


_LIMIT_S = 300.0  # [s] a host that hangs is ended then, so that its test fails instead of waiting for ever


class _HostProcess:
    """A host started as the C++ window starts it."""

    def __init__(self):
        self.process = subprocess.Popen([sys.executable, "-m", "spacemissionstudio.engine_host"],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.limit = threading.Timer(_LIMIT_S, self.process.kill)
        self.limit.daemon = True
        self.limit.start()

    def ask(self, **head):
        engine_host.write_frame(self.process.stdin, head)

    def answer(self):
        frame = engine_host.read_frame(self.process.stdout)
        assert frame is not None, self.process.stderr.read().decode(errors="replace")[-2000:]
        return frame

    def until(self, *events):
        """The frames up to the first of ``events``, that one last."""
        frames = [self.answer()]
        while frames[-1][0]["event"] not in events:
            frames.append(self.answer())
        return frames


@pytest.fixture
def host():
    started = _HostProcess()
    yield started
    started.limit.cancel()
    started.process.kill()
    started.process.communicate()


def _numbers(head, body):
    """``{name: (from, times, data)}`` of a frame."""
    found, at = {}, 0
    for entry in head["series"]:
        rows, columns = entry["rows"], len(entry["columns"])
        time_s = np.frombuffer(body, "<f8", rows, at)
        data = np.frombuffer(body, "<f8", rows * columns, at + 8 * rows).reshape(rows, columns)
        at += 8 * rows * (1 + columns)
        found[entry["name"]] = (entry["from"], time_s, data)
    assert at == len(body)
    return found


def _capped(name, tmp_path, days):
    scenario = api.load(api.template(name))
    scenario.sim_settings.duration_days = days
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(scenario.to_dict()), encoding="utf-8")
    return path


_APPS_RUN = """
import pickle, sys
import numpy as np
from spacemissionstudio import api
from spacemissionstudio.engine.service import SimulationService
series = SimulationService(api.load(sys.argv[1])).run_live(lambda *_: None).series
with open(sys.argv[2], "wb") as out:
    pickle.dump({name: (s.units, list(s.columns), np.asarray(s.time_s), np.asarray(s.data))
                 for name, s in series.items()}, out)
"""


def test_a_frame_comes_back_as_it_was_written():
    """A frame, its header and its blocks of bytes, is read back unchanged."""
    stream = io.BytesIO()
    engine_host.write_frame(stream, {"event": "phase", "text": "Köln"}, [b"ab", b"c"])
    stream.seek(0)
    assert engine_host.read_frame(stream) == ({"event": "phase", "text": "Köln"}, b"abc")
    assert engine_host.read_frame(stream) is None


@pytest.mark.parametrize("sent", [b"printed text, not a frame at all", b"\x02" + bytes(15) + b"[]", b"\x05" + bytes(15)])
def test_bytes_that_are_no_frame_are_refused(sent):
    """Bytes that are not a whole frame raise ProtocolError, not a wrong result."""
    with pytest.raises(engine_host.ProtocolError):
        engine_host.read_frame(io.BytesIO(sent))


@pytest.mark.requires_basilisk
def test_a_run_in_the_host_gives_the_apps_numbers_bit_for_bit(host, tmp_path):
    """A run in the host process gives the same bits as the app's own run."""
    path = _capped("02_elliptical_orbit_with_perturbations", tmp_path, 0.1)
    host.ask(op="run", id=7, path=str(path), live=["sat-1.position_N"])
    frames = host.until("finished", "failed")
    head, body = frames[-1]
    assert (head["event"], head["id"], head["cancelled"]) == ("finished", 7, False)
    assert frames[0][0]["event"] == "ready" and frames[0][0]["protocol"] == engine_host.PROTOCOL

    # The app's own way (gui.run_worker.RunWorker), in a process of its own as well: conftest hides this user's
    # Earth orientation and space weather files from this one.
    subprocess.run([sys.executable, "-c", _APPS_RUN, str(path), str(tmp_path / "expected.pickle")], check=True,
                   timeout=300)  # [s]
    expected = pickle.loads((tmp_path / "expected.pickle").read_bytes())
    found = _numbers(head, body)
    assert list(found) == list(expected)
    for entry in head["series"]:
        units, columns, expected_time_s, expected_data = expected[entry["name"]]
        assert (entry["units"], entry["columns"]) == (units, columns)
        _first, time_s, data = found[entry["name"]]
        assert time_s.tobytes() == expected_time_s.tobytes()
        assert data.tobytes() == expected_data.tobytes()

    # The live samples follow one another without a gap, and are the finished run's.
    live = [_numbers(h, b)["sat-1.position_N"] for h, b in frames if h["event"] == "progress"]
    assert [first for first, _t, _d in live] == list(np.cumsum([0, *(len(t) for _f, t, _d in live)])[:-1])
    assert np.array_equal(np.concatenate([d for _f, _t, d in live]), found["sat-1.position_N"][2])


@pytest.mark.requires_basilisk
def test_a_mission_sequence_runs_and_a_script_block_needs_consent(host):
    """A mission sequence runs; one with a script block is refused until the user allows it."""
    host.ask(op="run", id=1, path=str(api.template("08_mission_sequence_orbit_raise")))
    frames = host.until("finished", "failed")
    assert frames[-1][0]["event"] == "finished"
    assert "Step 1 of " in " ".join(h.get("text", "") for h, _b in frames)
    host.ask(op="run", id=2, path=str(api.template("46_mission_sequence_control_flow")))
    head, _body = host.until("finished", "failed")[-1]
    assert (head["event"], head["id"]) == ("failed", 2)


def test_the_standard_input_of_a_host_is_not_the_window_s_pipe(tmp_path):
    """Descriptor 0 is empty while a thread waits for the window: on Windows a run hung in its first import otherwise."""
    code = ("import os, threading, time; from spacemissionstudio import engine_host as e\n"
            "def serve(host):\n"
            "    threading.Thread(target=host._read, daemon=True).start(); time.sleep(0.5)\n"
            "    e.write_frame(host._sink, {'read': len(os.read(0, 1))}); return 0\n"
            "e.Host.serve = serve; e.main()")
    process = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        out, _err = process.communicate(timeout=60) if process.wait(60) == 0 else (b"", b"")
    finally:
        process.kill()
    assert engine_host.read_frame(io.BytesIO(out)) == ({"read": 0}, b"")


@pytest.mark.requires_basilisk
def test_a_wrong_file_fails_and_the_end_of_the_input_ends_the_host(host, tmp_path):
    """A missing file gives a "failed" event that names it; closing the input ends the process."""
    host.ask(op="run", id=1, path=str(tmp_path / "missing.json"))
    head, _body = host.until("finished", "failed")[-1]
    assert head["event"] == "failed" and "missing.json" in head["message"]
    host.process.stdin.close()
    assert host.process.wait(30) == 0


@pytest.mark.requires_basilisk
def test_a_host_never_outlives_its_window(host, tmp_path):
    """The process ends when its window is gone in the middle of a run."""
    host.ask(op="run", id=1, path=str(_capped("02_elliptical_orbit_with_perturbations", tmp_path, 5.0)))
    host.until("progress")
    host.process.stdin.close()  # the window is gone in the middle of a run
    assert host.process.wait(30) == 0


@pytest.mark.requires_basilisk
def test_cancel_keeps_the_results_so_far(host, tmp_path):
    """A cancelled run still gives the samples it made until then."""
    host.ask(op="run", id=1, path=str(_capped("02_elliptical_orbit_with_perturbations", tmp_path, 5.0)))
    host.until("progress")
    host.ask(op="cancel")
    head, body = host.until("finished", "failed")[-1]
    assert (head["event"], head["cancelled"]) == ("finished", True)
    assert 0.0 < _numbers(head, body)["sat-1.position_N"][1][-1] < 5.0 * 86400.0
