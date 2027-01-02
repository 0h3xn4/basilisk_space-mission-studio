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
"""Scenario › Assumptions (transparency plan, Phase 3d): the project
configuration file the scenario names, and every parameter of the registry
with the value in effect, its unit and source, the changed ones in bold.

Each parameter shows its name ("Residual propellant fraction") and, as a
muted second line, its key (``propellant_budget.residual_fraction``): the
key is what the file and the command line use (UI audit B4, UI-19).
Numbers are right-aligned, a model's name left-aligned, and the areas are
section headings. The columns fit the page at 1280 x 720: the name takes
the width left, and a long value or source is elided, whole on hover and
under the table.

Selecting a parameter shows what it controls, why, and the values it may
take. A value set here is checked against those, then written into the
configuration file: only that parameter's line changes, so the file's
comments stay (``config.files.set_value``). Reset comments the line out
again. The scenario itself stores only the file's name, as it did; the page
is the form field the JSON view was until now.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
                               QWidget)

from ..config import files, models, registry
from ..config.registry import ConfigError, Configuration
from . import file_places, units
from .data_table import DataTable, Row
from .field_text import area_label, parameter_label
from .theme import SPACE, set_role
from .widgets import set_off_reason

_HEADERS = ("Parameter", "Value", "Default", "Unit", "Source")
_VALUE, _DEFAULT, _UNIT, _SOURCE = 1, 2, 3, 4
# [px] the widest these columns take at first (drag them wider): with them the
# columns fit the page at 1280 x 720, and the name takes the rest (UI-19).
_COLUMN_MAX_PX = {_VALUE: 96, _DEFAULT: 96, _UNIT: 72, _SOURCE: 152}


def _unit(unit: str) -> str:
    """A registry unit ("[deg]", "[-]") as the table shows it ("°", "")."""
    return units.shown(unit.strip().removeprefix("[").removesuffix("]"))


def _is_number(value) -> bool:
    """A number or a list of numbers (right-aligned); a model's name is text."""
    if isinstance(value, (list, tuple)):
        return bool(value) and all(_is_number(item) for item in value)
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class AssumptionsPage(QWidget):
    """``config_file_changed(str | None)``: the scenario names another file
    (or none); ``configuration_edited``: a value was written to the file."""

    config_file_changed = Signal(object)
    configuration_edited = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config_file: str | None = None
        self._base_dir_provider = None
        self._configuration: Configuration | None = None
        self._names: list[str | None] = []  # the parameter of each table row; None for an area's heading
        self._areas: list[str] = []  # the area of each table row

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE["lg"], SPACE["lg"], SPACE["lg"], SPACE["lg"])
        layout.setSpacing(SPACE["sm"])
        intro = set_role(QLabel(
            "The rules and margins the analyses use. A project configuration file changes them for this "
            "scenario; values it changes are in bold. Every result records the values it used."),
            tone="secondary")
        intro.setWordWrap(True)  # never sets the window's width (the 1280 px check)
        layout.addWidget(intro)

        row = QHBoxLayout()
        row.addWidget(QLabel("Configuration file"))
        self.file_edit = QLineEdit()
        self.file_edit.setReadOnly(True)
        self.file_edit.setPlaceholderText("None: every value is its default")
        row.addWidget(self.file_edit, 1)
        self.choose_button = QPushButton("Choose...")
        self.choose_button.setToolTip("Name an existing configuration file (YAML) for this scenario")
        self.choose_button.clicked.connect(self._on_choose)
        row.addWidget(self.choose_button)
        self.new_button = QPushButton("New...")
        self.new_button.setToolTip("Write a new configuration file listing every parameter, commented out, and "
                                   "name it for this scenario")
        self.new_button.clicked.connect(self._on_new)
        row.addWidget(self.new_button)
        self.remove_button = QPushButton("Remove")
        self.remove_button.setToolTip("Name no configuration file: every value back to its default (the file "
                                      "itself is kept)")
        self.remove_button.clicked.connect(lambda: self._name_file(None))
        row.addWidget(self.remove_button)
        layout.addLayout(row)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        # The installed plugins (spacemissionstudio.plugins, Phase 6c): shown only when there are any.
        self.plugins_label = QLabel()
        self.plugins_label.setWordWrap(True)
        layout.addWidget(self.plugins_label)
        self._show_plugins()

        self.changed_only = QCheckBox("Changed values only")
        self.changed_only.toggled.connect(self._apply_filter)
        layout.addWidget(self.changed_only)
        self.table = DataTable("No parameters.")
        self.table.set_single_pick()
        self.table.row_chosen.connect(self._on_row_chosen)
        layout.addWidget(self.table, 1)

        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        layout.addWidget(self.detail_label)
        edit_row = QHBoxLayout()
        edit_row.addWidget(QLabel("Value"))
        self.value_edit = QLineEdit()
        self.value_edit.returnPressed.connect(self._on_set)
        edit_row.addWidget(self.value_edit, 1)
        self.set_button = QPushButton("Set")
        self.set_button.clicked.connect(self._on_set)
        edit_row.addWidget(self.set_button)
        self.reset_button = QPushButton("Reset to default")
        self.reset_button.clicked.connect(self._on_reset)
        edit_row.addWidget(self.reset_button)
        layout.addLayout(edit_row)
        self.edit_error = set_role(QLabel(), tone="critical")
        self.edit_error.setWordWrap(True)
        layout.addWidget(self.edit_error)
        self._selected: str | None = None
        self.refresh()

    # -- the scenario's file ------------------------------------------------------------------
    def set_base_dir_provider(self, provider) -> None:
        """``provider()``: the scenario file's folder, or None while unsaved."""
        self._base_dir_provider = provider

    def set_config_file(self, config_file: str | None) -> None:
        """The scenario's ``config_file`` (as loaded); no signal."""
        self._config_file = config_file or None
        self.refresh()

    @property
    def config_file(self) -> str | None:
        return self._config_file

    def _base_dir(self) -> Path | None:
        base = self._base_dir_provider() if self._base_dir_provider is not None else None
        return Path(base) if base else None

    def file_path(self) -> Path | None:
        """The configuration file named, resolved (None when there is none,
        or it is relative and the scenario is not saved yet)."""
        if not self._config_file:
            return None
        if self._base_dir() is None and not Path(self._config_file).expanduser().is_absolute():
            return None
        return files.resolve_path(self._config_file, self._base_dir())

    def _name_file(self, path: Path | None) -> None:
        """Name ``path`` (relative to the scenario's folder when inside it)."""
        name = None
        if path is not None:
            base = self._base_dir()
            try:
                name = str(path.resolve().relative_to(base.resolve())) if base is not None else str(path.resolve())
            except ValueError:
                name = str(path.resolve())
        if name == self._config_file:
            return
        self._config_file = name
        self.refresh()
        self.config_file_changed.emit(name)

    def _ask_open_path(self) -> str:
        start = str(self._base_dir() or file_places.home())
        return QFileDialog.getOpenFileName(self, "Configuration file", start, "YAML (*.yaml *.yml)")[0]

    def _ask_save_path(self) -> str:
        start = str((self._base_dir() or file_places.home()) / "project.yaml")
        return QFileDialog.getSaveFileName(self, "New configuration file", start, "YAML (*.yaml *.yml)")[0]

    def _on_choose(self) -> None:
        chosen = self._ask_open_path()
        if chosen:
            self._name_file(Path(chosen))

    def _on_new(self) -> None:
        chosen = self._ask_save_path()
        if not chosen:
            return
        try:
            files.new_file(chosen)
        except ConfigError as exc:
            self.edit_error.setText(str(exc))
            return
        self._name_file(Path(chosen))

    # -- the parameters -----------------------------------------------------------------------
    def _show_plugins(self) -> None:
        from .. import plugins

        registry.parameters()  # loads them
        loaded, problems = plugins.loaded(), plugins.problems()
        text = ""
        if loaded:
            text = "Plugins: " + "; ".join(f"{p.name} ({p.distribution} {p.version})".replace(" )", ")")
                                           for p in loaded) + "."
        if problems:
            text += (" " if text else "") + "Not loaded: " + "; ".join(problems) + "."
        set_role(self.plugins_label, tone="caution" if problems else "secondary")
        self.plugins_label.setText(text)
        self.plugins_label.setVisible(bool(text))

    def refresh(self) -> None:
        """Read the file named again and show every parameter's value in effect."""
        self.file_edit.setText(self._config_file or "")
        self.remove_button.setEnabled(self._config_file is not None)
        self._configuration, error = None, ""
        if self._config_file:
            path = self.file_path()
            if path is None:
                error = (f"{self._config_file} is relative to the scenario file's folder: save the scenario "
                         "first, or choose the file again")
            else:
                try:
                    self._configuration = files.read(path)
                except ConfigError as exc:
                    error = str(exc)
        overrides = self._configuration.overrides if self._configuration is not None else {}
        if error:
            set_role(self.status_label, tone="critical")
            self.status_label.setText(f"{error}. The scenario does not validate until the file is fixed.")
        else:
            set_role(self.status_label, tone="secondary")
            self.status_label.setText(f"{len(overrides)} value(s) changed by the file." if self._config_file
                                      else "No configuration file: every value is its default.")
        rows, self._names, self._areas, area = [], [], [], None
        for parameter in registry.parameters():
            if parameter.area != area:
                area = parameter.area
                rows.append(Row((area_label(area),), tooltips={0: area}, group=True))  # a section heading
                self._names.append(None)
                self._areas.append(area)
            changed = parameter.name in overrides
            value = registry.effective(parameter.name, overrides)
            setter = None if changed else models.set_by(parameter.name, overrides)
            source = f"{setter.title} ({setter.choice})" if setter is not None else parameter.source
            plain = frozenset(column for column, shown in ((_VALUE, value), (_DEFAULT, parameter.default))
                              if not _is_number(shown))
            shown = (files.format_value(value), files.format_value(parameter.default))
            rows.append(Row((parameter_label(parameter.name), *shown, _unit(parameter.unit), source),
                            tooltips={0: f"{parameter.name}: {parameter.controls}", _VALUE: shown[0],
                                      _DEFAULT: shown[1],
                                      _SOURCE: setter.method if setter is not None else parameter.rationale or source},
                            bold=changed, plain=plain, notes={0: parameter.name}))
            self._names.append(parameter.name)
            self._areas.append(area)
        self.table.set_table(_HEADERS, rows, numeric=(_VALUE, _DEFAULT), stretch=0)
        for column, width in _COLUMN_MAX_PX.items():
            self.table.view.setColumnWidth(column, min(self.table.view.columnWidth(column), width))
        self._apply_filter()
        self._show_selected()

    def overrides(self) -> dict:
        """The values the file named changes ({} without one)."""
        return dict(self._configuration.overrides) if self._configuration is not None else {}

    def _apply_filter(self) -> None:
        if not self.changed_only.isChecked():
            self.table.set_row_filter(None)
            return
        changed = self.overrides()
        areas = {name.split(".", 1)[0] for name in changed}
        self.table.set_row_filter(lambda row: (self._names[row] in changed) if self._names[row] is not None
                                  else self._areas[row] in areas)

    def select(self, name: str) -> None:
        """Select parameter ``name`` (its details and value below the table)."""
        self._selected = name
        self._show_selected()

    def _on_row_chosen(self, row: int) -> None:
        name = self._names[row] if 0 <= row < len(self._names) else None
        if name is not None:
            self.select(name)

    def _show_selected(self) -> None:
        self.edit_error.setText("")
        name = self._selected
        editable = name is not None and self.file_path() is not None and self._configuration is not None
        # Off with the reason and what turns it on, in the tooltip (UI audit UI-42).
        set_off_reason(self.value_edit, name is not None, "Off: select a parameter in the table first.")
        no_file = "Off: choose or create a configuration file to change a value."
        set_off_reason(self.set_button, editable, no_file if name is not None else
                       "Off: select a parameter in the table first.")
        set_off_reason(self.reset_button, editable and name in self.overrides(),
                       no_file if not editable else "Off: the value is its default already.")
        if name is None:
            self.detail_label.setText("Select a parameter to see what it controls and to change it.")
            self.value_edit.clear()
            return
        parameter = registry.parameter(name)
        if parameter.kind == "model":
            limits = "one of " + "; ".join(f"{m.name} ({m.title})" for m in models.models(name))
        elif parameter.choices is not None:
            limits = "one of " + parameter.choices_text()
        else:
            bounds = [f"at least {parameter.minimum:g}" if parameter.minimum is not None else "",
                      f"at most {parameter.maximum:g}" if parameter.maximum is not None else ""]
            limits = ", ".join(b for b in bounds if b) or "any value"
        rationale = f" {parameter.rationale}" if parameter.rationale else ""
        overrides = self.overrides()
        setter = None if name in overrides else models.set_by(name, overrides)
        set_by = (f" Set to {files.format_value(registry.effective(name, overrides))} by {setter.choice}: "
                  f"{setter.title}; a value set here replaces it." if setter is not None else "")
        self.detail_label.setText(f"{name} {parameter.unit}: {parameter.controls} Source: {parameter.source}."
                                  f"{rationale} It may take {limits} ({parameter.kind}).{set_by}")
        self.value_edit.setText(files.format_value(registry.effective(name, overrides)))

    def _on_set(self) -> None:
        import yaml

        name, path = self._selected, self.file_path()
        if name is None or path is None or not self.set_button.isEnabled():
            return
        try:
            value = yaml.safe_load(self.value_edit.text())
        except yaml.YAMLError:
            value = self.value_edit.text()
        try:
            files.set_value(path, name, value)
        except ConfigError as exc:
            self.edit_error.setText(str(exc))
            return
        self.refresh()
        self.configuration_edited.emit()

    def _on_reset(self) -> None:
        name, path = self._selected, self.file_path()
        if name is None or path is None:
            return
        try:
            files.reset_value(path, name)
        except ConfigError as exc:
            self.edit_error.setText(str(exc))
            return
        self.refresh()
        self.configuration_edited.emit()
