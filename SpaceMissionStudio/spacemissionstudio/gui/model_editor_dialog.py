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

"""The 3D model editor: build a spacecraft's model from simple shapes or
imported ``.obj`` groups, and see the mass properties and facets it gives.

Left, the parts; in the middle, the selected part's form; right, the 3D
view (:mod:`.model_view_widget`). The part form also gives the part its
material, maturity and subsystem, and each face a material and
reflection coefficients of its own. Above, a header strip (review slice
S9, ME-12): the totals, what OK applies to the spacecraft, and the two
switches that decide it. Below, nine tabs: **Mass
properties** (computed from the parts, typed in, or imported from a
file), **Mass report** (per part, inertia about a chosen point, exports:
:class:`~.model_check_tabs.MassReportTab`), **Measure and check**
(distances, bounding box, overlaps: :class:`~.model_check_tabs.CheckTab`),
**Surfaces** (the facets drag and solar pressure will act on),
**Equipment** (what is mounted on the model, drawn in the view with its
field of view or plume cone), **Stowed** (each part's pose folded for
launch, and the view of either configuration), **Materials** (the
model's own, beside the library's), **Budget and launcher** (the mass
budget's policy and limit, the launcher envelope) and **Use** (what the
next run takes from the model, and an ``.obj`` export). Every change recomputes the model
(``model3d.model.derive``) a moment later.

The dialog edits a copy of the model, and of the spacecraft's devices when
given (their mounts are edited in the Equipment tab);
:meth:`ModelEditorDialog.model` and :meth:`ModelEditorDialog.devices`
return them after OK, and :func:`apply_device_mounts` copies the devices'
mounts back. Applying the model to the spacecraft's fields is the
spacecraft editor's job.

The editor is a window of its own (:meth:`ModelEditorDialog.show_window`):
not modal, so the rest of the application stays usable while it is open,
and not attached to the window that opened it, so it moves, minimises and
stacks on its own. Its owner applies the result when it emits
``accepted``.

The same editor can also show inside the main window, as the pages of the
Spacecraft model area (workspaces review slice M-2,
:mod:`.model_workspace`): :meth:`ModelEditorDialog.embed` puts it in a host
page, and an editor that shows while :func:`shown_in` lasts goes into that
host instead of a window. Embedded, OK is "Apply to <spacecraft>", Cancel
is "Discard changes" (both still emit ``accepted`` and ``finished`` for
the owner), Esc and Enter do not close it, and "Open in own window" moves
it back into a window of its own with its edits. Files it writes (a copied ``.obj``, an IDM-CIC import's
meshes) go beside the scenario file, so it refuses to write while the
scenario has no folder of its own: unsaved, a built-in template, or a
read-only folder.
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import os
import shutil
import time
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QColor, QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QApplication, QButtonGroup, QCheckBox,
                               QColorDialog, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QMenu, QMessageBox, QPushButton, QRadioButton,
                               QScrollArea, QSizePolicy, QSplitter, QStyle, QToolButton, QVBoxLayout, QWidget)
from shiboken6 import isValid

from . import export_log, file_places, model_part_form, native_pages
from ..model3d import equipment as equipment_module
from ..model3d import groups as groups_module
from ..model3d import mass_import, mass_report, mesh_files, obj_io, placement
from ..model3d import model as model3d
from ..schema import references
from ..schema.scenario import (MESH_UNITS, MODEL_SHAPE_DIMENSIONS, MODEL_SHAPE_FACES, ModelMassPropertiesConfig,
                               ModelMeshConfig, ModelPartConfig, ScenarioValidationError, SpacecraftModelConfig,
                               name_error)
from .feedback import report, show_dialog_error, show_toast
from .field_paths import tag
from .load_scenario_widget import TEMPLATES_DIR
from .model_check_tabs import CheckTab, MassReportTab
from .model_equipment_tabs import EquipmentTab, StowedTab
from .model_groups_tab import GroupsTab
from . import model_joints_tab as joints_module
from .model_joints_tab import JointsTab
from .model_placement import PlacementRow, place_against_dialog, point_axis_dialog
from .model_property_tabs import BudgetLauncherTab, FacePropertiesTable, MaterialsTab, fill_material_combo
from .model_undo import SnapshotHistory
from .model_view_widget import ModelViewWidget
from .model_worker import SerialWorker
from .theme import ROW_HEIGHT, SPACE, TOKENS, icon, set_role
from .theme.palettes import swatch_style
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import (ComboBox, PreciseDoubleSpinBox, SpinBox, TabWidget, connect_while_alive, finish_form,
                      make_window, own_tooltip, precise_spin, set_off_reason, show_window)

_RECOMPUTE_DELAY_MS = 150  # [ms] after the last edit
# The mesh files the editor reads and writes (review slice S10). Qt's patterns are case-sensitive on Linux.
_IMPORT_FILTER = ("3D models (*.obj *.OBJ *.stl *.STL *.gltf *.GLTF *.glb *.GLB *.step *.STEP *.stp *.STP "
                  "*.bdf *.BDF *.nas *.NAS);;"
                  "Wavefront OBJ (*.obj *.OBJ);;STL (*.stl *.STL);;glTF (*.gltf *.GLTF *.glb *.GLB);;"
                  "STEP (*.step *.STEP *.stp *.STP);;Nastran bulk data (*.bdf *.BDF *.nas *.NAS)")
# glTF for STK (review slice S15, model3d.gltf_stk): joints as articulations, mounts as attach points.
_STK_FILTER = "glTF for STK, with joints and attach points (*.glb *.gltf)"
_EXPORT_SUFFIXES = {"Wavefront OBJ (*.obj)": ".obj", "glTF binary (*.glb)": ".glb", "glTF (*.gltf)": ".gltf",
                    _STK_FILTER: ".glb"}
_EXPORT_FILTER = ";;".join(_EXPORT_SUFFIXES)
# A model whose last derive took longer than this, or whose mesh files are larger, is derived in a worker
# (review ME-10): a 389 000-triangle export froze the window 3.3 s on its first derive.
_BACKGROUND_DERIVE_S = 0.05  # [s] design rule 6
_BACKGROUND_FILE_BYTES = 2_000_000  # [B] about 40 000 triangles of .obj text

# What "Add" puts in: a sensible size and mass to start from.
# A new part's size and how its mass spreads. It starts at 0 kg (review ME-14: a placeholder shape added for
# its looks brought 80 kg with it and changed the total at once); its list row and form say it needs a mass.
_NEW_PARTS = {
    "box": ({"x": 0.5, "y": 0.5, "z": 0.5}, "solid"),  # [m]
    "prism": ({"width_across_flats": 1.0, "height": 1.0}, "solid"),  # [m]
    "cylinder": ({"diameter": 0.3, "height": 0.5}, "solid"),  # [m]
    "cone": ({"base_diameter": 0.6, "height": 0.25}, "shell"),  # [m]
    "sphere": ({"diameter": 0.3}, "solid"),  # [m]
    "panel": ({"width": 1.0, "length": 2.0, "thickness": 0.03}, "shell"),  # [m]
}
_ADD_LABELS = {"box": "Box", "prism": "Prism (octagon; any number of sides)", "cylinder": "Cylinder",
               "cone": "Cone", "sphere": "Sphere", "panel": "Panel (flat plate)"}
_UP_AXIS_LABELS = {"z": "Z up (as the body frame)", "y": "Y up (most modelling tools)"}
# The caption of each box of a vector row (model editor review ME-07): which component it holds.
_XYZ = ("x", "y", "z")
_ROLL_PITCH_YAW = ("roll", "pitch", "yaw")
# The bottom tabs, in order: the Spacecraft model area lists them as its pages (model_workspace).
TAB_TITLES = ("Mass properties", "Mass report", "Measure and check", "Surfaces", "Equipment", "Stowed", "Groups",
              "Joints", "Materials", "Budget and launcher", "Use")
_UNDO_TOAST_MS = 4000  # [ms] "Deleted bus. Undo: Ctrl+Z." stays this long
_DONE_TOAST_MS = 2000  # [ms] "Undone: ..." and "Redone: ..."


# The hosts that take the editors shown while shown_in() lasts, innermost last.
_OPENING_HOSTS: list = []


@contextlib.contextmanager
def shown_in(host):
    """While this lasts, an editor asked to show (:meth:`ModelEditorDialog.show_window`)
    goes into ``host`` instead of a window of its own: ``host.take_editor(editor)``
    embeds it (the Spacecraft model area opening a spacecraft's editor
    through its owner, ``SpacecraftListEditor.open_model_editor``)."""
    _OPENING_HOSTS.append(host)
    try:
        yield host
    finally:
        _OPENING_HOSTS.remove(host)


def _spin(minimum: float, maximum: float, value: float, decimals: int = 3, step: float = 0.1,
          suffix: str = "") -> PreciseDoubleSpinBox:
    return precise_spin(minimum, maximum, value, decimals=decimals, step=step, suffix=suffix)


def _row(*widgets) -> QWidget:
    holder = QWidget()
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        if isinstance(widget, PreciseDoubleSpinBox):
            widget.setMinimumWidth(70)  # [px] three to a row must fit the form column
            widget.setButtonSymbols(PreciseDoubleSpinBox.ButtonSymbols.NoButtons)
        # A tick box keeps its own width, so its text is never cut (UI audit UI-28: "Shov").
        layout.addWidget(widget, 0 if isinstance(widget, QCheckBox) else 1)
    return holder


def _captioned_row(boxes, captions, what: str) -> QWidget:
    """``boxes`` side by side, each with a small caption under it (x, y, z
    or roll, pitch, yaw: model editor review ME-07) that screen readers read
    with ``what`` as the box's name. Under, not beside: three boxes and
    their captions in one line did not fit the form column at 1280 px."""
    holder = QWidget()
    grid = QGridLayout(holder)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setVerticalSpacing(0)
    for column, (box, caption) in enumerate(zip(boxes, captions, strict=True)):
        label = set_role(QLabel(caption), role="caption")
        label.setBuddy(box)
        box.setAccessibleName(f"{what} {caption}")
        box.setMinimumWidth(70)  # [px] three to a row must fit the form column
        box.setButtonSymbols(PreciseDoubleSpinBox.ButtonSymbols.NoButtons)
        grid.addWidget(box, 0, column)
        grid.addWidget(label, 1, column, Qt.AlignmentFlag.AlignHCenter)
        grid.setColumnStretch(column, 1)
    return holder


def _shortcut_keys(standard: QKeySequence.StandardKey, *extra: str) -> list[QKeySequence]:
    """The platform's keys for ``standard`` and ``extra``, each once; never
    Alt+Backspace (in Undo's keys on Linux: it edits text)."""
    keys = []
    for sequence in [*QKeySequence.keyBindings(standard), *(QKeySequence(text) for text in extra)]:
        if sequence != QKeySequence("Alt+Backspace") and sequence not in keys:
            keys.append(sequence)
    return keys


class _FieldUndoKeys(QObject):
    """The editor's Undo and Redo keys while a text field has the focus.
    A field takes Ctrl+Z for its own text even when it has nothing to undo,
    so the editor's Undo never came; with this filter on it the field keeps
    the keys only while it has its own text to undo or redo."""

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._undo = _shortcut_keys(QKeySequence.StandardKey.Undo)
        self._redo = _shortcut_keys(QKeySequence.StandardKey.Redo, "Ctrl+Y", "Ctrl+Shift+Z")

    def watch(self, widget: QWidget) -> None:
        """Watch ``widget`` (a line edit, or the spin box around one), once."""
        if not widget.property("sms_model_undo_keys"):
            widget.setProperty("sms_model_undo_keys", True)
            widget.installEventFilter(self)

    def eventFilter(self, watched, event):  # noqa: N802 -- Qt API name
        kind = event.type()
        if kind not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) or not isinstance(event, QKeyEvent):
            return False
        edit = watched.lineEdit() if isinstance(watched, QAbstractSpinBox) else watched
        if not isinstance(edit, QLineEdit):
            return False
        pressed = QKeySequence(event.keyCombination())
        editor = self.parent()
        if pressed in self._undo:
            passed, act = not edit.isUndoAvailable(), "undo"
        elif pressed in self._redo:
            passed, act = not edit.isRedoAvailable(), "redo"
        else:
            return False
        if kind == QEvent.Type.ShortcutOverride:
            return passed  # True: the field does not take it, the editor's shortcut runs
        # Embedded, the editor takes the key itself (no shortcut): the field would undo its own text again.
        if passed and getattr(editor, "host", None) is not None:
            getattr(editor, act)()
            return True
        return False


