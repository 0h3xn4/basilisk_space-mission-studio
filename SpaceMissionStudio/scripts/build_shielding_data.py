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
"""Write NIST's depth-dose tables of SHIELDOSE-2 into
``spacemissionstudio/data/radiation/`` (decision DOSE-2).

    python scripts/build_shielding_data.py spacepy-0.8.0.tar.gz

The tables are the numbers of NIST's two data files PROTBAS2.DAT and
ELBRBAS2.DAT (S. M. Seltzer, NISTIR 5477, 1994). The files themselves are
not online; the IRBEM library carries their numbers as Fortran ``DATA``
statements, and the source package of SpacePy on PyPI
(https://pypi.org/project/spacepy/0.8.0/) contains IRBEM. This script
takes the numbers, and nothing else, from that one file of the archive,
which is read in memory and never run.

It writes them back in the order in which NIST's program reads its files
(the ``READ`` statements, kept as comments in IRBEM's shieldose2.f): a
title, the array sizes, then the arrays, each starting on a new line. No
number changes. NIST's program adds a 34th depth to the electron dose by
itself, at which the dose is nearly nothing; IRBEM has it in the numbers,
NIST's file and this one do not.

**One known error of NIST's file is corrected**, as IRBEM did (June 2013,
found by D. Heynderickx) and as NASA/TM-20230010640, section 7.1.4, says it
must be: for every material but aluminium, NIST's file has the two
bremsstrahlung tables (thick slab, finite slab) in each other's place.
IRBEM's statements carry the right index, and this script goes by the
index."""

from __future__ import annotations

import re
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spacemissionstudio.hashing import file_sha256  # noqa: E402

ARCHIVE_SHA256 = "4b650a303925d8f9b8b4f93c7d32a3ee099a3d969b50f361a3f6ab824c53508d"
MEMBER = "source/prot_and_elbr_bas2.f"
OUT = ROOT / "spacemissionstudio" / "data" / "radiation"
MATERIALS = 11  # [-] detector materials
PER_LINE = 10  # [-] numbers
_DATA = re.compile(r"DATA \((\w+)\(([^)]*)\),[LM]=1,(\d+)\) /(.*?)/", re.DOTALL)


def data_statements(source: str) -> dict[tuple, list[float]]:
    """``(array, its fixed indices) -> values`` of every DATA statement."""
    found = {}
    for name, subscripts, count, body in _DATA.findall(source):
        fixed = tuple(int(word) for word in subscripts.replace(" ", "").split(",") if word.isdigit())
        values = [float(word.replace("D", "E")) for word in re.findall(r"[-+.\dD]+", body.replace("&", " "))]
        if len(values) != int(count) or (name, *fixed) in found:
            raise ValueError(f"{name}{fixed}: {len(values)} values, expected {count} once")
        found[(name, *fixed)] = values
    return found


def _text(title: str, sizes: list[int], rows: list[list[float]]) -> str:
    lines = [title, " ".join(str(size) for size in sizes)]
    for row in rows:
        lines += [" ".join(f"{value:.4g}" for value in row[i:i + PER_LINE]) for i in range(0, len(row), PER_LINE)]
    return "\n".join(lines) + "\n"


def proton_text(data: dict) -> str:
    """The order of PROTBAS2.DAT."""
    rows = [data[(name,)] for name in ("EP_tab", "RP_tab", "TEPN_tab", "FEPN_tab", "TP_tab", "ZRP_tab")]
    energies = len(data[("TP_tab",)])
    for n in range(1, energies + 1):
        rows += [data[("DALP", n, i)] for i in (1, 2)]
        rows += [data[("DRATP", n, i)] for i in range(1, MATERIALS + 1)]
    sizes = [len(data[(name,)]) for name in ("EP_tab", "TEPN_tab", "TP_tab", "ZRP_tab")]
    return _text("SHIELDOSE PROTON DATA: BASED ON ICRU-49, W & W/O ATTENUATION, PREPARED 6 AUG 93.",
                 [*sizes, MATERIALS], rows)


def electron_text(data: dict) -> str:
    """The order of ELBRBAS2.DAT."""
    depths = len(data[("BS_tab",)]) - 1  # the last is set by NIST's program, not read
    rows = [data[(name,)] for name in ("EE_tab", "RE_tab", "YE_tab", "TE_tab", "AR_tab", "RS_tab")]
    rows += [data[("BS_tab",)][:depths], data[("ZRE_tab",)], data[("ZS_tab",)], data[("ZB_tab",)]]
    for n in range(1, len(data[("TE_tab",)]) + 1):
        rows += [data[("DALE_tab", n)][:depths], data[("DALB_tab", n)]]
        for i in range(1, MATERIALS + 1):
            for m in (1, 2):
                rows += [data[("DRATE", n, i, m)], data[("DRATB", n, i, m)]]
    sizes = [len(data[("EE_tab",)]), len(data[("TE_tab",)]), depths,
             *(len(data[(name,)]) for name in ("ZRE_tab", "ZS_tab", "ZB_tab"))]
    return _text("SHIELDOSE ELECTRON & BREMS DATA: FROM ETRAN CALCS, PREPARED 23 JUN 93.", [*sizes, MATERIALS], rows)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    if file_sha256(Path(argv[0])) != ARCHIVE_SHA256:
        print(f"ERROR: {argv[0]} is not the file this script knows (SHA-256 differs)", file=sys.stderr)
        return 1
    with tarfile.open(argv[0]) as archive:
        member = next(m for m in archive if m.isfile() and m.name.endswith(MEMBER))
        source = archive.extractfile(member).read().decode("ascii")
    data = data_statements(source)
    for name, text in (("protbas2.txt", proton_text(data)), ("elbrbas2.txt", electron_text(data))):
        (OUT / name).write_text(text, encoding="ascii", newline="\n")
        print(f"{name}: {len(text)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
