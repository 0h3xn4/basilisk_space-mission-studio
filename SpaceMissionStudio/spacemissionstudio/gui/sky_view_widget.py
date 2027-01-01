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
"""Results › Sky View (idea I42-18): the sky around the spacecraft in its
own body frame, over the run (``analyses.sky_view``). It is how a star
tracker's place is chosen: where do the Sun, the Earth and the Moon go,
as the spacecraft sees them, and do they cross a sensor's field of view
or exclusion cone?

* **The map:** Hammer's equal-area projection of the body sphere, seen
  from inside (a sky chart), the chosen body axis in the middle
  (**Centre**; at first the axis nearest the first item with exclusion
  angles). The map's lines are 30 degrees apart; the six body axes are
  marked.
* **Paths:** the Sun, the central body's centre and the Moon over the
  run, each in its depicted colour, faint at the start of the run and
  full at its end. The Sun's path is dotted while the spacecraft is in
  umbra (it blinds nothing there).
* **At the time shown** (the shared time cursor; the end of the run
  without one): each body's marker, and the central body's disc. A click
  on a path moves the time cursor there.
* **Items:** each mounted sensor, camera and antenna: its boresight
  (a cross and its name), its field of view (filled, solid outline) and
  its exclusion cones (dashed, one dash pattern per body; **Exclusion
  cones** picks which). A body blinds an item while its disc reaches into
  the item's exclusion cone.
* **The table:** per item, its angles, the share of the run each body
  blinds it, the share with the lit Sun in its field of view, and whether
  it is blinded at the time shown (an icon and words, never colour alone).

The sky is computed in a worker (:class:`model_worker.SerialWorker`) when
the run is shown and the view is on screen; a hidden view does no work.
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QStackedWidget, QToolTip, QVBoxLayout, QWidget

from ..analyses import sky_view as sky
from .data_table import DataTable, Row
from .model_worker import SerialWorker
from .theme import SPACE, current_theme, on_change, set_role, ui_font
from .theme.sky_view_style import sky_view_style
from .value_sheet import NoteList
from .widgets import ComboBox, EmptyState

RASTER_MAX_PX = 720  # [px] the widest raster of the fills and the disc (drawn larger, smoothly)
CLICK_RADIUS_PX = 12  # [px] a click this close to a path moves the time cursor there
PATH_CHUNKS = 12  # [-] steps of a path's opacity, start to end of the run
FILLS_AT_FULL_ALPHA = 2  # [-] up to this many filled fields of view take the style's fill; more take less each
CONE_CHOICES = (("All", "all"), ("Sun", "sun"), ("Central body", "central"), ("Moon", "moon"), ("None", "none"))
_BLINDED_MARK = ("triangle-alert", "status.caution", "status.caution.text")
_CLEAR_MARK = ("circle-check", "status.normal", "status.normal.text")


def _percent(share: float | None) -> str:
    return "" if share is None else f"{100.0 * share:.1f}"


def _angle(value: float | None) -> str:
    return "" if value is None else f"{value:g}"


def _colour(hex_colour: str, alpha: float = 1.0) -> QColor:
    colour = QColor(hex_colour)
    colour.setAlphaF(max(0.0, min(1.0, alpha)))
    return colour


class SkyCanvas(QWidget):
    """The map. Its owner sets :attr:`view`, :attr:`centre`,
    :attr:`cones` and :attr:`index` and calls :meth:`changed`;
    ``time_clicked(time [s])``: a click on a path."""

    time_clicked = Signal(float)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.view: sky.SkyView | None = None
        self.centre = "+X"
        self.cones = "all"
        self.index = -1
        self.style = sky_view_style(current_theme())
        self._static: QImage | None = None
        self._static_key = None
        self._placed: list[QRectF] = []  # the labels of the static image, kept clear by the ones over it
        self._grid = None  # (key, directions (h, w, 3) float32, inside (h, w) bool)
        self._paths: dict = {}  # body key -> (indices, x, y) on the map, for the centre
        self._paths_key = None
        self.setMouseTracking(True)
        self.setMinimumHeight(240)  # [px] the map stays readable in a short window
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        on_change(self._on_theme)

    # -- state ----------------------------------------------------------------

    def changed(self) -> None:
        """The view, the centre or the cones changed: draw everything again."""
        self._static_key = None
        self.update()

    def _on_theme(self, mode: str) -> None:
        self.style = sky_view_style(mode)
        self.changed()

    def map_rect(self) -> QRectF:
        """[px] the map's ellipse's bounding box: 2 : 1, centred, inside the inset."""
        inset = self.style["inset_px"]
        width, height = max(self.width() - 2 * inset, 2), max(self.height() - 2 * inset, 1)
        w = min(width, 2.0 * height)
        return QRectF((self.width() - w) / 2.0, (self.height() - w / 2.0) / 2.0, w, w / 2.0)

    def to_pixels(self, x, y) -> tuple[np.ndarray, np.ndarray]:
        rect = self.map_rect()
        return (rect.center().x() + np.asarray(x) / sky.HAMMER_HALF_WIDTH * rect.width() / 2.0,
                rect.center().y() - np.asarray(y) / sky.HAMMER_HALF_HEIGHT * rect.height() / 2.0)

    def paths(self) -> dict:
        """Body key -> (display indices, x, y) on the map."""
        key = (id(self.view), self.centre)
        if self._paths_key != key:
            self._paths = {}
            if self.view is not None:
                indices = sky.display_indices(len(self.view.time_s))
                for body in self.view.bodies:
                    x, y = sky.hammer(body.direction_b[indices], self.centre)
                    self._paths[body.key] = (indices, x, y)
            self._paths_key = key
        return self._paths

    def _raster(self):
        """(directions (h, w, 3), inside (h, w)) of the raster over the map rect."""
        rect = self.map_rect()
        w = max(int(min(rect.width(), RASTER_MAX_PX)), 2)
        h = max(w // 2, 1)
        key = (w, h, self.centre)
        if self._grid is None or self._grid[0] != key:
            x = (np.arange(w) + 0.5) / w * 2.0 * sky.HAMMER_HALF_WIDTH - sky.HAMMER_HALF_WIDTH
            y = sky.HAMMER_HALF_HEIGHT - (np.arange(h) + 0.5) / h * 2.0 * sky.HAMMER_HALF_HEIGHT
            directions, inside = sky.inverse_hammer(x[None, :], y[:, None], self.centre)
            self._grid = (key, directions.astype(np.float32), inside)
        return self._grid[1], self._grid[2]

    def _mask_image(self, mask: np.ndarray, colour: str, alpha: float) -> QImage:
        """An image of the raster: ``colour`` at ``alpha`` where ``mask``, clear elsewhere."""
        h, w = mask.shape
        c = QColor(colour)
        rgba = np.zeros((h, w, 4), dtype=np.uint8)
        rgba[mask] = (c.red(), c.green(), c.blue(), round(255 * alpha))
        return QImage(rgba.data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy()

    # -- painting ---------------------------------------------------------------

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            ratio = self.devicePixelRatioF()
            key = (self.width(), self.height(), ratio, self.centre, self.cones, id(self.view), self.style["mode"])
            if self._static is None or self._static_key != key:
                self._static = self._paint_static(ratio)
                self._static_key = key
            painter.drawImage(QPointF(0.0, 0.0), self._static)
            labels = list(self._placed)
            self._paint_now(painter)
            self._placed = labels
        finally:
            painter.end()

    def _clip(self, painter: QPainter) -> None:
        path = QPainterPath()
        path.addEllipse(self.map_rect())
        painter.setClipPath(path)

    def _text(self, painter: QPainter, point: QPointF, away: float, text: str) -> None:
        """``text`` beside ``point``, ``away`` [px] from it, on a plate of the
        sky's colour (LK-12): at the first of its places around it that is in the
        widget and clear of the labels so far, or else at the one that covers
        them least. The plate keeps it readable over a path, over a field of
        view, and where the map's edge cuts it."""
        pad = self.style["pad_px"] / 2.0
        size = painter.fontMetrics().size(0, text).toSizeF() + QSizeF(2.0 * pad, 0.0)
        w, h, gap = size.width(), size.height(), away + pad
        left, right, above, below = -gap - w, gap, -gap - h, gap
        room = QRectF(self.rect())
        best, best_cover = None, math.inf
        for dx, dy in ((right, above), (right, below), (left, above), (left, below),
                       (right, -h / 2.0), (left, -h / 2.0), (-w / 2.0, above), (-w / 2.0, below),
                       (right, above - h), (right, below + h), (left, above - h), (left, below + h)):
            plate = QRectF(QPointF(point.x() + dx, point.y() + dy), size)
            plate.moveLeft(min(max(plate.left(), room.left()), room.right() - w))
            plate.moveTop(min(max(plate.top(), room.top()), room.bottom() - h))
            covers = (plate.intersected(other) for other in self._placed)
            cover = sum(shared.width() * shared.height() for shared in covers)
            if cover < best_cover:
                best, best_cover = plate, cover
            if cover == 0.0:
                break
        self._placed.append(best)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_colour(self.style["sky"], self.style["plate_alpha"]))
        painter.drawRoundedRect(best, pad, pad)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QColor(self.style["sky_text"]))
        painter.drawText(best, int(Qt.AlignmentFlag.AlignCenter), text)

    def _polyline(self, painter: QPainter, x, y) -> None:
        px, py = self.to_pixels(x, y)
        painter.drawPolyline(QPolygonF([QPointF(a, b) for a, b in zip(px, py)]))

    def _paint_static(self, ratio: float) -> QImage:
        style = self.style
        image = QImage(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)),
                       QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(QColor(style["margin"]))
        painter = QPainter(image)
        self._placed = []
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            rect = self.map_rect()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(style["sky"]))
            painter.drawEllipse(rect)
            self._clip(painter)
            view = self.view
            items = list(view.items) if view is not None else []
            fills = []
            filled = sum(item.field_of_view_deg is not None for item in items)
            # Many wide fields of view overlap: each fill fainter, so the sky under them still shows.
            fill_alpha = style["fill_alpha"] * min(1.0, FILLS_AT_FULL_ALPHA / max(filled, 1))
            if items:
                directions, inside = self._raster()
                for k, item in enumerate(items):
                    if item.field_of_view_deg is None:
                        continue
                    half = math.radians(min(item.field_of_view_deg, 359.9) / 2.0)  # [rad]
                    mask = (directions @ item.boresight_b.astype(np.float32) > math.cos(half)) & inside
                    fills.append(self._mask_image(mask, self._item_colour(k), fill_alpha))
            for fill in fills:
                painter.drawImage(rect, fill)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            grid = QPen(_colour(style["grid"], style["grid_alpha"]), 1.0)
            painter.setPen(grid)
            for x, y in graticule():
                self._polyline(painter, x, y)
            for k, item in enumerate(items):
                self._paint_cones(painter, item, self._item_colour(k))
            if view is not None:
                self._paint_paths(painter, view)
            painter.setClipping(False)
            self._paint_axes(painter)
            for k, item in enumerate(items):
                self._paint_boresight(painter, item, self._item_colour(k))
        finally:
            painter.end()
        return image

    def _item_colour(self, k: int) -> str:
        palette = self.style["items"]
        return palette[k] if k < len(palette) else palette[-1]  # the palette is never cycled; the table names each

    def _paint_cones(self, painter: QPainter, item, colour: str) -> None:
        style = self.style
        if item.field_of_view_deg is not None:
            painter.setPen(QPen(QColor(colour), style["cone_px"]))
            half = math.radians(min(item.field_of_view_deg, 359.9) / 2.0)  # [rad]
            for x, y in sky.pieces(*sky.hammer(sky.cone(item.boresight_b, half), self.centre)):
                self._polyline(painter, x, y)
        for body, angle in item.exclusions_deg.items():
            if self.cones not in ("all", body):
                continue
            pen = QPen(QColor(colour), style["cone_px"])
            pen.setDashPattern(list(style["exclusion_dash"][body]))
            painter.setPen(pen)
            for x, y in sky.pieces(*sky.hammer(sky.cone(item.boresight_b, math.radians(angle)), self.centre)):
                self._polyline(painter, x, y)

    def _paint_paths(self, painter: QPainter, view) -> None:
        style = self.style
        first = style["path_alpha_first"]
        for body in view.bodies:
            indices, x, y = self.paths()[body.key]
            shown = body.shown[indices]
            colour = style["bodies"][body.key]
            edges = np.linspace(0, len(indices), PATH_CHUNKS + 1).round().astype(int)
            for chunk in range(PATH_CHUNKS):
                lo, hi = edges[chunk], min(edges[chunk + 1] + 1, len(indices))
                if hi - lo < 2:
                    continue
                alpha = first + (1.0 - first) * chunk / max(PATH_CHUNKS - 1, 1)
                painter.setPen(QPen(_colour(colour, alpha), style["path_px"], Qt.PenStyle.SolidLine,
                                    Qt.PenCapStyle.RoundCap))
                for px, py in sky.pieces(x[lo:hi], y[lo:hi], shown[lo:hi]):
                    self._polyline(painter, px, py)
            if not shown.all():
                painter.setPen(QPen(_colour(colour, style["hidden_alpha"]), style["path_px"], Qt.PenStyle.DotLine))
                for px, py in sky.pieces(x, y, ~shown):
                    self._polyline(painter, px, py)

    def _paint_axes(self, painter: QPainter) -> None:
        style = self.style
        painter.setFont(ui_font("caption"))
        for name, (axis, _up) in sky.CENTRES.items():
            x, y = sky.hammer(np.asarray([axis]), self.centre)
            px, py = self.to_pixels(x, y)
            if abs(abs(float(x[0])) - sky.HAMMER_HALF_WIDTH) < 1e-6:  # the axis behind: both edges
                points = [(px[0], py[0]), self.to_pixels(-x, y)]
            else:
                points = [(px[0], py[0])]
            for qx, qy in points:
                qx, qy = float(np.ravel(qx)[0]), float(np.ravel(qy)[0])
                painter.setPen(QColor(style["sky_text"]))
                painter.drawEllipse(QPointF(qx, qy), 1.5, 1.5)
                self._text(painter, QPointF(qx, qy), 1.5, name)

    def _paint_boresight(self, painter: QPainter, item, colour: str) -> None:
        style = self.style
        x, y = sky.hammer(item.boresight_b[None, :], self.centre)
        px, py = (float(v[0]) for v in self.to_pixels(x, y))
        half = style["boresight_px"] / 2.0
        painter.setPen(QPen(QColor(colour), 2.0))
        painter.drawLine(QPointF(px - half, py), QPointF(px + half, py))
        painter.drawLine(QPointF(px, py - half), QPointF(px, py + half))
        painter.setFont(ui_font("caption"))
        self._text(painter, QPointF(px, py), half, item.name)

    def _paint_now(self, painter: QPainter) -> None:
        """The bodies at the time shown, over the static image."""
        view, style = self.view, self.style
        if view is None or not len(view.time_s):
            return
        index = self.index if 0 <= self.index < len(view.time_s) else len(view.time_s) - 1
        rect = self.map_rect()
        central = view.body("central")
        painter.save()
        self._clip(painter)
        if central is not None:
            directions, inside = self._raster()
            d = central.direction_b[index].astype(np.float32)
            radius = float(central.angular_radius_rad[index])
            mask = (directions @ d > math.cos(radius)) & inside
            painter.drawImage(rect, self._mask_image(mask, style["bodies"]["central"], style["disc_alpha"]))
            painter.setPen(QPen(QColor(style["bodies"]["central"]), style["cone_px"]))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for x, y in sky.pieces(*sky.hammer(sky.cone(central.direction_b[index], radius), self.centre)):
                self._polyline(painter, x, y)
        painter.restore()
        painter.setFont(ui_font("small", "medium"))
        for body in view.bodies:
            x, y = sky.hammer(body.direction_b[index][None, :], self.centre)
            px, py = (float(v[0]) for v in self.to_pixels(x, y))
            colour = QColor(style["bodies"][body.key])
            radius = style["marker_px"] / 2.0
            if body.key == "central":
                radius /= 2.0
            if body.shown[index]:
                painter.setPen(QPen(QColor(style["sky"]), 1.0))
                painter.setBrush(colour)
            else:  # the Sun from umbra: a ring
                painter.setPen(QPen(colour, 2.0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(px, py), radius, radius)
            self._text(painter, QPointF(px, py), radius, body.label)

    # -- the mouse --------------------------------------------------------------

    def nearest(self, pos: QPointF) -> tuple[str, int] | None:
        """``(body key, sample index)`` of the path point nearest ``pos``,
        within :data:`CLICK_RADIUS_PX`, or None."""
        best, found = CLICK_RADIUS_PX ** 2, None
        for key, (indices, x, y) in self.paths().items():
            px, py = self.to_pixels(x, y)
            d2 = (px - pos.x()) ** 2 + (py - pos.y()) ** 2
            k = int(np.argmin(d2)) if len(d2) else -1
            if k >= 0 and d2[k] <= best:
                best, found = float(d2[k]), (key, int(indices[k]))
        return found

    def mousePressEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        hit = self.nearest(event.position())
        if hit is not None and event.button() == Qt.MouseButton.LeftButton:
            self.time_clicked.emit(float(self.view.time_s[hit[1]]))
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        hit = self.nearest(event.position())
        if hit is None:
            QToolTip.hideText()
        else:
            body = self.view.body(hit[0])
            QToolTip.showText(event.globalPosition().toPoint(),
                              f"{body.label} at T+{self.view.time_s[hit[1]] / 3600.0:.3f} h (click: show this time)",
                              self)
        super().mouseMoveEvent(event)


def graticule(step_deg: float = 30.0, points: int = 91) -> list:
    """The map's lines every ``step_deg``, in map coordinates: meridians
    from pole to pole and parallels from edge to edge."""
    lines = []
    lat = np.radians(np.linspace(-90.0, 90.0, points))
    for lon_deg in np.arange(-180.0 + step_deg, 180.0, step_deg):
        lines.append(_hammer_local(np.full(points, math.radians(lon_deg)), lat))
    lon = np.radians(np.linspace(-180.0, 180.0, 2 * points))
    for lat_deg in np.arange(-90.0 + step_deg, 90.0, step_deg):
        lines.append(_hammer_local(lon, np.full(2 * points, math.radians(lat_deg))))
    return lines


def _hammer_local(longitude: np.ndarray, latitude: np.ndarray):
    scale = np.sqrt(1.0 + np.cos(latitude) * np.cos(longitude / 2.0))
    return (2.0 * math.sqrt(2.0) * np.cos(latitude) * np.sin(longitude / 2.0) / scale,
            math.sqrt(2.0) * np.sin(latitude) / scale)


class SkyViewWidget(QWidget):
    """Results › Sky View. :meth:`set_run` gives it the run;
    :meth:`set_time_cursor` the shared cursor. ``run_requested``: the
    empty state's Run."""

    run_requested = Signal()
    COLUMNS = ("Item", "Kind", "Field of\nview [deg]", "Sun exclusion\n[deg]", "{central} exclusion\n[deg]",
               "Moon exclusion\n[deg]", "Blinded by\nSun [%]", "Blinded by\n{central} [%]", "Blinded by\nMoon [%]",
               "Blinded\n[%]", "Lit Sun in\nview [%]", "At the time\nshown")

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._scenario = None
        self._result = None
        self._epoch_utc = None
        self._time_cursor = None
        self._dirty = False  # a run waits to be computed until the view is shown
        self.view: sky.SkyView | None = None
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_computed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        layout.setSpacing(SPACE["sm"])
        bar = QHBoxLayout()
        bar.setSpacing(SPACE["sm"])
        bar.addWidget(QLabel("Spacecraft"))
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft whose body-frame sky is shown")
        self.spacecraft_combo.currentTextChanged.connect(self._on_spacecraft)
        bar.addWidget(self.spacecraft_combo, 1)
        bar.addWidget(QLabel("Centre"))
        self.centre_combo = ComboBox()
        self.centre_combo.addItems(list(sky.CENTRES))
        self.centre_combo.setToolTip("The body axis in the middle of the map (the map's back edge is opposite it)")
        self.centre_combo.currentTextChanged.connect(self._on_centre)
        bar.addWidget(self.centre_combo)
        bar.addWidget(QLabel("Exclusion cones"))
        self.cones_combo = ComboBox()
        for label, key in CONE_CHOICES:
            self.cones_combo.addItem(label, key)
        self.cones_combo.setToolTip("Which exclusion cones the map draws: dashed for the Sun, dotted for the "
                                    "central body, dash-dot for the Moon")
        self.cones_combo.currentIndexChanged.connect(self._on_cones)
        bar.addWidget(self.cones_combo)
        layout.addLayout(bar)

        self.stack = QStackedWidget()
        self.empty = EmptyState("No sky to show",
                                "Run a scenario with attitude whose spacecraft has a mounted sensor, camera or "
                                "antenna: its body-frame sky is shown here.", "Run")
        self.empty.button.clicked.connect(self.run_requested)
        self.stack.addWidget(self.empty)
        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.canvas = SkyCanvas()
        self.canvas.time_clicked.connect(self._on_time_clicked)
        column.addWidget(self.canvas, 3)
        self.time_label = set_role(QLabel(""), tone="secondary")
        self.time_label.setWordWrap(True)
        column.addWidget(self.time_label)
        self.legend_label = set_role(QLabel(""), tone="secondary")
        self.legend_label.setWordWrap(True)
        column.addWidget(self.legend_label)
        self.table = DataTable()
        column.addWidget(self.table)
        self.notes = NoteList("note")
        column.addWidget(self.notes)
        self.stack.addWidget(content)
        layout.addWidget(self.stack, 1)
        self._show_empty("No sky to show", self.empty.text_label.text())

    # -- the run ----------------------------------------------------------------

    def set_run(self, scenario, result, epoch_utc: str | None = None) -> None:
        """The run shown (None: none)."""
        self._scenario, self._result = scenario, result
        self._epoch_utc = epoch_utc if epoch_utc is not None else getattr(scenario, "epoch_utc", None)
        names = sky.spacecraft_names(scenario, result) if scenario is not None and result is not None else []
        self.spacecraft_combo.blockSignals(True)
        current = self.spacecraft_combo.currentText()
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        if current in names:
            self.spacecraft_combo.setCurrentText(current)
        self.spacecraft_combo.blockSignals(False)
        self.worker.cancel()
        self.view = None
        self.canvas.view = None
        self.canvas.changed()
        if not names:
            self._show_empty("No sky to show", "Run a scenario with attitude whose spacecraft has a mounted sensor, "
                                               "camera or antenna: its body-frame sky is shown here.")
            return
        self._dirty = True
        if self.isVisible():
            self._compute()

    def _show_empty(self, title: str, text: str) -> None:
        self.empty.set_text(title, text, "Run")
        self.stack.setCurrentWidget(self.empty)

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        if self._dirty:
            self._compute()

    def _compute(self) -> None:
        name = self.spacecraft_combo.currentText()
        if not name or self._result is None:
            return
        self._dirty = False
        scenario, result = self._scenario, self._result
        self._show_empty("Computing the sky...", f"{name}: the Sun, the {self._central_label()} and the Moon in the "
                                                 "body frame over the run.")
        self.empty.button.hide()
        self.worker.request(lambda: sky.sky_view(result, scenario, name))

    def wait(self) -> None:
        """Until the sky asked for is computed (tests); its result still arrives through the event loop."""
        self.worker.wait()

    def _central_label(self) -> str:
        return sky.body_label(self._scenario.gravity.central_body) if self._scenario is not None else "central body"

    def _on_computed(self, view, error: str) -> None:
        if error or view is None:
            self._show_empty("No sky to show", f"The sky could not be computed: {error}" if error
                             else "The run recorded no attitude for this spacecraft.")
            return
        self.view = view
        self.canvas.view = view
        self.centre_combo.blockSignals(True)
        self.centre_combo.setCurrentText(sky.default_centre(view))
        self.centre_combo.blockSignals(False)
        self.canvas.centre = self.centre_combo.currentText()
        central = view.body("central")
        if central is not None:
            index = [label for label, _key in CONE_CHOICES].index("Central body")
            self.cones_combo.setItemText(index, central.label)
        self.legend_label.setText(self._legend())
        self.notes.set_notes(list(view.notes))
        self.stack.setCurrentIndex(1)
        self._on_cursor_moved()

    def _legend(self) -> str:
        central = self.view.body("central") if self.view is not None else None
        name = central.label if central is not None else "the central body"
        return (f"Paths of the Sun, {name} (its centre) and the Moon in the body frame, faint at the start of the "
                "run and full at its end; the Sun's is dotted in umbra. Each item: a cross on its boresight, its "
                f"field of view filled, its exclusion cones dashed (Sun), dotted ({name}) or dash-dot (Moon). "
                "Equal-area map seen from inside the spacecraft, lines every 30°.")

    # -- the controls ---------------------------------------------------------

    def _on_spacecraft(self, _name: str) -> None:
        if self._result is not None:
            self._dirty = True
            if self.isVisible():
                self._compute()

    def _on_centre(self, centre: str) -> None:
        if centre:
            self.canvas.centre = centre
            self.canvas.changed()

    def _on_cones(self, _index: int) -> None:
        self.canvas.cones = self.cones_combo.currentData() or "all"
        self.canvas.changed()

    # -- the time cursor ------------------------------------------------------

    def set_time_cursor(self, cursor) -> None:
        """Follow ``cursor`` (a :class:`gui.time_cursor.TimeCursor`); a click on a path sets it."""
        self._time_cursor = cursor
        cursor.changed.connect(self._on_cursor_moved)

    def _cursor_time(self) -> float | None:
        return None if self._time_cursor is None else self._time_cursor.time_s

    def _on_time_clicked(self, time_s: float) -> None:
        if self._time_cursor is not None:
            self._time_cursor.set_time(time_s)
        else:
            self._on_cursor_moved(time_s)

    def _on_cursor_moved(self, time_s=None) -> None:
        if self.view is None:
            return
        time_s = self._cursor_time() if self._time_cursor is not None else time_s
        index = self.view.index_at(time_s)
        self.canvas.index = index
        self.canvas.update()
        from .time_cursor import describe

        shown = float(self.view.time_s[index]) if len(self.view.time_s) else None
        self.time_label.setText(("At the end of the run: " if time_s is None else "At the time cursor: ")
                                + (describe(shown, self._epoch_utc) if shown is not None else ""))
        self._fill_table(index)

    def _fill_table(self, index: int) -> None:
        view = self.view
        central = view.body("central")
        name = central.label if central is not None else "Central body"
        headers = [column.format(central=name) for column in self.COLUMNS]
        rows = []
        for item in view.items:
            now = view.blinded_at(item, index)
            labels = {"sun": "Sun", "central": name, "moon": "Moon"}
            marks = {}
            if item.blinded is not None:
                state = ("Blinded by " + ", ".join(labels[key] for key in now)) if now else "Clear"
                marks[11] = _BLINDED_MARK if now else _CLEAR_MARK
            elif item.sun_in_view is not None and 0 <= index < len(item.sun_in_view):
                state = "Lit Sun in view" if item.sun_in_view[index] else "No lit Sun in view"
            else:
                state = ""
            share = item.blinded_share
            cells = (item.name, item.kind.replace("_", " "), _angle(item.field_of_view_deg),
                     _angle(item.exclusions_deg.get("sun")), _angle(item.exclusions_deg.get("central")),
                     _angle(item.exclusions_deg.get("moon")), _percent(share.get("sun")),
                     _percent(share.get("central")), _percent(share.get("moon")), _percent(share.get("any")),
                     _percent(item.sun_in_view_share), state)
            rows.append(Row(cells, marks=marks, plain=frozenset({1, 11}),
                            tooltips={0: "Its colour on the map is its place in the list (categorical palette)"}))
        self.table.set_table(headers, rows, numeric=range(2, 11), stretch=0)
        self.table.fit_rows()

    def table_text(self) -> list[list[str]]:
        """The table's cells, row by row (tests, copying)."""
        model = self.table.view.model()
        return [[model.index(r, c).data() or "" for c in range(model.columnCount())] for r in range(model.rowCount())]