def _scrolled(widget: QWidget) -> QScrollArea:
    """``widget`` in a scroll area: a tall tab scrolls rather than squeezing
    the parts, the form and the 3D view above it."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidget(widget)
    return area


def unique_name(base: str, taken: list[str]) -> str:
    """``base``, or ``base 2``, ``base 3``... -- the first not in ``taken``.
    Characters a part name cannot hold become ``_``."""
    cleaned = "".join("_" if (c in '/\\:*?"<>|.' or ord(c) < 32) else c for c in base).strip() or "part"
    if name_error("part", cleaned) is not None:
        cleaned = f"{cleaned}_"
    if cleaned not in taken:
        return cleaned
    k = 2
    while f"{cleaned} {k}" in taken:
        k += 1
    return f"{cleaned} {k}"


class _ImportOptionsDialog(QDialog):
    """Units, up axis and whether to copy a mesh file beside the scenario.
    A glTF file fixes its units and up axis (metres, +Y up), a STEP file
    its units (metres, as the STEP reader gives them): they are shown, not
    asked."""

    def __init__(self, path: Path, can_copy: bool, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Import {path.name}")
        layout = QVBoxLayout(self)
        frame = mesh_files.fixed_frame(path)
        kind = {".stl": "STL files", ".obj": ".obj files"}.get(path.suffix.lower(), "These files")
        if frame is None:
            text = f"{kind} store neither a unit nor which way is up: say what this one uses."
        elif mesh_files.is_step(path):
            text = "A STEP file says its unit, and the STEP reader gives the model in metres. Say which way is up."
        else:
            text = "glTF files are in metres with +Y up, as the format says: the import turns them to +Z up."
        note = QLabel(text)
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QFormLayout()
        self.units = ComboBox()
        for unit in MESH_UNITS:
            self.units.addItem({"m": "metres", "mm": "millimetres", "cm": "centimetres", "in": "inches"}[unit], unit)
        form.addRow("Units", self.units)
        self.up_axis = ComboBox()
        for axis, label in _UP_AXIS_LABELS.items():
            self.up_axis.addItem(label, axis)
        form.addRow("Up axis", self.up_axis)
        for combo, value in zip((self.units, self.up_axis), frame or (None, None)):
            if value is not None:
                combo.setCurrentIndex(combo.findData(value))
                set_off_reason(combo, False, "The file's format fixes it.")
        layout.addLayout(form)
        self.copy_check = QCheckBox("Copy the file into the scenario's folder (models/)")
        self.copy_check.setEnabled(can_copy)
        self.copy_check.setChecked(can_copy)
        self.copy_check.setToolTip("Keeps the scenario and its model together when you move or share them."
                                   if can_copy else "Save the scenario as your own file first to copy models beside it.")
        layout.addWidget(self.copy_check)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


def _part_label(part) -> str:
    """A part's row in the parts list: its name and shape, its group, "hidden" when it is not shown and
    "needs a mass" when it counts toward the mass with 0 kg (review ME-14)."""
    return (f"{part.name}  ({part.shape})" + (f"  in {part.group}" if part.group else "")
            + ("" if part.visible else "  hidden")
            + ("  needs a mass" if part.counts_toward_mass and part.mass_kg <= 0.0 else ""))


def apply_device_mounts(target, devices) -> bool:
    """Copy the mounts of ``devices`` (as :meth:`ModelEditorDialog.devices`
    returns them) onto spacecraft ``target``'s sensors, actuators and RF
    antenna, matched by name; returns whether one changed."""
    if devices is None:
        return False
    changed = False
    for source in ("sensors", "actuators"):
        mounts = {device.name: device.mount for device in getattr(devices, source)}
        for device in getattr(target, source):
            if device.name in mounts and getattr(device, "mount", None) != mounts[device.name]:
                device.mount = copy.deepcopy(mounts[device.name])
                changed = True
    if target.rf_link is not None and devices.rf_link is not None \
            and target.rf_link.antenna_mount != devices.rf_link.antenna_mount:
        target.rf_link.antenna_mount = copy.deepcopy(devices.rf_link.antenna_mount)
        changed = True
    return changed


def uses_note(simulation_mode: str | None) -> str:
    """What the next run takes from an applied model in a scenario of this
    simulation mode; empty when the mode is not known."""
    if simulation_mode == "orbit_only":
        return ("This scenario runs orbit only (Simulation mode, on the Scenario page): the next run uses the "
                "dry mass, for drag and solar pressure. The center of mass, inertia and facets take effect "
                "in a full-attitude run.")
    if simulation_mode:
        return ("The next run uses the mass, center of mass and inertia in the attitude dynamics, and the "
                "facets for the drag and solar pressure forces and torques (when drag or solar pressure is "
                "on).")
    return ""


def _shown_model(model, base_dir, cache, derived, configuration: str, preview: dict | None):
    """The model the view draws: ``derived`` itself when deployed with no
    Deploy preview, else the model derived in ``configuration`` with the
    preview's joint angles (slice S13)."""
    if configuration == "deployed" and preview is None:
        return derived
    return model3d.derive(model, base_dir, cache=cache, configuration=configuration, joint_angles=preview)


