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
"""What the cameras see on the 2D map (``ground_map_widget``): the outline
of each one's field of view on the ground now, and the strip it has
covered up to the time shown (decisions FOV-1 to FOV-5,
``engine.footprint``), in the colour of its spacecraft's ground track.

The strip is painted in the map's worker, on a layer that is kept and only
added to while the time moves forward, as the ground tracks: the outline
at places so close together that the map cannot show the difference
(:data:`_EDGE_PX`) and the ground between them, or a line as wide as the strip where the outline is
only a pixel or two across. The layer is opaque and drawn translucent, so
ground covered twice looks the same as ground covered once.
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from ..engine import footprint
from .ground_map_paths import closed_areas, colour, draw_path, polygon, to_pixels

_EDGE_PX = 0.25  # [px] how far the strip's edge may be off between two outlines
_THIN_PX = 1.5  # [px] an outline of a smaller radius is drawn as a line
_BLOCK = 256  # [-] frames worked out together (the interpreter lock is free in between)


def _areas(painter: QPainter, lat, lon, width: float, height: float) -> None:
    """The inside of a closed loop on the ground, filled."""
    for area in closed_areas(lat, lon):
        x, y = to_pixels(area[:, 0], area[:, 1], width, height)
        painter.drawPolygon(polygon(np.column_stack([x, y])))


def _radius_deg(outlines: np.ndarray) -> np.ndarray:
    """[deg] at the body's centre: half of each outline's (m, n, 3) greatest width, about."""
    middle = outlines.mean(axis=1)
    middle /= np.linalg.norm(middle, axis=1, keepdims=True)
    out = outlines / np.linalg.norm(outlines, axis=2, keepdims=True)
    return np.degrees(np.arccos(np.clip(np.einsum("mni,mi->mn", out, middle), -1.0, 1.0)).max(axis=1))


def _between(outlines: np.ndarray, run: np.ndarray) -> np.ndarray:
    """The areas (k, 6, 3) between each outline (m, n, 3) and the next of the
    same ``run`` (m,): across their middles and their outermost points beside
    the way from one to the next. They keep the strip's edge straight where an
    outline has a corner."""
    middle = outlines.mean(axis=1)
    beside = np.cross(middle[:-1], middle[1:])
    here = np.flatnonzero((run[1:] == run[:-1]) & (np.linalg.norm(beside, axis=1) > 0.0))
    corners = []
    for at in (here, here + 1):
        side = np.einsum("mni,mi->mn", outlines[at], beside[here])
        row = np.arange(len(at))
        corners.append((outlines[at][row, side.argmax(axis=1)], middle[at], outlines[at][row, side.argmin(axis=1)]))
    (left0, middle0, right0), (left1, middle1, right1) = corners
    return np.stack([left0, middle0, right0, right1, middle1, left1], axis=1)


def _draw_strip(painter: QPainter, scene, craft, look, start: int, stop: int, ink: QColor, width: int,
                height: int) -> None:
    """The ground that ``look`` covered from the frame before ``start`` up to before ``stop``."""
    body, per_deg = footprint.ellipsoid(scene), width / 360.0  # [px/deg]
    at, dcm = footprint.standpoints(scene, craft, np.arange(max(start - 1, 0), stop))
    outlines = footprint.outlines(look, at, dcm, body)
    outlines = outlines[~np.isnan(outlines[:, 0, 0])]
    if not len(outlines):
        return
    radius = float(np.median(_radius_deg(outlines))) * per_deg  # [px]
    step = max(1.0, 2.0 * math.sqrt(2.0 * radius * _EDGE_PX)) / per_deg  # [deg] over the ground
    at, dcm, joined, _time_s = footprint.strip_standpoints(scene, craft, max(start - 1, 0), stop, step)
    outlines = footprint.outlines(look, at, dcm, body)
    seen = ~np.isnan(outlines[:, 0, 0])
    joined = joined & seen & np.concatenate([[False], seen[:-1]])
    unit = outlines / np.linalg.norm(outlines, axis=2, keepdims=True)
    moved = np.zeros(len(outlines))
    moved[1:] = np.degrees(np.nan_to_num(np.linalg.norm(np.diff(unit, axis=0), axis=2)).max(axis=1))
    count = np.floor(np.cumsum(moved) / step)
    keep = seen & (~joined | (np.diff(count, prepend=-1.0) > 0.0))
    keep[-1] = seen[-1]
    if radius < _THIN_PX:
        painter.setPen(QPen(ink, max(1.0, 2.0 * radius), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        lat, lon = footprint.latitude_longitude(np.where(seen[:, None], np.nan_to_num(unit).mean(axis=1), 1.0))
        for piece in np.split(np.arange(len(at)), np.flatnonzero(~joined)):
            piece = piece[seen[piece]]
            if len(piece):  # a single place: a dot
                piece = piece if len(piece) > 1 else np.repeat(piece, 2)
                draw_path(painter, lat[piece], lon[piece], width, height)
        return
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(ink)
    lat, lon = footprint.latitude_longitude(outlines[keep])
    for k in range(len(lat)):
        _areas(painter, lat[k], lon[k], width, height)
    for lat, lon in zip(*footprint.latitude_longitude(_between(unit[keep], np.cumsum(~joined)[keep]))):
        _areas(painter, lat, lon, width, height)


def draw_strips(painter: QPainter, request, cache: dict) -> None:
    """The ground each camera has covered up to the frame of ``request`` (a
    ``ground_map_widget.MapRequest``), on the layer kept in ``cache``."""
    scene, width, height = request.scene, request.width, request.height
    crafts = [(k, craft) for k, craft in enumerate(scene.crafts) if footprint.looks_down(scene, craft)]
    wanted = len(scene.times_s) if request.split_s is None else min(request.frame + 1, len(scene.times_s))
    if not crafts or not wanted:
        return
    key = (width, height, request.style["mode"], request.token)
    if cache.get("strips_key") != key or cache.get("strips_drawn", 0) > wanted:
        layer = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        layer.fill(Qt.GlobalColor.transparent)
        cache["strips"], cache["strips_key"], cache["strips_drawn"] = layer, key, 0
    strips = QPainter(cache["strips"])
    strips.setRenderHint(QPainter.RenderHint.Antialiasing)
    tracks = request.style["tracks"]
    for start in range(cache["strips_drawn"], wanted, _BLOCK):
        stop = min(start + _BLOCK, wanted)
        for k, craft in crafts:
            for look in craft.looks:
                _draw_strip(strips, scene, craft, look, start, stop, QColor(tracks[k % len(tracks)]), width, height)
    strips.end()
    cache["strips_drawn"] = wanted
    painter.save()
    painter.setOpacity(request.style["strip_alpha"])
    painter.drawImage(0, 0, cache["strips"])
    painter.restore()


def paint_outlines(painter: QPainter, rect: QRectF, scene, frame: int, style: dict) -> None:
    """What each camera sees at ``frame``, on the map in ``rect``."""
    painter.save()
    painter.translate(rect.topLeft())
    for k, craft in enumerate(scene.crafts):
        if not footprint.looks_down(scene, craft):
            continue
        at, dcm = footprint.standpoints(scene, craft, np.array([frame]))
        text = style["tracks"][k % len(style["tracks"])]
        for look in craft.looks:
            (outline,) = footprint.outlines(look, at, dcm, footprint.ellipsoid(scene))
            if np.isnan(outline[0, 0]):
                continue
            lat, lon = footprint.latitude_longitude(outline)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colour(text, style["footprint_alpha"]))
            _areas(painter, lat, lon, rect.width(), rect.height())
            pen = QPen(QColor(text), style["footprint_px"])
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            draw_path(painter, np.append(lat, lat[0]), np.append(lon, lon[0]), rect.width(), rect.height())
    painter.restore()
