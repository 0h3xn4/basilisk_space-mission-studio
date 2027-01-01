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
"""The files that the app writes for the cases FIL-01 to FIL-03, for other
programs to read (``compliance/validation/external/file_refs.py``).

    python app_files.py <folder>"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from external_cases import CONTROLLED, FILES, PARTS  # noqa: E402

CREATED = datetime(2026, 1, 1)


def messages() -> dict[str, str]:
    """An OPM, an OMM, an OEM and an AEM."""
    from spacemissionstudio.engine import ccsds_adm, ccsds_odm
    from spacemissionstudio.engine.attitude import mrp_to_dcm

    start = datetime.fromisoformat(FILES["epoch_utc"])
    epochs = [start + timedelta(seconds=k * FILES["step_s"]) for k in range(len(FILES["r_km"]))]
    both = {"object_name": FILES["name"], "object_id": FILES["id"]}
    orbit = {**both, "center_name": "EARTH", "ref_frame": "EME2000", "time_system": "UTC"}
    return {"state.opm": ccsds_odm.write_opm(
                **orbit, epoch=start, r_km=FILES["r_km"][0], v_km_s=FILES["v_km_s"][0], gm_km3_s2=398600.436,
                mass_kg=FILES["mass_kg"], drag_area_m2=FILES["drag"][0], drag_coeff=FILES["drag"][1],
                srp_area_m2=FILES["srp"][0], srp_coeff=FILES["srp"][1], creation=CREATED),
            "elements.omm": ccsds_odm.omm_from_tle(*FILES["tle"], FILES["name"], creation=CREATED),
            "path.oem": ccsds_odm.write_oem([{**orbit, "epochs": epochs, "r_km": FILES["r_km"], "v_km_s": FILES["v_km_s"],
                                              "interpolation": "HERMITE", "interpolation_degree": 7}], creation=CREATED),
            "attitude.aem": ccsds_adm.write_aem([{**both, "center_name": "EARTH", "epochs": epochs,
                                                  "dcm_bn": np.array([mrp_to_dcm(np.array(s)) for s in FILES["sigma"]])}],
                                                creation=CREATED)}


def parts():
    """The model of SHP-01, as the app builds it."""
    from spacemissionstudio.model3d import model
    from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

    made = SpacecraftModelConfig(parts=[
        ModelPartConfig(name=name, shape=shape, distribution="shell" if hollow else "solid", mass_kg=weight,
                        dimensions_m=dict(size), position_b_m=list(place), rotation_deg=list(turn), segments=32)
        for name, (shape, hollow, weight, size, place, turn) in PARTS.items()])
    return made, model.derive(made)


def packets() -> tuple[str, bytes, list]:
    """The description (XTCE) of the flight software of a turn with four wheels, its packets, and their values."""
    from test_external_attitude import controlled

    from spacemissionstudio.fsw_export.capture import capture
    from spacemissionstudio.fsw_export.machine_icd import icd_xtce
    from spacemissionstudio.fsw_export.model import decode
    from spacemissionstudio.fsw_export.packets import packets as described

    taken = capture(controlled(CONTROLLED["wheels"]), "sat-1", steps=3)
    data, values = b"", []
    for packet in described(taken):
        layout = taken.message_types[packet.port.message_type].layout
        for k, time_ns in enumerate(taken.times_ns):
            trace = (taken.input_trace if packet.group == "inputs" else taken.output_trace)[k]
            payload = trace.get(packet.port.name) or next((v for key, v in trace.items() if key.endswith(packet.port.name)), None)
            raw = bytes.fromhex(payload) if payload else None
            data += packet.encode(time_ns, raw, k)
            values.append([packet.apid, time_ns, decode(layout, raw) if raw else None])
    return icd_xtce(taken), data, values


def write(folder: Path) -> None:
    from spacemissionstudio.model3d import mesh_files
    from spacemissionstudio.model3d.obj_io import ObjGroup

    folder.mkdir(parents=True, exist_ok=True)
    for name, text in messages().items():
        (folder / name).write_text(text, encoding="utf-8")
    groups = [ObjGroup(part.name, part.mesh, part.color) for part in parts()[1].parts]
    for name in ("parts.obj", "parts.glb"):
        mesh_files.write_mesh(folder / name, groups)
    description, data, values = packets()
    (folder / "packets.xtce.xml").write_text(description, encoding="utf-8")
    (folder / "packets.bin").write_bytes(data)
    print(json.dumps(values, default=lambda x: np.asarray(x).tolist())[:1500])


if __name__ == "__main__":
    write(Path(sys.argv[1]))
