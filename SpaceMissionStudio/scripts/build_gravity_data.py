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
"""Write the gravity fields in ``spacemissionstudio/data/gravity/`` (LIM-1,
decision GF-1): the Moon, Venus, Mercury and Jupiter, in the comma-separated
format that Basilisk's ``loadGravFromFileToList`` reads.

    python scripts/build_gravity_data.py GMAT_FOLDER JUPITER_COMMENTS MERCURY_TABLE

``GMAT_FOLDER`` is GMAT's source tree (https://github.com/0h3xn4/GMAT_forked),
which has the fields of the Moon and Venus as COF files.
``JUPITER_COMMENTS`` is the comment file of NAIF's Jupiter satellite
ephemeris,
https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/satellites/jup365.cmt.
``MERCURY_TABLE`` is the table of HgM008 in NASA's Planetary Data System,
https://pds-geosciences.wustl.edu/messenger/mess-h-rss_mla-5-sdp-v1/messrs_1001/data/shadr/ggmes_100v08_sha.tab.

The Moon, Venus and Mercury: each number is copied as text, and the terms
above the degree kept are left out. Mercury's radius and GM are written in m
and m^3/s^2. Jupiter: the kernel's unnormalised J2 to J10 are divided by
``-sqrt(2n + 1)``."""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spacemissionstudio.hashing import file_sha256  # noqa: E402

OUT = ROOT / "spacemissionstudio" / "data" / "gravity"
#: The file written: (the COF file under GMAT_FOLDER, its SHA-256, the degree and order kept).
COF_FILES = {
    "grgm900c.txt": ("application/data/gravity/luna/grgm900c.cof",
                     "f80c5a30f8aa0c67bcefb6a0ad00ac6a06c8d5a71bee4465d72a50b1b7c16e46", 180),
    "mgnp180u.txt": ("application/data/gravity/venus/MGNP180U.cof",
                     "29f09ed492961277befa9bfb99e5d5e7d09b39aceb7ad7c86bbb13ae92b983c1", 70),
}
JUPITER_SHA256 = "3c851a4b5d1223e155320e7f63558ebcc81908c8f68fb1c7b43985a69663e08a"
MERCURY_SHA256 = "f81b33663ced0c6e05c775aa2d8c6c8eb99c41a20d4063d240fed536e45058fd"


def table(radius_m: str, gm_m3_s2: str, degree: int, terms) -> str:
    """The text of a field file: the header (radius [m], GM [m^3/s^2], its
    uncertainty (not used), degree, order, 1 for normalised coefficients,
    reference longitude and latitude), then ``degree, order, C, S``."""
    rows = [f"{radius_m}, {gm_m3_s2}, 0.0, {degree}, {degree}, 1, 0.0, 0.0"]
    rows += [f"{n}, {m}, {c}, {s}" for n, m, c, s in terms]
    return "\n".join(rows) + "\n"


def from_cof(text: str, degree: int) -> str:
    """The terms of a COF file up to ``degree``. The columns are fixed: an
    S may follow its C without a space, and a zonal term may have no S."""
    radius = gm = ""
    terms = []
    for line in text.splitlines():
        if line.startswith("POTFIELD"):
            gm, radius = line[17:38].strip(), line[38:59].strip()
        elif line.startswith("RECOEF"):
            n, m = int(line[8:11]), int(line[11:14])
            if n <= degree:
                terms.append((n, m, line[17:38].strip(), line[38:59].strip() or "0.0"))
    if not radius or len(terms) != (degree + 1) * (degree + 2) // 2 - 3:
        raise ValueError("the header or a term is missing")
    return table(radius, gm, degree, terms)


def from_jupiter_comments(text: str) -> str:
    """Jupiter's zonal terms J2 to J10 (``J502`` to ``J510``), its GM
    (the row of body 599) and their reference radius (``RADIUS``) in the
    comments' first tables."""
    def constant(name: str) -> float:
        return float(re.search(rf"\b{name}\s+(-?\d\.\d+E[+-]\d+)", text).group(1))

    terms = [(n, 0, f"{-constant(f'J5{n:02d}') / math.sqrt(2 * n + 1):.15e}", "0.0") for n in range(2, 11)]
    return table(f"{constant('RADIUS') * 1e3:.1f}", f"{constant('Jupiter    599') * 1e9:.15e}", 10, terms)


def from_pds_table(text: str) -> str:
    """All terms from degree 2 of a table of spherical harmonics of the
    Planetary Data System (SHADR): a header with the radius [km], the GM
    [km^3/s^2] and the degree, then ``degree, order, C, S`` and their
    uncertainties, which are left out."""
    header, *lines = text.splitlines()
    radius_km, gm_km3_s2, _, degree = (float(value) for value in header.split(",")[:4])
    terms = [(int(n), int(m), c, s) for n, m, c, s in
             ([value.strip() for value in line.split(",")[:4]] for line in lines if line.strip()) if int(n) >= 2]
    if len(terms) != (degree + 1) * (degree + 2) // 2 - 3:
        raise ValueError("a term is missing")
    return table(f"{radius_km * 1e3:.1f}", f"{gm_km3_s2 * 1e9:.13e}", int(degree), terms)


def _known(path: Path, sha256: str) -> Path:
    if file_sha256(path) != sha256:
        raise ValueError(f"{path} is not the file this script knows (SHA-256 differs)")
    return path


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    fields = {name: from_cof(_known(Path(argv[0]) / source, sha256).read_text(encoding="ascii"), degree)
              for name, (source, sha256, degree) in COF_FILES.items()}
    fields["jup365.txt"] = from_jupiter_comments(_known(Path(argv[1]), JUPITER_SHA256).read_text(encoding="ascii"))
    fields["hgm008.txt"] = from_pds_table(_known(Path(argv[2]), MERCURY_SHA256).read_text(encoding="ascii"))
    for name, text in fields.items():
        (OUT / name).write_text(text, encoding="ascii", newline="\n")
        print(f"{name}: {len(text.splitlines()) - 1} terms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
