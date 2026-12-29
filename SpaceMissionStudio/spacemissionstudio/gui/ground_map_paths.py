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
"""The 2D map's projection (equirectangular, 2 : 1) and the paths on it:
where a place is on the map, a line cut at the date line, an area that
holds a pole. Used by ``ground_map_widget`` and ``ground_map_cameras``."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QPainter, QPolygonF

POLYLINE_POINTS = 256  # [-] points per Qt call when a line is drawn (each call holds the interpreter lock)


def to_pixels(lat_deg, lon_deg, width: float, height: float) -> tuple[np.ndarray, np.ndarray]:
    """``(x, y)`` of geocentric latitude and longitude [deg] on an
    equirectangular map ``width`` x ``height`` (2 : 1): longitude -180 at
    the left edge, latitude 90 at the top."""
    lat = np.asarray(lat_deg, dtype=float)
    lon = np.asarray(lon_deg, dtype=float)
    return (lon + 180.0) / 360.0 * width, (90.0 - lat) / 180.0 * height


def from_pixels(x, y, width: float, height: float) -> tuple[np.ndarray, np.ndarray]:
    """Latitude and longitude [deg] of the point ``(x, y)`` of the map."""
    return 90.0 - np.asarray(y, dtype=float) / height * 180.0, np.asarray(x, dtype=float) / width * 360.0 - 180.0


def wrap_segments(lat_deg, lon_deg) -> list[np.ndarray]:
    """The pieces ``(n, 2)`` (latitude, longitude [deg]) of a path on the
    map: cut where it crosses the date line (two points more than 180
    degrees apart in longitude), each piece ending on the edge, and the
    next starting on the other edge, at the latitude where the path
    crosses (linear between the two points)."""
    lat = np.asarray(lat_deg, dtype=float)
    lon = np.asarray(lon_deg, dtype=float)
    if len(lat) == 0:
        return []
    jumps = np.nonzero(np.abs(np.diff(lon)) > 180.0)[0]
    pieces, start, head = [], 0, None
    for j in jumps:
        east = lon[j + 1] < lon[j]  # 179 -> -179: eastwards over +180
        edge = 180.0 if east else -180.0  # [deg]
        far = lon[j + 1] + (360.0 if east else -360.0)  # [deg] the next point, unwrapped
        span = far - lon[j]
        t = (edge - lon[j]) / span if span else 0.0
        crossing = lat[j] + t * (lat[j + 1] - lat[j])  # [deg]
        piece = np.column_stack([lat[start:j + 1], lon[start:j + 1]])
        if head is not None:
            piece = np.vstack([head, piece])
        pieces.append(np.vstack([piece, [[crossing, edge]]]))
        head = np.array([[crossing, -edge]])
        start = j + 1
    piece = np.column_stack([lat[start:], lon[start:]])
    if head is not None:
        piece = np.vstack([head, piece])
    pieces.append(piece)
    return [piece for piece in pieces if len(piece) >= 2]


def closed_areas(lat_deg, lon_deg) -> list[np.ndarray]:
    """The areas ``(n, 2)`` (latitude, longitude [deg]) that a closed loop on
    the ground, its first point not repeated, encloses on the map: once more
    a turn to the east or west where it reaches over the date line, and led
    along the map's edge around a pole that it holds."""
    lat, lon = np.asarray(lat_deg, dtype=float), np.asarray(lon_deg, dtype=float)
    step = (np.roll(lon, -1) - lon + 180.0) % 360.0 - 180.0
    around = float(step.sum())  # [deg] 0, or a whole turn around a pole
    lon = lon[0] + np.concatenate([[0.0], np.cumsum(step[:-1])])
    if abs(around) > 180.0:
        pole = 90.0 if lat.mean() > 0.0 else -90.0  # [deg]
        lat = np.concatenate([lat, [lat[0], pole, pole]])
        lon = np.concatenate([lon, [lon[0] + around, lon[0] + around, lon[0]]])
    first, last = float(lon.min()), float(lon.max())
    turns = [turn for turn in (-360.0, 0.0, 360.0) if last + turn > -180.0 and first + turn < 180.0]
    return [np.column_stack([lat, lon + turn]) for turn in turns]


def polygon(xy: np.ndarray) -> QPolygonF:
    """``xy`` (n, 2) as a ``QPolygonF``, copied straight into its memory."""
    xy = np.ascontiguousarray(xy, dtype=np.float64)
    made = QPolygonF()
    made.resize(len(xy))
    try:
        import shiboken6

        memory = shiboken6.VoidPtr(made.data(), len(xy) * 16, True)
        np.frombuffer(memoryview(memory), dtype=np.float64).reshape(-1, 2)[:] = xy
    except Exception:  # noqa: BLE001 -- the plain way, point by point
        made = QPolygonF([QPointF(x, y) for x, y in xy.tolist()])
    return made


def draw_path(painter: QPainter, lat, lon, width: float, height: float) -> None:
    """A path on the map, cut at the date line, in short Qt calls."""
    for piece in wrap_segments(lat, lon):
        x, y = to_pixels(piece[:, 0], piece[:, 1], width, height)
        xy = np.column_stack([x, y])
        for start in range(0, len(xy) - 1, POLYLINE_POINTS):
            painter.drawPolyline(polygon(xy[start:start + POLYLINE_POINTS + 1]))


def colour(text: str, alpha: float = 1.0) -> QColor:
    made = QColor(text)
    made.setAlphaF(alpha)
    return made
