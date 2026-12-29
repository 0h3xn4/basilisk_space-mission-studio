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
"""What Results › 3D View shows, asked the same way whether the page draws
it (``MV.state()``) or the C++ widget (decision CPP-9): a test that reads
:func:`state` covers both. A test that needs the page itself has the
marker ``web_3d``."""

import json
import re

_PAGE_STATE = ("JSON.stringify(Object.assign(MV.state(), {waiting: MV.dirty, autoQuality: MV.autoQuality, "
               "ready: MV.ready && MV.style !== null, camera: MV.camera.position.toArray(), "
               "cameraLooks: MV.camera.getWorldDirection(new THREE.Vector3()).toArray(), "
               "rotation: MV.data ? MV.rotation() : null, "
               "badge: MV.live ? document.getElementById('live').textContent : ''}))")


def with_camera(scenario, fov_deg: float = 20.0, boresight=(-1.0, 0.0, 0.0)):
    """``scenario`` with a camera of ``fov_deg`` mounted on its first spacecraft, looking along ``boresight``."""
    from spacemissionstudio.schema.model import MountConfig, MountedEquipmentConfig, SpacecraftModelConfig

    craft = scenario.spacecraft[0]
    if craft.model is None:
        craft.model = SpacecraftModelConfig()
    craft.model.equipment = [MountedEquipmentConfig(name="camera", kind="camera", mount=MountConfig(
        position_m=[0.0, 0.0, 0.0], field_of_view_deg=fov_deg, boresight=list(boresight)))]
    return scenario


def ask_page(qtbot, view, script: str):
    """The value of ``script`` in the web page of ``view``."""
    out = []
    view.web_view.page().runJavaScript(script, 0, out.append)
    qtbot.waitUntil(lambda: bool(out), timeout=20000)
    return out[0]


def state(qtbot, view) -> dict:
    """What ``view`` shows now."""
    if view.native is not None:
        return view.native.state()
    said = json.loads(ask_page(qtbot, view, _PAGE_STATE))
    said["hudBackground"] = "#%02x%02x%02x" % tuple(int(x) for x in re.findall(r"\d+", said["hudBackground"])[:3])
    return said


def set_camera(qtbot, view, position_km) -> None:
    """Put the camera at ``position_km``, looking at what it looked at."""
    where = json.dumps([float(x) for x in position_km])
    if view.native is not None:
        view.native.do("setCamera", where)
    else:
        ask_page(qtbot, view, f"MV.camera.position.fromArray({where}); MV.camera.lookAt(MV.controls.target); "
                             "MV.dirty = true; 1")


def wait_until_ready(qtbot, view) -> None:
    """Wait until ``view`` has its look and its run."""
    qtbot.waitUntil(lambda: view.scene is not None and view._page_ready, timeout=60000)
    qtbot.waitUntil(lambda: state(qtbot, view)["ready"] is True, timeout=60000)


def wait_until_drawn(qtbot, view, frame: int | None = None) -> None:
    """Wait until the picture shown is of the newest state (of ``frame``,
    when given)."""
    if frame is not None:
        qtbot.waitUntil(lambda: state(qtbot, view)["frame"] == frame, timeout=10000)
    qtbot.waitUntil(lambda: not state(qtbot, view)["waiting"], timeout=10000)
