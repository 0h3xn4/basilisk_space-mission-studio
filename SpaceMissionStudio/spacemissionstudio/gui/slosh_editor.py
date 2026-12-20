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

"""The spacecraft editor's table of propellant slosh modes
(``schema.scenario.SloshConfig``, schema 19, ``engine.slosh``), one row
per mode."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QStyledItemDelegate, QWidget

from ..schema.scenario import SloshConfig
from .data_handling_editor import _TableEditor
from .widgets import ComboBox

# How a model (SloshConfig.model) reads in the table: words, not the file's identifiers.
MODEL_TEXT = {"spring_mass": "spring-mass", "pendulum": "pendulum"}  # a test checks it covers SLOSH_MODELS

# (header, attribute, kind): "text", "number", "vector" ("x, y, z") or "model"
_COLUMNS = (
    ("Name", "name", "text"),
    ("Model", "model", "model"),
    ("Mass [kg]", "mass_kg", "number"),
    ("Position [m] (x, y, z)", "position_b_m", "vector"),
    ("Axis (x, y, z)", "axis_b", "vector"),
    ("Frequency [Hz]", "frequency_hz", "number"),
    ("Damping ratio", "damping_ratio", "number"),
    ("Initial displacement [m]", "initial_displacement_m", "number"),
    ("Pendulum length [m]", "length_m", "number"),
    ("Pendulum damping [N*s/m]", "damping_n_s_m", "number"),
)


class _ModelDelegate(QStyledItemDelegate):
    """The Model cell's editor: a list of the models, in words."""

    def createEditor(self, parent, option, index):  # noqa: N802 -- Qt API name
        combo = ComboBox(parent)
        for model, words in MODEL_TEXT.items():
            combo.addItem(words, model)
        return combo

    def setEditorData(self, editor, index) -> None:  # noqa: N802 -- Qt API name
        found = editor.findText(str(index.data(Qt.ItemDataRole.EditRole) or ""), Qt.MatchFlag.MatchFixedString)
        editor.setCurrentIndex(max(found, 0))

    def setModelData(self, editor, model, index) -> None:  # noqa: N802 -- Qt API name
        model.setData(index, editor.currentText())


class SloshTableWidget(_TableEditor):
    """Propellant slosh modes, one per row. Vectors are body-frame
    ``x, y, z``."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__([header for header, _, _ in _COLUMNS], parent)
        self._model_delegate = _ModelDelegate(self.table)
        self.table.setItemDelegateForColumn([kind for _, _, kind in _COLUMNS].index("model"), self._model_delegate)
        self.table.setToolTip(
            "Each row is the part of a tank's liquid that sloshes. Spring-mass: a mass that moves along the axis "
            "from its position, at the frequency and damping ratio of the tank's slosh analysis. Pendulum: a "
            "mass on a rod of the pendulum length from the tank's centre (the position), resting along the axis, "
            "the way thrust settles the liquid. The mass is part of the dry mass.")

    def from_list(self, modes: list[SloshConfig]) -> None:
        self.table.setRowCount(0)
        for mode in modes:
            texts = []
            for _header, attribute, kind in _COLUMNS:
                value = getattr(mode, attribute)
                if kind == "vector":
                    texts.append(", ".join(f"{v:g}" for v in value))
                elif kind == "model":
                    texts.append(MODEL_TEXT.get(value, value))
                elif kind == "number":
                    texts.append(f"{value:g}")
                else:
                    texts.append(value)
            self._append_row(texts)

    def to_list(self) -> list[SloshConfig]:
        """Raises ValueError naming the cell when a value doesn't parse."""
        modes = []
        for row in range(self.table.rowCount()):
            values = {}
            for column, (header, attribute, kind) in enumerate(_COLUMNS):
                text = self._cell(row, column)
                if kind == "text":
                    values[attribute] = text
                elif kind == "number":
                    values[attribute] = self._number(row, column, "Slosh")
                elif kind == "model":
                    found = [key for key, words in MODEL_TEXT.items() if text.lower() in (words.lower(), key)]
                    if not found:
                        raise ValueError(f"Slosh row {row + 1}: {header} {text!r} must be "
                                         f"{' or '.join(MODEL_TEXT.values())}")
                    values[attribute] = found[0]
                else:
                    parts = [p.strip() for p in text.split(",")]
                    try:
                        vector = [float(p) for p in parts]
                    except ValueError:
                        vector = []
                    if len(vector) != 3:
                        raise ValueError(f"Slosh row {row + 1}: {header} {text!r} must be three numbers, x, y, z")
                    values[attribute] = vector
            modes.append(SloshConfig(**values))
        return modes

    def _on_add(self) -> None:
        number = self.table.rowCount() + 1
        self._append_row([f"tank-{number}", "spring-mass", "1", "0, 0, 0", "1, 0, 0", "0.1", "0.001", "0", "0.1",
                          "0"])
