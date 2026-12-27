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
"""Check that an installed app gives the results recorded for its version.

Run it with the package's own Python (``-I``)::

    python -I packaging/check_installed_results.py <release>/SpaceMissionStudio

It runs every template of the installed app and compares it with the
fingerprint that the tests of that release keep (``tests/golden/``), by the
rules of this checkout's ``tests/golden_capture.py``. So a setup program
that is built after its release gives the numbers of the release, not those
of a later version (decision WIN-8). The package leaves some data out
(audit 2026-12 Q-02). The space weather then comes from the release's
files, as for the records. The support data must be in Basilisk's cache.

Exit status 0 when every template gives its recorded results, else 1.
"""

import argparse
import concurrent.futures
import json
import os
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1] / "tests"


def pairs(templates: Path, golden: Path) -> tuple[list[tuple[Path, Path]], list[str]]:
    """Each installed template with its record, and what has no partner."""
    installed = {path.name: path for path in templates.glob("*.json")}
    recorded = {path.name: path for path in golden.glob("*.json")}
    unmatched = [f"{name}: no record in {golden}" for name in sorted(set(installed) - set(recorded))]
    unmatched += [f"{name}: recorded, but not in the package" for name in sorted(set(recorded) - set(installed))]
    if not installed:
        unmatched.append(f"no template in {templates}")
    return [(installed[name], recorded[name]) for name in sorted(set(installed) & set(recorded))], unmatched


def use_space_weather_of(release: Path) -> None:
    """The app reads the space weather that the records were made with."""
    from spacemissionstudio.engine import spaceweather

    folder = release / "spacemissionstudio" / "data" / "spaceweather"
    for name in ("BUNDLED_DATA_PATH", "MSFC_BUNDLED_PATH"):
        path = folder / getattr(spaceweather, name).name
        if not path.is_file():
            raise FileNotFoundError(path)
        setattr(spaceweather, name, path)


def differences(template: Path, record: Path, release: Path) -> list[str]:
    """What the installed app gives otherwise than ``record``."""
    sys.path.insert(0, str(TESTS))
    import golden_capture

    use_space_weather_of(release)
    golden = json.loads(record.read_text(encoding="utf-8"))
    try:
        return golden_capture.compare(golden, golden_capture.capture(template))
    except Exception as error:  # one template that stops must not hide the others
        return [f"{type(error).__name__}: {error}"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("release", type=Path, help="the SpaceMissionStudio folder of the release's sources")
    parser.add_argument("--jobs", type=int, default=os.cpu_count(), help="templates to run at a time")
    parser.add_argument("--only", action="append", help="the name of a template file; may be given again")
    args = parser.parse_args()
    import spacemissionstudio

    package = Path(spacemissionstudio.__file__).parent
    print(f"SpaceMissionStudio {spacemissionstudio.__version__} in {package}", flush=True)
    work, unmatched = pairs(package / "scenarios" / "templates", args.release / "tests" / "golden")
    if args.only:
        work = [pair for pair in work if pair[0].name in args.only]
    failed = len(unmatched)
    print("\n".join(unmatched), end="\n" if unmatched else "")
    with concurrent.futures.ProcessPoolExecutor(args.jobs) as pool:
        runs = {pool.submit(differences, *pair, args.release): pair[0].name for pair in work}
        for run in concurrent.futures.as_completed(runs):
            found = run.result()
            failed += bool(found)
            print(f"{'DIFFERENT' if found else 'as recorded'}: {runs[run]}", *found[:20], sep="\n  ", flush=True)
    print(f"{len(work)} templates compared, {failed} problem(s)")
    return 1 if failed or not work else 0


if __name__ == "__main__":
    sys.exit(main())
