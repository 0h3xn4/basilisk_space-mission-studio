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
"""The --shard option of the test suite (decisions CI-3, CI-5): the shards
of a split together run each test once, shared out by their measured
time, and the measured times are recorded and kept up to date."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import shards

_TOOL = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("test_durations_script", _TOOL / "scripts" / "test_durations.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_each_test_is_in_exactly_one_shard_whatever_the_order():
    """For 1 to 6 shards, each node ID has one shard in 1 to N, no shard is
    empty, and the split does not depend on the order of the node IDs."""
    ids = [f"tests/test_{n}.py::test_case_{m}" for n in range(40) for m in range(10)]
    durations = {ids[7]: 300.0, ids[50]: 120.0, ids[51]: 2.5}
    for count in range(1, 7):
        plan = shards.split(ids, count, durations)
        assert set(plan) == set(ids) and set(plan.values()) == set(range(1, count + 1))
        assert shards.split(list(reversed(ids)), count, durations) == plan


def test_the_shards_end_near_the_same_total():
    """Longest first to the least loaded shard: the shards' totals differ by
    no more than the longest test, and a test not in the file counts as
    DEFAULT_S."""
    ids = [f"tests/test_{n}.py::test_{n}" for n in range(200)]
    durations = {nodeid: float(1 + (n * 37) % 90) for n, nodeid in enumerate(ids[:120])}  # [s]
    for count in (2, 3, 4, 5):
        plan = shards.split(ids, count, durations)
        totals = [sum(durations.get(i, shards.DEFAULT_S) for i in ids if plan[i] == k)
                  for k in range(1, count + 1)]
        assert max(totals) - min(totals) <= max(durations.values())
    assert sorted(shards.split(["a", "b"], 2, {}).values()) == [1, 2]


def test_a_group_split_on_its_own_reaches_every_shard():
    """split_groups shares each group out on its own: five timing tests
    reach all five shards even when the other tests' times would have
    filled some shards first (a shard's timing step with no test fails
    with pytest's exit status 5), and every test still has one shard."""
    timing = [f"tests/test_t.py::test_timing_{n}" for n in range(5)]
    rest = [f"tests/test_r.py::test_{n}" for n in range(50)]
    durations = {rest[0]: 900.0, rest[1]: 800.0}  # [s]
    plan = shards.split_groups([timing, rest], 5, durations)
    assert {plan[t] for t in timing} == {1, 2, 3, 4, 5}
    assert set(plan) == set(timing) | set(rest)


def test_the_long_tests_start_first_and_the_rest_keep_their_order():
    """A shard's tests of FIRST_FROM_S or more move to the front, longest
    first; the other tests keep their collected order."""
    items = ["t1", "t2", "t3", "t4", "t5"]
    durations = {"t4": 40.0, "t2": 600.0, "t3": 5.0}  # [s]
    assert shards.long_first(items, durations) == ["t2", "t4", "t1", "t3", "t5"]


def test_the_durations_file_lists_both_platforms_from_a_second_up():
    """tests/shard_durations.json holds measured times for Linux and for
    Windows, each a second or more, and each platform reads its own."""
    for platform in ("linux", "windows"):
        durations = shards.load_durations(platform)
        assert durations and min(durations.values()) >= shards.LISTED_FROM_S
    assert shards.platform_key("win32") == "windows" and shards.platform_key("linux") == "linux"


def _collected(*args: str) -> list:
    out = subprocess.run([sys.executable, "-m", "pytest", "tests/test_shards.py", "tests/test_writing_style.py",
                          "--collect-only", "-q", "-p", "no:cacheprovider", "-p", "no:xdist", *args],
                         cwd=_TOOL, capture_output=True, text=True, check=True, timeout=600).stdout
    return [line for line in out.splitlines() if "::" in line]


def test_the_shards_of_a_run_split_its_tests_without_overlap_or_loss():
    """Two and three shards collect disjoint sets whose union is the whole
    run."""
    whole = set(_collected())
    for count in (2, 3):
        parts = [set(_collected("--shard", f"{k}/{count}")) for k in range(1, count + 1)]
        assert whole and sum(len(p) for p in parts) == len(whole) and set().union(*parts) == whole


def test_a_wrong_shard_is_refused():
    out = subprocess.run([sys.executable, "-m", "pytest", "tests/test_shards.py", "--collect-only", "-q",
                          "-p", "no:cacheprovider", "--shard", "3/2"], cwd=_TOOL, capture_output=True, text=True,
                         timeout=600)
    assert out.returncode != 0 and "--shard 3/2" in out.stderr + out.stdout


def test_a_run_records_each_tests_seconds(tmp_path):
    """--record-durations writes every test's node ID and seconds, which
    the script reads back, reports and writes into a durations file."""
    measured = tmp_path / "measured.json"
    subprocess.run([sys.executable, "-m", "pytest", "tests/test_durations.py", "-q", "-p", "no:cacheprovider",
                    "-p", "no:xdist", "--record-durations", str(measured)],
                   cwd=_TOOL, capture_output=True, text=True, check=True, timeout=600)
    seconds = json.loads(measured.read_text(encoding="utf-8"))
    assert seconds and all(k.startswith("tests/test_durations.py::") and v >= 0.0 for k, v in seconds.items())
    script = _script()
    assert script.read_measured(measured) == seconds
    slow = tmp_path / "slow.json"
    slow.write_text(json.dumps({"tests/test_x.py::test_long": 75.0, "tests/test_x.py::test_short": 0.2}))
    lines = script.report([slow], top=5, platform="linux")
    assert "DURATION 75.0 tests/test_x.py::test_long" in lines
    assert not any("test_short" in line and line.startswith("DURATION") for line in lines)
    assert any(line.startswith("::warning::tests/test_x.py::test_long took 75 s") for line in lines)
    log = tmp_path / "job.log"
    log.write_text("2026-12-18T11:29:06.6862168Z DURATION 75.0 tests/test_x.py::test_long[a b]\n"
                   "2026-12-18T11:29:06.6862168Z DURATION 3.5 tests/test_y.py::test_other\n")
    target = tmp_path / "shard_durations.json"
    assert script.update([log], "windows", path=target) == 2
    assert script.update([slow], "linux", path=target) == 1
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data == {"linux": {"tests/test_x.py::test_long": 75.0},
                    "windows": {"tests/test_x.py::test_long[a b]": 75.0, "tests/test_y.py::test_other": 3.5}}