class ModelEditorDialog(QDialog):
    """Edits a copy of a :class:`SpacecraftModelConfig` (see the module
    docstring). ``base_dir`` is the scenario file's folder: mesh paths are
    stored relative to it, and imports can be copied into it. ``devices``
    (anything with ``sensors``, ``actuators``, ``rf_link`` and
    ``comms_pointing``, such as the spacecraft) is copied: its mounts are
    edited in the Equipment tab and its items drawn in the view.
    ``base_dir`` may also be a callable returning the folder, so the editor
    follows a scenario saved under a new name while it is open.
    ``accept_check``, when set, is called on OK and returns why the result
    cannot be applied now ('' when it can): OK then keeps the window open."""

    def __init__(self, model: SpacecraftModelConfig | None, spacecraft_name: str = "sat-1",
                 base_dir=None, parent: QWidget | None = None, simulation_mode: str | None = None, devices=None,
                 previous_import=None):
        super().__init__(parent)
        make_window(self)  # a window of its own (show_window), with the buttons of one; not a dialog frame
        self.accept_check = None
        self._host = None  # the page it shows in, when embedded (embed); None: a window of its own
        self._window_parent = parent  # the owner it goes back to as a window (pop_out)
        # The spacecraft's earlier IDM-CIC import record (re-import compares with it), and the one an import
        # here makes (import_record(); the caller keeps it with the scenario on OK).
        self._previous_import = previous_import
        self._import_record = None
        self._device_import = None  # (plan, device choices) of an IDM-CIC import: device_import()
        self._power_import = None  # (plan, power choice) of an IDM-CIC import: power_import()
        self._origin_shift = [0.0, 0.0, 0.0]  # [m] how far imports here moved the origin: origin_shift()
        self._devices = None if devices is None else SimpleNamespace(
            sensors=copy.deepcopy(list(devices.sensors)), actuators=copy.deepcopy(list(devices.actuators)),
            rf_link=copy.deepcopy(devices.rf_link), comms_pointing=copy.deepcopy(getattr(devices, "comms_pointing",
                                                                                         None)),
            # Read only: the Joints tab takes a hinge line from one (slice S13); OK writes none back.
            solar_arrays=copy.deepcopy(list(getattr(devices, "solar_arrays", None) or [])),
            power=copy.deepcopy(getattr(devices, "power", None)),  # read only: the STK export's panel efficiency
            part_names={})  # the parts renamed here, old name to new: renamed_parts()
        self._simulation_mode = simulation_mode
        self.setWindowTitle(f"3D model: {spacecraft_name}")
        self.resize(1280, 820)
        self._spacecraft_name = spacecraft_name
        self._base_dir_source = base_dir
        self._model = copy.deepcopy(model) if model is not None else SpacecraftModelConfig(parts=[])
        self._original = (copy.deepcopy(self._model), copy.deepcopy(self._devices))  # Close asks when they differ
        self._cache = model3d.MeshCache()
        self.derived: model3d.DerivedModel = model3d.DerivedModel()
        self.shown: model3d.DerivedModel = self.derived  # what the view draws: the deployed or stowed model
        self.items: list = []  # the mounted equipment drawn (model3d.equipment.MountedItem)
        self._loading_form = False
        self._history: SnapshotHistory | None = None  # the undo steps (ME-02), from the end of __init__
        self._pending_edit: tuple[str, object] = ("", None)  # (label, key) of the edit _schedule records
        self._restoring = False  # an undo or redo is being shown: its loads record nothing
        self._groups_editing = False  # the Groups tab's own edit: it keeps its tree (and the field typed in)
        self._joint_preview: dict | None = None  # the Deploy slider's joint angles shown in the view (S13)
        self._recompute_timer = QTimer(self)
        self._recompute_timer.setSingleShot(True)
        self._recompute_timer.setInterval(_RECOMPUTE_DELAY_MS)
        self._recompute_timer.timeout.connect(self._recompute_soon)
        # Detailed models are read, derived and drawn in workers (review ME-10).
        self._deriver = SerialWorker(self)
        self._deriver.finished.connect(self._on_derived)
        self._reader = SerialWorker(self)
        self._reader.finished.connect(self._on_read)
        self._import_request: tuple = ()  # (path, units, up axis, copy to the scenario) of the import being read
        self._last_derive_s = 0.0  # [s] how long the last derive took

        outer = QVBoxLayout(self)
        outer.addWidget(self._build_header())
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_parts_panel())
        self._form_area = QScrollArea()
        self._form_area.setWidgetResizable(True)
        self._form_area.setMinimumWidth(460)
        splitter.addWidget(self._form_area)
        self.view = ModelViewWidget()
        editing = getattr(self.view, "enable_editing", None)  # handles and Larger view (S4); a stand-in has none
        if editing is not None:
            editing()
        splitter.addWidget(self.view)
        splitter.setStretchFactor(2, 1)
        # The view has the most room (review S4: a larger default view share); the form scrolls.
        splitter.setSizes([210, 460, 610])
        self._parts_split = splitter

        vertical = QSplitter(Qt.Orientation.Vertical)
        vertical.addWidget(splitter)
        vertical.addWidget(self._build_bottom_tabs())
        vertical.setSizes([560, 240])
        # On a small screen the parts, the form (it scrolls) and the view give up the height, and the tabs
        # below keep theirs (UI audit UI-01).
        vertical.setStretchFactor(0, 1)
        vertical.setStretchFactor(1, 0)
        outer.addWidget(vertical)
        self._larger_view = False  # the 3D view has the whole window (S4)
        self._tabs_wanted = True  # the bottom tabs are shown when the view gives the room back

        self.messages = NoteList("warning")  # each problem on its own row
        outer.addWidget(self.messages)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_ok)
        buttons.rejected.connect(self.reject)
        self.button_box = buttons
        outer.addWidget(buttons)
        outer.addWidget(self._build_page_buttons())

        self._refresh_parts_list()
        self._load_use_tab()
        self._load_mass_tab()
        if self._model.parts:
            self.parts_list.setCurrentRow(0)
        else:
            self._show_part_form(None)
        if self._heavy():  # a detailed CAD export: the window opens at once and fills in (ME-10)
            self._recompute_soon()
        else:
            self.recompute_now()
        self._tag_fields()
        # Units in the fields, optional groups collapse (M4a); one label column per area, not one for the
        # whole window: the part form lined up with the Equipment tab's wide labels (review ME-03).
        for page in self._tab_pages:
            finish_form(page)
        self._history = SnapshotHistory.start(self._state(), self._extra())
        self._field_keys = _FieldUndoKeys(self)
        self._build_shortcuts()
        self._update_undo_buttons()
        QApplication.instance().focusChanged.connect(self._on_focus_changed)
        self._connect_view()

    # The index in inertia_kg_m2 (row-major 3 x 3) of each typed moment and product.
    _INERTIA_INDEX = {"Ixx": 0, "Iyy": 4, "Izz": 8, "Ixy": 1, "Ixz": 2, "Iyz": 5}

    def _tag_fields(self) -> None:
        """The dialog's own widgets' fields of the spacecraft (gui.field_paths,
        TR-R1a-19b): the parts list, the mass properties and their source,
        the model's flags."""
        for widget in (self.parts_list, self.add_button, self.duplicate_button, self.delete_button):
            tag(widget, "model.parts")
        for button in self.source_buttons.values():
            tag(button, "model.mass_properties_source")
        tag(self.typed_mass, "model.mass_properties.mass_kg")
        for index, box in enumerate(self.typed_com):
            tag(box, f"model.mass_properties.center_of_mass_b_m[{index}]")
        for key, box in self.typed_inertia.items():
            tag(box, f"model.mass_properties.inertia_kg_m2[{self._INERTIA_INDEX[key]}]")
        tag(self.apply_mass_check, "model.apply_mass_properties")
        tag(self.apply_facets_check, "model.apply_facets")

    # -- the window --------------------------------------------------------------------------------------------

    def show_window(self) -> None:
        """Show the editor as a window of its own, in front: not modal, and
        not attached to the window that opened it (a window manager moves a
        modal dialog with its parent, and keeps a transient one above it).
        Opened from inside a modal dialog it stays that dialog's transient
        window, the one kind a modal dialog leaves usable.

        Embedded, or asked while :func:`shown_in` lasts, its host shows it
        instead (``host.take_editor``): one editor per spacecraft, where it
        is."""
        host = self._host if self._host is not None else (_OPENING_HOSTS[-1] if _OPENING_HOSTS else None)
        if host is not None:
            host.take_editor(self)
            return
        show_window(self)

    @property
    def host(self):
        """The page the editor shows in (:meth:`embed`), or None for a window of its own."""
        return self._host

    def embed(self, host) -> None:
        """The editor as a page of ``host``, which puts it in its layout: no
        window frame, "Apply to <spacecraft>" and "Discard changes" for OK
        and Cancel, and "Open in own window". The bottom tabs' bar is the
        host's to hide (its side list names them)."""
        self._host = host
        if self.windowType() != Qt.WindowType.Widget:
            self.setWindowFlags(Qt.WindowType.Widget)
        self._show_buttons()
        self._show_header()

    def pop_out(self) -> None:
        """Back in a window of its own, in front, with its edits (Open in
        own window): its host lets it go first (``host.release_editor``)."""
        host, self._host = self._host, None
        if host is None:
            return
        host.release_editor(self)
        self.bottom_tabs.tabBar().show()
        self.set_tabs_shown(True)
        self.setParent(self._window_parent)
        make_window(self)
        self._show_buttons()
        self._show_header()
        self.resize(1280, 820)
        show_window(self)

    def set_tabs_shown(self, shown: bool) -> None:
        """Embedded, on the Parts page: the bottom tabs out of the way, so
        the parts, the form and the view have the height."""
        self._tabs_wanted = bool(shown)
        self.bottom_tabs.setVisible(shown and not self._larger_view)

    def set_larger_view(self, on: bool) -> None:
        """The 3D view takes the whole window (``on``: the parts list, the
        form and the bottom tabs out of the way), or gives the room back
        (the view's Tools › Larger view, key M; review S4)."""
        self._larger_view = bool(on)
        self._parts_split.widget(0).setVisible(not on)
        self._form_area.setVisible(not on)
        self.bottom_tabs.setVisible(not on and self._tabs_wanted)
        if self.view.larger_view_action is not None and self.view.larger_view_action.isChecked() != on:
            self.view.set_larger_view(on)

    def larger_view(self) -> bool:
        """Whether the 3D view has the whole window (:meth:`set_larger_view`)."""
        return self._larger_view

    def _build_page_buttons(self) -> QWidget:
        """OK and Cancel of the embedded editor (:meth:`embed`), and Open in
        own window. Not a button box: a page has no default button (Enter in
        a field must not apply the model), and the one accent of the view is
        the top bar's Run (UI audit UI-03)."""
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.pop_out_button = QPushButton("Open in own window")
        set_role(self.pop_out_button, variant="secondary")
        own_tooltip(self.pop_out_button, "Show this 3D model in a window of its own, with the changes not yet "
                                         "applied.")
        self.pop_out_button.clicked.connect(self.pop_out)
        layout.addWidget(self.pop_out_button)
        layout.addStretch(1)
        self.apply_button = QPushButton()
        self.apply_button.clicked.connect(self._on_ok)
        layout.addWidget(self.apply_button)
        self.discard_button = QPushButton("Discard changes")
        set_role(self.discard_button, variant="secondary")
        self.discard_button.clicked.connect(self.reject)
        layout.addWidget(self.discard_button)
        for button in (self.pop_out_button, self.apply_button, self.discard_button):
            button.setAutoDefault(False)
        self.page_buttons = row
        row.hide()
        return row

    def _apply_word(self) -> str:
        """What the header strip calls the button that applies the model."""
        return "OK" if self._host is None else f"Apply to {self._spacecraft_name}"

    def _show_buttons(self) -> None:
        """OK and Cancel as a window's, or Apply and Discard as a page's."""
        embedded = self._host is not None
        self.button_box.setVisible(not embedded)
        self.page_buttons.setVisible(embedded)
        self.apply_button.setText(f"Apply to {self._spacecraft_name}")
        own_tooltip(self.apply_button, f"Write this model, and what the strip above says it writes, into "
                                       f"{self._spacecraft_name}.")
        own_tooltip(self.discard_button, f"Go back to {self._spacecraft_name}'s model as it is in the scenario.")
        for shortcut in getattr(self, "_shortcuts", ()):
            shortcut.setEnabled(not embedded)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 -- Qt API name
        """Embedded, the editor's keys (:meth:`_build_shortcuts`), and Esc
        and Enter are the page's, not Cancel and OK."""
        slot = self._embedded_slot(event)
        if slot is not None:
            event.accept()
            slot()
            return
        if self._host is not None and event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            QWidget.keyPressEvent(self, event)
            return
        super().keyPressEvent(event)

    @property
    def spacecraft_name(self) -> str:
        return self._spacecraft_name

    def set_spacecraft_name(self, name: str) -> None:
        """The spacecraft was renamed while the editor was open."""
        self._spacecraft_name = name
        self.setWindowTitle(f"3D model: {name}")
        if self._host is not None:
            self._show_buttons()
            self._show_header()
            self._host.editor_renamed(self)

    @property
    def _base_dir(self) -> Path | None:
        """The scenario file's folder now (mesh paths are relative to it)."""
        source = self._base_dir_source() if callable(self._base_dir_source) else self._base_dir_source
        return Path(source) if source else None

    def _write_problem(self) -> str:
        """Why nothing can be written beside the scenario file now; '' when
        it can (its folder exists, is not the built-in templates' and can
        be written to)."""
        base = self._base_dir
        if base is None:
            return "the scenario is not saved yet: save it first (File › Save)"
        try:
            template = base.resolve() == TEMPLATES_DIR.resolve()
        except OSError:
            template = False
        if template:
            return ("the scenario is a built-in template: save it as your own file first (File › Save As), "
                    "then try again")
        if not os.access(base, os.W_OK):
            return f"its folder {base} is read-only: save the scenario somewhere else first (File › Save As)"
        return ""

    def has_changes(self) -> bool:
        """Whether anything was edited since the editor opened."""
        return (self._model, self._devices) != self._original or self._import_record is not None

    def reject(self) -> None:
        """Cancel, Esc or the window's close button: asks first when
        something was edited, as the edits go with the window."""
        if self.isVisible() and self.has_changes():
            answer = QMessageBox.question(
                self, "Discard the changes?",
                f"Close the 3D model of {self._spacecraft_name} without applying your changes?",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            if answer != QMessageBox.StandardButton.Discard:
                return
        super().reject()

    def discard(self) -> None:
        """Close without applying and without asking (the scenario it edits
        is being closed, after the user agreed)."""
        super().reject()

    # -- parts list -------------------------------------------------------------------------------------------

    def _build_parts_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QHBoxLayout()
        # The filter names the list ("Filter parts"), so the panel needs no title row of its own (S12).
        self.parts_filter = QLineEdit()
        self.parts_filter.setPlaceholderText("Filter parts")
        self.parts_filter.setAccessibleName("Filter parts")
        self.parts_filter.setToolTip("Shows only the parts whose name, shape or group holds this text.")
        self.parts_filter.setClearButtonEnabled(True)
        self.parts_filter.textChanged.connect(self._filter_parts)
        layout.addWidget(self.parts_filter)  # a line of its own: beside the buttons it read "Filt..." (LK-18)
        self.bulk_button = QToolButton()
        self.bulk_button.setIcon(icon("sliders-horizontal"))
        self.bulk_button.setText("Selected parts")
        self.bulk_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.bulk_button.setToolTip("Selected parts: changes every selected part at once (Ctrl or Shift click "
                                    "to select more), as one undo step.")
        self.bulk_menu = QMenu(self.bulk_button)
        self.bulk_menu.aboutToShow.connect(self._fill_bulk_menu)
        self.bulk_button.setMenu(self.bulk_menu)
        header.addWidget(self.bulk_button)
        self.undo_button = QToolButton()
        self.undo_button.setIcon(icon("undo-2"))
        self.undo_button.setText("Undo")
        self.undo_button.clicked.connect(self.undo)
        self.redo_button = QToolButton()
        self.redo_button.setIcon(icon("redo-2"))
        self.redo_button.setText("Redo")
        self.redo_button.clicked.connect(self.redo)
        for button in (self.bulk_button, self.undo_button, self.redo_button):
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            header.addWidget(button)
        header.addStretch(1)
        layout.addLayout(header)
        self.parts_list = QListWidget()
        self.parts_list.setMinimumHeight(ROW_HEIGHT)  # one row: the window fits a 480 px high screen
        # Ctrl or Shift click selects more parts, for the Selected menu and New group (review ME-11).
        self.parts_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.parts_list.currentRowChanged.connect(self._on_part_selected)
        self.parts_list.itemSelectionChanged.connect(self._update_part_actions)
        layout.addWidget(self.parts_list)
        self.add_button = QToolButton()
        set_role(self.add_button, tertiary=True)  # framed, as the buttons beside it
        self.add_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.add_button.setText("Add")
        self.add_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.add_button)
        for shape, label in _ADD_LABELS.items():
            menu.addAction(label, lambda s=shape: self.add_part(s))
        self.add_button.setMenu(menu)
        self.add_button.setToolTip("Adds a simple shape to the model (Ctrl+N).")
        self.import_button = QPushButton("Import mesh...")
        own_tooltip(self.import_button, "Adds the parts of a mesh file: Wavefront .obj, STL, or glTF (.gltf, .glb).")
        self.import_button.clicked.connect(self._on_import_obj)
        self.import_idm_button = QPushButton("Import IDM-CIC model...")
        self.import_idm_button.setToolTip("Build or update the model from an IDM-CIC model (.idm; IDM-CIC is © CNES)")
        self.import_idm_button.clicked.connect(self._on_import_idm)
        self.duplicate_button = QPushButton("Duplicate")
        own_tooltip(self.duplicate_button, "Copies the selected part, under a new name (Ctrl+D).")
        self.duplicate_button.clicked.connect(self.duplicate_part)
        self.delete_button = QPushButton("Delete")
        own_tooltip(self.delete_button, "Removes the selected part (Delete). Undo brings it back (Ctrl+Z).")
        self.delete_button.clicked.connect(self.delete_part)
        grid = QGridLayout()
        grid.addWidget(self.add_button, 0, 0)
        grid.addWidget(self.import_button, 0, 1)
        grid.addWidget(self.duplicate_button, 1, 0)
        grid.addWidget(self.delete_button, 1, 1)
        grid.addWidget(self.import_idm_button, 2, 0, 1, 2)
        layout.addLayout(grid)
        return panel

    def _filter_parts(self, text: str = "") -> None:
        """Hide the rows whose name, shape and group do not hold ``text`` (case ignored); rows keep
        their places, so a row is still its part's index."""
        text = (text or self.parts_filter.text()).strip().lower()
        for row, part in enumerate(self._model.parts):
            words = f"{part.name} {part.shape} {part.group}".lower()
            self.parts_list.setRowHidden(row, bool(text) and text not in words)

    def selected_parts(self) -> list[ModelPartConfig]:
        """The parts selected in the parts list, in model order (the current part when none is)."""
        rows = sorted({index.row() for index in self.parts_list.selectedIndexes()})
        chosen = [self._model.parts[row] for row in rows if 0 <= row < len(self._model.parts)]
        part = self.selected_part()
        return chosen or ([part] if part is not None else [])

    def _fill_bulk_menu(self) -> None:
        menu = self.bulk_menu
        menu.clear()
        count = len(self.selected_parts())
        menu.addSection(f"{count} part(s) selected")
        into = menu.addMenu("Put in group")
        into.addAction("(no group)", lambda: self.put_in_group(""))
        for group in self._model.groups:
            into.addAction(group.name, lambda g=group.name: self.put_in_group(g))
        into.addAction("New group", lambda: self.groups_tab.group_selected())
        for label, field, value in (("Show", "visible", True), ("Hide", "visible", False),
                                    ("Count toward the mass", "counts_toward_mass", True),
                                    ("Do not count toward the mass", "counts_toward_mass", False),
                                    ("Outer faces are facets", "in_surface_model", True),
                                    ("Outer faces are not facets", "in_surface_model", False)):
            menu.addAction(label, lambda f=field, v=value, t=label: self.bulk_set(f, v, t))
        materials = menu.addMenu("Set material")
        for name in self._material_names():
            materials.addAction(name or "(none)", lambda n=name: self.bulk_set("material", n, f"Material {n}"))
        for action in menu.actions():
            action.setEnabled(count > 0)

    def _material_names(self) -> list[str]:
        combo = ComboBox()
        fill_material_combo(combo, self._model, "")
        return [combo.itemData(index) for index in range(combo.count())]

    def bulk_set(self, field: str, value, label: str = "") -> int:
        """Set ``field`` to ``value`` on every selected part, as one undo
        step; returns how many parts changed."""
        parts = [part for part in self.selected_parts() if getattr(part, field) != value]
        for part in parts:
            setattr(part, field, value)
        if parts:
            self._after_bulk(f"{label or field}: {', '.join(p.name for p in parts)}")
        return len(parts)

    def put_in_group(self, group: str, names: list[str] | None = None) -> list[str]:
        """Put the selected parts (or ``names``) in ``group`` ("" for none),
        where they are in the body frame, as one undo step."""
        names = names if names is not None else [part.name for part in self.selected_parts()]
        moved = groups_module.move_into(self._model, names, group)
        if moved:
            self._after_bulk(f"Put {', '.join(moved)} in {group or 'no group'}")
        return moved

    def _after_bulk(self, label: str) -> None:
        selected = {index.row() for index in self.parts_list.selectedIndexes()}
        self._refresh_parts_list()
        for row in selected:
            item = self.parts_list.item(row)
            if item is not None:
                item.setSelected(True)
        self._show_part_form(self.selected_part())
        self.stowed_tab.show_part(self.selected_part())
        self._edited(label)

    def _refresh_parts_list(self) -> None:
        row = self.parts_list.currentRow()
        blocked = self.parts_list.blockSignals(True)
        self.parts_list.clear()
        for part in self._model.parts:
            self.parts_list.addItem(_part_label(part))
        self._filter_parts()
        self.parts_list.blockSignals(blocked)  # still blocked when an undo shows its state (_restore)
        if self._model.parts:
            self.parts_list.setCurrentRow(min(max(row, 0), len(self._model.parts) - 1))
        if not self._groups_editing:  # the Groups tab keeps its own tree while it edits a group
            self.groups_tab.refresh()
        self._update_part_actions()

    def _update_part_actions(self) -> None:
        """Duplicate and Delete only with a part to act on, and say why not (review ME-14)."""
        has_part = self.selected_part() is not None
        set_off_reason(self.duplicate_button, has_part, "Add a part or import one first: there is nothing to copy.")
        set_off_reason(self.delete_button, has_part, "Add a part or import one first: there is nothing to delete.")
        set_off_reason(self.bulk_button, has_part, "Add a part or import one first: there is nothing to change.")

    def select_part(self, name: str) -> bool:
        """Select the part called ``name``; returns whether there is one.
        The hook for picking a part in the 3D view (review slice S4)."""
        names = [part.name for part in self._model.parts]
        if name not in names:
            return False
        self.parts_list.setCurrentRow(names.index(name))
        return True

    def _connect_view(self) -> None:
        """A view that tells which part was clicked (a ``part_picked``
        signal with the part's name: review slice S4) selects it."""
        picked = getattr(self.view, "part_picked", None)
        if picked is not None:
            picked.connect(self.select_part)
        drawn = getattr(self.view, "drawn", None)  # a detailed model's figure, built in a worker (ME-10)
        if drawn is not None:
            drawn.connect(self._show_busy)
        handle = getattr(self.view, "handle_clicked", None)  # the move and turn handles (S4)
        if handle is not None:
            handle.connect(self.use_handle)
        larger = getattr(self.view, "larger_view_toggled", None)
        if larger is not None:
            larger.connect(self.set_larger_view)

    def selected_part(self) -> ModelPartConfig | None:
        row = self.parts_list.currentRow()
        return self._model.parts[row] if 0 <= row < len(self._model.parts) else None

    def add_part(self, shape: str) -> ModelPartConfig:
        """Add a new part of ``shape`` (a simple shape) and select it."""
        dims, distribution = _NEW_PARTS[shape]
        part = ModelPartConfig(name=unique_name(shape, [p.name for p in self._model.parts]), shape=shape,
                               dimensions_m=dict(dims), mass_kg=0.0, distribution=distribution)
        self._model.parts.append(part)
        self._refresh_parts_list()
        self.parts_list.setCurrentRow(len(self._model.parts) - 1)
        self._edited(f"Add {part.name}")
        return part

    def duplicate_part(self) -> None:
        part = self.selected_part()
        if part is None:
            return
        twin = copy.deepcopy(part)
        twin.name = unique_name(part.name, [p.name for p in self._model.parts])
        twin.source_id = ""  # a copy is the user's own: a re-import does not match it
        self._model.parts.insert(self.parts_list.currentRow() + 1, twin)
        row = self.parts_list.currentRow() + 1
        self._refresh_parts_list()
        self.parts_list.setCurrentRow(row)
        self._edited(f"Duplicate {part.name}")

    def _holder(self) -> SimpleNamespace:
        """The model and the devices as one spacecraft (schema.references)."""
        devices = self._devices
        return SimpleNamespace(name=self._spacecraft_name, model=self._model,
                               sensors=devices.sensors if devices else [], actuators=devices.actuators if devices else [],
                               rf_link=devices.rf_link if devices else None,
                               comms_pointing=devices.comms_pointing if devices else None)

    def delete_part(self) -> None:
        row = self.parts_list.currentRow()
        if not 0 <= row < len(self._model.parts):
            return
        name = self._model.parts[row].name
        mounted = [ref.path.split(": ", 1)[1].removesuffix(".part").removesuffix(".mount").removesuffix(
            ".antenna_mount").removeprefix("model.") for ref in references.find_part_references(self._holder(), name)
                   if "mount" in ref.path]
        if mounted:
            self.messages.set_notes([f"{name!r} carries {', '.join(mounted)}: move them to another part (Equipment "
                                     "tab) before deleting it."])
            return
        # Its stowed pose and face properties go with it.
        self._model.stowed = [pose for pose in self._model.stowed if pose.part != name]
        self._model.face_properties = [face for face in self._model.face_properties if face.part != name]
        for joint in self._model.joints:  # and its place in the joints (a joint left with nothing goes, S13)
            if name in joint.parts:
                joint.parts.remove(name)
        self._model.joints = [joint for joint in self._model.joints if joint.parts or joint.groups]
        del self._model.parts[row]
        self._drop_unused_meshes()
        self._refresh_parts_list()
        self.joints_tab.refresh()
        if not self._model.parts:
            self._show_part_form(None)
        self.equipment_tab.refresh()
        self._edited(f"Delete {name}")
        # No question first: the toast says how to get it back (review ME-02).
        show_toast(self, f"Deleted {name}. Undo: Ctrl+Z.", kind="info", duration_ms=_UNDO_TOAST_MS)

    def _drop_unused_meshes(self) -> None:
        used = sorted({p.mesh_index for p in self._model.parts if p.shape == "mesh"})
        remap = {old: new for new, old in enumerate(used)}
        self._model.meshes = [self._model.meshes[k] for k in used]
        for part in self._model.parts:
            if part.shape == "mesh":
                part.mesh_index = remap[part.mesh_index]

    def _on_part_selected(self, row: int) -> None:
        self._show_part_form(self.selected_part())
        self.stowed_tab.show_part(self.selected_part())
        self._update_part_actions()
        self._redraw()

    # -- importing ---------------------------------------------------------------------------------------------

    def _on_import_obj(self) -> None:
        start = str(self._base_dir) if self._base_dir else str(file_places.home())
        name, _ = QFileDialog.getOpenFileName(self, "Import a 3D model", start, _IMPORT_FILTER)
        if not name:
            return
        options = _ImportOptionsDialog(Path(name), not self._write_problem(), self)
        if options.exec() != QDialog.DialogCode.Accepted:
            return
        self.start_import(name, options.units.currentData(), options.up_axis.currentData(),
                          options.copy_check.isChecked())

    def start_import(self, path, units: str = "m", up_axis: str = "z", copy_to_scenario: bool = False) -> None:
        """:meth:`import_obj`, with the file read in the worker (review
        ME-10: a 14 MB export took 1.5 s to read): the window answers
        meanwhile, Import waits, and Cancel (:meth:`cancel_import`) drops
        the import. A file that cannot be read is said in a message."""
        source = Path(path)
        units, up_axis = mesh_files.frame_for(source, units, up_axis)

        def read():
            try:
                return mesh_files.read_mesh(source, units=units, up_axis=up_axis)
            except (OSError, obj_io.ObjError) as exc:
                return exc

        self._import_request = (path, units, up_axis, copy_to_scenario)
        self._reader.request(read)
        self._show_busy()

    def cancel_import(self) -> None:
        """Drop the import being read: nothing is added."""
        if self._reader.busy:
            self._reader.cancel()
            self._show_busy()
            show_toast(self, f"Import of {Path(self._import_request[0]).name} cancelled.", kind="info",
                       duration_ms=_DONE_TOAST_MS)

    def _on_read(self, obj, error: str) -> None:
        path, units, up_axis, copy_to_scenario = self._import_request
        self._show_busy()
        problem = error if obj is None else str(obj) if isinstance(obj, Exception) else ""
        if not problem:
            try:
                self.import_obj(path, units, up_axis, copy_to_scenario, obj=obj)
            except OSError as exc:  # copying it beside the scenario
                problem = str(exc)
        if problem:
            report(self, f"Could not import {path}: {problem}")

    def import_obj(self, path, units: str = "m", up_axis: str = "z", copy_to_scenario: bool = False,
                   obj: obj_io.ObjFile | None = None) -> list[str]:
        """Add every group of the mesh file at ``path`` (``.obj``, ``.stl``,
        ``.gltf`` or ``.glb``: review slice S10; ``.step`` or ``.stp`` with
        the optional STEP reader: S11) as a mesh part (mass 0 until set);
        returns their names. Raises ObjError or OSError. ``obj`` is the file
        already read (:meth:`start_import`). What the file's format fixes
        (glTF: metres, +Y up; STEP: metres) replaces ``units`` and
        ``up_axis``."""
        source = Path(path)
        units, up_axis = mesh_files.frame_for(source, units, up_axis)
        if obj is None:
            obj = mesh_files.read_mesh(source, units=units, up_axis=up_axis)  # check before anything is copied
        if copy_to_scenario and not self._write_problem():
            target_dir = self._base_dir / "models"
            target_dir.mkdir(parents=True, exist_ok=True)
            target = target_dir / source.name
            if target.resolve() != source.resolve():
                shutil.copy2(source, target)
                for companion in mesh_files.companion_files(source):  # .mtl, glTF buffers and images
                    copied = target_dir / companion.relative_to(source.parent)
                    copied.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(companion, copied)
            source = target
        stored = self._stored_path(source)
        self._model.meshes.append(ModelMeshConfig(path=stored, sha256=model3d.file_sha256(source), units=units,
                                                  up_axis=up_axis))
        index = len(self._model.meshes) - 1
        names = []
        for group in obj.groups:
            name = unique_name(group.name, [p.name for p in self._model.parts])
            color = list(group.color) if group.color is not None else [0.7, 0.7, 0.7]
            self._model.parts.append(ModelPartConfig(name=name, shape="mesh", mesh_index=index,
                                                     mesh_group=group.name, color=color, mass_kg=0.0))
            names.append(name)
        self._refresh_parts_list()
        self.parts_list.setCurrentRow(len(self._model.parts) - len(names))
        self._edited(f"Import {Path(path).name}")
        return names

    def _on_import_idm(self) -> None:
        from .idm_import_dialog import IdmImportDialog

        problem = self._write_problem()
        if problem:
            report(self, f"Cannot import here yet: {problem}. The import writes the model's meshes beside the "
                         "scenario file.", kind="warning")
            return
        from .. import idm_import

        dialog = IdmImportDialog(parent=self, start_dir=self._base_dir,
                                 devices_allowed=self._devices is not None and self._simulation_mode != "orbit_only",
                                 mappings=idm_import.recorded_mappings(self._import_record or self._previous_import),
                                 origin=idm_import.recorded_origin(self._import_record or self._previous_import)[0])
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.plan() is None:
            return
        try:
            summary = self.import_idm(dialog.plan(), dialog.device_choices(), dialog.power_choice(), dialog.origin())
        except (OSError, ValueError) as exc:
            report(self, f"Could not import the model: {exc}")
            return
        chosen = sum(1 for choice in (self._device_import[1] if self._device_import else []) if choice.add)
        box = QMessageBox(QMessageBox.Icon.Information, "IDM-CIC model imported",
                          f"{len(summary.added)} added, {len(summary.updated)} updated, {len(summary.kept)} kept as "
                          f"edited, {len(summary.gone)} no longer in the file."
                          + (f" {chosen} device(s) found by name are added to the spacecraft on OK." if chosen else "")
                          + (" The power budget values chosen are set on OK." if self._power_import else ""),
                          parent=self)
        box.setDetailedText("\n".join(summary.lines()))
        box.exec()

    def import_idm(self, plan, device_choices=None, power_choice=None, origin=None):
        """Merge an IDM-CIC import plan (``idm_import.plan``) into the model
        (``idm_import.merge``); keeps its record for :meth:`import_record`
        and returns the summary. Needs the scenario's folder. The devices
        chosen (``device_choices``, one ``idm_devices.DeviceChoice`` per
        device found) are added by the spacecraft's editor on OK
        (:meth:`device_import`), which holds the whole spacecraft; so are
        the power budget values chosen (``power_choice``, an
        ``idm_import.PowerChoice``: :meth:`power_import`). ``origin`` (one
        of ``idm_import.ORIGINS``; None: as the last import) is where the
        body frame's origin goes: the model and the devices' mounts here move
        with it, and the rest of the spacecraft on OK (:meth:`origin_shift`)."""
        from .. import history, idm_import

        problem = self._write_problem()
        if problem:
            raise ValueError(problem)
        previous = self._import_record or self._previous_import
        holder = SimpleNamespace(name=self._spacecraft_name, model=self._model, solar_arrays=[], dry_mass_kg=0.0,
                                 center_of_mass_b_m=[0.0, 0.0, 0.0], inertia_kg_m2=[0.0] * 9, facets=[])
        shim = SimpleNamespace(spacecraft=[holder], imports=[previous] if previous is not None else [])
        summary = idm_import.merge(shim, self._spacecraft_name, plan, self._base_dir / "scenario.json",
                                   author=history.current_author(),
                                   orbit_only=self._simulation_mode == "orbit_only", origin=origin)
        self._import_record = shim.imports[-1]
        if summary.origin_moved_m:
            from ..model3d.origin import move_mounts

            if self._devices is not None:  # their mounts are edited here: they move with the model
                move_mounts(self._devices, summary.origin_moved_m)
            self._origin_shift = [a + b for a, b in zip(self._origin_shift, summary.origin_moved_m, strict=True)]
        if device_choices is not None and any(choice.add for choice in device_choices):
            self._device_import = (plan, list(device_choices))
        if power_choice is not None and power_choice.any:
            self._power_import = (plan, power_choice)
        self._refresh_parts_list()
        if self._model.parts:
            self.parts_list.setCurrentRow(0)
        self.equipment_tab.refresh()
        self._edited("Import the IDM-CIC model")
        return summary

    def origin_shift(self) -> list | None:
        """[m] How far the IDM-CIC imports made here moved the origin of the
        body frame (None for not at all): the rest of the spacecraft moves by
        it on OK (``model3d.origin.move_spacecraft_origin``)."""
        return list(self._origin_shift) if any(self._origin_shift) else None

    def import_record(self):
        """The record of an IDM-CIC import made here (``ImportRecord``), or None."""
        return self._import_record

    def device_import(self):
        """``(plan, device choices)`` of the last IDM-CIC import made here
        with devices chosen to be added (``idm_import.add_devices`` takes
        them), or None."""
        return self._device_import

    def power_import(self):
        """``(plan, power choice)`` of the last IDM-CIC import made here with
        power budget values chosen (``idm_import.apply_power`` takes them),
        or None."""
        return self._power_import

    def _stored_path(self, path: Path) -> str:
        """Relative to the scenario's folder when inside it, else absolute."""
        path = path.resolve()
        if self._base_dir is not None:
            try:
                return path.relative_to(self._base_dir.resolve()).as_posix()
            except ValueError:
                pass
        return str(path)

    # -- part form ---------------------------------------------------------------------------------------------

    def _show_part_form(self, part: ModelPartConfig | None) -> None:
        self._loading_form = True
        if part is not None and self._show_part_page(part):
            self._loading_form = False
            return
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        self.part_widgets = {}
        if part is None:
            hint = QLabel("Add a shape, or import an .obj file. Each part gets a size, a place, a mass and the "
                          "surface properties drag and sunlight act on.")
            hint.setWordWrap(True)
            form.addRow(hint)
            self._form_area.setWidget(form_widget)
            self._loading_form = False
            return
        w = self.part_widgets
        w["name"] = QLineEdit(part.name)
        w["name"].editingFinished.connect(self._on_name_edited)
        form.addRow("Name", w["name"])
        if part.shape == "mesh":
            source = QLabel(model_part_form.mesh_source(self._model, part))
            source.setWordWrap(True)
            form.addRow("From", source)
        else:
            form.addRow("Shape", QLabel(part.shape))
            for key in MODEL_SHAPE_DIMENSIONS[part.shape]:
                box = _spin(0.001, 1000.0, float(part.dimensions_m.get(key, 1.0)), suffix=" m")
                box.valueChanged.connect(lambda value, k=key: self._set_dimension(k, value))
                w[f"dim:{key}"] = box
                form.addRow(model_part_form.DIMENSION_LABELS.get(key, key), box)
        if part.shape == "prism":
            w["sides"] = SpinBox()
            w["sides"].setRange(3, 64)
            w["sides"].setValue(part.sides)
            w["sides"].valueChanged.connect(lambda v: self._set("sides", int(v)))
            form.addRow("Sides", w["sides"])
        if part.shape in ("cylinder", "cone", "sphere"):
            w["segments"] = SpinBox()
            w["segments"].setRange(8, 256)
            w["segments"].setValue(part.segments)
            w["segments"].setToolTip("Flat sides it is drawn and faceted with; its mass properties are exact.")
            w["segments"].valueChanged.connect(lambda v: self._set("segments", int(v)))
            form.addRow("Segments", w["segments"])
        self._vector_row(form, "Position [m]", "position_b_m", part.position_b_m, -100.0, 100.0)
        w["position_b_m"][0].parentWidget().setToolTip("x, y, z of the part's centre, from body point B.")
        self._vector_row(form, "Rotation [deg]", "rotation_deg", part.rotation_deg, -360.0, 360.0, step=5.0,
                         captions=_ROLL_PITCH_YAW)
        w["rotation_deg"][0].parentWidget().setToolTip(
            "Roll, pitch, yaw: the part's axes turned from the body axes by yaw about z, then pitch about the new "
            "y, then roll about the new x.")
        self._add_group_and_place_rows(form, part)
        if part.shape == "mesh":
            self._vector_row(form, "Scale [-]", "scale", part.scale, -1000.0, 1000.0, decimals=4)
        w["color"] = QPushButton()
        w["color"].clicked.connect(self._on_pick_color)
        self._paint_color_button(part.color)
        w["visible"] = QCheckBox("Shown")
        w["visible"].setToolTip("Drawn in the 3D views. A hidden part keeps its mass and facets.")
        w["visible"].setChecked(part.visible)
        w["visible"].toggled.connect(self._on_visible_toggled)
        form.addRow("Colour", _row(w["color"], w["visible"]))

        mass_group = QGroupBox("Mass")
        mass_form = QFormLayout(mass_group)
        w["mass_kg"] = _spin(0.0, 1.0e6, float(part.mass_kg), step=1.0, suffix=" kg")
        w["mass_kg"].valueChanged.connect(lambda v: self._set_and_relabel("mass_kg", float(v)))
        w["mass_from_density"] = QPushButton("From density")
        own_tooltip(w["mass_from_density"], "Material density times the part's volume (a solid part with a material "
                                            "that has a density).")
        w["mass_from_density"].clicked.connect(self.mass_from_density)
        mass_form.addRow("Mass", _row(w["mass_kg"], w["mass_from_density"]))
        if part.counts_toward_mass and part.mass_kg <= 0.0:
            zero = set_role(QLabel("0 kg: this part adds no mass. Give it one, or untick \"Counts\" below when its "
                                   "mass is in another part."), role="caption")
            zero.setWordWrap(True)
            mass_form.addRow(zero)
        w["distribution"] = ComboBox()
        w["distribution"].addItem("Solid (through the volume)", "solid")
        w["distribution"].addItem("Shell (over the surface)", "shell")
        w["distribution"].setCurrentIndex(0 if part.distribution == "solid" else 1)
        w["distribution"].currentIndexChanged.connect(
            lambda _i: self._set("distribution", w["distribution"].currentData()))
        mass_form.addRow("Spread", w["distribution"])
        w["counts_toward_mass"] = QCheckBox("Counts toward the spacecraft's mass")
        w["counts_toward_mass"].setToolTip("Untick for a part whose mass is modelled elsewhere, such as a flexible "
                                           "solar array (its mass is in the array's own settings).")
        w["counts_toward_mass"].setChecked(part.counts_toward_mass)
        w["counts_toward_mass"].toggled.connect(lambda v: self._set_and_relabel("counts_toward_mass", bool(v)))
        mass_form.addRow(w["counts_toward_mass"])
        form.addRow(mass_group)

        surface_group = QGroupBox("Surface (drag and solar pressure)")
        surface_form = QFormLayout(surface_group)
        w["in_surface_model"] = QCheckBox("Its outer faces are facets")
        w["in_surface_model"].setChecked(part.in_surface_model)
        w["in_surface_model"].toggled.connect(lambda v: self._set("in_surface_model", bool(v)))
        surface_form.addRow(w["in_surface_model"])
        faces = MODEL_SHAPE_FACES[part.shape]
        if faces:
            face_boxes = []
            for face in faces:
                box = QCheckBox(face)
                box.setChecked(face not in part.excluded_faces)
                box.toggled.connect(self._on_faces_toggled)
                w[f"face:{face}"] = box
                face_boxes.append(box)
            holder = _row(*face_boxes)
            holder.setToolTip("Untick a face that touches another part, so it is not counted as exposed.")
            surface_form.addRow("Faces", holder)
        for key, label in (("drag_coeff", "Drag coefficient"), ("specular_coeff", "Specular reflection"),
                           ("diffuse_coeff", "Diffuse reflection")):
            box = _spin(0.0, 10.0 if key == "drag_coeff" else 1.0, float(getattr(part, key)), step=0.05)
            box.valueChanged.connect(lambda v, k=key: self._set(k, float(v)))
            w[key] = box
            surface_form.addRow(label, box)
        if faces:
            w["face_properties"] = FacePropertiesTable(self._model, part)
            w["face_properties"].changed.connect(lambda: self._edited(f"Faces of {part.name}", ("faces", part.name)))
            w["face_properties"].setMinimumHeight(60 + 30 * len(faces))  # [px] every face's row in view
            surface_form.addRow("Per face", w["face_properties"])
        form.addRow(surface_group)

        budget_group = QGroupBox("Material and mass budget")
        budget_form = QFormLayout(budget_group)
        w["material"] = ComboBox()
        fill_material_combo(w["material"], self._model, part.material)
        w["material"].setToolTip("Used by the re-entry estimate (melting, heat of fusion), the surface exposure "
                                 "(erosion yield) and the design checks. The library's materials are sourced.")
        w["material"].currentIndexChanged.connect(lambda _i: self._set("material", w["material"].currentData()))
        if faces:
            w["material"].currentIndexChanged.connect(lambda _i: w["face_properties"].show_part_material())
        budget_form.addRow("Material", w["material"])
        w["maturity"] = ComboBox()
        policy = self._policy()
        for value, text in model_part_form.maturity_choices(policy, part.maturity):
            w["maturity"].addItem(text, value)
        w["maturity"].setCurrentIndex(max(w["maturity"].findData(part.maturity), 0))
        w["maturity"].setToolTip(f"The mass budget's maturity category ({policy.name}): it sets the growth "
                                 "allowance on the part's mass")
        w["maturity"].currentIndexChanged.connect(lambda _i: self._set("maturity", w["maturity"].currentData()))
        budget_form.addRow("Maturity", w["maturity"])
        w["subsystem"] = QLineEdit(part.subsystem)
        w["subsystem"].setPlaceholderText("Groups the mass budget, e.g. structure, power, propulsion")
        w["subsystem"].editingFinished.connect(self._on_subsystem_edited)
        budget_form.addRow("Subsystem", w["subsystem"])
        form.addRow(budget_group)
        self._tag_part_form(part)
        # Every part's form gets the form rules, not only the first one's (review ME-04), with a label
        # column of its own (ME-03).
        finish_form(form_widget)
        self._form_area.setWidget(form_widget)
        self._loading_form = False

    def _show_part_page(self, part: ModelPartConfig) -> bool:
        """Show ``part`` in the C++ page of the part form: in the one that is
        there where it offers what the part needs, so choosing another box
        builds nothing. False: this installation has no C++ pages."""
        if native_pages.library() is None:
            return False
        offers = model_part_form.offers(self._model, part, self._policy())
        page = self._form_area.widget()
        if not isinstance(page, native_pages.NativePage) or page.offers != offers:
            page = native_pages.NativePage("model.part", offers)
            page.layout().setContentsMargins(*[self.style().pixelMetric(QStyle.PixelMetric.PM_LayoutLeftMargin)] * 4)
            page.edited.connect(self._on_part_page_edited)
            page.asked.connect(self._on_part_page_asked)
            page.field("name").editingFinished.connect(self._on_name_edited)
            page.field("subsystem").editingFinished.connect(self._on_subsystem_edited)
            self.part_widgets = model_part_form.fields(page, part.shape)
        page.load(model_part_form.record(self._model, part))
        self._paint_color_button(part.color)
        self._tag_part_form(part)
        if self._form_area.widget() is not page:
            old = self._form_area.takeWidget()
            if old is not None:  # one of its own buttons may have asked for this
                old.hide()
                old.deleteLater()
            self._form_area.setWidget(page)
        return True

    def faces_problem(self) -> str:
        """Which number of the table of faces does not read; empty without one."""
        page = self._form_area.widget()
        if isinstance(page, native_pages.NativePage):
            return page.field("faces").findChild(QLabel, "problem").text()
        return self.part_widgets["face_properties"].problem

    def _on_part_page_edited(self, path: str, value) -> None:
        part = self.selected_part()
        if part is None or self._loading_form or path in model_part_form.TYPED:
            return
        if path == "group":
            self._on_group_chosen(part.name, value)
            return
        field = model_part_form.put(self._model, part, path, value)
        if field == "faces":
            self._edited(f"Faces of {part.name}", ("faces", part.name))
            return
        # Each tick of a face is a step of its own for Undo.
        self._edited(f"Edit {part.name}", None if field == "excluded_faces" else (self.parts_list.currentRow(), field))
        item = self.parts_list.currentItem()
        if field in ("mass_kg", "counts_toward_mass", "visible") and item is not None:
            item.setText(_part_label(part))

    def _on_part_page_asked(self, what: str, of) -> None:
        done = {"turn": lambda: self.turn_part(float(of)), "mirror": lambda: self.mirror_part(of),
                "place against": self._on_place_against, "point an axis": self._on_point_axis,
                "pick a colour": self._on_pick_color, "mass from density": self.mass_from_density}
        done[what]()

    def _on_subsystem_edited(self) -> None:
        self._set("subsystem", self.part_widgets["subsystem"].text().strip())

    def _add_group_and_place_rows(self, form: QFormLayout, part: ModelPartConfig) -> None:
        """The part form's Group choice (slice S12) and Place row (S5)."""
        w = self.part_widgets
        if part.group:
            for field in ("position_b_m", "rotation_deg"):
                w[field][0].parentWidget().setToolTip(f"In the frame of group {part.group}: "
                                                      + w[field][0].parentWidget().toolTip())
        w["group"] = ComboBox()
        w["group"].addItem("(none)", "")
        for group in self._model.groups:
            w["group"].addItem(group.name, group.name)
        w["group"].setCurrentIndex(max(w["group"].findData(part.group), 0))
        w["group"].setToolTip("The group the part is placed in: its position and rotation are in the group's "
                              "frame. A part put in a group stays where it is. The Groups tab makes groups.")
        # After the combo's own signal: the edit builds the form, this combo too, again (see _on_visible_toggled).
        w["group"].currentIndexChanged.connect(lambda _i: self._on_group_chosen(part.name, w["group"].currentData()))
        form.addRow("Group", w["group"])
        w["place"] = PlacementRow()
        w["place"].turn_minus.clicked.connect(lambda: self.turn_part(-90.0))
        w["place"].turn_plus.clicked.connect(lambda: self.turn_part(90.0))
        w["place"].place_button.clicked.connect(self._on_place_against)
        set_off_reason(w["place"].place_button, len(self._model.parts) > 1,
                       "Add another part first: there is nothing to place this one against.")
        w["place"].point_button.clicked.connect(self._on_point_axis)
        for plane in placement.PLANES:
            w["place"].mirror_menu.addAction(f"Across the {plane} = 0 plane", lambda p=plane: self.mirror_part(p))
        form.addRow("Place", w["place"])

    def _tag_part_form(self, part: ModelPartConfig) -> None:
        """Each part widget's field of the spacecraft (gui.field_paths,
        TR-R1a-19b): ``model.parts[i]`` and the field, a dimension's key, a
        vector's component; a face's tick edits ``excluded_faces``, the
        per-face table the model's ``face_properties``."""
        where = f"model.parts[{self._model.parts.index(part)}]"
        for key, widget in self.part_widgets.items():
            if isinstance(widget, list):
                for index, box in enumerate(widget):
                    tag(box, f"{where}.{key}[{index}]")
            elif key.startswith("dim:"):
                tag(widget, f"{where}.dimensions_m.{key[4:]}")
            elif key.startswith("face:"):
                tag(widget, f"{where}.excluded_faces")
            elif key == "face_properties":
                tag(widget, "model.face_properties")
            elif key == "place":  # place against moves it; the quarter turns only turn it
                tag(widget, f"{where}.position_b_m")
                for button in (widget.turn_minus, widget.turn_plus):
                    tag(button, f"{where}.rotation_deg")
            else:
                tag(widget, f"{where}.{key}")

    def _policy(self):
        from ..config import materials as library

        budget = self._model.mass_budget
        return library.mass_policy(budget.policy if budget is not None else "")

    def _on_materials_changed(self) -> None:
        """A material added, renamed or deleted: the part form's choices follow."""
        if self._restoring:
            return
        self._show_part_form(self.selected_part())
        self._edited("Edit the materials", ("materials",))

    def _on_policy_changed(self) -> None:
        """Another margin policy: its maturity categories in the part form and the Equipment tab."""
        if self._restoring:
            return
        self._show_part_form(self.selected_part())
        self.equipment_tab.refresh()
        self._edited("Edit the mass budget", ("budget",))

    def _vector_row(self, form, label: str, field: str, values, low: float, high: float, step: float = 0.05,
                    decimals: int = 3, captions=_XYZ) -> None:
        boxes = []
        for k in range(3):
            box = _spin(low, high, float(values[k]), decimals=decimals, step=step)
            box.valueChanged.connect(lambda _v, f=field: self._set_vector(f))
            boxes.append(box)
        self.part_widgets[field] = boxes
        form.addRow(label, _captioned_row(boxes, captions, label.split(" [", 1)[0]))

    def _set(self, field: str, value) -> None:
        part = self.selected_part()
        if part is None or self._loading_form:
            return
        setattr(part, field, value)
        self._edited(f"Edit {part.name}", (self.parts_list.currentRow(), field))

    def _set_and_relabel(self, field: str, value) -> None:
        """Set ``field`` of the selected part and update its list row ("needs a mass", review ME-14). Only the
        row's text changes, as for "hidden": building the list again would build this form again."""
        self._set(field, value)
        part, item = self.selected_part(), self.parts_list.currentItem()
        if part is not None and item is not None and not self._loading_form:
            item.setText(_part_label(part))

    def _set_dimension(self, key: str, value: float) -> None:
        part = self.selected_part()
        if part is None or self._loading_form:
            return
        part.dimensions_m[key] = float(value)
        self._edited(f"Edit {part.name}", (self.parts_list.currentRow(), "dimensions_m", key))

    def _set_vector(self, field: str) -> None:
        self._set(field, [float(b.value()) for b in self.part_widgets[field]])

    def _on_faces_toggled(self) -> None:
        part = self.selected_part()
        if part is None or self._loading_form:
            return
        part.excluded_faces = [face for face in MODEL_SHAPE_FACES[part.shape]
                               if not self.part_widgets[f"face:{face}"].isChecked()]
        self._edited(f"Edit {part.name}")

    def _on_visible_toggled(self, visible: bool) -> None:
        """Shown: the part's row says "hidden" or not. Only the row's text changes: building the list
        again built the form again, which deleted this box inside its own click (the app crashed)."""
        self._set("visible", bool(visible))
        part, item = self.selected_part(), self.parts_list.currentItem()
        if part is not None and item is not None:
            item.setText(_part_label(part))

    def _on_name_edited(self) -> None:
        part = self.selected_part()
        if part is None:
            return
        name = self.part_widgets["name"].text().strip()
        others = [p.name for p in self._model.parts if p is not part]
        problem = name_error("part", name) or (f"another part is called {name!r}" if name in others else None)
        if problem:
            self.part_widgets["name"].setText(part.name)
            self.messages.set_notes([problem])
            return
        old = part.name
        if name != part.name:  # the mounts, stowed pose and face properties that name it follow
            references.rename_part(self._holder(), part.name, name)
            self._keep_rename(old, name)
        self._refresh_parts_list()
        self.equipment_tab.refresh()
        self.stowed_tab.show_part(part)
        self.joints_tab.refresh()  # what a joint carries names the part
        self._edited(f"Rename {old} to {name}")

    def _keep_rename(self, old: str, name: str) -> None:
        """Remember what a part that the window opened with is called now:
        the thermal model and the contact studies name parts too."""
        if self._devices is None:
            return
        names = self._devices.part_names
        first = next((known for known, now in names.items() if now == old), None)
        if first is None and any(part.name == old for part in self._original[0].parts):
            first = old
        if first is not None:
            self._devices.part_names = {known: now for known, now in {**names, first: name}.items() if known != now}

    def renamed_parts(self) -> dict:
        """``{old name: new name}`` of the parts renamed here that the model
        still has, for :func:`schema.references.follow_part_names`."""
        kept = {part.name for part in self._model.parts}
        return {old: new for old, new in getattr(self._devices, "part_names", {}).items() if new in kept}

    # -- placement (review slice S5, ME-06) -------------------------------------------------------------------

    def _built(self, name: str):
        """The derived part ``name`` as last built, or None."""
        return next((p for p in self.derived.parts if p.name == name and p.mesh is not None), None)

    def _on_group_chosen(self, name: str, group: str) -> None:
        if not self._loading_form:
            QTimer.singleShot(0, self, lambda: self.put_in_group(group, [name]))

    def _body_pose(self, part: ModelPartConfig) -> tuple[list, list]:
        """The part's position and rotation in the body frame, as the
        placement helpers work: its own for a part in no group (S12)."""
        return groups_module.body_pose(self._model, part)

    def _set_placement(self, part: ModelPartConfig, position, rotation, label: str) -> None:
        """Place ``part`` at a body-frame ``position`` and ``rotation``
        (stored in its group's frame when it is in one)."""
        position, rotation = groups_module.local_pose(self._model, part, position, rotation)
        part.position_b_m = [float(v) for v in position]
        part.rotation_deg = [float(v) for v in rotation]
        self._show_part_form(part)
        self._edited(label)
        self.recompute_now()  # the next placement starts from where this one put it

    def turn_part(self, angle_deg: float, axis: str | None = None) -> bool:
        """Turn the selected part by ``angle_deg`` about a body axis (the
        Place row's choice when ``axis`` is None); returns whether there is
        a part."""
        part = self.selected_part()
        if part is None:
            return False
        axis = axis or self.part_widgets["place"].turn_axis.currentData()
        position, rotation = self._body_pose(part)
        rotation = placement.turned(rotation, axis, angle_deg)
        self._set_placement(part, position, rotation, f"Turn {part.name} {angle_deg:+g}° about {axis}")
        if "place" in self.part_widgets:
            combo = self.part_widgets["place"].turn_axis
            combo.setCurrentIndex(combo.findData(axis))
        return True

    def move_part(self, offset_b_m) -> bool:
        """Move the selected part by ``offset_b_m`` (``[x, y, z]`` in m, body
        axes); returns whether there is a part."""
        part = self.selected_part()
        if part is None:
            return False
        position, rotation = self._body_pose(part)
        moved = [float(p) + float(d) for p, d in zip(position, offset_b_m)]
        self._set_placement(part, moved, rotation, f"Move {part.name}")
        return True

    def use_handle(self, handle: str) -> bool:
        """Do what a handle in the 3D view does to the selected part (review
        S4): "move +x" moves it one move step along +x_B, "turn -z" turns it
        one turn step about -z_B (the steps are the view's). Returns whether
        it did."""
        what, _, direction = handle.partition(" ")
        if what not in ("move", "turn") or len(direction) != 2 or direction[0] not in "+-" or direction[1] not in "xyz":
            return False
        move_m, turn_deg = self.view.handle_steps()
        sign = 1.0 if direction[0] == "+" else -1.0
        if what == "turn":
            return self.turn_part(sign * turn_deg, direction[1])
        offset = [0.0, 0.0, 0.0]
        offset["xyz".index(direction[1])] = sign * move_m
        return self.move_part(offset)

    def place_against(self, target: str, target_face: str, own_face: str, offset_m: float = 0.0,
                      alignment: str = "centre") -> bool:
        """Put the selected part's ``own_face`` on ``target``'s
        ``target_face`` (see :func:`model3d.placement.placed_against`);
        returns whether it could (both parts built)."""
        part = self.selected_part()
        other = next((p for p in self._model.parts if p.name == target), None)
        if part is None or other is None or other is part:
            return False
        mine, theirs = self._built(part.name), self._built(target)
        if mine is None or theirs is None:
            self.messages.set_notes([f"{part.name if mine is None else target} cannot be built, so it cannot be "
                                     "placed: see the problems below the parts."])
            return False
        (own_position, own_rotation), (other_position, other_rotation) = self._body_pose(part), self._body_pose(other)
        position, rotation = placement.placed_against(mine.mesh, own_position, own_rotation, own_face,
                                                      theirs.mesh, other_position, other_rotation,
                                                      target_face, offset_m, alignment)
        self._set_placement(part, position, rotation, f"Place {part.name} against {target}")
        return True

    def _on_place_against(self) -> None:
        part = self.selected_part()
        if part is None:
            return
        others = [p.name for p in self._model.parts if p is not part]
        dialog, fields = place_against_dialog(part.name, others, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.place_against(fields.target.currentData(), fields.target_face.currentData(),
                               fields.own_face.currentData(), fields.offset.value(), fields.alignment.currentData())

    def point_axis(self, local_axis: str, direction: str) -> bool:
        """Turn the selected part so its ``local_axis`` points along body
        ``direction`` (smallest turn)."""
        part = self.selected_part()
        if part is None:
            return False
        position, rotation = self._body_pose(part)
        rotation = placement.pointed(rotation, local_axis, direction)
        self._set_placement(part, position, rotation, f"Point {local_axis} of {part.name} along {direction}")
        return True

    def _on_point_axis(self) -> None:
        part = self.selected_part()
        if part is None:
            return
        dialog, fields = point_axis_dialog(part.name, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.point_axis(fields.local_axis.currentData(), fields.direction.currentData())

    def mirror_part(self, plane: str) -> ModelPartConfig | None:
        """Add a mirrored copy of the selected part across the body plane
        ``plane`` = 0, after it, and select it; its face properties come
        along (a box's +y and -y swapped)."""
        part = self.selected_part()
        if part is None:
            return None
        source = copy.copy(part)  # mirrored in the body frame, then put back in the part's group (S12)
        source.position_b_m, source.rotation_deg = self._body_pose(part)
        twin = placement.mirrored(source, plane, [p.name for p in self._model.parts])
        twin.position_b_m, twin.rotation_deg = groups_module.local_pose(self._model, part, twin.position_b_m,
                                                                        twin.rotation_deg)
        row = self.parts_list.currentRow() + 1
        self._model.parts.insert(row, twin)
        for face in [f for f in self._model.face_properties if f.part == part.name]:
            copied = copy.deepcopy(face)
            copied.part, copied.face = twin.name, placement.mirrored_face(part.shape, face.face)
            self._model.face_properties.append(copied)
        self._refresh_parts_list()
        self.parts_list.setCurrentRow(row)
        self._edited(f"Mirror {part.name} across {plane} = 0")
        self.recompute_now()
        return twin

    def _on_masses_set(self, masses: dict, label: str) -> None:
        """Masses from the Mass report tab (spread by volume): one undo step."""
        for part in self._model.parts:
            if part.name in masses:
                part.mass_kg = float(f"{masses[part.name]:.10g}")
        self._show_part_form(self.selected_part())
        self._edited(label)
        self.recompute_now()

    def mass_from_density(self) -> bool:
        """Set the selected part's mass from its material's density and its
        volume (review ME-09); returns whether it could."""
        part = self.selected_part()
        if part is None:
            return False
        built = next((p for p in self.derived.parts if p.name == part.name), None)
        mass, problem = mass_report.mass_from_density(self._model, part, built)
        if mass is None:
            self.messages.set_notes([f"No mass from the density for {part.name}: {problem}."])
            return False
        self.part_widgets["mass_kg"].setValue(float(f"{mass:.10g}"))  # the field's change records the edit
        return True

    def _on_pick_color(self) -> None:
        part = self.selected_part()
        if part is None:
            return
        chosen = QColorDialog.getColor(QColor.fromRgbF(*part.color), self, f"Colour of {part.name}")
        if chosen.isValid():
            part.color = [round(chosen.redF(), 4), round(chosen.greenF(), 4), round(chosen.blueF(), 4)]
            self._paint_color_button(part.color)
            self._edited(f"Colour of {part.name}")

    def _paint_color_button(self, color) -> None:
        r, g, b = (int(round(255 * c)) for c in color)
        button = self.part_widgets["color"]
        button.setText(f"#{r:02X}{g:02X}{b:02X}")
        button.setStyleSheet(swatch_style(f"#{r:02X}{g:02X}{b:02X}", TOKENS["border.strong"], TOKENS["border.focus"]))

    # -- bottom tabs -------------------------------------------------------------------------------------------

    def _build_bottom_tabs(self) -> QWidget:
        tabs = TabWidget()
        mass_tab = self._build_mass_tab()
        tabs.addTab(_scrolled(mass_tab), "Mass properties")
        self.mass_report_tab = MassReportTab()
        self.mass_report_tab.masses_set.connect(self._on_masses_set)
        tabs.addTab(_scrolled(self.mass_report_tab), "Mass report")
        self.check_tab = CheckTab()
        self.check_tab.measurement_changed.connect(lambda _m: self._redraw())
        tabs.addTab(_scrolled(self.check_tab), "Measure and check")
        surfaces = QWidget()
        surfaces_layout = QVBoxLayout(surfaces)
        self.surfaces_label = SurfaceSummary()
        surfaces_layout.addWidget(self.surfaces_label)
        surfaces_layout.addStretch(1)
        tabs.addTab(_scrolled(surfaces), "Surfaces")
        self.equipment_tab = EquipmentTab(self._model, self._devices)
        self.equipment_tab.changed.connect(lambda: self._edited("Edit the equipment", ("equipment",)))
        self.equipment_tab.list.currentRowChanged.connect(lambda _row: self._redraw())
        tabs.addTab(_scrolled(self.equipment_tab), "Equipment")
        self.stowed_tab = StowedTab(self._model)
        self.stowed_tab.changed.connect(lambda: self._edited("Edit a stowed pose", ("stowed",)))
        self.stowed_tab.configuration_changed.connect(lambda _c: self.recompute_now())
        tabs.addTab(_scrolled(self.stowed_tab), "Stowed")
        self.groups_tab = GroupsTab(self._model, lambda: [part.name for part in self.selected_parts()])
        self.groups_tab.changed.connect(self._on_groups_changed)
        self.groups_tab.part_clicked.connect(self.select_part)
        tabs.addTab(_scrolled(self.groups_tab), "Groups")
        self.joints_tab = JointsTab(self._model, lambda: [part.name for part in self.selected_parts()],
                                    lambda: list(getattr(self._devices, "solar_arrays", None) or []))
        self.joints_tab.changed.connect(self._on_joints_changed)
        self.joints_tab.preview_changed.connect(self._on_joint_preview)
        tabs.addTab(_scrolled(self.joints_tab), "Joints")
        self.materials_tab = MaterialsTab(self._model)
        self.materials_tab.changed.connect(self._on_materials_changed)
        tabs.addTab(_scrolled(self.materials_tab), "Materials")
        self.budget_tab = BudgetLauncherTab(self._model)
        self.budget_tab.changed.connect(lambda: self._edited("Edit the budget or launcher", ("budget",)))
        self.budget_tab.policy_changed.connect(self._on_policy_changed)
        tabs.addTab(_scrolled(self.budget_tab), "Budget and launcher")
        use_tab = self._build_use_tab()
        tabs.addTab(_scrolled(use_tab), "Use")
        self.bottom_tabs = tabs
        connect_while_alive(tabs.currentChanged, self._refresh_reading_tabs)  # a page deleted first (K-44)
        # Each finishes its own form (one label column each: review ME-03).
        self._tab_pages = [mass_tab, self.mass_report_tab, self.check_tab, surfaces, self.equipment_tab,
                           self.stowed_tab, self.groups_tab, self.joints_tab, self.materials_tab, self.budget_tab,
                           use_tab]
        return tabs

    def _on_groups_changed(self, label: str) -> None:
        """A group made, taken apart, renamed, moved or placed in the Groups
        tab: the parts' rows and form follow, one undo step (a group's
        place typed in one field joins one step)."""
        group = self.groups_tab.current_group()
        self._groups_editing = True
        try:
            self._refresh_parts_list()
            self._show_part_form(self.selected_part())
            self.stowed_tab.show_part(self.selected_part())
            self.joints_tab.refresh()  # a renamed or removed group changes what a joint carries
        finally:
            self._groups_editing = False
        self._edited(label, ("group", group.name) if label.startswith("Place group") and group else None)

    def _on_joints_changed(self, label: str) -> None:
        """A joint added, removed or edited in the Joints tab: one undo step
        (typing in one joint's fields joins one step), the view follows."""
        joint = self.joints_tab.current_joint()
        if self._joint_preview is not None:  # the slider's angles were worked out from the joints as they were
            self._joint_preview = joints_module.deployment_angles(
                self._model, self.joints_tab.deploy_fraction())
        self._edited(label, ("joint", joint.name) if label.startswith("Edit joint") and joint else None)

    def _on_joint_preview(self, angles) -> None:
        """The Deploy slider moved: the view shows the joints at ``angles``
        (``{joint: deg}``), or as the model is (None). Nothing is edited."""
        self._joint_preview = angles
        self._recompute_timer.start()

    def joint_preview(self) -> dict | None:
        """The joint angles the Deploy slider shows in the view, or None."""
        return self._joint_preview

    def _build_mass_tab(self) -> QWidget:
        tab = QWidget()
        layout = QHBoxLayout(tab)
        left = QVBoxLayout()
        self.source_group = QButtonGroup(self)
        self.source_buttons = {}
        for source, label in (("computed", "Computed from the parts"), ("typed", "Typed in"),
                              ("imported", "Imported from a file")):
            button = QRadioButton(label)
            self.source_group.addButton(button)
            self.source_buttons[source] = button
            button.toggled.connect(self._on_source_toggled)
            left.addWidget(button)
        self.import_mass_button = QPushButton("Import file...")
        self.import_mass_button.setToolTip("JSON or CSV with mass, center of mass and inertia (format: User Manual).")
        self.import_mass_button.clicked.connect(self._on_import_mass)
        self.copy_computed_button = QPushButton("Start from the computed values")
        self.copy_computed_button.clicked.connect(self._copy_computed_to_typed)
        left.addWidget(self.import_mass_button)
        left.addWidget(self.copy_computed_button)
        self.mass_source_label = QLabel()
        self.mass_source_label.setWordWrap(True)
        left.addWidget(self.mass_source_label)
        left.addStretch(1)
        layout.addLayout(left)

        typed_group = QGroupBox("Typed values (about the center of mass, body axes)")
        typed_form = QFormLayout(typed_group)
        self.typed_mass = _spin(0.001, 1.0e6, 100.0, step=1.0, suffix=" kg")
        typed_form.addRow("Mass", self.typed_mass)
        self.typed_com = [_spin(-100.0, 100.0, 0.0, decimals=4, step=0.01) for _ in range(3)]
        typed_form.addRow("Center of mass [m] from B", _captioned_row(self.typed_com, _XYZ, "Center of mass"))
        self.typed_inertia = {key: _spin(-1.0e8 if key[1] != key[2] else 0.0, 1.0e8, 0.0, decimals=4, step=1.0)
                              for key in ("Ixx", "Iyy", "Izz", "Ixy", "Ixz", "Iyz")}
        typed_form.addRow("Ixx, Iyy, Izz [kg m^2]",
                          _row(self.typed_inertia["Ixx"], self.typed_inertia["Iyy"], self.typed_inertia["Izz"]))
        typed_form.addRow("Ixy, Ixz, Iyz [kg m^2]",
                          _row(self.typed_inertia["Ixy"], self.typed_inertia["Ixz"], self.typed_inertia["Iyz"]))
        products_note = QLabel("Products of inertia in tensor form: Ixy = -integral(x y dm).")
        set_role(products_note, tone="secondary")
        typed_form.addRow(products_note)
        for box in [self.typed_mass, *self.typed_com, *self.typed_inertia.values()]:
            box.valueChanged.connect(self._on_typed_changed)
        self.typed_group = typed_group
        layout.addWidget(typed_group, 1)

        self.mass_summary = MassSummary()
        summary_group = QGroupBox("Result")
        summary_layout = QVBoxLayout(summary_group)
        summary_layout.addWidget(self.mass_summary)
        layout.addWidget(summary_group, 1)
        return tab

    def _load_mass_tab(self) -> None:
        self._loading_form = True
        self.source_buttons[self._model.mass_properties_source].setChecked(True)
        typed = self._model.mass_properties
        if typed is not None:
            self._show_typed(typed)
        self._loading_form = False
        self._update_mass_controls()

    def _show_typed(self, typed: ModelMassPropertiesConfig) -> None:
        loading = self._loading_form
        self._loading_form = True
        self.typed_mass.setValue(typed.mass_kg)
        for box, value in zip(self.typed_com, typed.center_of_mass_b_m):
            box.setValue(value)
        i = typed.inertia_kg_m2
        for key, index in (("Ixx", 0), ("Iyy", 4), ("Izz", 8), ("Ixy", 1), ("Ixz", 2), ("Iyz", 5)):
            self.typed_inertia[key].setValue(i[index])
        self._loading_form = loading

    def _typed_from_form(self) -> ModelMassPropertiesConfig:
        t = {k: float(b.value()) for k, b in self.typed_inertia.items()}
        previous = self._model.mass_properties
        return ModelMassPropertiesConfig(
            mass_kg=float(self.typed_mass.value()), center_of_mass_b_m=[float(b.value()) for b in self.typed_com],
            inertia_kg_m2=[t["Ixx"], t["Ixy"], t["Ixz"], t["Ixy"], t["Iyy"], t["Iyz"], t["Ixz"], t["Iyz"], t["Izz"]],
            source_file=previous.source_file if previous is not None and self._source() == "imported" else "",
            source_sha256=previous.source_sha256 if previous is not None and self._source() == "imported" else "",
            source_path=previous.source_path if previous is not None and self._source() == "imported" else "")

    def _source(self) -> str:
        return next(s for s, b in self.source_buttons.items() if b.isChecked())

    def _on_source_toggled(self, checked: bool) -> None:
        if not checked or self._loading_form:
            return
        source = self._source()
        self._model.mass_properties_source = source
        if source != "computed" and self._model.mass_properties is None:
            self._copy_computed_to_typed()
        self._update_mass_controls()
        self._edited("Mass properties source")

    def _update_mass_controls(self) -> None:
        source = self._model.mass_properties_source
        self.typed_group.setEnabled(source == "typed")
        self.copy_computed_button.setEnabled(source == "typed")
        typed = self._model.mass_properties
        if source == "imported" and typed is not None and typed.source_file:
            self.mass_source_label.setText(f"From {typed.source_file} (SHA-256 {typed.source_sha256[:12]}...)")
        else:
            self.mass_source_label.setText("")

    def _on_typed_changed(self) -> None:
        if self._loading_form or self._source() != "typed":
            return
        self._model.mass_properties = self._typed_from_form()
        self._edited("Edit the typed mass properties", ("typed",))

    def _copy_computed_to_typed(self) -> None:
        computed = model3d.tidy(self.derived.computed) if self.derived.computed.mass_kg > 0.0 else None
        typed = ModelMassPropertiesConfig(
            mass_kg=computed.mass_kg if computed else 100.0,
            center_of_mass_b_m=[float(v) for v in computed.center_of_mass_m] if computed else [0.0, 0.0, 0.0],
            inertia_kg_m2=[float(v) for v in computed.inertia_kg_m2.reshape(9)] if computed else
            [10.0, 0.0, 0.0, 0.0, 10.0, 0.0, 0.0, 0.0, 10.0])
        self._model.mass_properties = typed
        self._show_typed(typed)
        self._edited("Start from the computed values")

    def _on_import_mass(self) -> None:
        start = str(self._base_dir) if self._base_dir else str(file_places.home())
        name, _ = QFileDialog.getOpenFileName(self, "Import mass properties", start,
                                              "Mass properties (*.json *.csv)")
        if name:
            try:
                notes = self.import_mass_properties(name)
            except mass_import.MassImportError as exc:
                report(self, f"Could not import the mass properties from {name}: {exc}")
                return
            if notes:
                self.messages.set_notes(notes)

    def import_mass_properties(self, path) -> list[str]:
        """Read a mass-properties file and use it (source "imported")."""
        config, notes = mass_import.read_mass_properties(path)
        self._model.mass_properties = config
        self._model.mass_properties_source = "imported"
        self._loading_form = True
        self.source_buttons["imported"].setChecked(True)
        self._loading_form = False
        self._show_typed(config)
        self._update_mass_controls()
        self._edited(f"Import {Path(path).name}")
        return notes

    def _build_use_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.use_note = QLabel(uses_note(self._simulation_mode))
        self.use_note.setWordWrap(True)
        self.use_note.setVisible(bool(self.use_note.text()))
        layout.addWidget(self.use_note)
        where = QLabel("The switches that decide what OK applies to the spacecraft are in the strip at the top.")
        set_role(where, tone="secondary")
        where.setWordWrap(True)
        layout.addWidget(where)
        self.export_button = QPushButton("Export mesh...")
        self.export_button.setToolTip("Writes the visible parts as a Wavefront .obj and .mtl (body frame, metres, +z "
                                      "up) or as glTF (.glb or .gltf: metres, turned to glTF's +y up).")
        self.export_button.clicked.connect(self._on_export)
        layout.addWidget(self.export_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        return tab

    def _load_use_tab(self) -> None:
        self._loading_form = True
        self.apply_mass_check.setChecked(self._model.apply_mass_properties)
        self.apply_facets_check.setChecked(self._model.apply_facets)
        self._loading_form = False

    def _set_model_flag(self, field: str, value: bool) -> None:
        if not self._loading_form:
            setattr(self._model, field, bool(value))
            self._record_edit("Apply the mass properties" if field == "apply_mass_properties" else "Apply the facets")
            self._show_header()

    # -- header strip (review slice S9, ME-12) ---------------------------------------------------------------

    def _build_header(self) -> QWidget:
        """The totals, what OK applies, and the two apply switches: before,
        the switches sat in the last tab and nothing said that OK changes
        the next run (ME-12)."""
        strip = QFrame()
        set_role(strip, role="recessed")
        column = QVBoxLayout(strip)
        column.setContentsMargins(SPACE["md"], SPACE["xs"], SPACE["md"], SPACE["xs"])
        column.setSpacing(0)
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        self.header_values = {}
        for key, caption in (("mass", "Mass"), ("com", "Centre of mass"), ("facets", "Facets")):
            row.addWidget(set_role(QLabel(caption), role="caption"))
            value = QLabel()
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            set_role(value, role="strong")
            self.header_values[key] = value
            row.addWidget(value)
            row.addSpacing(SPACE["md"])
        row.addStretch(1)
        self.apply_mass_check = QCheckBox("Apply the mass properties")
        own_tooltip(self.apply_mass_check, "OK writes the model's mass, centre of mass and inertia into the "
                                           "spacecraft, which the next run uses.")
        self.apply_facets_check = QCheckBox("Apply the facets")
        own_tooltip(self.apply_facets_check, "OK writes the model's facets into the spacecraft: drag and solar "
                                             "pressure act on them in full-attitude runs.")
        for box, field in ((self.apply_mass_check, "apply_mass_properties"), (self.apply_facets_check, "apply_facets")):
            box.toggled.connect(lambda v, f=field: self._set_model_flag(f, v))
            row.addWidget(box)
        column.addLayout(row)
        second = QHBoxLayout()
        second.setSpacing(SPACE["sm"])
        self.applies_label = set_role(QLabel(), role="caption")
        self.applies_label.setWordWrap(True)
        second.addWidget(self.applies_label, 1)
        # What runs in the worker (review ME-10): the window still answers meanwhile.
        self.busy_label = set_role(QLabel(), role="caption")
        self.busy_label.hide()
        second.addWidget(self.busy_label)
        self.cancel_import_button = QPushButton("Cancel")
        set_role(self.cancel_import_button, variant="secondary")
        own_tooltip(self.cancel_import_button, "Stop the import: nothing is added.")
        self.cancel_import_button.clicked.connect(self.cancel_import)
        self.cancel_import_button.hide()
        second.addWidget(self.cancel_import_button)
        column.addLayout(second)
        return strip

    def _show_busy(self) -> None:
        """Say what the worker is doing, if anything."""
        reading = self._reader.busy
        text = (f"Reading {Path(self._import_request[0]).name}…" if reading
                else "Updating the model…" if self._deriver.busy or getattr(self.view, "drawing", False) else "")
        self.busy_label.setText(text)
        self.busy_label.setVisible(bool(text))
        self.cancel_import_button.setVisible(reading)
        self.import_button.setEnabled(not reading)

    def _show_header(self) -> None:
        """The strip's totals and its "OK applies" line, from the model as derived."""
        props = self.derived.mass_properties
        if props is None:
            self.header_values["mass"].setText("no mass")
            self.header_values["com"].setText("–")
        else:
            tidy = model3d.tidy(props)
            com = tidy.center_of_mass_m
            self.header_values["mass"].setText(f"{tidy.mass_kg:.6g} kg")
            # To 0.01 mm: rounded part masses leave micrometres that say nothing and take room.
            self.header_values["com"].setText(", ".join(f"{round(float(v), 5) + 0.0:.4g}" for v in com) + " m")
            self.header_values["com"].setToolTip("x, y, z from body point B")
        facets = self.derived.facets
        too_many = facets is None and len(self.derived.faces) > 0
        self.header_values["facets"].setText(f"{len(self.derived.faces)} (too many)" if too_many
                                             else str(len(facets or [])))
        applied = []
        if self._model.apply_mass_properties and props is not None:
            applied.append("mass, centre of mass, inertia")
        if self._model.apply_facets and facets:
            orbit_only = self._simulation_mode == "orbit_only"
            applied.append(f"{len(facets)} facets" + (" (not used: this scenario runs orbit only)" if orbit_only
                                                     else ""))
        if self._host is None:
            self.applies_label.setText(f"OK applies to {self._spacecraft_name}: " + "; ".join(applied) if applied
                                       else f"OK applies nothing to {self._spacecraft_name}'s run: the model is "
                                            "drawing only.")
        else:
            word = self._apply_word()
            self.applies_label.setText(f"{word} writes: " + "; ".join(applied) if applied else
                                       f"{word} writes nothing for its run: the model is drawing only.")

    def export_stk_gltf(self, path) -> Path:
        """Write the model as glTF for STK (review slice S15): the joints as
        articulations, the mounted equipment as attach points, the joints
        that are solar arrays as solar panel groups. Returns the path."""
        from ..model3d.gltf_stk import write_stk_gltf

        devices = self._devices
        holder = SimpleNamespace(name=self._spacecraft_name, model=self._model,
                                 sensors=getattr(devices, "sensors", []), actuators=getattr(devices, "actuators", []),
                                 rf_link=getattr(devices, "rf_link", None), power=getattr(devices, "power", None))
        return write_stk_gltf(path, holder, self._base_dir)

    def _on_export(self) -> None:
        groups = model3d.obj_groups(self.derived)
        if not groups:
            report(self, "Nothing to export: the model has no part that can be drawn", kind="info")
            return
        start = str((self._base_dir or file_places.home()) / f"{self._spacecraft_name}.obj")
        name, chosen = QFileDialog.getSaveFileName(self, "Export the 3D model", start, _EXPORT_FILTER)
        if name:
            if Path(name).suffix.lower() not in (".obj", ".glb", ".gltf"):  # no extension typed: the filter's
                name = str(Path(name).with_suffix(_EXPORT_SUFFIXES.get(chosen, ".obj")))
            try:
                if chosen == _STK_FILTER:
                    self.export_stk_gltf(name)
                else:
                    mesh_files.write_mesh(name, groups)
            except (OSError, ValueError, obj_io.ObjError) as exc:
                report(self, f"Could not export the model to {name}: {exc}")
                return
            export_log.record("model_obj", name)
            report(self, f"Exported the model to {name}", kind="success")

    # -- recomputing -------------------------------------------------------------------------------------------

    def _schedule(self) -> None:
        """The model changed: an undo step (:meth:`_edited` names it), and a recompute soon."""
        label, key = self._pending_edit
        self._pending_edit = ("", None)
        self._record_edit(label, key)
        self._recompute_timer.start()

    # -- undo and redo (review ME-02) --------------------------------------------------------------------------

    def _edited(self, label: str, key=None) -> None:
        """The model changed by an edit called ``label``; edits with the same
        ``key`` join one undo step while the focus stays (typing)."""
        self._pending_edit = (label, key)
        self._schedule()

    def _state(self) -> tuple:
        """What an undo step brings back: the model and the devices' mounts."""
        return (self._model, self._devices)

    def _extra(self) -> dict:
        """What goes with a state but does not make a step: the selected
        part, and what IDM-CIC imports here recorded."""
        return {"row": self.parts_list.currentRow(),
                "imports": (self._import_record, list(self._origin_shift), self._device_import, self._power_import)}

    def _record_edit(self, label: str, key=None) -> None:
        if self._history is None or self._restoring:
            return
        part = self.selected_part()
        label = label or (f"Edit {part.name}" if part is not None else "Edit the model")
        self._history.record(label, self._state(), self._extra(), key)
        self._update_undo_buttons()

    def close_undo_group(self) -> None:
        """The next edit is an undo step of its own, even in the same field."""
        if self._history is not None:
            self._history.close_group()

    def _on_focus_changed(self, _old, new) -> None:
        """The focus moved: typing in a new field is a new undo step; a text
        field of this window leaves Ctrl+Z to the editor while it has
        nothing of its own to undo."""
        if not isValid(self):
            return
        self.close_undo_group()
        if isinstance(new, QLineEdit) and self.isAncestorOf(new):
            self._field_keys.watch(new)
            if isinstance(new.parentWidget(), QAbstractSpinBox):
                self._field_keys.watch(new.parentWidget())

    def _build_shortcuts(self) -> None:
        """Undo, Redo, Delete, Duplicate and Add from the keyboard (design
        rule 5, review ME-02); the buttons' tooltips name the keys.

        Embedded (:meth:`embed`) the shortcuts are off: the main window has
        its own Ctrl+Z, Ctrl+Y and Ctrl+N, and a key bound twice fires
        neither. The editor then takes the same keys while the focus is in
        it (:meth:`event`, :meth:`keyPressEvent`), and the main window's
        keys work everywhere else."""
        self._shortcuts: list[QShortcut] = []
        self._key_slots: list[tuple[list[QKeySequence], object, QWidget | None]] = []

        def bind(keys, slot, parent=None, context=Qt.ShortcutContext.WindowShortcut):
            self._key_slots.append((list(keys), slot, parent))
            for sequence in keys:
                shortcut = QShortcut(sequence, parent or self)
                shortcut.setContext(context)
                shortcut.activated.connect(slot)
                self._shortcuts.append(shortcut)

        bind(_shortcut_keys(QKeySequence.StandardKey.Undo), self.undo)
        bind(_shortcut_keys(QKeySequence.StandardKey.Redo, "Ctrl+Y", "Ctrl+Shift+Z"), self.redo)
        # Delete only from the parts list: in a field it deletes text.
        bind(_shortcut_keys(QKeySequence.StandardKey.Delete), self._delete_from_keys, self.parts_list,
             Qt.ShortcutContext.WidgetWithChildrenShortcut)
        bind([QKeySequence("Ctrl+D")], self._duplicate_from_keys)
        bind([QKeySequence("Ctrl+[")], lambda: self.turn_part(-90.0))
        bind([QKeySequence("Ctrl+]")], lambda: self.turn_part(90.0))
        bind([QKeySequence("Ctrl+N")], self.add_button.showMenu)
        self._show_buttons()  # embedded before its shortcuts were made: they are off

    def _embedded_slot(self, event: QKeyEvent):
        """Embedded, the editor's own action for the key ``event``, while the
        focus is in the editor (Delete: in the parts list); None otherwise."""
        if self._host is None or not hasattr(self, "_key_slots"):
            return None
        focus = QApplication.focusWidget()
        if focus is None or not (focus is self or self.isAncestorOf(focus)):
            return None
        pressed = QKeySequence(event.keyCombination())
        for keys, slot, within in self._key_slots:
            if pressed in keys and (within is None or focus is within or within.isAncestorOf(focus)):
                return slot
        return None

    def event(self, event) -> bool:
        """Embedded, the editor's keys are its own while the focus is in it:
        no shortcut of the main window fires for them."""
        if event.type() == QEvent.Type.ShortcutOverride and self._embedded_slot(event) is not None:
            event.accept()
            return True
        return super().event(event)

    def _delete_from_keys(self) -> None:
        if self.delete_button.isEnabled():
            self.delete_part()

    def _duplicate_from_keys(self) -> None:
        if self.duplicate_button.isEnabled():
            self.duplicate_part()

    def _update_undo_buttons(self) -> None:
        history = self._history
        undo_label = history.undo_label() if history is not None else ""
        redo_label = history.redo_label() if history is not None else ""
        self.undo_button.setEnabled(bool(undo_label))
        self.undo_button.setToolTip(f"Undo {undo_label} (Ctrl+Z)" if undo_label else "Nothing to undo (Ctrl+Z)")
        self.redo_button.setEnabled(bool(redo_label))
        self.redo_button.setToolTip(f"Redo {redo_label} (Ctrl+Y, Ctrl+Shift+Z)" if redo_label
                                    else "Nothing to redo (Ctrl+Y, Ctrl+Shift+Z)")

    def undo(self) -> None:
        """Take back the last edit (Ctrl+Z)."""
        if self._history is None or not self._history.can_undo():
            return
        label = self._history.undo_label()
        self._restore(self._history.undo(), f"Undone: {label}.")

    def redo(self) -> None:
        """Make the edit just undone again (Ctrl+Y, Ctrl+Shift+Z)."""
        if self._history is None or not self._history.can_redo():
            return
        label = self._history.redo_label()
        self._restore(self._history.redo(), f"Redone: {label}.")

    def _restore(self, snapshot, message: str) -> None:
        """Show ``snapshot`` (a copy from the history): the model and the
        devices change in place, as the tabs hold them, and every list,
        form and tab shows them again."""
        model, devices = snapshot.state
        self._restoring = True
        try:
            for item in dataclasses.fields(self._model):
                setattr(self._model, item.name, getattr(model, item.name))
            if self._devices is not None and devices is not None:
                vars(self._devices).update(vars(devices))
            record, shift, device_import, power_import = snapshot.extra["imports"]
            self._import_record, self._origin_shift = record, list(shift)
            self._device_import, self._power_import = device_import, power_import
            self.parts_list.blockSignals(True)
            self._refresh_parts_list()
            if self._model.parts:
                self.parts_list.setCurrentRow(min(max(snapshot.extra["row"], 0), len(self._model.parts) - 1))
            self.parts_list.blockSignals(False)
            self.equipment_tab.refresh()
            self._show_part_form(self.selected_part())
            self.stowed_tab.show_part(self.selected_part())
            self.joints_tab.refresh()
            self._update_part_actions()
            self.materials_tab.refresh()
            self.budget_tab.load()
            self._load_use_tab()
            self._load_mass_tab()
        finally:
            self._restoring = False
        self._history.replace_current(self._state(), self._extra())
        self._update_undo_buttons()
        self.recompute_now()
        show_toast(self, message, kind="info", duration_ms=_DONE_TOAST_MS)

    def _heavy(self) -> bool:
        """Whether the model takes long to derive: the last derive took
        longer than design rule 6 allows, or a mesh file is large (the
        first derive of a detailed CAD export takes seconds)."""
        if self._last_derive_s > _BACKGROUND_DERIVE_S:
            return True
        size = 0
        for mesh in self._model.meshes:
            if mesh_files.is_step(mesh.path):  # STEP: meshing its solids takes a while (S11)
                return True
            try:
                size += model3d.mesh_path(mesh, self._base_dir).stat().st_size
            except OSError:
                continue
        return size > _BACKGROUND_FILE_BYTES

    def _recompute_soon(self) -> None:
        """The edits have settled: derive now, or in the worker for a
        detailed model, whose result :meth:`_on_derived` shows."""
        if not self._heavy():
            self.recompute_now()
            return
        model, base_dir, cache = copy.deepcopy(self._model), self._base_dir, self._cache
        configuration, preview = self.stowed_tab.configuration(), self._shown_preview()

        def derive():
            start = time.perf_counter()
            derived = model3d.derive(model, base_dir, cache=cache)
            return derived, _shown_model(model, base_dir, cache, derived, configuration, preview), \
                time.perf_counter() - start

        self._deriver.request(derive)
        self._show_busy()

    def _on_derived(self, result, error: str) -> None:
        if result is None:  # never expected: derive reports problems itself
            self._show_busy()
            self.messages.set_notes([f"the model could not be worked out: {error}"])
            return
        self.derived, self.shown, self._last_derive_s = result
        self._show_derived()

    def recompute_now(self) -> None:
        """Derive the model now and update the view, the tabs and messages."""
        self._recompute_timer.stop()
        self._deriver.cancel()  # a result from the worker would be older than this one
        start = time.perf_counter()
        self.derived = model3d.derive(self._model, self._base_dir, cache=self._cache)
        self.shown = _shown_model(self._model, self._base_dir, self._cache, self.derived,
                                  self.stowed_tab.configuration(), self._shown_preview())
        self._last_derive_s = time.perf_counter() - start
        self._show_derived()

    def _shown_preview(self) -> dict | None:
        """The Deploy slider's joint angles while the deployed model shows (the
        stowed one keeps its own angles), else None."""
        return self._joint_preview if self.stowed_tab.configuration() == "deployed" else None

    def _show_derived(self) -> None:
        """The view, the tabs and the messages, from :attr:`derived` and :attr:`shown`."""
        props = self.derived.mass_properties
        computed = self.derived.computed
        parts_note = (f"The parts alone give {computed.mass_kg:.6g} kg."
                      if self._model.mass_properties_source != "computed" and computed.mass_kg > 0.0 else "")
        self.mass_summary.show_properties(props, parts_note)
        self.surfaces_label.show_faces(self.derived)
        problems = self.derived.errors + self.derived.warnings
        configuration = self.stowed_tab.configuration()
        try:
            self.items = equipment_module.mounted_items(self._holder(), configuration)
        except (ValueError, TypeError, KeyError, IndexError) as exc:  # a device half-edited: draw the model alone
            self.items = []
            problems = [*problems, f"equipment not drawn: {exc}"]
        self.messages.set_notes(problems)
        self._show_header()
        self._refresh_reading_tabs()
        self._redraw()
        self._show_busy()

    def _refresh_reading_tabs(self) -> None:
        """The mass report and the checks, only while one of them is shown:
        the checks take tens of milliseconds on a detailed model."""
        current = self.bottom_tabs.currentWidget()
        page = current.widget() if isinstance(current, QScrollArea) else current
        part = self.selected_part()
        if page is self.mass_report_tab:
            self.mass_report_tab.show_model(self._model, self.derived, self._spacecraft_name, self._base_dir)
        elif page is self.check_tab:
            self.check_tab.show_model(self.derived, part.name if part is not None else None, self._model.parts)
        elif self.check_tab.measurement is not None:
            self.check_tab.measurement = None  # the line goes with the tab: it would go stale unseen
            self._redraw()

    def _redraw(self) -> None:
        part = self.selected_part()
        # The measured line belongs to the deployed model the check measures.
        measurement = self.check_tab.measurement if self.shown is self.derived else None
        self.view.handles_allowed = self.shown is self.derived  # the handles move the deployed placement
        self.view.show_model(self.shown, part.name if part is not None else None, self.items,
                             self.equipment_tab.selected_name(), measurement=measurement)

    # -- result ------------------------------------------------------------------------------------------------

    def model(self) -> SpacecraftModelConfig:
        """The edited model (a copy; the one passed in is untouched)."""
        return copy.deepcopy(self._model)

    def devices(self):
        """The devices with their edited mounts (a copy; for
        :func:`apply_device_mounts`), or None when none were given."""
        return copy.deepcopy(self._devices)

    def _on_ok(self) -> None:
        problem = self.accept_check() if self.accept_check is not None else ""
        if problem:
            show_dialog_error(self, problem)
            return
        if self._model.mass_properties_source == "typed":
            self._model.mass_properties = self._typed_from_form()
        try:
            self._model.validate(self._spacecraft_name)
            part_names = [part.name for part in self._model.parts]
            for source in ("sensors", "actuators"):
                for device in getattr(self._devices, source, []):
                    if getattr(device, "mount", None) is not None:
                        device.mount.validate(f"{self._spacecraft_name}: {source} {device.name!r}", part_names)
            rf_link = getattr(self._devices, "rf_link", None)
            if rf_link is not None and rf_link.antenna_mount is not None:
                rf_link.antenna_mount.validate(f"{self._spacecraft_name}: rf_link.antenna_mount", part_names)
        except ScenarioValidationError as exc:
            show_dialog_error(self, f"The model is not complete: {exc}")
            return
        self.recompute_now()
        if self.derived.errors:
            answer = QMessageBox.question(
                self, "Parts that cannot be built",
                "These parts cannot be built and are left out of the model, its mass and its facets:\n\n"
                + "\n".join(self.derived.errors) + "\n\nKeep the model without them?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.accept()


class MassSummary(QWidget):
    """The mass properties, to be read: mass and centre of mass, the
    inertia tensor as a matrix, and the principal axes as a table (each
    with its moment, direction and the body axis it is nearest)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["lg"])
        self.empty_label = set_role(QLabel("No mass yet: give the parts a mass."), tone="secondary")
        layout.addWidget(self.empty_label)
        self.mass_sheet = ValueSheet("Mass and centre of mass", note="From the body frame's origin B")
        layout.addWidget(self.mass_sheet)
        self.inertia_table = ValueTable("Inertia about the centre of mass [kg m²]", ["", "x", "y", "z"],
                                        numeric=(1, 2, 3), note="Products in tensor form: Ixy = -∫ x y dm")
        layout.addWidget(self.inertia_table)
        self.axes_table = ValueTable("Principal axes", ["Axis", "Moment [kg m²]", "Direction (x, y, z)",
                                                        "Nearest body axis", "Off it [°]"], numeric=(1, 2, 4))
        layout.addWidget(self.axes_table)
        self.parts_note = set_role(QLabel(), role="caption")
        layout.addWidget(self.parts_note)
        layout.addStretch(1)
        self._lines: list[str] = []
        self.show_properties(None, "")

    def show_properties(self, props, parts_note: str = "") -> None:
        shown = props is not None
        for widget in (self.mass_sheet, self.inertia_table, self.axes_table):
            widget.setVisible(shown)
        self.empty_label.setVisible(not shown)
        self.parts_note.setText(parts_note)
        self.parts_note.setVisible(bool(parts_note))
        if not shown:
            self._lines = [self.empty_label.text()] + ([parts_note] if parts_note else [])
            return
        tidy = model3d.tidy(props)
        com = tidy.center_of_mass_m
        self.mass_sheet.set_rows([("Mass", f"{tidy.mass_kg:.6g}", "kg"),
                                  ("Centre of mass x", f"{com[0]:.6g}", "m"),
                                  ("Centre of mass y", f"{com[1]:.6g}", "m"),
                                  ("Centre of mass z", f"{com[2]:.6g}", "m")])
        i = tidy.inertia_kg_m2
        self.inertia_table.set_rows([[axis, *(f"{i[row, column]:.6g}" for column in range(3))]
                                     for row, axis in enumerate("xyz")])
        self.axes_table.set_rows([[str(number), f"{axis.moment_kg_m2:.6g}",
                                   "  ".join(f"{v:+.4f}" for v in axis.direction), axis.nearest_body_axis,
                                   f"{axis.off_axis_deg:.1f}"]
                                  for number, axis in enumerate(model3d.principal_axes(props), start=1)])
        self._lines = model3d.principal_summary(props) + ([parts_note] if parts_note else [])

    def text(self) -> str:
        """The summary as the command line prints it."""
        return "\n".join(self._lines)


class SurfaceSummary(QWidget):
    """The surface model: how many facets, their area, and the area seen
    from each body axis."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["lg"])
        self.sheet = ValueSheet("Surface model", empty="No facets: no part is in the surface model.",
                                note="Each facet takes its part's drag and reflection coefficients. Parts do not "
                                     "shade each other in the simulation.")
        layout.addWidget(self.sheet)
        self.areas = ValueSheet("Area seen from each body axis")
        layout.addWidget(self.areas)
        layout.addStretch(1)

    def show_faces(self, derived) -> None:
        faces = derived.faces if derived is not None else []
        if not faces:
            self.sheet.set_rows([])
            self.sheet.note_label.hide()
            self.areas.hide()
            return
        self.sheet.note_label.show()
        self.sheet.set_rows([("Number of facets", f"{len(faces)}", ""),
                             ("Total area", f"{sum(f.area_m2 for f in faces):.4g}", "m²")])
        self.areas.set_rows([(f"From {axis}", f"{area:.4g}", "m²")
                             for axis, area in derived.projected_areas_m2().items()])
        self.areas.show()

    def text(self) -> str:
        return "\n".join(part for part in (self.sheet.text(), self.areas.text() if self.areas.isVisibleTo(self)
                                            else "") if part)
