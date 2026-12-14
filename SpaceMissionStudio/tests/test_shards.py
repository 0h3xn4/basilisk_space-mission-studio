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
"""The --shard option of the test suite (decision CI-3): the shards of a
split together run each test once."""
import subprocess
import sys
from pathlib import Path

from shards import shard_of

_TOOL = Path(__file__).resolve().parents[1]


def test_each_test_is_in_exactly_one_shard():
    """For 1 to 4 shards, each node ID has one shard in 1 to N, and the
    shards are not empty for a realistic set of IDs."""
    ids = [f"tests/test_{n}.py::test_case_{m}" for n in range(40) for m in range(10)]
    for count in range(1, 5):
        shards = [shard_of(nodeid, count) for nodeid in ids]
        assert set(shards) == set(range(1, count + 1))


def _collected(*args: str) -> set:
    out = subprocess.run([sys.executable, "-m", "pytest", "tests/test_shards.py", "tests/test_writing_style.py",
                          "--collect-only", "-q", "-p", "no:cacheprovider", "-p", "no:xdist", *args],
                         cwd=_TOOL, capture_output=True, text=True, check=True, timeout=600).stdout
    return {line for line in out.splitlines() if "::" in line}


def test_the_shards_of_a_run_split_its_tests_without_overlap_or_loss():
    """Two shards collect disjoint sets whose union is the whole run."""
    whole = _collected()
    first, second = _collected("--shard", "1/2"), _collected("--shard", "2/2")
    assert whole and not first & second and first | second == whole


def test_a_wrong_shard_is_refused():
    out = subprocess.run([sys.executable, "-m", "pytest", "tests/test_shards.py", "--collect-only", "-q",
                          "-p", "no:cacheprovider", "--shard", "3/2"], cwd=_TOOL, capture_output=True, text=True,
                         timeout=600)
    assert out.returncode != 0 and "--shard 3/2" in out.stderr + out.stdout
