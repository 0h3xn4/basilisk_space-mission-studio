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

"""The trace record of a SIL run (review FSW-UX-11, slice SW-08): the
files are in the export's trace format, a run that stops early is still
a complete file, and the app keeps only the newest runs."""

import os
import struct
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from spacemissionstudio.sil import trace
from spacemissionstudio.sil.contract import PortSpec

_IN = [PortSpec("in", "A", 8, "0123456789abcdef")]
_OUT = [PortSpec("cmd", "B", 4, "fedcba9876543210"), PortSpec("tlm", "C", 2, "00112233aabbccdd")]


def test_a_recorded_run_is_in_the_export_trace_format_and_complete_when_it_stops_early(tmp_path):
    """The header is "SMSFTRC1", kind, port count and record count, then
    size and hash per port (fsw_trace.h). The record count is written when
    the recorder closes, so a run that stopped after two steps reads as two
    steps. A dropped step has no port written in outputs.trace; the
    reference has every step."""
    from spacemissionstudio.sil.report import SilReport

    report = SilReport("sat-1", "/bin/fsw_host", "0" * 64, "", "", "", 1, 10**9, "unix")
    options = SimpleNamespace(trace_dir=str(tmp_path / "run"))
    expected = SimpleNamespace(inputs=_IN, outputs=_OUT[:1], telemetry=_OUT[1:])
    rec = trace.recorder(options, expected, report)
    assert report.trace_dir == str(tmp_path / "run")
    rec.reset(0, [None])
    rec.step(10**9, [b"\x01" * 8], SimpleNamespace(outputs=[b"\x02" * 4], telemetry=[None]), [b"\x03" * 4, b"\x04" * 2])
    rec.step(2 * 10**9, [b"\x05" * 8], None, [b"\x06" * 4, b"\x07" * 2])
    rec.close(report)
    folder = tmp_path / "run"
    raw = (folder / "inputs.trace").read_bytes()
    assert raw[:8] == b"SMSFTRC1" and struct.unpack_from("<III", raw, 8) == (1, 1, 3)
    assert raw[20:40] == struct.pack("<I", 8) + b"0123456789abcdef"
    kind, ports, records = trace.read_trace(folder / "inputs.trace")
    assert kind == trace.KIND_INPUTS and ports == [(8, "0123456789abcdef")]
    assert records == [(0, [None]), (10**9, [b"\x01" * 8]), (2 * 10**9, [b"\x05" * 8])]
    kind, ports, records = trace.read_trace(folder / "outputs.trace")
    assert kind == trace.KIND_OUTPUTS and [size for size, _ in ports] == [4, 2]
    assert records == [(10**9, [b"\x02" * 4, None]), (2 * 10**9, [None, None])]
    assert [r[1] for r in trace.read_trace(folder / "reference.trace")[2]] == [[b"\x03" * 4, b"\x04" * 2],
                                                                               [b"\x06" * 4, b"\x07" * 2]]
    assert SilReport.from_json((folder / "report.json").read_text()).spacecraft == "sat-1"
    assert "trace_dir" not in report.to_json()
    if os.name == "posix":
        assert folder.stat().st_mode & 0o777 == 0o700


def test_no_trace_folder_records_nothing_and_a_bad_layout_hash_is_refused(tmp_path):
    """Without a trace folder the recorder does nothing and the program's
    output stays where it was; with one, it goes to fsw.log there unless a
    wrapper has the terminal. A layout hash must have 16 characters."""
    from spacemissionstudio.sil.runner import SilOptions

    assert isinstance(trace.recorder(SimpleNamespace(trace_dir=None), None, None), trace.NoRecorder)
    assert trace.with_trace_log(SilOptions("p")).log_path is None
    assert trace.with_trace_log(SilOptions("p", trace_dir=str(tmp_path))).log_path == str(tmp_path / "fsw.log")
    assert trace.with_trace_log(SilOptions("p", trace_dir=str(tmp_path), wrapper=["gdb"])).log_path is None
    with pytest.raises(ValueError, match="16 characters"):
        trace.TraceWriter(tmp_path / "x.trace", 1, [(4, "short")])


def test_the_app_keeps_the_newest_runs_and_names_them_by_time_and_spacecraft(tmp_path):
    """Each GUI run gets a new folder named by its UTC time and the
    spacecraft (unsafe characters replaced), made only when the recorder
    starts; beyond the newest few, the oldest are deleted. Other folders
    and files there are left alone."""
    start = datetime(2026, 12, 17, 5, 0, 0, tzinfo=timezone.utc)
    (tmp_path / "notes").mkdir()
    folders = []
    for i in range(5):
        folder = trace.new_run_folder("sat 1/../x", start + timedelta(seconds=i), root=tmp_path, keep=3)
        assert not folder.exists()  # the recorder makes it, once the program has started
        folder.mkdir()
        folders.append(folder)
    assert folders[0].name == "20261217T050000_000000Z_sat_1_.._x"
    assert trace.recorded_runs(tmp_path) == folders[:1:-1]
    assert not folders[0].exists() and not folders[1].exists() and (tmp_path / "notes").is_dir()
    assert trace.replay_command("/x/fsw_host", folders[-1]) == [
        "/x/fsw_host", "replay", str(folders[-1] / "inputs.trace"), str(folders[-1] / "replayed.trace"), "--expect",
        str(folders[-1] / "outputs.trace")]
