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
"""A satellite's picture for the gallery: the app's own 3D view of its model
(``cpp/view3d``), without a window.

It is drawn on black and on white. What differs is the background, so it can
be left out, and one picture fits both themes. The app draws the picture of
a satellite that the user saves (``satellite_save_dialog``), and
``scripts/build_satellite_gallery.py`` those of the app's satellites."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter

from .model_view_widget import model_spec
from .native_model_view import NativeModelView, described
from .theme.palettes import CUT_OUT_GROUNDS

SIZE_PX = (480, 320)  # [px] of a picture: twice a card's, for a screen at 200 %
MARGIN = 0.03  # [-] of the picture kept free around the satellite
_DISTANCE = 1.75  # [-] of the eye from the middle, in the view's units: the whole model is in sight
_DRAWN_PX = 1600  # [px] the square it is drawn on, then cut to the satellite and made smaller


def satellite_spec(derived, direction, up, revision: str) -> dict:
    """The figure of the satellite ``derived`` alone, without axes, seen
    from ``direction`` with the body axis ``up`` up. The view keeps its
    camera while ``revision`` stays."""
    eye = np.asarray(direction, dtype=float)
    eye = eye / np.linalg.norm(eye) * _DISTANCE
    camera = {"eye": dict(zip("xyz", eye.tolist())), "up": dict(zip("xyz", (float(v) for v in up)))}
    spec = model_spec(derived, camera=camera)
    spec["data"] = [trace for trace in spec["data"] if trace["type"] == "mesh3d"]
    spec["layout"]["uirevision"] = revision
    for axis in "xyz":
        spec["layout"]["scene"][f"{axis}axis"]["visible"] = False
    return spec


class SatellitePainter:
    """Draws the pictures. It needs the C++ 3D view (``gui.native_view3d.library``)."""

    def __init__(self, drawn_px: int = _DRAWN_PX) -> None:
        self._view = NativeModelView()
        self._view.widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        side = round(drawn_px / self._view.widget.devicePixelRatioF())
        self._view.widget.resize(side, side)
        self._drawn = 0

    def close(self) -> None:
        self._view.widget.deleteLater()

    def _on(self, spec: dict, background: str) -> np.ndarray | None:
        """``spec`` on ``background`` as float RGB, rows first; None where the computer cannot draw."""
        spec["layout"]["paper_bgcolor"] = spec["layout"]["scene"]["bgcolor"] = background
        self._view.show(described(spec))
        image = QImage.fromData(self._view.picture()).convertToFormat(QImage.Format.Format_RGB888)
        if image.isNull():
            return None
        rows = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(image.height(), image.bytesPerLine())
        return rows[:, :3 * image.width()].reshape(image.height(), image.width(), 3).astype(float)

    def picture(self, derived, direction, up) -> QImage | None:
        """The satellite cut to what is seen of it, on a transparent
        background; None where the computer cannot draw, or nothing is there
        to see."""
        self._drawn += 1
        spec = satellite_spec(derived, direction, up, f"picture {self._drawn}")
        black, white = CUT_OUT_GROUNDS
        on_black = self._on(spec, black)
        on_white = None if on_black is None else self._on(spec, white)
        if on_white is None:
            return None
        alpha = 1.0 - np.clip((on_white - on_black).mean(axis=2) / 255.0, 0.0, 1.0)
        colour = np.clip(on_black / np.maximum(alpha, 1.0e-3)[:, :, None], 0.0, 255.0)
        rows, columns = np.where(alpha.max(axis=1) > 0.02)[0], np.where(alpha.max(axis=0) > 0.02)[0]
        if not len(rows):
            return None
        cut = (slice(rows[0], rows[-1] + 1), slice(columns[0], columns[-1] + 1))
        pixels = np.ascontiguousarray(np.dstack([colour, 255.0 * alpha])[cut].round().astype(np.uint8))
        image = QImage(pixels.data, pixels.shape[1], pixels.shape[0], 4 * pixels.shape[1],
                       QImage.Format.Format_RGBA8888)
        width, height = (round(side * (1.0 - 2.0 * MARGIN)) for side in SIZE_PX)
        small = image.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
        whole = QImage(*SIZE_PX, QImage.Format.Format_ARGB32)
        whole.fill(Qt.GlobalColor.transparent)
        painter = QPainter(whole)
        painter.drawImage((SIZE_PX[0] - small.width()) // 2, (SIZE_PX[1] - small.height()) // 2, small)
        painter.end()
        return whole


def png(image: QImage) -> bytes:
    """``image`` as a PNG file."""
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG", 0)  # 0: the smallest file
    return bytes(buffer.data())
