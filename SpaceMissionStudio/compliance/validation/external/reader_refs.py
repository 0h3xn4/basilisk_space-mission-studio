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
"""What other programs read from the files that the app writes
(``tests/validation/app_files.py``): python-sgp4 (MIT) for the orbit mean-
elements message, oem (MIT) for the ephemeris, space_packet_parser
(BSD-3-Clause) for the description of the flight software's packets and the
packets, and VTK (BSD-3-Clause) through PyVista (MIT) for the 3D model.

    python reader_refs.py [--only elements ephemeris packets model]"""

from __future__ import annotations

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

import reference_file

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

MADE_WITH = "reader_refs.py"
FILES = reference_file.DATA / "files"


def elements() -> None:
    """FIL-02: the message that python-sgp4 makes from the same two lines."""
    from sgp4.api import Satrec
    from sgp4.exporter import export_omm

    found = export_omm(Satrec.twoline2rv(*cases.FILES["tle"]), cases.FILES["name"])
    reference_file.write("sgp4_omm", f"python-sgp4 {version('sgp4')}", MADE_WITH, cases.FILES["tle"],
                         {key: value if isinstance(value, str) else float(value) for key, value in found.items()},
                         "the fields of an OMM [the units of the standard]")


def ephemeris() -> None:
    """FIL-01: the OEM as the oem package reads it."""
    from oem import OrbitEphemerisMessage

    message = OrbitEphemerisMessage.open(str(FILES / "path.oem"))
    rows = [[state.epoch.isot, *state.position, *state.velocity] for state in message.states]
    reference_file.write("oem_states", f"oem {version('oem')}", MADE_WITH, cases.FILES, {"states": rows},
                         "times, positions [km], velocities [km/s]")


def packets() -> None:
    """FIL-03: every value of every packet."""
    from space_packet_parser import ccsds_generator, load_xtce

    described, read = load_xtce(FILES / "packets.xtce.xml"), []
    with open(FILES / "packets.bin", "rb") as source:
        for raw in ccsds_generator(source):
            found = described.parse_bytes(raw)
            names = [name for name in found if not name.startswith("CCSDS_")]
            read.append([int(found["CCSDS_APID"]), int(found["CCSDS_SEQUENCE_COUNT"]), int(found["SIMULATION_TIME"]),
                         names[1:], [float(found[name]) for name in names[1:]]])
    names = {str(row[0]): row[3] for row in read}
    reference_file.write("xtce_packets", f"space_packet_parser {version('space_packet_parser')}", MADE_WITH,
                         {"files": ["packets.xtce.xml", "packets.bin"]},
                         {"names": names, "packets": [[*row[:3], row[4]] for row in read]},
                         "packet number (APID), count, time [ns], values in the order of names")


def model() -> None:
    """FIL-04: each part of the 3D model files: the box around it, its surface and its volume."""
    import pyvista as pv

    def parts(block) -> list:
        if isinstance(block, pv.MultiBlock):
            return [found for inner in block for found in parts(inner)]
        return [block] if block is not None and block.n_cells else []

    results = {}
    for name in ("parts.glb", "parts.obj"):
        rows = []
        for part in parts(pv.read(FILES / name)):
            whole = part.extract_surface().triangulate().clean(tolerance=1e-7)
            rows.append([*whole.bounds, whole.area, whole.volume])
        results[name] = rows
    reference_file.write("vtk_model", f"VTK {version('vtk')}", MADE_WITH, cases.PARTS, results,
                         "x, y and z from and to [m], area [m2], volume [m3]")


JOBS = {"elements": elements, "ephemeris": ephemeris, "packets": packets, "model": model}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    for name in parser.parse_args().only:
        JOBS[name]()


if __name__ == "__main__":
    main()
