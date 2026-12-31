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
"""The 3D View's data: a scene (``engine.scene3d``) as the page's
``MV.load`` and ``MV.append`` take it, and a live run's scene from its
samples. Plain data, no widgets: the live scene's worker (``live_scene``)
and the view (``mission_view_widget``) both use it (audit CQ-04)."""

from __future__ import annotations

from datetime import datetime

import numpy as np

from ..constants import CENTRAL_BODY_EQUATORIAL_RADIUS_KM
from ..engine import live_view, scene3d, scene_segments
from ..schema.epochs import parse_epoch_utc

_ORBIT_CRAFT_FRACTION = 0.04  # [-] in Whole orbit, a spacecraft is drawn this fraction of the scene's half-width
#: The bodies drawn with a map of their own (``assets/mission_view/<picture>_4k.jpg`` and ``_2k.jpg``).
_PICTURES = {"earth": "earth_day", "mercury": "mercury", "venus": "venus", "moon": "moon", "mars barycenter": "mars",
             "jupiter barycenter": "jupiter"}


def _linear(rgb: np.ndarray) -> np.ndarray:
    """sRGB components (0 to 1) to linear light, as WebGL vertex colours take them."""
    rgb = np.asarray(rgb, dtype=float)
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def _rows(array, decimals: int) -> list:
    return np.round(np.asarray(array, dtype=float), decimals).tolist()


def _triangle_runs(part_of_triangle, parts) -> list:
    """``[[start, stop], ...]``: the runs of triangles (by index) whose
    part is one of ``parts`` (a part's triangles are consecutive)."""
    inside = np.isin(np.asarray(part_of_triangle), parts).astype(np.int8)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], inside, [0]])))
    return edges.reshape(-1, 2).tolist()


def turns_payload(craft) -> list:
    """``craft``'s driven solar arrays as the page's ``MV.turnArrays``
    takes them (decision SAD-11, ``engine.scene3d.array_turns``): the
    triangle runs it turns, the hinge [km], the drive's axis, a two-axis
    drive's hinge line, and the angles [deg] per frame (null: the start).
    Then its arms' and booms' segments (decision MB-37): their triangle
    runs, and their turn and shift [km] per frame, or once."""
    return [{"array": turn["array"], "runs": _triangle_runs(craft.part_of_triangle, turn["parts"]),
             "o": _rows(turn["origin_km"], 8), "a": _rows(turn["axis"], 8),
             "h": None if turn["tip_axis"] is None else _rows(turn["tip_axis"], 8),
             "a0": turn["initial_deg"], "t0": turn["initial_tip_deg"],
             "angle": None if turn["angle_deg"] is None else _rows(turn["angle_deg"], 3),
             "tip": None if turn["tip_deg"] is None else _rows(turn["tip_deg"], 3)}
            for turn in craft.turns] + [
                {"segment": segment["segment"], "runs": _triangle_runs(craft.part_of_triangle, segment["parts"]),
                 "pose": _rows(scene_segments.poses_of(segment), 9)} for segment in craft.segments]


def _small_body_radius_km(name: str) -> float:
    """The mean radius of the small body ``name`` [km], or 0: a sphere for a body whose shape is not installed."""
    from ..engine import small_bodies

    body = small_bodies.body(name)
    return 0.0 if body is None else body.mean_radius_m / 1000.0


def _body_shape(scene) -> dict | None:
    """The central body's own shape as a spacecraft's mesh, its edges smooth."""
    if scene.body_shape is None:
        return None
    vertices, triangles = scene.body_shape
    corners = vertices[triangles]
    normals = np.zeros_like(vertices)
    for corner in range(3):  # each corner: the normals of its facets, by their area
        np.add.at(normals, triangles[:, corner], np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]))
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    return {"p": _rows(vertices.ravel(), 5), "n": _rows(normals.ravel(), 4), "t": triangles.ravel().tolist()}


def _fixed(scene, window: slice) -> list | None:
    """The Earth-fixed frame ``[FN]`` of the frames in ``window``, for the ground under the cameras; None without one."""
    if scene.body_dcm_FN is None or not any(craft.looks for craft in scene.crafts):
        return None
    return _rows(scene.body_dcm_FN[window].reshape(-1, 9), 10)


def _values(scene, craft) -> dict:
    """What the card of values takes besides the frames: ``engine.scene_values``."""
    names = [other.name for other in scene.crafts]
    hints = {**craft.value_hints, "rows": [row.payload() for row in craft.value_rows]}
    hints["partner"] = names.index(hints["partner"]) if hints.get("partner") in names else -1
    return hints


