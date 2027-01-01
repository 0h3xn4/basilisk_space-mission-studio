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
"""The spacecraft editor's tables of the moving segments of arms and booms
(``schema.arms``, schema 39, ``engine.arms``), one row per segment. The C++
tables are ``hingedSegmentTable`` and ``slidingSegmentTable``
(cpp/pages/spacecraft_tables.cpp)."""

from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidgetItem, QWidget

from ..schema.arms import HingedSegmentConfig, SlidingSegmentConfig
from .data_handling_editor import _TableEditor
from .solar_array_editor import WordDelegate
from .units import ambiguous_comma_problem, typed_number

# How what moves a joint (schema.arms.DRIVES) reads in the table; a test checks that it covers them all.
_DRIVE_TEXT = {"motor": "motor", "spring": "spring"}

# (header, attribute, kind): "text", "number", "vector" ("x, y, z"), "matrix" ("Ixx, Iyy, Izz" or all nine), "moves"
# ("time: target; time: target"), "drive" (a word) or "yesno"
_START = (("Name", "name", "text"), ("Attached to", "attached_to", "text"), ("Mass [kg]", "mass_kg", "number"))
_BODY = (("Center of mass [m] (x, y, z)", "center_of_mass_b_m", "vector"),
         ("Inertia [kg*m^2] (Ixx, Iyy, Izz)", "inertia_kg_m2", "matrix"))
_MOTOR = (("Motor or spring [Hz]", "drive_frequency_hz", "number"), ("Damping ratio", "drive_damping_ratio", "number"))
_DEPLOYMENT = (("Moved by", "drive", "drive"), ("Latch [Hz]", "latch_frequency_hz", "number"),
               ("Latch damping ratio", "latch_damping_ratio", "number"), ("Solar cells [m^2]", "cell_area_m2", "number"),
               ("Cells face (x, y, z)", "cell_normal_b", "vector"),
               ("Cells covered until the move", "cells_covered_until_move", "yesno"))
HINGED_COLUMNS = (
    *_START,
    ("Joint at [m] (x, y, z)", "joint_position_b_m", "vector"),
    ("Turns about (x, y, z)", "joint_axis_b", "vector"),
    *_BODY,
    ("Start [deg]", "initial_angle_deg", "number"),
    ("Max rate [deg/s]", "max_rate_deg_s", "number"),
    ("Max acceleration [deg/s^2]", "max_acceleration_deg_s2", "number"),
    *_MOTOR,
    ("Moves (s: °; ...)", "moves", "moves"),
    *_DEPLOYMENT,
)
SLIDING_COLUMNS = (
    *_START,
    ("Slides toward (x, y, z)", "joint_axis_b", "vector"),
    *_BODY,
    ("Start [m]", "initial_extension_m", "number"),
    ("Max speed [m/s]", "max_speed_m_s", "number"),
    ("Max acceleration [m/s^2]", "max_acceleration_m_s2", "number"),
    *_MOTOR,
    ("Moves (s: m; ...)", "moves", "moves"),
    *_DEPLOYMENT,
)
_COMMON_TIP = (" All positions and directions are in the body frame, with every joint at zero. Attached to: the "
               "segment that carries it, empty for the body. The mass is part of the dry mass; a segment without mass "
               "is only a joint. Motor: how stiffly the joint follows its command. Moves: when each move starts and "
               "where it goes, such as 10: 30; 120: 0. Moved by: a motor follows the plan; a spring is released at the "
               "one move. Latch: how stiff the joint is once it has reached its target, 0 for no latch. Solar cells "
               "make power with a power system, and turn with the segment.")
_KEPT = Qt.ItemDataRole.UserRole  # the text that the cell was shown with, and the record's value for it


def _shown(value, kind: str) -> str:
    if kind == "text":
        return value
    if kind == "number":
        return f"{value:g}"
    if kind == "yesno":
        return "yes" if value else "no"
    if kind == "drive":
        return _DRIVE_TEXT.get(value, value)
    if kind == "moves":
        return "; ".join(f"{time_s:g}: {target:g}" for time_s, target in value)
    if kind == "matrix" and len(value) == 9 and not any(value[k] for k in (1, 2, 3, 5, 6, 7)):
        value = (value[0], value[4], value[8])  # no products of inertia
    return ", ".join(f"{part:g}" for part in value)


