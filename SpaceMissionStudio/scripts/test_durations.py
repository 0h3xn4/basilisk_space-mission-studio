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
"""The measured test times that share the suite out over CI's shards
(``tests/shard_durations.json``, decision CI-5).

``report FILE...`` prints the slowest tests of ``pytest
--record-durations`` files, one ``DURATION <seconds> <node ID>`` line for
each test of a second or more (a CI log keeps them, so they can be read
back from it), and a warning for each long test the durations file does
not list or lists at less than half its time.

``update --platform linux|windows FILE...`` writes those times into the
durations file for the platform: from ``--record-durations`` JSON files,
or from CI job logs with the ``DURATION`` lines of ``report``. Each test
keeps its largest time; the tests under a second are left out."""
import argparse
import json
import re
import sys
from pathlib import Path

_TOOL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_TOOL / "tests"))
import shards  # noqa: E402

_LINE = re.compile(r"DURATION (\d+(?:\.\d+)?) (\S.*?)\s*$")
# [s] A test this long that the file does not list (or lists at less than
# half) makes the shards uneven: report names it.
_WARN_FROM_S = 60.0


def read_measured(path: Path) -> dict[str, float]:
    """Node ID: seconds, from a ``--record-durations`` JSON file or from a
    log with ``DURATION`` lines."""
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        return {str(k): float(v) for k, v in json.loads(text).items()}
    except json.JSONDecodeError:
        found = (_LINE.search(line) for line in text.splitlines())
        return {m.group(2): float(m.group(1)) for m in found if m}


def _merged(paths) -> dict[str, float]:
    merged: dict[str, float] = {}
    for path in paths:
        for nodeid, seconds in read_measured(Path(path)).items():
            merged[nodeid] = max(merged.get(nodeid, 0.0), seconds)
    return merged


def report(paths, top: int, platform: str | None = None) -> list[str]:
    """The report's lines (see the module's description)."""
    measured = _merged(paths)
    listed = shards.load_durations(platform)
    ordered = sorted(measured.items(), key=lambda kv: (-kv[1], kv[0]))
    lines = [f"Slowest {min(top, len(ordered))} of {len(ordered)} tests, {sum(measured.values()) / 60:.1f} min "
             "in all:"]
    lines += [f"  {seconds:8.1f} s  {nodeid}" for nodeid, seconds in ordered[:top]]
    lines += [f"DURATION {seconds:.1f} {nodeid}" for nodeid, seconds in ordered if seconds >= shards.LISTED_FROM_S]
    for nodeid, seconds in ordered:
        if seconds >= _WARN_FROM_S and listed.get(nodeid, 0.0) < seconds / 2:
            lines.append(f"::warning::{nodeid} took {seconds:.0f} s, tests/shard_durations.json has "
                         f"{listed.get(nodeid, shards.DEFAULT_S):.0f} s: run scripts/test_durations.py update "
                         "(decision CI-5)")
    return lines


def update(paths, platform: str, path: Path = shards.DURATIONS_FILE) -> int:
    """Write the measured times of the platform into the durations file;
    the number of tests it lists for the platform."""
    measured = {k: v for k, v in _merged(paths).items() if v >= shards.LISTED_FROM_S}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    data[platform] = {k: round(v, 1) for k, v in sorted(measured.items())}
    path.write_text(json.dumps(dict(sorted(data.items())), indent=1) + "\n", encoding="utf-8")
    return len(data[platform])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="the slowest tests, their DURATION lines and the warnings")
    rep.add_argument("files", nargs="+")
    rep.add_argument("--top", type=int, default=25)
    upd = sub.add_parser("update", help="write the measured times into tests/shard_durations.json")
    upd.add_argument("--platform", choices=("linux", "windows"), required=True)
    upd.add_argument("files", nargs="+")
    args = parser.parse_args(argv)
    if args.command == "report":
        print("\n".join(report(args.files, args.top)))
    else:
        count = update(args.files, args.platform)
        print(f"{shards.DURATIONS_FILE}: {count} tests for {args.platform}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
