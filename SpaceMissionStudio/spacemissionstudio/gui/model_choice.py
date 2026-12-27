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
"""A selectable model, offered where it is used (transparency R4-20,
decisions MIP-1 to MIP-4).

A choice of model (``config.models``, a registry parameter of kind
"model") is set in the project configuration file, as on Scenario ›
Assumptions. :class:`ModelChoiceField` shows the model in effect on the
page that uses it, with its method in the tooltip, and writes another
choice into that file. Without a configuration file it shows the model
in effect and says where to name one.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..config import files, models, registry
from ..config.registry import ConfigError
from .theme import set_role
from .widgets import ComboBox, set_off_reason

#: Why the field is off: the scenario names no configuration file to write the choice into.
NO_CONFIGURATION = ("Off: the scenario names no project configuration file. Name one on Scenario › Assumptions to "
                    "choose the model here.")


def model_text(found) -> str:
    """The tooltip of a model: its title, method and assumptions."""
    return f"{found.title}. {found.method} Assumes: {'; '.join(found.assumptions)}."


def shown(choice: str, path: Path | None, overrides: dict) -> dict:
    """What a field for ``choice`` shows with the project configuration file
    ``path`` (or None), which sets ``overrides``: the model in effect, its
    tooltip, why another one can't be chosen (or None), and the note."""
    name = registry.effective(choice, overrides)
    return {"name": name, "tip": f"{model_text(models.model(choice, name))} Parameter {choice}.",
            "off": NO_CONFIGURATION if path is None else None,
            "note": "The default. Name a configuration file on Scenario › Assumptions to choose another."
            if path is None else f"Set in {path.name} ({choice})." if choice in overrides else
            f"The default; a choice here goes into {path.name}."}


def offer(choice: str) -> dict:
    """``choice`` for a C++ page (``cpp/pages/model_choice.h``)."""
    return {"choice": choice, "says": registry.parameter(choice).controls,
            "models": [{"name": found.name, "title": found.title, "tip": model_text(found)}
                       for found in models.models(choice)]}


class _ModelChoice:
    """The choice ``choice`` (e.g. ``"dynamics.shadowing_bodies"``).
    :meth:`set_configuration` gives the file and the values it sets; a
    choice made writes the file, then ``edited`` is sent so the page reads
    the configuration again."""

    choice: str
    _path: Path | None = None
    _overrides: dict = {}
    _source = None

    def _show(self, values: dict) -> None:
        raise NotImplementedError

    def set_configuration(self, path, overrides: dict) -> None:
        """``path``: the project configuration file, or None; ``overrides``:
        the values it sets."""
        self._path = Path(path) if path is not None else None
        self._overrides = dict(overrides or {})
        self._show(shown(self.choice, self._path, self._overrides))

    def set_source(self, configuration) -> None:
        """Read the file and its values from ``configuration`` (the
        Assumptions page: ``file_path()`` and ``overrides()``), now and at
        each :meth:`refresh`."""
        self._source = configuration
        self.refresh()

    def refresh(self) -> None:
        """The configuration again, from the source set (if any)."""
        if self._source is not None:
            self.set_configuration(self._source.file_path(), self._source.overrides())

    def choose(self, name: str) -> None:
        """The user chose the model ``name``."""
        if self._path is None or name == registry.effective(self.choice, self._overrides):
            return
        try:
            if name == registry.parameter(self.choice).default:
                files.reset_value(self._path, self.choice)  # back to the default: the line commented out
                self._overrides.pop(self.choice, None)
            else:
                files.set_value(self._path, self.choice, name)
                self._overrides[self.choice] = name
        except ConfigError as exc:
            self._show(shown(self.choice, self._path, self._overrides) | {"note": str(exc)})
            return
        self.set_configuration(self._path, self._overrides)
        self.edited.emit(self.choice)


class ModelChoiceField(_ModelChoice, QWidget):
    """A list of the models of a choice and a note under it."""

    edited = Signal(str)  # the choice

    def __init__(self, choice: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.choice = choice
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.combo = ComboBox()
        for found in models.models(choice):
            self.combo.addItem(found.title, found.name)
            self.combo.setItemData(self.combo.count() - 1, model_text(found), Qt.ItemDataRole.ToolTipRole)
        self.combo.setAccessibleName(registry.parameter(choice).controls)
        row.addWidget(self.combo, 1)
        layout.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        set_role(self.note, tone="secondary")
        layout.addWidget(self.note)
        self.combo.activated.connect(lambda _index: self.choose(self.current()))
        self.set_configuration(None, {})

    def current(self) -> str:
        """The model shown (its name)."""
        return self.combo.currentData()

    def _show(self, values: dict) -> None:
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(max(self.combo.findData(values["name"]), 0))
        self.combo.blockSignals(False)
        self.combo.setToolTip(values["tip"])
        set_off_reason(self.combo, values["off"] is None, NO_CONFIGURATION)
        self.note.setText(values["note"])


class NativeModelChoice(_ModelChoice, QObject):
    """The same for the field that the C++ ``page`` (a
    :class:`native_pages.NativePage`) has for ``choice``."""

    edited = Signal(str)  # the choice

    def __init__(self, page, choice: str):
        super().__init__(page)
        self.choice, self._page = choice, page
        self.combo, self.note = page.field(f"model {choice}"), page.field(f"model {choice} note")
        page.asked.connect(self._on_asked)
        self.set_configuration(None, {})

    def current(self) -> str:
        """The model shown (its name)."""
        return self.combo.currentData()

    def _show(self, values: dict) -> None:
        self._page.tell({f"model {self.choice}": values})

    def _on_asked(self, what: str, of) -> None:
        if what == "choose model" and of[0] == self.choice:
            self.choose(of[1])
