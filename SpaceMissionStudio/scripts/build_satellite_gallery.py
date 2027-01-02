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

The pictures are the app's own 3D view (``gui.satellite_picture``) without
a screen. With keys, only their pictures are drawn again."""

from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")

from spacemissionstudio.engine import satellite_gallery as gallery
from spacemissionstudio.model3d import model as model3d


def fact_of(satellite) -> dict:
    spacecraft = gallery.new_spacecraft(satellite.variants[0], satellite.key)
    return {**gallery.facts_of(spacecraft),
            "model_sha256": gallery.model_sha256(spacecraft)}


def main(argv=None) -> int:
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.satellite_picture import SatellitePainter

    only = set(argv if argv is not None else sys.argv[1:])
    if unknown := only - set(gallery.BY_KEY):
        raise SystemExit(f"no such satellite: {', '.join(sorted(unknown))}")
    gallery.FOLDER.mkdir(exist_ok=True)
    found = {satellite.key: fact_of(satellite) for satellite in gallery.SATELLITES}
    gallery.FACTS_FILE.write_text(json.dumps({"satellites": found}, indent=1) + "\n", encoding="utf-8")
    app = QApplication.instance() or QApplication([])
    painter = SatellitePainter()
    for satellite in gallery.SATELLITES:
        if not only or satellite.key in only:
            model = gallery.new_spacecraft(satellite.variants[0], satellite.key).model
            picture = painter.picture(model3d.derive(model), satellite.view, satellite.up)
            if picture is None:
                raise SystemExit("this computer cannot draw the 3D view (OpenGL 3.3 is needed)")
            picture.save(str(satellite.picture), "PNG", 0)
            print(satellite.key, satellite.picture.stat().st_size)
    for old in gallery.FOLDER.glob("*.png"):
        if old.stem not in gallery.BY_KEY:
            old.unlink()
    painter.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    sys.exit(main())