def _numbers(text: str, between: str) -> list[float]:
    """The numbers of ``text``; empty when one does not read."""
    try:
        found = [float(part) for part in text.split(between)]
    except ValueError:
        return []
    return found if all(math.isfinite(value) for value in found) else []


def _read(text: str, kind: str):
    """The value of a cell; raises ValueError with what it must be."""
    if kind == "text":
        return text
    if kind == "number":
        try:
            found = typed_number(text)
        except ValueError:
            raise ValueError("is not a number") from None
        if not math.isfinite(found):
            raise ValueError("is not a number")
        return found
    if kind in ("yesno", "drive"):
        words = {"yes": True, "no": False} if kind == "yesno" else {words: key for key, words in _DRIVE_TEXT.items()}
        if text.lower() not in words:
            raise ValueError(f"must be {' or '.join(words)}")
        return words[text.lower()]
    if kind == "vector":
        found = _numbers(text, ",")
        if len(found) != 3:
            raise ValueError("must be three numbers, x, y, z")
        return found
    if kind == "matrix":
        found = _numbers(text, ",")
        if len(found) == 3:
            return [found[0], 0.0, 0.0, 0.0, found[1], 0.0, 0.0, 0.0, found[2]]
        if len(found) != 9:
            raise ValueError("must be Ixx, Iyy, Izz, or all nine numbers, row by row")
        return found
    moves = [_numbers(part, ":") for part in text.split(";")] if text else []
    if any(len(move) != 2 for move in moves):
        raise ValueError("must be time: target, with ; between two moves, such as 10: 30; 120: 0")
    return moves


class _SegmentTable(_TableEditor):
    """Moving segments, one per row: ``_ENTRY`` objects."""

    _ENTRY: type
    _COLUMNS: tuple = ()
    _WHAT = _NEW_NAME = _TIP = ""

    def __init__(self, parent: QWidget | None = None):
        super().__init__([header for header, _, _ in self._COLUMNS], parent)
        self.table.setToolTip(self._TIP + _COMMON_TIP)
        self._drive_delegate = WordDelegate(_DRIVE_TEXT, self.table)
        self.table.setItemDelegateForColumn([kind for _, _, kind in self._COLUMNS].index("drive"), self._drive_delegate)

    def _append_entry(self, segment) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        for column, (_header, attribute, kind) in enumerate(self._COLUMNS):
            value = getattr(segment, attribute)
            text = _shown(value, kind)
            item = QTableWidgetItem(text)
            item.setData(_KEPT, (text, value))
            self.table.setItem(row, column, item)

    def from_list(self, segments: list) -> None:
        self.table.setRowCount(0)
        for segment in segments:
            self._append_entry(segment)

    def to_list(self) -> list:
        """Raises ValueError naming the cell when a value doesn't parse. A
        cell that nobody changed gives the number it had, every digit."""
        segments = []
        for row in range(self.table.rowCount()):
            values = {}
            for column, (header, attribute, kind) in enumerate(self._COLUMNS):
                text = self._cell(row, column)
                kept = self.table.item(row, column).data(_KEPT)
                if kept is not None and kept[0] == text:
                    values[attribute] = kept[1]
                    continue
                ambiguous = ambiguous_comma_problem(text) if kind == "number" else ""
                if ambiguous:
                    raise ValueError(f"{self._WHAT} row {row + 1}: {header} {ambiguous}")
                try:
                    values[attribute] = _read(text, kind)
                except ValueError as problem:
                    raise ValueError(f"{self._WHAT} row {row + 1}: {header} {text!r} {problem}") from None
            segments.append(self._ENTRY(**values))
        return segments

    def _on_add(self) -> None:
        self._append_entry(self._ENTRY(f"{self._NEW_NAME}-{self.table.rowCount() + 1}"))


class HingedSegmentTableWidget(_SegmentTable):
    """The segments that turn."""

    _ENTRY = HingedSegmentConfig
    _COLUMNS = HINGED_COLUMNS
    _WHAT, _NEW_NAME = "Hinged segment", "arm"
    _TIP = "Each row is a rigid segment that turns about a line through its joint."


class SlidingSegmentTableWidget(_SegmentTable):
    """The segments that slide."""

    _ENTRY = SlidingSegmentConfig
    _COLUMNS = SLIDING_COLUMNS
    _WHAT, _NEW_NAME = "Sliding segment", "mast"
    _TIP = "Each row is a rigid segment that slides along a line."
