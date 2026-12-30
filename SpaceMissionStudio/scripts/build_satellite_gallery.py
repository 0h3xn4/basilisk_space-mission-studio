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

"""Write what the satellite gallery shows without reading a mission
(``engine.satellite_gallery``, decision GAL-2): each satellite's mass and
size, and its picture, into ``spacemissionstudio/scenarios/satellites/``.

Run it after a change of a satellite's 3D model or of the gallery's list
(``tests/test_satellite_gallery.py`` says when)::

    SMS_VIEW3D_LIBRARY=/path/to/libsms_view3d.so python3 scripts/build_satellite_gallery.py [key ...]

The pictures are the app's own 3D view (``cpp/view3d``) without a screen,
drawn on black and on white: what differs is the background, so it can be
left out and one picture fits both themes. With keys, only their pictures
are drawn again."""

from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")

import numpy as np

from spacemissionstudio.engine import satellite_gallery as gallery
from spacemissionstudio.model3d import model as model3d

SIZE_PX = (480, 320)  # [px] of a stored picture: twice a card's, for a screen at 200 %
DRAWN_PX = 1600  # [px] the square it is drawn on, then cut to the satellite and made smaller
MARGIN = 0.03  # [-] of the picture kept free around the satellite


def fact_of(satellite) -> dict:
    spacecraft = gallery.new_spacecraft(satellite.variants[0], satellite.key)
    low, high = model3d.derive(spacecraft.model).bounds()
    bus = next(part for part in spacecraft.model.parts if part.name == "bus").dimensions_m
    if "x" not in bus:  # a round or many-sided one: its width across, and its height
        across = next(value for name, value in bus.items() if name != "height")
        bus = {"x": across, "y": across, "z": bus["height"]}
    return {"mass_kg": spacecraft.dry_mass_kg, "size_m": [round(float(v), 2) for v in high - low],
            "bus_m": [bus[axis] for axis in "xyz"], "parts": len(spacecraft.model.parts),
            "model_sha256": gallery.model_sha256(spacecraft)}


def _drawn(view, spec: dict, background: str) -> np.ndarray:
    """The view's picture on ``background`` as float RGB, rows first."""
    from PySide6.QtGui import QImage

    from spacemissionstudio.gui.native_model_view import described

    spec["layout"]["paper_bgcolor"] = background
    spec["layout"]["scene"]["bgcolor"] = background
    view.show(described(spec))
    image = QImage.fromData(view.picture()).convertToFormat(QImage.Format.Format_RGB888)
    if image.isNull():
        raise SystemExit("this computer cannot draw the 3D view (OpenGL 3.3 is needed)")
    rows = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :3 * image.width()].reshape(image.height(), image.width(), 3).astype(float)


def picture_of(satellite, view):
    """The satellite's picture, cut to it, on a transparent background."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter

    from spacemissionstudio.gui.model_view_widget import model_spec

    model = gallery.source_spacecraft(satellite.variants[0]).model
    gallery._own_paths(model)
    direction = np.array(satellite.view) / np.linalg.norm(satellite.view) * 1.75
    camera = {"eye": dict(zip("xyz", direction.tolist())), "up": dict(zip("xyz", satellite.up))}
    spec = model_spec(model3d.derive(model), camera=camera)
    spec["data"] = [trace for trace in spec["data"] if trace["type"] == "mesh3d"]
    spec["layout"]["uirevision"] = satellite.key  # else the view keeps the camera of the one before
    for axis in "xyz":
        spec["layout"]["scene"][f"{axis}axis"]["visible"] = False
    on_black, on_white = _drawn(view, spec, "#000000"), _drawn(view, spec, "#ffffff")
    alpha = 1.0 - np.clip((on_white - on_black).mean(axis=2) / 255.0, 0.0, 1.0)
    colour = np.clip(on_black / np.maximum(alpha, 1.0e-3)[:, :, None], 0.0, 255.0)
    rows, columns = np.where(alpha.max(axis=1) > 0.02)[0], np.where(alpha.max(axis=0) > 0.02)[0]
    cut = (slice(rows[0], rows[-1] + 1), slice(columns[0], columns[-1] + 1))
    pixels = np.ascontiguousarray(np.dstack([colour, 255.0 * alpha])[cut].round().astype(np.uint8))
    image = QImage(pixels.data, pixels.shape[1], pixels.shape[0], 4 * pixels.shape[1], QImage.Format.Format_RGBA8888)
    width, height = (round(side * (1.0 - 2.0 * MARGIN)) for side in SIZE_PX)
    small = image.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    whole = QImage(*SIZE_PX, QImage.Format.Format_ARGB32)
    whole.fill(Qt.GlobalColor.transparent)
    painter = QPainter(whole)
    painter.drawImage((SIZE_PX[0] - small.width()) // 2, (SIZE_PX[1] - small.height()) // 2, small)
    painter.end()
    return whole


def main(argv=None) -> int:
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.native_model_view import NativeModelView

    only = set(argv if argv is not None else sys.argv[1:])
    if unknown := only - set(gallery.BY_KEY):
        raise SystemExit(f"no such satellite: {', '.join(sorted(unknown))}")
    gallery.FOLDER.mkdir(exist_ok=True)
    found = {satellite.key: fact_of(satellite) for satellite in gallery.SATELLITES}
    gallery.FACTS_FILE.write_text(json.dumps({"satellites": found}, indent=1) + "\n", encoding="utf-8")
    app = QApplication.instance() or QApplication([])
    view = NativeModelView()
    view.widget.resize(DRAWN_PX, DRAWN_PX)
    view.widget.show()
    app.processEvents()
    for satellite in gallery.SATELLITES:
        if not only or satellite.key in only:
            picture_of(satellite, view).save(str(satellite.picture), "PNG", 0)
            print(satellite.key, satellite.picture.stat().st_size)
    for old in gallery.FOLDER.glob("*.png"):
        if old.stem not in gallery.BY_KEY:
            old.unlink()
    view.widget.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
