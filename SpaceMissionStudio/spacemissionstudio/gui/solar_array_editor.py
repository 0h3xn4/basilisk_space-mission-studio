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


"""The spacecraft editor's table of flexible solar arrays
(``schema.scenario.SolarArrayConfig``), one row per array."""

from __future__ import annotations


from PySide6.QtCore import Qt
from PySide6.QtWidgets import QStyledItemDelegate, QWidget

from ..schema.scenario import DEFAULT_DRIVE_ELEVATION_LIMIT_DEG, DEFAULT_DRIVE_MAX_RATE_DEG_S, SolarArrayConfig
from .data_handling_editor import _TableEditor
from .widgets import ComboBox

# How a drive (SolarArrayConfig.drive, schema 11) reads in the table: words, not the file's identifiers.
_DRIVE_TEXT = {"fixed": "fixed", "sun_tracking": "Sun tracking",
               "sun_tracking_two_axis": "Sun tracking (two axes)"}  # a test checks it covers SOLAR_ARRAY_DRIVES

# (header, attribute, kind): "text", "number", "vector" ("x, y, z"), "yesno", "drive" or "optional"
# (a number, or empty for none: the end stops drive_min_angle_deg and drive_max_angle_deg, decision SAD-8)
_COLUMNS = (
    ("Name", "name", "text"),
    ("Mass [kg]", "mass_kg", "number"),
    ("Span [m]", "span_m", "number"),
    ("Width [m]", "width_m", "number"),
    ("Hinge at [m] (x, y, z)", "hinge_position_b", "vector"),
    ("Extends toward (x, y, z)", "deploy_direction_b", "vector"),
    ("Cell-side normal (x, y, z)", "normal_b", "vector"),
    ("First mode [Hz]", "first_mode_hz", "number"),
    ("Damping ratio", "damping_ratio", "number"),
    ("Initial deflection [deg]", "initial_deflection_deg", "number"),
    ("Initial rate [deg/s]", "initial_rate_deg_s", "number"),
    ("Generates power", "generates_power", "yesno"),
    ("Drive", "drive", "drive"),
    ("Drive max rate [deg/s]", "drive_max_rate_deg_s", "number"),
    ("Drive initial angle [deg]", "drive_initial_angle_deg", "number"),
    ("Min stop [deg]", "drive_min_angle_deg", "optional"),
    ("Max stop [deg]", "drive_max_angle_deg", "optional"),
    ("Elevation limit [deg]", "drive_elevation_limit_deg", "number"),
    ("Initial elevation [deg]", "drive_initial_elevation_deg", "number"),
    ("Drive power [W]", "drive_power_w", "number"),
)


class WordDelegate(QStyledItemDelegate):
    """The editor of a cell that takes one of ``words`` (the file's
    identifier: what the cell says): a list of them (FA-25: a choice field
    offers its values)."""

    def __init__(self, words: dict[str, str], parent=None):
        super().__init__(parent)
        self._words = words

    def createEditor(self, parent, option, index):  # noqa: N802 -- Qt API name
        combo = ComboBox(parent)
        for value, words in self._words.items():
            combo.addItem(words, value)  # the words shown, the file's identifier as the item's data
        return combo

    def setEditorData(self, editor, index) -> None:  # noqa: N802 -- Qt API name
        found = editor.findText(str(index.data(Qt.ItemDataRole.EditRole) or ""), Qt.MatchFlag.MatchFixedString)
        editor.setCurrentIndex(max(found, 0))

    def setModelData(self, editor, model, index) -> None:  # noqa: N802 -- Qt API name
        model.setData(index, editor.currentText())


class SolarArrayTableWidget(_TableEditor):
    """Flexible solar arrays, one per row. Vectors are body-frame
    ``x, y, z``; "Generates power" is yes or no."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__([header for header, _, _ in _COLUMNS], parent)
        self._drive_delegate = WordDelegate(_DRIVE_TEXT, self.table)
        self.table.setItemDelegateForColumn([kind for _, _, kind in _COLUMNS].index("drive"), self._drive_delegate)
        self.table.setToolTip(
            "Each array is a flat panel on a spring-damper hinge at its root. First mode: its first bending "
            "frequency with the spacecraft held fixed, from the array's structural analysis. Mass is part of "
            "the dry mass; the inertia above is the body's without the arrays. Drive: \"Sun tracking\" turns "
            "the array about the direction it extends toward, so its cell side faces the Sun as well as one axis "
            "allows, at no more than the drive's max rate; \"fixed\" holds it at the drive's initial angle. "
            "Min and max stop: the drive turns only between them (both empty: none). \"Sun tracking (two axes)\" "
            "also tips the array about its hinge line, within the elevation limit. Drive power: drawn from the battery while it tracks.")

    def from_list(self, arrays: list[SolarArrayConfig]) -> None:
        self.table.setRowCount(0)
        for array in arrays:
            texts = []
            for _header, attribute, kind in _COLUMNS:
                value = getattr(array, attribute)
                if kind == "vector":
                    texts.append(", ".join(f"{v:g}" for v in value))
                elif kind == "yesno":
                    texts.append("yes" if value else "no")
                elif kind == "drive":
                    texts.append(_DRIVE_TEXT.get(value, value))
                elif kind == "optional":
                    texts.append("" if value is None else f"{value:g}")
                elif kind == "number":
                    texts.append(f"{value:g}")
                else:
                    texts.append(value)
            self._append_row(texts)

    def to_list(self) -> list[SolarArrayConfig]:
        """Raises ValueError naming the cell when a value doesn't parse."""
        arrays = []
        for row in range(self.table.rowCount()):
            values = {}
            for column, (header, attribute, kind) in enumerate(_COLUMNS):
                text = self._cell(row, column)
                if kind == "text":
                    values[attribute] = text
                elif kind == "number":
                    values[attribute] = self._number(row, column, "Solar array")
                elif kind == "yesno":
                    if text.lower() not in ("yes", "no"):
                        raise ValueError(f"Solar array row {row + 1}: {header} {text!r} must be yes or no")
                    values[attribute] = text.lower() == "yes"
                elif kind == "drive":
                    found = [key for key, words in _DRIVE_TEXT.items() if text.lower() in (words.lower(), key)]
                    if not found:
                        raise ValueError(f"Solar array row {row + 1}: {header} {text!r} must be "
                                         f"{' or '.join(_DRIVE_TEXT.values())}")
                    values[attribute] = found[0]
                elif kind == "optional":
                    values[attribute] = self._number(row, column, "Solar array") if text.strip() else None
                else:
                    parts = [p.strip() for p in text.split(",")]
                    try:
                        vector = [float(p) for p in parts]
                    except ValueError:
                        vector = []
                    if len(vector) != 3:
                        raise ValueError(f"Solar array row {row + 1}: {header} {text!r} must be three numbers, "
                                         "x, y, z")
                    values[attribute] = vector
            arrays.append(SolarArrayConfig(**values))
        return arrays

    def _on_add(self) -> None:
        number = self.table.rowCount() + 1
        sign = 1 if number % 2 else -1
        self._append_row([f"wing-{number}", "5", "1.2", "0.6", f"0, {0.4 * sign:g}, 0", f"0, {sign}, 0", "0, 0, 1",
                          "1", "0.01", "0", "0", "yes", "fixed", f"{DEFAULT_DRIVE_MAX_RATE_DEG_S:g}", "0", "", "",
                          f"{DEFAULT_DRIVE_ELEVATION_LIMIT_DEG:g}", "0", "0"])
