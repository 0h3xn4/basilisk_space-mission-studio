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
"""Run the wheel reference firmware twice in the wheel bench, built for this
computer and on the emulated board, and compare every series (README.md).

Usage, from SpaceMissionStudio/ after ``make -C docs/developer/renode-trial``::

    python docs/developer/renode-trial/compare.py --renode ~/renode/renode [--seconds 2]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from spacemissionstudio.fil.bench import BenchResult, BenchSetup, run_bench
from spacemissionstudio.fil.build import build
from spacemissionstudio.fil.compilers import find_compilers
from spacemissionstudio.fil.device_build import device_spec
from spacemissionstudio.fil.flags import FlagOptions
from spacemissionstudio.fil.guard import Limits
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.schema import load_scenario

HERE = Path(__file__).resolve().parent
TOOL = HERE.parents[2]
FIRMWARE = TOOL / "tests" / "data" / "fil" / "rw_reference" / "rw_firmware.c"
TEMPLATE = TOOL / "spacemissionstudio" / "scenarios" / "templates" / "07_attitude_pointing_with_adcs_hardware.json"
WHEEL, RATE_NS = "rw-1", 10_000_000  # the names and rate that generate.py gives the board's program; [ns] 100 Hz
TIMES = ("step_time_us", "round_trip_us")  # measured, not computed: they differ


def _native_program(folder: Path) -> Path:
    source = folder / "src"
    source.mkdir()
    shutil.copy(FIRMWARE, source)
    libraries = () if sys.platform == "win32" else ("m",)
    spec = device_spec(source, get("reaction_wheel", 1), (FIRMWARE.name,), options=FlagOptions(libraries=libraries),
                       device=WHEEL, rate_ns=RATE_NS)
    made = build(spec, find_compilers(chosen="").selected, folder / "builds")
    if not made.succeeded:
        raise SystemExit(made.error)
    return next(p for p in (folder / "builds").rglob("fil_host*") if p.is_file() and p.suffix in ("", ".exe"))


def _run(program: Path, limits: Limits, seconds: float) -> BenchResult:
    wheel = next(a for a in load_scenario(TEMPLATE).spacecraft[0].actuators if a.name == WHEEL)

    def commands(t: float) -> dict:  # [s] a torque, then its reverse
        return {"cmd_mode": 1, "cmd_torque_Nm": 0.02 if t < seconds / 2.0 else -0.02, "bus_voltage_V": 28.0,
                "temperature_degC": 20.0}

    start = time.perf_counter()
    result = run_bench(BenchSetup(program=program, interface=get("reaction_wheel", 1), wheel=wheel, device=WHEEL,
                                  rate_ns=RATE_NS, duration_s=seconds, commands=commands, limits=limits,
                                  step_timeout_s=30.0, initial_speed_rad_s=10.0))
    if result.error:
        raise SystemExit(f"{program.name}: {result.error}\n{result.program_output}")
    print(f"{program.name}: {result.steps} steps in {time.perf_counter() - start:.1f} s")
    for name in TIMES:
        p50, p99, most = np.nanpercentile(np.asarray(result.series[name], dtype=float), [50, 99, 100])
        print(f"  {name}: median {p50:.3g}, 99 % {p99:.3g}, largest {most:.3g}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--renode", required=True, type=Path, help="the Renode program")
    parser.add_argument("--elf", type=Path, default=HERE / "build" / "board.elf", help="the board's program")
    parser.add_argument("--seconds", type=float, default=2.0, help="length of the case [s]")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        native = _run(_native_program(Path(folder)), Limits(), args.seconds)
        board = Path(folder) / "board"
        board.mkdir()
        for name in ("renode_host.py", "board.repl"):
            shutil.copy(HERE / name, board)
        (board / "renode_host.json").write_text(json.dumps({"renode": str(args.renode.resolve()),
                                                            "elf": str(args.elf.resolve())}), encoding="utf-8")
        # Renode gives the serial ports as sockets, and a firmware program has no network.
        emulated = _run(board / "renode_host.py", Limits(network="allow"), args.seconds)
    different = [name for name in native.series if name not in TIMES
                 and not np.array_equal(np.asarray(native.series[name], dtype=float),
                                        np.asarray(emulated.series[name], dtype=float), equal_nan=True)]
    print(f"{len(native.series) - len(TIMES) - len(different)} series are the same, bit for bit")
    if different:
        print(f"different: {', '.join(different)}")
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
