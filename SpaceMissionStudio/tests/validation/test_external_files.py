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
"""The 3D model's mass and shading against MuJoCo and VTK, and the files that
the app writes as other programs read them."""

from datetime import datetime

import numpy as np
import pytest
from app_files import messages, packets, parts
from external_cases import FILES, GROUPS, PARTS, VIEW
from external_check import DATA, agrees, reference, worst

from spacemissionstudio.engine import ccsds_adm, ccsds_odm
from spacemissionstudio.engine.attitude import mrp_to_dcm
from spacemissionstudio.model3d import mesh_files, raycast
from spacemissionstudio.model3d.obj_io import ObjGroup

FOLDER = DATA / "files"


@pytest.fixture(scope="module")
def model():
    return parts()


def same_mass(where, found, theirs):
    agrees(where, "mass", abs(found.mass_kg - theirs["mass_kg"]), 1e-9, "kg")
    agrees(where, "center of mass", worst([found.center_of_mass_m], [theirs["center_m"]]), 1e-5, "m")
    agrees(where, "inertia, of the largest",
           worst(np.ravel(found.inertia_kg_m2), np.ravel(theirs["inertia_kg_m2"]), relative=True), 1e-4, "-")


def test_the_mass_properties_of_the_parts_match_mujoco(model):
    """SHP-01."""
    same_mass("SHP-01 parts put together", model[1].computed, reference("mujoco_mass")["results"])


def test_the_mass_properties_of_groups_on_a_joint_match_mujoco():
    """SHP-03: a hollow box, prisms with other numbers of sides, groups in groups, a turned joint, and a part that is only
    drawn."""
    from spacemissionstudio.model3d import model
    from spacemissionstudio.schema.model import ModelGroupConfig, ModelJointConfig, ModelPartConfig, SpacecraftModelConfig

    made = SpacecraftModelConfig(
        groups=[ModelGroupConfig(name, list(place), list(turn), parent) for name, (place, turn, parent) in GROUPS["groups"].items()],
        joints=[ModelJointConfig(name="hinge", **{k: list(v) if isinstance(v, tuple) else v for k, v in GROUPS["joint"].items()})],
        parts=[ModelPartConfig(name=name, shape=shape, distribution="shell" if hollow else "solid", mass_kg=weight,
                               dimensions_m=dict(size), position_b_m=list(place), rotation_deg=list(turn), group=group,
                               counts_toward_mass=name not in GROUPS["left_out"], **({"sides": sides} if sides else {}))
               for name, (shape, hollow, weight, size, place, turn, sides, group) in GROUPS["parts"].items()])
    same_mass("SHP-03 groups on a joint", model.derive(made).computed, reference("mujoco_groups")["results"])


def test_what_a_ray_meets_matches_vtk(model):
    """SHP-02."""
    theirs, title = reference("vtk_rays")["results"], "SHP-02 rays and shadows"
    rows = np.array(theirs["rows"])
    scene = raycast.scene_from_model(*model)
    distance, which = scene.nearest(np.broadcast_to(VIEW["place_m"], rows[:, :3].shape), rows[:, :3])
    numbers = [list(PARTS).index(scene.names[k]) if k >= 0 else -1 for k in which]
    agrees(title, "rays that meet another part", np.sum(numbers != rows[:, 4]), 0, "rays")
    hit = rows[:, 4] >= 0
    agrees(title, "distance to the part", worst(distance[hit], rows[hit, 3]), 1e-3, "m")
    cone = scene.cone_blockage(VIEW["place_m"], VIEW["toward"], np.radians(VIEW["half_angle_deg"]), samples=4096)
    agrees(title, "hidden share of a cone of view", abs(cone.fraction - theirs["hidden"]), 0.005, "-")
    top = scene.face_shading("bus", "+z", VIEW["sun"], samples=4096)
    agrees(title, "shaded share of the top of the bus", abs(top.shaded_fraction - theirs["shaded"]), 0.005, "-")
    # The app makes cylinders, cones and spheres of flat faces.
    areas = model[1].projected_areas_m2()
    agrees(title, "area toward each side, of the largest",
           worst([areas[name] for name in theirs["area_m2"]], list(theirs["area_m2"].values()), relative=True), 0.03, "-")