def scene_payload(scene: scene3d.Scene) -> dict:
    """``scene`` as the page's ``MV.load`` takes it: kilometres, seconds,
    plain lists. Colours are not in it (``MV.setStyle``), except each 3D
    part's own (the model's data, as linear light). Positions and velocities
    are not rounded: the C++ view works the orbit's elements out of them."""
    from ..engine.geodesy import ellipsoid_for

    epoch = parse_epoch_utc(scene.epoch_utc)
    crafts = []
    for craft in scene.crafts:
        positions, normals = scene3d.mesh_normals(craft.vertices_km, craft.triangles)
        colours = np.repeat(_linear(craft.face_rgb), 3, axis=0)
        crafts.append({
            "name": craft.name, "size": craft.size_km, "pos": craft.position_km.tolist(),
            "vel": craft.velocity_km_s.tolist(), "alt": None if craft.altitude_km is None
            else _rows(craft.altitude_km, 3), "dcm": None if craft.dcm_BN is None
            else _rows(craft.dcm_BN.reshape(-1, 9), 9), "nominal": craft.nominal_axes is not None,
            "mesh": {"p": _rows(positions.ravel(), 8), "n": _rows(normals.ravel(), 4),
                     "c": _rows(colours.ravel(), 4)},
            "rate": None if craft.omega_BN_B_rad_s is None else craft.omega_BN_B_rad_s.tolist(),
            "path": _rows(craft.path_km, 3), "element_frame": craft.element_frame,
            "element_dcm": None if craft.element_dcm_EN is None else craft.element_dcm_EN.tolist(),
            "bdcm": None if craft.believed_dcm_BN is None else _rows(craft.believed_dcm_BN.reshape(-1, 9), 6),
            "esun": None if craft.estimated_sun_B is None else _rows(craft.estimated_sun_B, 5),
            "track": None if craft.ground_track_deg is None else _rows(craft.ground_track_deg, 3),
            "tt": None if craft.ground_track_deg is None or craft.path_times_s is None
            else _rows(craft.path_times_s, 3),
            "equipment": [{"name": item["name"], "kind": item["kind"], "p": _rows(item["position_km"], 8),
                           "b": _rows(item["boresight"], 6), "fov": item["fov_deg"], "plume": item["plume_half_deg"]}
                          for item in craft.equipment],
            "looks": [{"name": look.name, "axis": _rows(look.axis_b, 9), "loop": _rows(look.directions_b, 9),
                       "horizon": look.horizon_deg} for look in craft.looks],
            "turns": turns_payload(craft), "values": _values(scene, craft), "sunlight": None if craft.sunlight is None else _rows(craft.sunlight, 4)})
    radius_km = scene.body_radius_km or _small_body_radius_km(scene.body)
    flattening = ellipsoid_for(scene.body, scene.body_radius_km * 1000.0).flattening if scene.body_radius_km else 0.0
    return {
        "epoch_ms": (epoch - datetime(1970, 1, 1)).total_seconds() * 1000.0, "times": _rows(scene.times_s, 3),
        "live": scene.live,
        "body": {"name": scene.body.title(), "radius": radius_km, "flattening": flattening, "mu": scene.mu_km3_s2,
                 "earth": scene.body == "earth", "rotation": None if scene.body_rotation_rad is None
                 else _rows(scene.body_rotation_rad, 7),
                 "fixed": _fixed(scene, slice(None)),
                 "picture": _PICTURES.get(scene.body), "shape": _body_shape(scene),
                 "dcm": None if scene.body_dcm_PN is None else _rows(scene.body_dcm_PN.reshape(-1, 9), 7)},
        "sun": None if scene.sun_direction_N is None else _rows(scene.sun_direction_N, 6),
        "moon": None if scene.moon_position_km is None else _rows(scene.moon_position_km, 1),
        "moon_radius": CENTRAL_BODY_EQUATORIAL_RADIUS_KM["moon"], "crafts": crafts,
        "stations": [{"name": name, "p": _rows(point, 4), "min_el": minimum,
                      "visible": scene.station_visible[n].astype(int).tolist()}
                     for n, ((name, point), minimum) in enumerate(zip(scene.stations, scene.station_min_elevation_deg))],
        "extent": scene.extent_km, "orbit_fraction": _ORBIT_CRAFT_FRACTION,
        "orrery": None if scene.body_helio_km is None else {
            "body": _rows(scene.body_helio_km, 0), "extent": scene.orrery_extent_km,
            "planets": [{"name": name.title(), "pos": _rows(scene.planets_km[name], 0),
                         "orbit": _rows(scene.planet_orbits_km[name], 0)} for name in scene.planets_km]}}


