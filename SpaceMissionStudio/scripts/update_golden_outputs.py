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
"""Compare or rewrite the regression baseline in ``tests/golden/``
(``tests/golden_capture.py``).

    python scripts/update_golden_outputs.py              # compare every template, write nothing
    python scripts/update_golden_outputs.py --write      # rewrite every fingerprint
    python scripts/update_golden_outputs.py 01_two_body  # only templates whose name starts so

The long cases (``golden_capture.LONG_SPANS``, in ``tests/golden/long/``)
are compared and written with their templates.

Rewrite only for a change that is meant: each number that changes needs an
entry in ``docs/changes.md`` with its before and after values. The comparison
printed before writing lists them.
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import golden_capture  # noqa: E402 -- after the path above


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("only", nargs="*", help="template name prefixes (default: all)")
    parser.add_argument("--write", action="store_true", help="rewrite the stored fingerprints")
    args = parser.parse_args(argv)
    paths = [p for p in golden_capture.template_paths() if not args.only or any(p.stem.startswith(o) for o in args.only)]
    cases = [(path, golden_capture.GOLDEN, golden_capture.SPAN_DAYS) for path in paths]
    cases += [(path, golden_capture.LONG_GOLDEN, golden_capture.LONG_SPANS[path.stem]) for path in paths
              if path.stem in golden_capture.LONG_SPANS]
    changed = 0
    for path, folder, span_days in cases:
        started = time.perf_counter()
        actual = golden_capture.capture(path, span_days)
        stored = folder / f"{path.stem}.json"
        problems = (golden_capture.compare(json.loads(stored.read_text(encoding="utf-8")), actual)
                    if stored.exists() else ["no stored fingerprint"])
        label = path.stem if folder == golden_capture.GOLDEN else f"{path.stem} ({span_days:g} days)"
        print(f"{label}: {len(problems)} difference(s), {time.perf_counter() - started:.1f} s")
        for problem in problems[:20]:
            print(f"    {problem}")
        if len(problems) > 20:
            print(f"    ... and {len(problems) - 20} more")
        changed += bool(problems)
        if args.write:
            folder.mkdir(parents=True, exist_ok=True)
            stored.write_text(json.dumps(actual, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{changed} of {len(cases)} fingerprint(s) differ" + (" (rewritten)" if args.write else ""))
    return 1 if changed and not args.write else 0


if __name__ == "__main__":
    sys.exit(main())
