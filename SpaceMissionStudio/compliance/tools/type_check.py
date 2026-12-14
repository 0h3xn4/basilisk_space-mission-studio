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
"""The static type check of ``schema/`` and ``engine/`` (audit CQ-14: the
code is annotated, but nothing checked the annotations).

mypy runs with the settings in ``pyproject.toml`` (``[tool.mypy]``). The
errors it found when the check began are counted per file and error code
in ``compliance/type_check_baseline.json``. The check fails when a count
goes up (a new error) or down (an error fixed: then write the baseline
again, so it only shrinks).

Usage::

    python compliance/tools/type_check.py [--write-baseline]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT.parent
BASELINE = ROOT / "type_check_baseline.json"
MYPY_VERSION = "2.4.1"  # the version CI installs (.github/workflows/spacemissionstudio.yml)
_ERROR = re.compile(r"^(?P<file>[^:\s]+\.py):\d+(?::\d+)?: error: .*\[(?P<code>[a-z0-9-]+)\]$")


def run_mypy(timeout_s: float = 600.0) -> str:
    """mypy's output for the files ``pyproject.toml`` names, from the
    tool's folder."""
    done = subprocess.run([sys.executable, "-m", "mypy", "--no-pretty", "--no-error-summary"], cwd=TOOL,
                          capture_output=True, text=True, timeout=timeout_s)
    if done.returncode not in (0, 1):  # 1: errors found; 2: mypy itself failed
        raise RuntimeError(f"mypy did not run (exit {done.returncode}):\n{done.stdout}{done.stderr}")
    return done.stdout


def counts(output: str) -> dict[str, int]:
    """``{"file [code]": number of errors}`` from mypy's output (paths with
    forward slashes)."""
    found: Counter[str] = Counter()
    for line in output.splitlines():
        match = _ERROR.match(line.strip())
        if match:
            found[f"{match['file'].replace(chr(92), '/')} [{match['code']}]"] += 1
    return dict(sorted(found.items()))


def findings(current: dict[str, int], baseline: dict[str, int]) -> list[str]:
    """One message per file and code whose count differs from the
    baseline: more errors (new ones to fix) or fewer (write the baseline
    again)."""
    found = []
    for key in sorted(set(current) | set(baseline)):
        now, before = current.get(key, 0), baseline.get(key, 0)
        if now > before:
            found.append(f"{key}: {now} type error(s), {before} in {BASELINE.name}: fix the new one(s)")
        elif now < before:
            found.append(f"{key}: {now} type error(s), {before} in {BASELINE.name}: fewer, write the baseline "
                         "again (type_check.py --write-baseline)")
    return found


def read_baseline(path: Path = BASELINE) -> dict[str, int]:
    """The error counts allowed per file and code."""
    return json.loads(path.read_text(encoding="utf-8"))["errors"]


def write_baseline(current: dict[str, int], path: Path = BASELINE) -> None:
    """Write ``current`` as the baseline."""
    path.write_text(json.dumps({
        "note": f"mypy {MYPY_VERSION} errors in schema/ and engine/ per file and error code when the type check "
                "began (audit CQ-14); written by compliance/tools/type_check.py --write-baseline. The counts only "
                "go down: the check fails for a new error and for a fixed one until the baseline is written again.",
        "total": sum(current.values()), "errors": current}, indent=1) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write-baseline", action="store_true", help=f"write today's errors to {BASELINE.name}")
    args = parser.parse_args(argv)
    current = counts(run_mypy())
    if args.write_baseline:
        write_baseline(current)
        print(f"wrote {BASELINE.name}: {sum(current.values())} error(s) in {len(current)} file/code pair(s)")
        return 0
    problems = findings(current, read_baseline())
    for message in problems:
        print(message, file=sys.stderr)
    print(f"type check: {sum(current.values())} known error(s), {len(problems)} change(s) against the baseline")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