def test_orekit_and_others_read_the_orbit_and_attitude_messages():
    """FIL-01 and FIL-02."""
    for name, text in messages().items():
        assert (FOLDER / name).read_text(encoding="utf-8") == text, f"{name}: write the files again (app_files.py)"
    orekit, states = reference("orekit_files")["results"], reference("oem_states")["results"]["states"]
    meters = np.hstack([np.array(FILES["r_km"]), np.array(FILES["v_km_s"])]) * 1e3

    def late(rows) -> float:
        start = datetime.fromisoformat(FILES["epoch_utc"])
        return max(abs((datetime.fromisoformat(row[0]) - start).total_seconds() - k * FILES["step_s"])
                   for k, row in enumerate(rows))

    title = "FIL-01 messages written by the app, read by Orekit"
    opm = orekit["opm"]
    agrees(title, "times", max(late([opm["state"]]), late(orekit["oem"]), late(orekit["aem"])), 1e-6, "s")
    agrees(title, "state of the OPM", worst(opm["state"][1:], meters[0]), 1e-5, "m, m/s")
    agrees(title, "mass, areas and coefficients of the OPM",
           worst([opm["mass_kg"], *opm["drag"], *opm["srp"]], [FILES["mass_kg"], *FILES["drag"], *FILES["srp"]]),
           1e-9, "kg, m2, -")
    assert (opm["name"], opm["id"], opm["frame"]) == (FILES["name"], FILES["id"], "EME2000")
    agrees(title, "states of the OEM", worst(np.ravel([row[1:] for row in orekit["oem"]]), np.ravel(meters)), 1e-3, "m, m/s")
    turns = np.array([mrp_to_dcm(np.array(s)) for s in FILES["sigma"]])
    theirs = np.array([row[1:] for row in orekit["aem"]]).reshape(-1, 3, 3).transpose(0, 2, 1)
    agrees(title, "attitudes of the AEM, as direction cosines", worst(np.ravel(theirs), np.ravel(turns)), 1e-10, "-")
    agrees("FIL-01 messages written by the app, read by oem", "states of the OEM",
           worst(np.ravel([row[1:] for row in states]) * 1e3, np.ravel(meters)), 1e-3, "m, m/s")
    # The OMM: what python-sgp4 makes of the same two lines, and the lines that Orekit makes of the app's OMM.
    message, _ = ccsds_odm.read_checked(messages()["elements.omm"])
    theirs = reference("sgp4_omm")["results"]
    numbers = {key: value for key, value in theirs.items() if not isinstance(value, str)}
    agrees("FIL-02 OMM written by the app", "numbers, against python-sgp4's",
           worst([message.number(key) for key in numbers], list(numbers.values())), 1e-9, "-")
    words = [key for key, value in theirs.items() if isinstance(value, str) and message.get(key) != value]
    agrees("FIL-02 OMM written by the app", "words that differ from python-sgp4's", len(words), 0, "words")
    # Orekit halves the drag term of an OMM and of the lines it makes (columns 34 to 43); SGP4 does not use it.
    ours, theirs = [list(line[:68]) for line in FILES["tle"]], [list(line[:68]) for line in orekit["omm"]]
    ours[0][33:43] = theirs[0][33:43] = " "
    agrees("FIL-02 OMM written by the app", "characters that differ in the lines Orekit makes",
           sum(a != b for x, y in zip(ours, theirs, strict=True) for a, b in zip(x, y, strict=True)), 0, "characters")


def test_the_app_reads_the_messages_that_orekit_writes():
    """FIL-01 and FIL-02, the other way."""
    title = "FIL-01 messages written by Orekit, read by the app"
    read = lambda name: (FOLDER / f"orekit-{name}").read_text(encoding="utf-8")  # noqa: E731
    orbit, epoch, _ = ccsds_odm.orbit_ic_from_odm(read("state.opm"), "earth")
    agrees(title, "state of the OPM",
           worst([*orbit.position_km, *orbit.velocity_km_s], [*FILES["r_km"][0], *FILES["v_km_s"][0]]), 1e-9, "km, km/s")
    agrees(title, "time of the OPM", abs((epoch.replace(tzinfo=None) - datetime.fromisoformat(FILES["epoch_utc"]))
                                        .total_seconds()), 1e-6, "s")
    lines, _, _ = ccsds_odm.orbit_ic_from_odm(read("elements.omm"), "earth")
    agrees("FIL-02 OMM written by Orekit, read by the app", "characters that differ in the second line",
           sum(a != b for a, b in zip(lines.tle_line2[:68], FILES["tle"][1][:68], strict=True)), 0, "characters")
    message = ccsds_adm.read(read("attitude.aem"))
    turns = np.array([mrp_to_dcm(np.array(s)) for s in FILES["sigma"]])
    agrees(title, "attitudes of the AEM, as direction cosines",
           worst(np.ravel(message.segments[0].dcm_bn), np.ravel(turns)), 1e-10, "-")