def frames_payload(scene: scene3d.Scene, start: int, stop: int) -> dict:
    """Frames ``start`` to ``stop`` of a live ``scene`` as the page's
    ``MV.append`` takes them (as :func:`scene_payload`: kilometres,
    seconds; a live path and ground track are its frames)."""
    window = slice(start, stop)
    crafts = [{"pos": craft.position_km[window].tolist(), "vel": craft.velocity_km_s[window].tolist(),
               "alt": None if craft.altitude_km is None else _rows(craft.altitude_km[window], 3),
               "dcm": None if craft.dcm_BN is None else _rows(craft.dcm_BN[window].reshape(-1, 9), 9),
               "rate": None if craft.omega_BN_B_rad_s is None else craft.omega_BN_B_rad_s[window].tolist(),
               "path": _rows(craft.path_km[window], 3),
               "rows": [row.numbers(window) for row in craft.value_rows],
               "sunlight": None if craft.sunlight is None else _rows(craft.sunlight[window], 4),
               "track": None if craft.ground_track_deg is None else _rows(craft.ground_track_deg[window], 3),
               "tt": None if craft.ground_track_deg is None else _rows(scene.times_s[window], 3),
               "turns": [{key: None if turn[f"{key}_deg"] is None else _rows(turn[f"{key}_deg"][window], 3)
                          for key in ("angle", "tip")} for turn in craft.turns]
               + [{"pose": None if segment["poses"] is None else _rows(segment["poses"][window], 9)}
                  for segment in craft.segments]}
              for craft in scene.crafts]
    return {"times": _rows(scene.times_s[window], 3), "crafts": crafts,
            "rotation": None if scene.body_rotation_rad is None else _rows(scene.body_rotation_rad[window], 7),
            "body_fixed": _fixed(scene, window),
            "body_dcm": None if scene.body_dcm_PN is None else _rows(scene.body_dcm_PN[window].reshape(-1, 9), 7),
            "sun": None if scene.sun_direction_N is None else _rows(scene.sun_direction_N[window], 6),
            "moon": None if scene.moon_position_km is None else _rows(scene.moon_position_km[window], 1),
            "visible": scene.station_visible[:, :, window].astype(int).tolist(), "extent": scene.extent_km}


def _turned_on(turn: dict, craft_name: str, feed: live_view.LiveFeed, samples: live_view.LiveSamples) -> dict:
    """``turn`` (of ``scene3d.array_turns``) with its drive's angles of
    ``samples`` added, as a new one: the scene before keeps its own."""
    if (craft_name, turn["array"]) not in feed.drives:
        return turn
    drive_deg = np.degrees(samples.drive_rad[:, feed.drives.index((craft_name, turn["array"]))])
    turn = dict(turn)
    for column, key in enumerate(("angle_deg", "tip_deg")):
        if key == "angle_deg" or turn["tip_axis"] is not None:
            seen = np.zeros(0) if turn[key] is None else turn[key]
            turn[key] = np.concatenate([seen, drive_deg[:, column]])
    return turn


def _read_on(craft, readings: dict) -> None:
    """``readings`` of the probe added to the body rate and to the card's rows of ``craft``, as new
    arrays: the scene before keeps its own. The first ones say which rows there are."""
    if "omega_x" in readings:
        rate = np.column_stack([readings[f"omega_{axis}"] for axis in "xyz"])
        craft.omega_BN_B_rad_s = (rate if craft.omega_BN_B_rad_s is None
                                  else np.concatenate([craft.omega_BN_B_rad_s, rate]))
    new = craft.live_rows(readings) if craft.live_rows is not None else []
    craft.value_rows = [row.after(before) for row, before in zip(new, craft.value_rows or [None] * len(new))]


def live_frames(scene: scene3d.Scene, feed: live_view.LiveFeed, samples: live_view.LiveSamples) -> scene3d.Scene:
    """``samples`` added to ``scene`` (``scene3d.extend_scene``): kilometres,
    each spacecraft's MRP as its DCM where the run records an attitude, each
    solar array drive's angle, and each segment of an arm or a boom, and the
    values of the card that the probe reads (decision VAL-12)."""
    joints = {key: samples.joints[:, column] for column, key in enumerate(feed.joints)}
    for k, craft in enumerate(scene.crafts):
        light = samples.sunlight[:, k]
        if len(light) and not np.isnan(light[0]):  # NaN: a run without the Sun
            craft.sunlight = light if craft.sunlight is None else np.concatenate([craft.sunlight, light])
        _read_on(craft, {key: samples.readings[:, column] for column, (name, key) in enumerate(feed.readings)
                         if name == craft.name})
        craft.turns = [_turned_on(turn, craft.name, feed, samples) for turn in craft.turns]
        craft.segments = scene_segments.extend(craft, joints)
    dcms = [scene3d.mrp_to_dcm(samples.sigma_BN[:, k])
            if craft.dcm_BN is not None and craft.nominal_axes is None else None for k, craft in enumerate(scene.crafts)]
    return scene3d.extend_scene(scene, samples.times_s, samples.position_m / 1000.0, samples.velocity_m_s / 1000.0,
                                dcms)


def live_scene(scenario, feed: live_view.LiveFeed, samples: live_view.LiveSamples, base_dir=None) -> scene3d.Scene:
    """The scene of a live run from its first ``samples``: the scenario's
    spacecraft in the feed's order, the first frames, and an extent from
    the orbits at the start (so the Whole orbit camera holds them)."""
    by_name = {sc.name: sc for sc in scenario.spacecraft}
    scene = scene3d.empty_scene(scenario, [(by_name[name], has) for name, has in zip(feed.names, feed.attitude)],
                                base_dir=base_dir)
    scene.extent_km = max(scene.extent_km, 1.1 * feed.extent_m / 1000.0)
    scene.mu_km3_s2 = feed.mu_m3_s2 / 1e9
    scene.live = True
    if feed.readings_left_out:
        for craft in scene.crafts:
            craft.value_hints["more_later"] = True
    return live_frames(scene, feed, samples)
