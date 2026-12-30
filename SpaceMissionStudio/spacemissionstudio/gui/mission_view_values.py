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
"""The 3D View's orbit and attitude values (decisions VAL-1 to VAL-10).

The C++ view works the numbers out of the run's positions, velocities and
attitudes for the frame it draws, and draws them itself
(``cpp/view3d/craft_values.cpp``). This is the part of the Show menu that
goes with them: whose values they are, what the attitude is measured from,
and Copy values. The switches are in ``mission_view_widget.TOGGLES``.

The web page that a source installation without the C++ libraries shows
has no values: the entries are then disabled and say so."""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QApplication, QMenu

from .. import output_provenance
from . import native_view3d

#: The switches of the values, keys of ``mission_view_widget.TOGGLES``.
VALUE_TOGGLES = ("orbitValues", "attitudeValues", "systemsValues")
#: What opens each section with all its values and digits; a click on the section does too (decision VAL-9).
DETAIL_TOGGLES = ("orbitDetails", "attitudeDetails", "systemsDetails")
#: What the attitude is measured from: key in the C++ view, menu text, tooltip.
REFERENCES = (
    ("scenario", "What suits the scenario",
     "The orbit frame (RTN) when the attitude follows the orbit, else EME2000. The card names it."),
    ("eme2000", "EME2000 (inertial)", "The body's axes from the inertial axes, as Results shows them"),
    ("rtn", "RTN (orbit frame)", "x radial outwards, y along the track, z along the orbit normal"),
    ("lvlh", "LVLH (nadir)", "x along the track, y against the orbit normal, z to the body's centre"),
)
_NOT_HERE = "Only in the app's own 3D view: this installation shows the web page instead"


def values_text(values: dict, time_text: str, scenario=None) -> str:
    """``values`` (the C++ view's ``state()["values"]``) as tab-separated
    lines for a spreadsheet: name, value, unit; above them the spacecraft,
    the time and, with ``scenario``, where the numbers come from."""
    lines = [f"Spacecraft\t{values['craft']}", f"Time\t{time_text}"]
    if scenario is not None:  # provenance on every output (UX/UI guidelines)
        lines += [f"# {line}" for line in output_provenance.scenario_lines(scenario)]
    for sheet in values["sheets"]:
        rows = ["\t".join(row).rstrip("\t") for row in sheet["rows"] if row[1]]
        lines += [f"{sheet['title']}\t{sheet['frame']}", *rows] if rows else []
    return "\n".join(lines) + "\n"


