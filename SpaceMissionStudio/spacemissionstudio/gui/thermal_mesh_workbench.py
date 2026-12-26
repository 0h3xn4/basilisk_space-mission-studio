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
"""The thermal model editor's Mesh tab (thermal coherence review TC-03,
slice S3, decisions MW-01 to MW-05): the mesh the solver will use, in 3D
and in numbers, edited where it is seen.

- A 3D view of the current mesh, each node in its own colour; a click on
  a node's elements selects it, and the others fade.
- A table of the nodes, a row each: the element type (quad or triangle),
  element size, shell thickness and conductivity, which edit the Nodes
  table's cells (one model, two views), and what the cut gives: the
  element count, the smallest and largest element (each element's longest
  edge) and the worst aspect ratio. Selecting a row selects the node in 3D.
- The selected node's face sizes: a finer (or coarser) element size on
  chosen faces of its parts (``mesh.face_sizes_m``, thermal section
  version 6).
- Each element's number on hover, ``"bus #12"``, the number an element
  move names (S5, decision EE-06); a moved element shows where it went,
  ``"spot (bus #12)"``. The cut also gives each meshed node's fingerprint
  (:attr:`Built.fingerprints`), which an element move records.

Every edit cuts the model again a moment later in a worker, and the view
and the numbers follow (CLAUDE.md: nothing over 50 ms on the GUI thread).
The 3D view, a ``QWebEngineView``, is made when the tab is first shown."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
import dataclasses
from dataclasses import dataclass, field

import numpy as np
import plotly.graph_objects as go
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..schema import thermal as thermal_schema
from ..thermal import mesh as mesh_module
from .model_worker import SerialWorker
from .theme import SPACE, TOKENS, set_role

PREVIEW_DELAY_MS = 300  # [ms] an edit waits this long for the next before the model is cut again
VIEW_HEIGHT_PX = 90 * SPACE["xs"]  # [px] the 3D view's height on the page (360 px)
CAPTION = "Each node in its own colour; grey: in no node. Click a node's elements to select it."
#: The nodes table's columns: the node's mesh cells (the Nodes table's, by name) and what the cut gives.
NODE_COLUMNS = (("name", "Node", "s"), ("mesh.element_type", "Element type", "s"),
                ("mesh.element_size_m", "Element [m]", "f?"), ("mesh.thickness_m", "Shell t [m]", "f?"),
                ("mesh.conductivity_w_m_k", "Shell k [W/(m·K)]", "f?"), ("=elements", "Elements", "c"),
                ("=smallest", "Smallest [m]", "c"), ("=largest", "Largest [m]", "c"),
                ("=aspect", "Worst aspect", "c"))
FACE_COLUMNS = (("face", "Face", "s"), ("element_size_m", "Element [m]", "f"))
#: A face size's heading tips (the editor's _HEADING_TIPS take them).
HEADING_TIPS = {
    "Element type": ("Element type: quad (rectangles along a box's or a panel's edges) or triangle (each element "
                     "cut in two; a sphere's and an imported mesh's triangles cut to size). Blank: quad"),
    "Elements": "Elements: how many elements the node's parts are cut into (read-only)",
    "Smallest [m]": "Smallest [m]: the longest edge of the node's smallest element (read-only)",
    "Largest [m]": "Largest [m]: the longest edge of the node's largest element (read-only)",
    "Worst aspect": ("Worst aspect: the largest ratio of an element's longest edge to its shortest, 1 for a square "
                     "(read-only; above about 5 an element conducts unevenly)"),
    "Face": "Face: a part (all its faces), or 'part:face' (a face, or a group such as 'sides')",
}


@dataclass
class FaceSize:
    """One row of the face sizes table: a face key and its element size."""

    face: str
    element_size_m: float  # [m]


@dataclass
class Built:
    """What a cut gave, for the view and the table."""

    mesh: object  # thermal.mesh.MeshModel
    owner: dict  # part -> node
    quality: dict  # node -> thermal.mesh.Quality or None
    seconds: float
    labels: list | None = None  # per element: "bus #12", or "spot (bus #12)" when moved (S5)
    element_nodes: list | None = None  # per element: its node after the element moves ("" in none)
    fingerprints: dict = field(default_factory=dict)  # meshed node -> thermal.mesh.fingerprint as cut (EE-02)
    move_problems: list = field(default_factory=list)  # element moves this cut cannot apply, and why


def cut(spacecraft, thermal, base_dir=None) -> Built:
    """Cut ``spacecraft``'s 3D model as ``thermal`` asks (every part: a
    meshed node's to its size, the others once per face). Raises
    ``thermal.mesh.MeshError`` or ValueError with what is wrong."""
    from ..thermal import meshed

    model = getattr(spacecraft, "model", None)
    if model is None or not model.parts:
        raise ValueError("The mesh needs a 3D model: build or open one first.")
    start = time.perf_counter()
    arrays = list(getattr(spacecraft, "solar_arrays", None) or [])
    made = mesh_module.build(model, meshed.sizes_of(thermal), arrays=arrays, base_dir=base_dir)
    owner = {part: node.name for node in thermal.nodes for part in node.parts}
    quality = {node.name: mesh_module.quality(made, node.parts) for node in thermal.nodes}
    labels, element_nodes, fingerprints, problems = _numbered(made, thermal)
    return Built(made, owner, quality, time.perf_counter() - start, labels, element_nodes, fingerprints, problems)


def _numbered(made, thermal) -> tuple[list, list, dict, list]:
    """Each element's label and node, each meshed node's fingerprint, and
    the element moves that do not apply to this cut (S5, EE-02/06)."""
    from ..thermal import meshed
    from ..thermal.network import ThermalModelError

    entries = {e.name: e for e in thermal.faces}
    plain = meshed._element_nodes(made, dataclasses.replace(thermal, element_moves=[]), entries)
    labels = [""] * len(made.elements)
    fingerprints = {}
    for node in thermal.nodes:
        mine = meshed.node_elements(plain, node.name)
        if node.mesh is not None and mine:
            fingerprints[node.name] = mesh_module.fingerprint([made.elements[k] for k in mine])
        for number, k in enumerate(mine, start=1):
            labels[k] = f"{node.name} #{number}" if node.mesh is not None else node.name
    after, problems = dict(plain), []
    for move in thermal.element_moves:
        single = dataclasses.replace(thermal, element_moves=[move])
        try:
            moved = meshed._element_nodes(made, single, entries)
        except ThermalModelError as exc:
            problems.append(str(exc))
            continue
        for k, node in moved.items():
            if plain.get(k) != node:
                after[k] = node
                labels[k] = f"{node} ({labels[k]})"
    element_nodes = [after.get(k, "") for k in range(len(made.elements))]
    return labels, element_nodes, fingerprints, problems


def workbench_figure(mesh, owner: dict, selected: str = "", edges: bool = True, *, revision: int = 0,
                     camera: dict | None = None, labels: list | None = None,
                     element_nodes: list | None = None) -> go.Figure:
    """The mesh, a trace per node in its colour (``meta.part`` its name,
    which a click sends back: ``ModelViewWidget.part_picked``), the
    elements of parts in no node grey; with ``selected``, every other
    node faded. ``element_nodes`` and ``labels`` (:class:`Built`'s) give
    each element its node after the element moves and its number."""
    from .theme.palettes import NO_TEMPERATURE_COLOUR, depicted
    from .thermal_map import prepare_drawing

    drawing = prepare_drawing(mesh)
    if element_nodes is not None:
        nodes = list(dict.fromkeys([*owner.values(), *[n for n in element_nodes if n]]))
        element_node = np.array(list(element_nodes), dtype=object)
    else:
        nodes = list(dict.fromkeys(owner.values()))
        element_node = np.array([owner.get(e.part, "") for e in mesh.elements], dtype=object)
    colours = depicted()
    colour_of = {node: colours[k % len(colours)] for k, node in enumerate(nodes)}
    triangle_element = drawing["triangle_element"]
    vertices = drawing["vertices"]
    traces = []
    for node in [*nodes, ""]:
        triangles = np.nonzero(element_node[triangle_element] == node)[0] if len(triangle_element) else []
        if not len(triangles):
            continue
        faded = bool(selected) and node != selected
        colour = NO_TEMPERATURE_COLOUR if not node or faded else colour_of[node]
        shown = np.array([f"{(labels[k] if labels and labels[k] else node) or 'in no node'} "
                          f"({mesh.elements[k].part}, {mesh.elements[k].skins[0].face})"
                          for k in triangle_element[triangles]], dtype=object)
        corners = (3 * triangles[:, None] + np.arange(3)[None, :]).reshape(-1)
        points = vertices[corners]
        count = len(triangles)
        trace = {"type": "mesh3d", "x": points[:, 0], "y": points[:, 1], "z": points[:, 2],
                 "i": 3 * np.arange(count), "j": 3 * np.arange(count) + 1, "k": 3 * np.arange(count) + 2,
                 "name": node or "in no node", "color": colour, "text": np.repeat(shown, 3),
                 "hovertemplate": "%{text}<extra></extra>", "flatshading": True, "showscale": False,
                 "opacity": 0.45 if faded else 1.0,
                 "lighting": {"ambient": 0.75, "diffuse": 0.4, "specular": 0.02}}
        if node:
            trace["meta"] = {"part": node}
        traces.append(trace)
    if edges and drawing["edge_x"]:
        traces.append({"type": "scatter3d", "x": drawing["edge_x"], "y": drawing["edge_y"], "z": drawing["edge_z"],
                       "mode": "lines", "name": "element edges", "hoverinfo": "skip", "opacity": 0.55,
                       "line": {"color": TOKENS["text.primary"], "width": 1}})
    axis = {"visible": False, "showbackground": False}
    scene = {"xaxis": dict(axis), "yaxis": dict(axis), "zaxis": dict(axis), "aspectmode": "data",
             "bgcolor": TOKENS["bg.surface"],
             "camera": dict(camera or {"eye": {"x": 1.4, "y": -1.4, "z": 0.9}}, projection={"type": "perspective"})}
    layout = {"scene": scene, "paper_bgcolor": TOKENS["bg.surface"], "showlegend": False,
              "margin": {"l": 0, "r": 0, "t": 0, "b": 28}, "uirevision": revision,
              "font": {"color": TOKENS["text.primary"]},
              "annotations": [{"text": CAPTION, "showarrow": False, "xref": "paper", "yref": "paper",
                               "x": 0.0, "y": 0.0, "xanchor": "left", "yanchor": "top",
                               "font": {"color": TOKENS["text.secondary"]}}]}
    return go.Figure({"data": traces, "layout": layout}, _validate=False)


def face_keys(parts: list[str], faces_of: dict) -> list[str]:
    """The face sizes a node's ``parts`` can take: each part, then each of
    its faces and face groups (``faces_of``: part -> names, None for an
    imported mesh)."""
    keys = []
    for part in parts:
        keys.append(part)
        keys += [f"{part}:{face}" for face in (faces_of.get(part) or ())]
    return keys


class MeshWorkbench(QWidget):
    """The Mesh tab (module docstring). ``nodes`` is the editor's Nodes
    table, whose mesh cells this tab edits; ``read_config`` the section as
    the tables hold it (raises ValueError while a cell does not read);
    ``faces_of`` each part's face names."""

    node_selected = Signal(str)
    cut_changed = Signal()  # a new cut (its fingerprints, for the element moves: S5)

    def __init__(self, nodes, read_config: Callable, spacecraft_provider: Callable | None = None,
                 base_dir_provider: Callable | None = None, faces_of: Callable[[], dict] | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        # The tables are the editor's own kind; taken from ``nodes`` so that
        # this module does not import thermal_editor (which imports it).
        RecordTable = type(nodes)  # noqa: N806 - a class

        self._nodes = nodes
        self._read_config = read_config
        self._spacecraft_provider = spacecraft_provider
        self._base_dir_provider = base_dir_provider
        self._faces_of = faces_of or (lambda: {})
        self._mirroring = False  # copying the Nodes table in: not an edit to write back
        self.built: Built | None = None
        self._selected = ""
        self._figure_for = None  # (built, selected, edges) of the figure shown
        self.view = None  # the 3D view, made when the tab is first shown for a moment
        self._dirty = True  # the tables changed since the last cut
        self._worker = SerialWorker(self)
        self._worker.finished.connect(self._on_cut)
        self._drawer = SerialWorker(self)
        self._drawer.finished.connect(self._on_drawn)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(PREVIEW_DELAY_MS)
        self._timer.timeout.connect(self.refresh)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        intro = set_role(QLabel("The mesh the solver uses, each node in its own colour. Give a node an element "
                                "size, pick quad or triangle and refine faces below; the view follows each edit."), tone="secondary")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.view_box = QWidget()
        self.view_box.setFixedHeight(VIEW_HEIGHT_PX)
        self._view_layout = QVBoxLayout(self.view_box)
        self._view_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view_box)
        controls = QHBoxLayout()
        self.edges_check = QCheckBox("Element edges")
        self.edges_check.setChecked(True)
        self.edges_check.setToolTip("Draw each element's outline.")
        self.edges_check.toggled.connect(self._draw)
        controls.addWidget(self.edges_check)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.summary_label = set_role(QLabel(""), tone="secondary")
        self.summary_label.setWordWrap(True)
        self.summary_label.setAccessibleName("Mesh summary")
        layout.addWidget(self.summary_label)

        self.nodes_view = RecordTable(thermal_schema.ThermalNodeConfig, NODE_COLUMNS)
        self.nodes_view.setAccessibleName("Mesh of each node")
        self.nodes_view.setToolTip("One row per node: its mesh (edits the Nodes table) and what it is cut into.")
        self.nodes_view.set_choices("mesh.element_type", lambda _row: list(thermal_schema.ELEMENT_TYPES))
        layout.addWidget(self.nodes_view)
        self.faces_title = set_role(QLabel("Face sizes"), role="heading")
        layout.addWidget(self.faces_title)
        self.faces_note = set_role(QLabel(""), tone="secondary")
        self.faces_note.setWordWrap(True)
        layout.addWidget(self.faces_note)
        self.faces_view = RecordTable(FaceSize, FACE_COLUMNS)
        self.faces_view.setAccessibleName("Face sizes")
        self.faces_view.setToolTip("The selected node's faces with their own element size (thermal section "
                                   "version 6).")
        self.faces_view.set_choices("face", self._face_choices)
        layout.addWidget(self.faces_view)
        buttons = QHBoxLayout()
        self.add_face_button = QPushButton("Add face size")
        self.add_face_button.setToolTip("Give a face of the selected node half its element size.")
        self.add_face_button.clicked.connect(self.add_face_size)
        self.remove_face_button = QPushButton("Remove face size")
        self.remove_face_button.setToolTip("Remove the selected face size: the face takes the node's size again.")
        self.remove_face_button.clicked.connect(self.faces_view.remove_current)
        buttons.addWidget(self.add_face_button)
        buttons.addWidget(self.remove_face_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        layout.addStretch(1)

        model = nodes.model_
        for signal in (model.modelReset, model.rowsInserted, model.rowsRemoved, model.dataChanged):
            signal.connect(self._mirror)
        self.nodes_view.model_.dataChanged.connect(self._write_back)
        self.nodes_view.selectionModel().currentRowChanged.connect(lambda current, _old: self._select_row(
            current.row()))
        self.faces_view.model_.edited.connect(self._write_faces)
        self._mirror()

    # -- the view ------------------------------------------------------------------------------------------------
    def showEvent(self, event) -> None:  # noqa: N802 - Qt's name
        """Shown: the 3D view is made and the model cut a moment later, if
        the tab is still shown then (a glance at the tab costs nothing)."""
        super().showEvent(event)
        if self.view is None or self._dirty:
            self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt's name
        """Hidden: no cut is started until the tab shows again (CLAUDE.md rule 6)."""
        super().hideEvent(event)
        self._timer.stop()

    def _ensure_view(self) -> None:
        """Make the 3D view (a QWebEngineView, made only when needed: CLAUDE.md rule 6)."""
        if self.view is not None:
            return
        from .model_view_widget import ModelViewWidget

        self.view = ModelViewWidget()
        self.view.setToolTip("The mesh, each node in its own colour; hover an element for its node, part and "
                             "face, click it to select its node.")
        self.view.part_picked.connect(self.select_node)
        self._view_layout.addWidget(self.view)
        self._figure_for = None

    def select_node(self, name: str) -> None:
        """Select node ``name``: its row, its face sizes, and the others faded in 3D."""
        names = self._nodes.column_texts("name")
        if name in names:
            self.nodes_view.set_current_row(names.index(name))
            self._select_row(names.index(name))

    def _select_row(self, row: int) -> None:
        names = self._nodes.column_texts("name")
        name = names[row] if 0 <= row < len(names) else ""
        if name == self._selected:
            return
        self._selected = name
        self._load_faces()
        self._draw()
        self.node_selected.emit(name)

    @property
    def selected(self) -> str:
        return self._selected

    # -- mirroring the Nodes table ---------------------------------------------------------------------------------
    def _mirror(self, *_args) -> None:
        """Copy the Nodes table's mesh cells in, and cut again a moment later."""
        nodes = self._nodes
        columns = [nodes.column(name) if kind != "c" else None for name, _label, kind in NODE_COLUMNS]
        rows = [[nodes.cell(row, c) if c is not None else "" for c in columns] for row in range(nodes.row_count())]
        self._mirroring = True
        try:
            keep = self._selected
            self.nodes_view.model_.set_rows(rows)
            self._fill_quality()
            names = nodes.column_texts("name")
            sizes = nodes.column_texts("mesh.element_size_m")
            self._selected = ""
            if keep not in names:  # the first meshed node (else the first), so its face sizes show at once
                keep = next((n for n, size in zip(names, sizes, strict=True) if size.strip()), names[0] if names else "")
            if keep in names:
                self.nodes_view.set_current_row(names.index(keep))
                self._selected = keep
            self._load_faces()
        finally:
            self._mirroring = False
        self.schedule()

    def _write_back(self, top_left, bottom_right, _roles=()) -> None:
        """An edit in the mesh table: write it to the Nodes table's cell."""
        if self._mirroring:
            return
        for row in range(top_left.row(), bottom_right.row() + 1):
            for column in range(top_left.column(), bottom_right.column() + 1):
                name, _label, kind = NODE_COLUMNS[column]
                if kind == "c":
                    continue
                text = self.nodes_view.cell(row, column)
                if row < self._nodes.row_count() and self._nodes.cell(row, self._nodes.column(name)) != text:
                    self._nodes.set_cell(row, self._nodes.column(name), text)

    # -- face sizes ------------------------------------------------------------------------------------------------
    def _node_row(self) -> int:
        names = self._nodes.column_texts("name")
        return names.index(self._selected) if self._selected in names else -1

    def _node_parts(self) -> list[str]:
        row = self._node_row()
        if row < 0:
            return []
        text = self._nodes.cell(row, self._nodes.column("parts"))
        return [name.strip() for name in text.split(",") if name.strip()]

    def _face_choices(self, _row: int) -> list[str]:
        return face_keys(self._node_parts(), self._faces_of())

    def _load_faces(self) -> None:
        row = self._node_row()
        sizes = {}
        if row >= 0:
            text = self._nodes.cell(row, self._nodes.column("mesh.face_sizes_m"))
            try:
                sizes = json.loads(text) if text else {}
            except json.JSONDecodeError:
                sizes = {}
            if not isinstance(sizes, dict):  # a cell typed by hand that is no object: the section refuses it
                sizes = {}
        meshed = row >= 0 and bool(self._nodes.cell(row, self._nodes.column("mesh.element_size_m")).strip())
        self.faces_note.setText(
            "Select a node above to give its faces their own element size." if row < 0 else
            f"Faces of {self._selected} with their own element size; the others take the node's." if meshed else
            f"{self._selected} is lumped: give it an element size above to refine its faces.")
        self._mirroring = True
        try:
            self.faces_view.set_records([FaceSize(k, v) for k, v in sizes.items() if isinstance(v, (int, float))])
        finally:
            self._mirroring = False
        for widget in (self.add_face_button, self.remove_face_button):
            widget.setEnabled(meshed)

    def add_face_size(self) -> None:
        """A face of the selected node not yet given a size, at half the node's size."""
        row = self._node_row()
        if row < 0:
            self.summary_label.setText("Select a node first.")
            return
        try:
            size = float(self._nodes.cell(row, self._nodes.column("mesh.element_size_m")))
        except ValueError:
            self.summary_label.setText(f"{self._selected} is lumped: give it an element size first.")
            return
        taken = set(self.faces_view.column_texts("face"))
        free = [key for key in self._face_choices(0) if key not in taken]
        if not free:
            self.summary_label.setText(f"Each face of {self._selected} has a size.")
            return
        preferred = [key for key in free if ":" in key] or free
        self.faces_view.add_record(FaceSize(preferred[0], max(round(size / 2.0, 4), 0.001)))

    def _write_faces(self) -> None:
        """The face sizes table into the selected node's ``mesh.face_sizes_m`` cell."""
        if self._mirroring:
            return
        row = self._node_row()
        if row < 0:
            return
        try:
            records = self.faces_view.records("face_sizes")
        except ValueError as exc:
            self.summary_label.setText(str(exc))
            return
        text = json.dumps({r.face: r.element_size_m for r in records if r.face}) if records else ""
        column = self._nodes.column("mesh.face_sizes_m")
        if self._nodes.cell(row, column) != text:
            self._nodes.set_cell(row, column, text)

    # -- cutting and drawing ---------------------------------------------------------------------------------------
    def schedule(self) -> None:
        """Cut the model again a moment after the last edit, once the tab
        is shown (a hidden tab only notes that its cut is out of date)."""
        self._dirty = True
        if self.isVisible():
            self._timer.start()

    def busy(self) -> bool:
        """A cut or a drawing is waiting or being made."""
        return self._timer.isActive() or self._worker.busy or self._drawer.busy

    def refresh(self) -> None:
        """Cut the model as the tables hold it (in the worker), and make
        the 3D view first when the tab is shown."""
        self._timer.stop()
        if self.isVisible():
            self._ensure_view()
            if not self._dirty and self.built is not None:
                self._draw()
                return
        self._dirty = False
        spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
        if spacecraft is None or getattr(spacecraft, "model", None) is None:
            self.summary_label.setText("The mesh needs a 3D model: build or open one first.")
            return
        try:
            thermal = self._read_config()
        except ValueError as exc:
            self.summary_label.setText(f"The mesh waits for the tables to read: {exc}")
            return
        if thermal is None or not thermal.nodes:
            self.summary_label.setText("No node yet: add nodes, or Generate from the 3D model.")
            return
        base_dir = self._base_dir_provider() if self._base_dir_provider else None
        selected, edges = self._selected, self.edges_check.isChecked()
        revision = self.view.revision if self.view is not None else 0
        draw = self.view is not None

        def job():
            built = cut(spacecraft, thermal, base_dir)
            figure = _figure_json(built, selected, edges, revision) if draw else None
            return built, (selected, edges), figure

        self.summary_label.setText("Cutting the model...")
        self._worker.request(job)

    def _on_cut(self, result, error: str) -> None:
        if result is None:
            self.built = None
            self.summary_label.setText(f"The model does not cut: {error}")
            self._fill_quality()
            return
        self.built, drawn_for, figure = result
        made = self.built.mesh
        meshed = [n for n, q in self.built.quality.items() if q is not None]
        counted = sum(len(made.by_part.get(part, [])) for part, size in made.element_size_m.items()
                      if size is not None)
        text = (f"{counted} elements in the meshed nodes ({len(made.elements)} drawn), cut in "
                f"{self.built.seconds:.2f} s." if meshed else "No node is meshed: give a node an element size.")
        if made.notes:
            text += " " + " ".join(made.notes)
        if self.built.move_problems:
            text += " " + " ".join(self.built.move_problems)
        self.summary_label.setText(text)
        self.cut_changed.emit()
        self._fill_quality()
        if figure is not None:
            self._figure_for = (self.built, *drawn_for)
            self._show(figure)
        self._draw()

    def _fill_quality(self) -> None:
        names = self.nodes_view.column_texts("name")
        quality = self.built.quality if self.built is not None else {}
        meshed = {name for name, size in zip(names, self.nodes_view.column_texts("mesh.element_size_m"),
                                             strict=True) if size.strip()}
        columns = {"=elements": [], "=smallest": [], "=largest": [], "=aspect": []}
        for name in names:
            found = quality.get(name) if name in meshed else None
            if found is None:
                why = "lumped: one temperature" if name not in meshed else "not cut yet"
                for values in columns.values():
                    values.append(("", why))
                continue
            columns["=elements"].append((f"{found.elements}", "elements, each its own temperature"))
            columns["=smallest"].append((f"{found.smallest_m:.3g}", "the smallest element's longest edge"))
            columns["=largest"].append((f"{found.largest_m:.3g}", "the largest element's longest edge"))
            columns["=aspect"].append((f"{found.worst_aspect:.2f}", "longest over shortest edge, worst element"))
        for name, values in columns.items():
            self.nodes_view.model_.set_computed(name, values)
        self.nodes_view._fit()

    def _draw(self, *_args) -> None:
        """Show the figure of the current cut, selection and edges (made in a worker)."""
        if self.view is None or self.built is None:
            return
        wanted = (self.built, self._selected, self.edges_check.isChecked())
        if self._figure_for == wanted:
            return
        built, selected, edges = wanted
        revision = self.view.revision
        self._drawer.request(lambda: (wanted, _figure_json(built, selected, edges, revision)))

    def _on_drawn(self, result, _error: str) -> None:
        if result is None:
            return
        wanted, figure = result
        if wanted[0] is not self.built:
            return
        self._figure_for = wanted
        self._show(figure)
        self._draw()  # the selection or edges may have changed while it was drawn

    def _show(self, figure) -> None:
        if self.view is not None and self.built is not None:
            self.view.show_built_preview(self.built.mesh, self.built.owner, CAPTION, self.edges_check.isChecked(),
                                         figure)

    def stop(self) -> None:
        """No cut or drawing is started or shown after this (the editor closes)."""
        self._timer.stop()
        self._worker.cancel()
        self._drawer.cancel()


def _figure_json(built: Built, selected: str, edges: bool, revision: int) -> tuple:
    """``(figure, JSON text)`` of the workbench's view (in a worker)."""
    figure = workbench_figure(built.mesh, built.owner, selected, edges, revision=revision, labels=built.labels,
                              element_nodes=built.element_nodes)
    return figure, figure.to_json()
