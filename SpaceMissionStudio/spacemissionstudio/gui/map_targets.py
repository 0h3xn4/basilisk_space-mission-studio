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
"""The targets of Scenario › Operations in the 3D View: what the globe and
the map draw, the panel beside the map, and what a click on the map does
(decisions FOV-6 to FOV-8).

The view (:class:`.mission_view_widget.MissionViewWidget`) says which run it
shows; the window says which targets the scenario has.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Signal

from ..analyses.target_views import ground_target
from .target_panel import TargetPanel
from .target_watch import TargetWatch

_EARTH = "earth"


class MapTargets(QObject):
    """The targets shown by one 3D View."""

    changed = Signal()  # the globe's and the map's targets

    def __init__(self, ground_map, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.ground_map = ground_map
        self.section = None  # the scenario's operations section as edited now
        self.watch = TargetWatch(self)
        self.watch.changed.connect(self._show)
        self.panel = TargetPanel()
        self.panel.hide()
        self.panel.changed.connect(self._show)
        self.panel.closed.connect(self._show)
        ground_map.set_side_panel(self.panel)
        ground_map.clicked.connect(self._on_clicked)
        ground_map.target_button.clicked.connect(self._on_button)
        self._on_earth = True

    # -- from the window ----------------------------------------------------------------
    def set_section(self, section) -> None:
        self.section = section
        self.watch.set_section(section)
        target = self.panel.target
        if target is not None and not self.panel.is_new:
            now = self._named(target.name)
            if now is None:
                self.panel.close_panel()
            elif repr(now) != repr(target):
                self.panel.open_target(now)

    def added(self, name: str) -> None:
        """The new target is in the scenario: the panel shows it as one."""
        target = self._named(name)
        if target is not None:
            self.panel.open_target(target)

    # -- from the view ------------------------------------------------------------------
    def set_run(self, scenario, result) -> None:
        self._set_body(scenario)
        self.watch.set_run(scenario, result)
        self.panel.set_run(scenario, result)

    def start_live(self, scenario) -> None:
        self._set_body(scenario)
        self.watch.set_run(None, None)
        self.panel.set_run(None, None, live=True)

    def set_scene(self, scene, first: bool = False) -> None:
        """A live run's scene so far."""
        self.watch.set_scene(scene, first)

    def set_time(self, time_s: float) -> None:
        self.panel.set_time(time_s)

    def is_idle(self) -> bool:
        return self.watch.is_idle() and self.panel.times.is_idle()

    def wait(self) -> None:
        self.watch.wait()
        self.panel.times.wait()

    def script(self) -> str:
        """The JSON of the C++ view's ``setTargets``."""
        return json.dumps(self.watch.payload(self._shown(), self._picked()))

    # -- inside -------------------------------------------------------------------------
    def _set_body(self, scenario) -> None:
        self._on_earth = scenario is None or scenario.gravity.central_body == _EARTH
        self.ground_map.target_button.setEnabled(self._on_earth)
        if not self._on_earth and self.panel.target is not None:
            self.panel.close_panel()

    def _named(self, name: str):
        return next((t for t in (self.section.targets if self.section is not None else []) if t.name == name), None)

    def _picked(self) -> str | None:
        return self.panel.target.name if self.panel.target is not None else None

    def _shown(self) -> list:
        """The scenario's targets, and the place that is not one yet."""
        if not self._on_earth:
            return []
        new = [ground_target(self.panel.target)] if self.panel.target is not None and self.panel.is_new else []
        return self.watch.targets + new

    def _show(self) -> None:
        self.ground_map.set_targets(self._shown(), self.watch.views, self._picked())
        self.changed.emit()

    def _on_clicked(self, latitude_deg: float, longitude_deg: float, name: str) -> None:
        target = self._named(name) if name else None
        if target is not None:
            self.panel.open_target(target)
        elif self._on_earth:
            self.panel.open_place(self.section, latitude_deg, longitude_deg)

    def _on_button(self) -> None:
        """Without the mouse: a place to type in."""
        self.panel.close_panel()
        self.panel.open_place(self.section, 0.0, 0.0)
        self.panel.name_edit.setFocus()
        self.panel.name_edit.selectAll()
