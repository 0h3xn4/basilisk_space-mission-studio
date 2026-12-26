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
"""Check the installed app's own C compiler (firmware in the loop, slice
FIL-22): run with the installed Python, outside the checkout::

    <installed python> -I packaging/check_bundled_compiler.py tests/data/fil/rw_reference/rw_firmware.c

It finds the bundled zig (``fil.compilers.bundled_zig``), builds the
given reference wheel firmware with it for a wheel of template 07 and
runs cases RW-01 and RW-02 on the bench. It prints the build's time
(the first use: zig builds its C library) and exits with ``fil test``'s
status: 0 when both cases pass.
"""

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: check_bundled_compiler.py REFERENCE_FIRMWARE.c", file=sys.stderr)
        return 2
    from spacemissionstudio import cli
    from spacemissionstudio.fil.compilers import bundled_zig
    from spacemissionstudio.scenarios.catalog import TEMPLATES_DIR

    zig = bundled_zig()
    if zig is None:
        print(f"ERROR: no bundled compiler next to {sys.prefix} (compiler/zig)", file=sys.stderr)
        return 1
    work = Path(tempfile.mkdtemp(prefix="sms-zig-check-"))
    data = json.loads(next(Path(TEMPLATES_DIR).glob("07_*.json")).read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [{
        "id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
        "spacecraft": "sat-1", "devices": ["rw-1"], "source": {"folder": "fw"}}]}
    (work / "fw").mkdir()
    shutil.copy(argv[0], work / "fw" / "rw_firmware.c")
    scenario = work / "wheel.json"
    scenario.write_text(json.dumps(data, indent=1), encoding="utf-8")
    started = time.monotonic()
    status = cli.main(["fil", "build", str(scenario), "--compiler", zig])
    print(f"the bundled compiler {zig}: build status {status} in {time.monotonic() - started:.1f} s")
    if status != 0:
        return status
    return cli.main(["fil", "test", str(scenario), "--compiler", zig, "--case", "RW-01", "--case", "RW-02"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
