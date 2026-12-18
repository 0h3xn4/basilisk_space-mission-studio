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
"""The shards of the test suite (``pytest --shard K/N``, decisions CI-3
and CI-5): CI splits the suite over runners, and the N shards together
run each test once.

The tests are shared out by their measured time (decision CI-5): the
file ``shard_durations.json`` next to this one holds, per platform, the
seconds of each test that took ``LISTED_FROM_S`` or more in CI. A test
not in it counts as ``DEFAULT_S``. Longest first, each test goes to the
shard with the least time so far (ties: the lower shard, then the node
ID decides the order), so every shard ends near the same total. Every
process computes the same split from the same collected tests, so the
shards stay disjoint and complete with no list of their own.
"""
import json
import sys
import zlib
from pathlib import Path

DURATIONS_FILE = Path(__file__).with_name("shard_durations.json")
# [s] A test not in the file: most tests take well under a second.
DEFAULT_S = 0.3
# [s] The file lists the tests that took this long or more.
LISTED_FROM_S = 1.0
# [s] A shard starts its tests that are known to take this long or more
# first, so they do not start last and run on alone (decision CI-5).
FIRST_FROM_S = 30.0


def platform_key(platform: str | None = None) -> str:
    """The key of the platform's times in the file: ``windows`` on
    Windows, ``linux`` elsewhere."""
    return "windows" if (platform or sys.platform).startswith("win") else "linux"


def load_durations(platform: str | None = None, path: Path = DURATIONS_FILE) -> dict[str, float]:
    """The measured seconds of each listed test on the platform; empty
    when the file is missing."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {str(k): float(v) for k, v in data.get(platform_key(platform), {}).items()}


def split(nodeids, count: int, durations: dict[str, float]) -> dict[str, int]:
    """Each node ID's shard (1 to ``count``): longest first to the shard
    with the least time so far. The result depends only on the set of
    node IDs, their times and ``count``, not on their order."""
    totals = [0.0] * count
    shards = {}
    ordered = sorted(set(nodeids), key=lambda n: (-durations.get(n, DEFAULT_S), zlib.crc32(n.encode("utf-8")), n))
    for nodeid in ordered:
        index = min(range(count), key=lambda i: (totals[i], i))
        shards[nodeid] = index + 1
        totals[index] += durations.get(nodeid, DEFAULT_S)
    return shards


def split_groups(groups, count: int, durations: dict[str, float]) -> dict[str, int]:
    """:func:`split` of each group of node IDs on its own, together: a
    group CI runs in a step of its own (the ``timing`` tests) is spread
    over the shards too, so no shard's step finds no test (pytest's exit
    status 5)."""
    shards = {}
    for nodeids in groups:
        shards.update(split(nodeids, count, durations))
    return shards


def write_measured(path, seconds: dict[str, float]) -> None:
    """``seconds`` (node ID: setup, call and teardown together) as JSON at
    ``path``, longest first: what ``pytest --record-durations`` writes and
    ``scripts/test_durations.py`` reads."""
    ordered = dict(sorted(seconds.items(), key=lambda kv: (-kv[1], kv[0])))
    Path(path).write_text(json.dumps({k: round(v, 2) for k, v in ordered.items()}, indent=1) + "\n",
                          encoding="utf-8")


def long_first(items, durations: dict[str, float], key=lambda item: item):
    """``items`` with the ones known to take ``FIRST_FROM_S`` or more moved
    to the front, longest first; the rest keep their order."""
    long = sorted((i for i in items if durations.get(key(i), 0.0) >= FIRST_FROM_S),
                  key=lambda i: -durations[key(i)])
    moved = {id(i) for i in long}
    return long + [i for i in items if id(i) not in moved]
