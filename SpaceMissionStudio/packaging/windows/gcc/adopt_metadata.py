#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
"""Give the GCC build of Basilisk the metadata of the official wheels.

``adopt_metadata.py OUT WHEEL...`` copies each wheel's ``*.dist-info`` beside ``OUT/Basilisk``, writes a
``RECORD`` of the files that this build has, and stops when a module of the official wheel is missing.
"""

import sys
import zipfile
from pathlib import Path

#: Upstream's experimental Rust example modules (off by default in Basilisk's own build): the app uses none.
RUST_EXAMPLES = ("mrpPDRust", "rustModuleTemplate")
#: MuJoCo's own plug-ins, a folder of the Windows wheel only: Basilisk loads none, and the Linux wheel has none.
PLUGINS = "Basilisk/mujoco_plugin/"
#: Of the Visual C++ build only: import libraries, and DLLs (GCC names its own differently).
OTHER_BUILD = (".lib", ".dll")


def adopt(out: Path, wheel: Path) -> list[str]:
    """Write the wheel's metadata into ``out``; return its modules that ``out`` lacks."""
    with zipfile.ZipFile(wheel) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        for name in names:
            if ".dist-info/" in name and not name.endswith(("/RECORD", "/WHEEL", "/DELVEWHEEL")):
                archive.extract(name, out)
    info = out / next(name.split("/")[0] for name in names if ".dist-info/" in name)
    (info / "WHEEL").write_text("Wheel-Version: 1.0\nGenerator: SpaceMissionStudio packaging/windows/gcc\n"
                                "Root-Is-Purelib: false\nTag: cp39-abi3-mingw_x86_64_ucrt_gnu\n", encoding="utf-8")
    wanted = {name for name in names if name.startswith("Basilisk/") and not name.endswith(OTHER_BUILD)
              and not name.startswith(PLUGINS) and not any(example in name for example in RUST_EXAMPLES)}
    built = {path.relative_to(out).as_posix() for path in (out / "Basilisk").rglob("*") if path.is_file()}
    if wheel.name.startswith("bsk_opnav"):
        owned = wanted & built
    else:  # everything but the modules of the bsk-opnav package
        camera = {"camera", "centerRadiusCNN", "houghCircles", "limbFinding", "opNavNative", "load_opnav"}
        owned = {name for name in built if Path(name).stem.lstrip("_").removeprefix("lib") not in camera}
    owned |= {path.relative_to(out).as_posix() for path in info.rglob("*") if path.is_file()}
    record = f"{info.name}/RECORD"
    (info / "RECORD").write_text("".join(f"{name},,\n" for name in sorted(owned | {record})), encoding="utf-8")
    return sorted(wanted - built)


if __name__ == "__main__":
    missing = [name for wheel in sys.argv[2:] for name in adopt(Path(sys.argv[1]), Path(wheel))]
    if missing:
        raise SystemExit(f"{len(missing)} files of the official wheels are not in this build: " + ", ".join(missing[:60]))