class ValuesMenu(QObject):
    """The entries under the switches, in ``menu``."""

    details_changed = Signal(str, bool)  #: a section to open or close: its key in ``DETAIL_TOGGLES``
    changed = Signal()  #: another spacecraft or reference: send :meth:`choice` to the view
    copy_requested = Signal()

    def __init__(self, menu: QMenu, toggles: dict[str, QAction], reference: str, parent: QObject):
        super().__init__(parent)
        self._toggles = [toggles[key] for key in VALUE_TOGGLES]
        for action in self._toggles:
            action.setToolTip("At the top left of the view, for the frame it shows (V: all)")
        toggles["attitudeValues"].setToolTip(
            "At the top left of the view, for the frame it shows (V: all).\nThe quaternion is as Markley and "
            "Crassidis write it: the vector part q1, q2, q3, then the scalar part q4.")
        self.details = dict.fromkeys(DETAIL_TOGGLES, False)
        self.details_action = menu.addAction("Every value (elements, quaternion, body rate and more)")
        self.details_action.setCheckable(True)
        self.details_action.setToolTip("Opens all sections, with all digits. A click on a section in the view opens or "
                                       "closes that one.")
        self.details_action.setShortcut(QKeySequence("Shift+V"))
        self.details_action.triggered.connect(self._open_all)
        self.craft_menu = menu.addMenu("Values of")
        self.craft_group = QActionGroup(self)
        self.reference_menu = menu.addMenu("Attitude relative to")
        self.reference_menu.setToolTipsVisible(True)
        self.reference_group = QActionGroup(self)
        for key, text, tip in REFERENCES:
            action = self.reference_menu.addAction(text)
            action.setCheckable(True)
            action.setData(key)
            action.setToolTip(tip)
            action.setChecked(key == reference)
            self.reference_group.addAction(action)
        if self.reference_group.checkedAction() is None:
            self.reference_group.actions()[0].setChecked(True)
        self.copy_action = menu.addAction("Copy values")
        self.copy_action.setToolTip("The values of the frame shown, as tab-separated text")
        self.copy_action.triggered.connect(self.copy_requested)
        self.switch_action = QAction("Orbit, attitude and system values", self)
        self.switch_action.setShortcut(QKeySequence("V"))
        self.switch_action.triggered.connect(self.switch)
        self.reference_group.triggered.connect(lambda _action: self.changed.emit())
        self.craft_group.triggered.connect(lambda _action: self.changed.emit())
        for action in self._toggles:  # Shift+V works, or not, without the menu having been opened
            action.toggled.connect(self.update_enabled)
        menu.aboutToShow.connect(self.update_enabled)
        self.set_crafts([])

    # -- what is chosen ------------------------------------------------------------------
    def reference(self) -> str:
        return self.reference_group.checkedAction().data()

    def craft(self) -> int:
        """The place, in the scene's spacecraft, of the one whose values are shown."""
        chosen = self.craft_group.checkedAction()
        return 0 if chosen is None else self.craft_group.actions().index(chosen)

    def choice(self) -> str:
        """The C++ view's ``setValues`` argument."""
        return json.dumps({"craft": self.craft(), "reference": self.reference()})

    def set_crafts(self, names: list[str]) -> None:
        """The spacecraft of a new scene; the chosen one stays chosen."""
        chosen = self.craft_group.checkedAction()
        kept = "" if chosen is None else chosen.data()
        for action in self.craft_group.actions():
            self.craft_group.removeAction(action)
            self.craft_menu.removeAction(action)
            action.deleteLater()
        for name in names:
            action = QAction(name, self.craft_menu)
            action.setCheckable(True)
            action.setData(name)
            self.craft_group.addAction(action)
            self.craft_menu.addAction(action)
        if names:
            self.craft_group.actions()[names.index(kept) if kept in names else 0].setChecked(True)
        self.update_enabled()

    def follow(self, craft: int | None) -> None:
        """The view follows ``craft`` now, so the values are of that one."""
        actions = self.craft_group.actions()
        if craft is not None and craft < len(actions):
            actions[craft].setChecked(True)

    # -- the sections --------------------------------------------------------------------
    def set_details(self, key: str, on: bool) -> None:
        """The section ``key`` is open now, or closed."""
        self.details[key] = on
        self.tick_details()

    def tick_details(self, shown=()) -> None:
        """Every value is ticked while all sections of the card are open;
        ``shown``: their keys, none for not known yet."""
        self.details_action.setChecked(all(self.details[key] for key in shown or DETAIL_TOGGLES))

    def _open_all(self, on: bool) -> None:
        for key in DETAIL_TOGGLES:
            self.details_changed.emit(key, on)

    # -- what can be used ----------------------------------------------------------------
    def update_enabled(self, _on: bool = False) -> None:
        native = native_view3d.library() is not None
        shown = any(action.isChecked() for action in self._toggles)
        for action in self._toggles:
            action.setEnabled(native)
            if not native:
                action.setToolTip(_NOT_HERE)
        count = len(self.craft_group.actions())
        self.details_action.setEnabled(native and shown)
        self.craft_menu.setEnabled(native and shown and count > 1)
        self.reference_menu.setEnabled(native and self._toggles[1].isChecked())
        self.copy_action.setEnabled(native and shown and count > 0)

    def switch(self) -> None:
        """V: all sections off if one is on, else all on."""
        if native_view3d.library() is None:
            return
        on = not any(action.isChecked() for action in self._toggles)
        for action in self._toggles:
            action.setChecked(on)


def copy(values: dict | None, time_text: str, scenario=None) -> bool:
    """Put ``values`` on the clipboard; False when there are none."""
    if not values or not values["sheets"]:
        return False
    QApplication.clipboard().setText(values_text(values, time_text, scenario))
    return True