def test_space_packet_parser_reads_the_packets_by_their_description():
    """FIL-03."""
    description, data, values = packets()
    assert (FOLDER / "packets.xtce.xml").read_text(encoding="utf-8") == description
    read, title = reference("xtce_packets")["results"], "FIL-03 flight software packets"
    agrees(title, "packets found less packets sent", abs(len(read["packets"]) - len(values)), 0, "packets")
    difference, count = 0.0, 0
    for (number, _, time_ns, theirs), (apid, when, ours) in zip(read["packets"], values, strict=True):
        assert (number, time_ns) == (apid, when)
        assert theirs[0] == (ours is not None)
        for name, value in zip(read["names"][str(number)][1:], theirs[1:], strict=True):
            found = ours or {}
            field, *places = name.split("__", 1)[1].rsplit("_", 0)
            for key in sorted(found, key=len, reverse=True):
                if field == key or field.startswith(f"{key}_"):
                    wanted = found[key]
                    for place in filter(None, field[len(key):].split("_")):
                        wanted = wanted[int(place)]
                    difference, count = max(difference, abs(float(wanted) - value)), count + 1
                    break
            else:
                assert ours is None, name
    assert count == sum(len(theirs) - 1 for _, _, _, theirs in read['packets'] if theirs[0]) and len(data) == (FOLDER / "packets.bin").stat().st_size and not places
    agrees(title, f"{count} values", difference, 1e-9, "-")


@pytest.mark.parametrize("name", ["parts.glb", "parts.obj"])
def test_vtk_reads_the_model_files(model, name, tmp_path):
    """FIL-04."""
    built = model[1].parts
    mesh_files.write_mesh(tmp_path / name, [ObjGroup(part.name, part.mesh, part.color) for part in built])
    # The last digit of a sine differs between Linux and Windows, so the numbers are compared and not the bytes.
    ours, kept = (mesh_files.read_mesh(folder / name).groups for folder in (tmp_path, FOLDER))
    assert [group.name for group in ours] == [group.name for group in kept], "write the files again (app_files.py)"
    for new, old in zip(ours, kept, strict=True):
        assert np.array_equal(new.mesh.triangles, old.mesh.triangles), "write the files again (app_files.py)"
        assert np.allclose(new.mesh.vertices, old.mesh.vertices, rtol=0.0, atol=1e-8), "write the files again (app_files.py)"  # [m]
    rows = np.array(reference("vtk_model")["results"][name])
    meshes = [(np.asarray(part.mesh.vertices), np.asarray(part.mesh.triangles)) for part in built]

    def volume(points, triangles) -> float:
        a, b, c = (points[triangles[:, k]] for k in range(3))
        return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0

    def box(points) -> np.ndarray:
        return np.ravel(np.column_stack([points.min(axis=0), points.max(axis=0)]))

    if name.endswith("glb"):  # a part at a time, with y up
        boxes = [box(points[:, [0, 2, 1]] * [1.0, 1.0, -1.0]) for points, _ in meshes]
        volumes = [volume(*mesh) for mesh in meshes]
    else:  # VTK puts the parts of an OBJ file together
        boxes, volumes = [box(np.concatenate([points for points, _ in meshes]))], [sum(volume(*mesh) for mesh in meshes)]
    agrees(f"FIL-04 {name}", "boxes around the parts", worst(np.ravel(rows[:, :6]), np.ravel(boxes)), 1e-6, "m")
    agrees(f"FIL-04 {name}", "volumes of the parts", worst(rows[:, 7], volumes), 1e-6, "m3")
