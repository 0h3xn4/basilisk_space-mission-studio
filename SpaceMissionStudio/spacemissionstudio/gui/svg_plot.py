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
"""A plot made as SVG text, shown without ever being stretched (decision
T-40).

``QSvgWidget`` paints an SVG into its whole rectangle, so x and y scale
differently and text and legends skew when the view is wider or shorter
than the picture. :class:`SvgPlotView` draws the picture in a rectangle
of the picture's own aspect ratio, centred (:meth:`SvgPlotView.target_rect`).
Its owner makes the picture at the view's size, in a worker
(:func:`render_image`), when :attr:`SvgPlotView.size_settled` says the
size has held still for :data:`SETTLE_MS`; until the new picture
arrives, the last one is drawn smaller or larger, never skewed.

A picture can come with its ``thermal.plots.Frame`` (:meth:`SvgPlotView.set_frame`,
thermal review TH-10): then the view reads the values under the pointer
(a cursor line, a dot per line and a read-out of each value), the arrow
keys move that cursor, Ctrl+C copies its values, a drag across the plot
asks to zoom into that span (:attr:`SvgPlotView.zoom_requested`), a
double-click or Esc asks to zoom out, a click on a legend entry asks to
hide or show that line and a click on a line picks it. The owner makes
the new picture; the view only reads the frame."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, QSizeF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QImage, QKeySequence, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QSizePolicy, QWidget

from .theme import RADIUS, SPACE, TOKENS, numeric_font, on_change, ui_font

SETTLE_MS = 250  # [ms] a resize is over when the size holds still this long
MIN_HEIGHT_PX = 160  # [px] the view's least height in a layout (the window still fits a short screen)
# [px] smaller views get this picture, drawn smaller. A view in a layout is never lower than MIN_HEIGHT_PX, so it
# gets a picture of its own height: with 240 px, the heat-flow plot at 229 px (Windows, 1000 x 640) got a picture
# drawn at 95 %, its text smaller than the theme's (docs/DECISIONS.md, "Run › Thermal on Windows CI", 2.22.0).
MIN_RENDER_SIZE = QSize(480, MIN_HEIGHT_PX)
DRAG_PX = 6  # [px] a press that moves less than this is a click, not a zoom drag
PICK_PX = 8  # [px] a click this close to a line picks it
_DRAG_FILL_ALPHA = 0.14  # the zoom drag's span: the accent (a selection), see-through
READOUT_ROWS = 12  # the read-out lists at most this many lines (the highest values), then "N more"
HINT = ("Point at the plot to read its values (arrow keys move the cursor, Ctrl+C copies them); drag across it to "
        "zoom in, double-click or Esc to zoom out; click a legend entry to hide or show its line; click a line to "
        "pick it")


def render_image(svg: str, size: QSize, device_pixel_ratio: float, background: str) -> QImage:
    """``svg`` drawn into an image of ``size`` (logical pixels) at
    ``device_pixel_ratio``, on ``background`` (``#RRGGBB``). Safe off the
    GUI thread: it paints into a ``QImage``."""
    ratio = max(float(device_pixel_ratio), 1.0)
    image = QImage(max(1, round(size.width() * ratio)), max(1, round(size.height() * ratio)),
                   QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(ratio)
    image.fill(QColor(background))
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0.0, 0.0, size.width(), size.height()))
    painter.end()
    return image


def render_size(view_size: QSize) -> QSize:
    """The picture's size for a view of ``view_size``: the view's own,
    but at least :data:`MIN_RENDER_SIZE` each way."""
    return QSize(max(view_size.width(), MIN_RENDER_SIZE.width()), max(view_size.height(), MIN_RENDER_SIZE.height()))


def fitted_rect(picture: QSizeF, area: QRectF) -> QRectF:
    """The largest rectangle of ``picture``'s aspect ratio inside ``area``,
    centred in it."""
    if picture.width() <= 0 or picture.height() <= 0 or area.width() <= 0 or area.height() <= 0:
        return QRectF()
    scale = min(area.width() / picture.width(), area.height() / picture.height())
    width, height = picture.width() * scale, picture.height() * scale
    return QRectF(area.x() + (area.width() - width) / 2.0, area.y() + (area.height() - height) / 2.0, width, height)


class SvgPlotView(QWidget):
    """An SVG plot at its own aspect ratio. :meth:`set_image` shows a
    picture made for the view (:func:`render_image`); :meth:`load` shows
    SVG text drawn by Qt here (small pictures only: it renders on the GUI
    thread). The text of the picture shown is :meth:`svg`."""

    size_settled = Signal()  # the view's size held still (or it was shown at a new size): time for a new picture
    legend_clicked = Signal(str)  # a legend entry's name (TH-10: hide or show that line)
    series_picked = Signal(str)  # the line clicked
    zoom_requested = Signal(float, float)  # [s] the time span dragged across
    zoom_reset = Signal()  # double-click or Esc: the whole time span again

    def __init__(self, name: str = "", waiting: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._svg = ""
        self._image: QImage | None = None
        self._renderer: QSvgRenderer | None = None
        self.waiting = waiting  # said while there is no picture
        self.setAccessibleName(name)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(MIN_HEIGHT_PX)
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.setInterval(SETTLE_MS)
        self._settle.timeout.connect(self.size_settled.emit)
        self._frame = None  # thermal.plots.Frame of the picture shown (TH-10), or None
        self._cursor_x: float | None = None  # [x unit] the read-out's time
        self._press: QPointF | None = None
        self._drag: QPointF | None = None
        on_change(self._on_theme_changed)

    # -- what is shown ------------------------------------------------------------
    def svg(self) -> str:
        """The SVG text of the picture shown ("" for none)."""
        return self._svg

    def set_image(self, svg: str, image: QImage) -> None:
        """Show ``image``, the picture of ``svg`` made for this view."""
        self._svg, self._image, self._renderer = svg, image, None
        self.update()

    def load(self, svg: str | bytes | QByteArray) -> None:
        """Show ``svg``, drawn here at its own aspect ratio."""
        data = svg if isinstance(svg, QByteArray) else QByteArray(svg.encode("utf-8") if isinstance(svg, str)
                                                                   else bytes(svg))
        self._svg = bytes(data.data()).decode("utf-8")
        self._renderer = QSvgRenderer(data, self)
        self._image = None
        self.update()

    def clear(self) -> None:
        self._svg, self._image, self._renderer = "", None, None
        self.set_frame(None)
        self.update()

    # -- reading and zooming (TH-10) ------------------------------------------
    def frame(self):
        """The ``thermal.plots.Frame`` of the picture shown, or None."""
        return self._frame

    def set_frame(self, frame) -> None:
        """Read values and zoom on the picture shown with ``frame``
        (``thermal.plots.Frame``; None: a plain picture)."""
        self._frame = frame
        interactive = frame is not None
        self.setMouseTracking(interactive)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if interactive else Qt.FocusPolicy.NoFocus)
        self.setToolTip(HINT if interactive else "")
        if not interactive:
            self._cursor_x = self._press = self._drag = None
        elif self._cursor_x is not None and not (min(frame.x_range) <= self._cursor_x <= max(frame.x_range)):
            self._cursor_x = None
        self.update()

    def cursor_x(self) -> float | None:
        """The read-out's x value (in the axis's unit), or None."""
        return self._cursor_x

    def set_cursor_x(self, x: float | None) -> None:
        """Put the read-out at ``x`` (the axis's unit), inside the plot."""
        if self._frame is None or x is None:
            self._cursor_x = None
        else:
            low, high = self._frame.x_range
            self._cursor_x = min(max(float(x), low), high)
        self.update()

    def readout(self) -> list[tuple[str, str, float, float]]:
        """At the cursor: ``(name, colour, x, value)`` of each line shown,
        each at its sample nearest the cursor (no line: empty)."""
        if self._frame is None or self._cursor_x is None:
            return []
        rows = []
        for series in self._frame.series:
            if len(series.x) == 0:
                continue
            k = _nearest(series.x, self._cursor_x)
            rows.append((series.name, series.colour, float(series.x[k]), float(series.y[k])))
        return rows

    def readout_text(self) -> str:
        """The read-out as tab-separated text (Ctrl+C): the time axis, then
        a row per line."""
        rows = self.readout()
        if not rows:
            return ""
        frame = self._frame
        lines = [f"{frame.x_title}\t{_figures(rows[0][2])}"]
        lines += [f"{name} [{frame.unit}]\t{_figures(value)}" for name, _colour, _x, value in rows]
        return "\n".join(lines)

    def _picture_scale(self) -> float:
        picture = self.picture_size()
        target = self.target_rect()
        return target.width() / picture.width() if picture.width() > 0 and not target.isEmpty() else 0.0

    def _to_picture(self, pos: QPointF) -> QPointF:
        scale = self._picture_scale() or 1.0
        target = self.target_rect()
        return QPointF((pos.x() - target.x()) / scale, (pos.y() - target.y()) / scale)

    def _to_view(self, point: tuple[float, float]) -> QPointF:
        scale = self._picture_scale()
        target = self.target_rect()
        return QPointF(target.x() + point[0] * scale, target.y() + point[1] * scale)

    def plot_rect(self) -> QRectF:
        """The plot area on the view (empty without a frame)."""
        frame = self._frame
        if frame is None or not self._picture_scale():
            return QRectF()
        top_left = self._to_view((frame.left, frame.top))
        scale = self._picture_scale()
        return QRectF(top_left.x(), top_left.y(), frame.width * scale, frame.height * scale)

    def legend_rect(self, name: str) -> QRectF:
        """``name``'s legend entry on the view (empty if it has none)."""
        frame = self._frame
        if frame is None or name not in frame.legend or not self._picture_scale():
            return QRectF()
        x, y, w, h = frame.legend[name]
        scale = self._picture_scale()
        corner = self._to_view((x, y))
        return QRectF(corner.x(), corner.y(), w * scale, h * scale)

    def _x_at(self, pos: QPointF) -> float:
        return self._frame.to_x(self._to_picture(pos).x())

    def _legend_at(self, pos: QPointF) -> str | None:
        return next((name for name in (self._frame.legend if self._frame else ()) if
                     self.legend_rect(name).contains(pos)), None)

    def _line_at(self, pos: QPointF) -> str | None:
        """The line within :data:`PICK_PX` of ``pos`` (the nearest), or None."""
        frame, best = self._frame, None
        x = self._x_at(pos)
        for series in frame.series:
            if len(series.x) == 0:
                continue
            k = _nearest(series.x, x)
            point = self._to_view(frame.to_px(float(series.x[k]), float(series.y[k])))
            gap = math.hypot(point.x() - pos.x(), point.y() - pos.y())
            if gap <= PICK_PX and (best is None or gap < best[0]):
                best = (gap, series.name)
        return best[1] if best else None

    def has_picture(self) -> bool:
        return self._image is not None or (self._renderer is not None and self._renderer.isValid())

    def picture_size(self) -> QSizeF:
        """The picture's size in logical pixels (empty without one)."""
        if self._image is not None:
            ratio = self._image.devicePixelRatio()
            return QSizeF(self._image.width() / ratio, self._image.height() / ratio)
        if self._renderer is not None and self._renderer.isValid():
            return QSizeF(self._renderer.defaultSize())
        return QSizeF()

    def target_rect(self) -> QRectF:
        """Where the picture is drawn: centred, at its own aspect ratio."""
        return fitted_rect(self.picture_size(), QRectF(self.rect()))

    def needs_picture(self) -> bool:
        """The picture was not made for the view's present size."""
        if self._image is None:
            return True
        return self.picture_size().toSize() != render_size(self.size())

    # -- Qt ---------------------------------------------------------------------
    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        target = self.target_rect()
        if self._image is not None and not target.isEmpty():
            painter.drawImage(target, self._image)
        elif self._renderer is not None and self._renderer.isValid() and not target.isEmpty():
            self._renderer.render(painter, target)
        elif self.waiting:
            painter.setFont(ui_font("body"))
            painter.setPen(QColor(TOKENS["text.secondary"]))
            painter.drawText(QRectF(self.rect()), int(Qt.AlignmentFlag.AlignCenter), self.waiting)
        if self._frame is not None and self._image is not None:
            self._paint_reading(painter)
        painter.end()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        if self._frame is None:
            super().mouseMoveEvent(event)
            return
        pos = event.position()
        plot = self.plot_rect()
        if self._press is not None:
            self._drag = QPointF(min(max(pos.x(), plot.left()), plot.right()), pos.y())
        inside = plot.contains(pos)
        self._cursor_x = self._x_at(pos) if inside else None
        cursor = (Qt.CursorShape.CrossCursor if inside else
                  Qt.CursorShape.PointingHandCursor if self._legend_at(pos) else Qt.CursorShape.ArrowCursor)
        self.setCursor(cursor)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        if self._frame is not None and event.button() == Qt.MouseButton.LeftButton:
            self._press, self._drag = event.position(), None
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        press, drag = self._press, self._drag
        self._press = self._drag = None
        if self._frame is None or press is None or event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        pos = event.position()
        plot = self.plot_rect()
        if drag is not None and abs(drag.x() - press.x()) >= DRAG_PX and plot.contains(press):
            low, high = sorted((self._x_at(press), self._x_at(drag)))
            seconds = self._frame.seconds_per_x
            self.update()
            self.zoom_requested.emit(low * seconds, high * seconds)
            return
        name = self._legend_at(pos)
        if name is not None:
            self.legend_clicked.emit(name)
        elif plot.contains(pos):
            line = self._line_at(pos)
            if line is not None:
                self.series_picked.emit(line)
        self.update()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        if self._frame is not None and self.plot_rect().contains(event.position()):
            self.zoom_reset.emit()
            return
        super().mouseDoubleClickEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().leaveEvent(event)
        if self._frame is not None and not self.hasFocus():
            self._cursor_x = None
            self.update()

    def keyPressEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        frame = self._frame
        if frame is None:
            super().keyPressEvent(event)
            return
        if event.matches(QKeySequence.StandardKey.Copy):
            text = self.readout_text()
            if text:
                QGuiApplication.clipboard().setText(text)
            return
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.zoom_reset.emit()
            return
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right) and frame.series:
            x = frame.series[0].x
            low, high = frame.x_range
            inside = np.flatnonzero((x >= low) & (x <= high))
            if len(inside):
                now = self._cursor_x
                if now is None:
                    k = int(inside[0] if key == Qt.Key.Key_Right else inside[-1])
                else:
                    step = max(1, len(inside) // 200) * (1 if key == Qt.Key.Key_Right else -1)
                    k = int(min(max(_nearest(x, now) + step, inside[0]), inside[-1]))
                self._cursor_x = float(x[k])
                self.update()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().focusOutEvent(event)
        self.update()

    def focusInEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().focusInEvent(event)
        self.update()

    def _paint_reading(self, painter: QPainter) -> None:
        """The zoom drag's span, the cursor line, a dot per line and the
        read-out box (TH-10); the focus ring when the view has the focus."""
        plot = self.plot_rect()
        if plot.isEmpty():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.hasFocus():
            painter.setPen(QPen(QColor(TOKENS["border.focus"]), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(self.rect()).adjusted(1, 1, -1, -1))
        if self._press is not None and self._drag is not None and abs(self._drag.x() - self._press.x()) >= DRAG_PX:
            left, right = sorted((self._press.x(), self._drag.x()))
            span = QRectF(left, plot.top(), right - left, plot.height())
            fill = QColor(TOKENS["accent"])
            fill.setAlphaF(_DRAG_FILL_ALPHA)
            painter.setPen(QPen(QColor(TOKENS["accent"]), 1))
            painter.setBrush(fill)
            painter.drawRect(span)
        rows = self.readout()
        if not rows:
            return
        frame = self._frame
        x_view = self._to_view(frame.to_px(rows[0][2], frame.y_range[0])).x()
        painter.setPen(QPen(QColor(TOKENS["border.strong"]), 1))
        painter.drawLine(QPointF(x_view, plot.top()), QPointF(x_view, plot.bottom()))
        for _name, colour, x, value in rows:
            if frame.y_range[0] <= value <= frame.y_range[1]:
                point = self._to_view(frame.to_px(x, value))
                painter.setPen(QPen(QColor(TOKENS["bg.surface"]), 1.5))
                painter.setBrush(QColor(colour))
                painter.drawEllipse(point, 4.0, 4.0)
        self._paint_readout(painter, plot, x_view, rows)

    def _paint_readout(self, painter: QPainter, plot: QRectF, x_view: float, rows: list) -> None:
        frame = self._frame
        ordered = sorted(rows, key=lambda r: -r[3])
        shown = ordered[:READOUT_ROWS]
        lines = [(None, _axis_name(frame.x_title), f"{_figures(rows[0][2])} {_axis_unit(frame.x_title)}".strip())]
        lines += [(colour, name, f"{value:.{_decimals(frame.unit)}f} {frame.unit}") for name, colour, _x, value in shown]
        if len(ordered) > len(shown):
            lines.append((None, f"{len(ordered) - len(shown)} more", ""))
        text_font, number_font = ui_font("small"), numeric_font("small")
        text_metrics, number_metrics = QFontMetricsF(text_font), QFontMetricsF(number_font)
        pad, gap, swatch = SPACE["sm"], SPACE["md"], 8.0
        row_h = max(text_metrics.height(), number_metrics.height()) + 2
        name_w = max(text_metrics.horizontalAdvance(name) for _c, name, _v in lines) + swatch + SPACE["xs"]
        value_w = max(number_metrics.horizontalAdvance(value) for _c, _n, value in lines)
        width, height = pad * 2 + name_w + gap + value_w, pad * 2 + row_h * len(lines)
        left = x_view + SPACE["md"]
        if left + width > plot.right():
            left = x_view - SPACE["md"] - width
        box = QRectF(max(left, plot.left()), plot.top() + SPACE["sm"], width, height)
        painter.setPen(QPen(QColor(TOKENS["border.subtle"]), 1))
        painter.setBrush(QColor(TOKENS["bg.raised"]))
        painter.drawRoundedRect(box, RADIUS["control"], RADIUS["control"])
        y = box.top() + pad
        for colour, name, value in lines:
            name_x = box.left() + pad
            if colour is not None:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(colour))
                painter.drawEllipse(QPointF(name_x + swatch / 2, y + row_h / 2), swatch / 2, swatch / 2)
            painter.setPen(QColor(TOKENS["text.primary" if colour is not None else "text.secondary"]))
            painter.setFont(text_font)
            painter.drawText(QRectF(name_x + swatch + SPACE["xs"], y, name_w, row_h),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name)
            painter.setFont(number_font)
            painter.drawText(QRectF(box.right() - pad - value_w, y, value_w, row_h),
                             int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), value)
            y += row_h

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().resizeEvent(event)
        self._settle.start()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        if self.needs_picture():
            self._settle.start()

    def _on_theme_changed(self, _mode: str) -> None:
        self.update()  # the waiting text's colour; the owner makes a new picture


def _nearest(x: np.ndarray, value: float) -> int:
    """The index of the sample of ascending ``x`` nearest ``value``."""
    k = int(np.searchsorted(x, value))
    if k <= 0:
        return 0
    if k >= len(x):
        return len(x) - 1
    return k if abs(x[k] - value) < abs(value - x[k - 1]) else k - 1


def _figures(value: float) -> str:
    """``value`` to four significant figures, no exponent below 1e6."""
    return f"{value:.4g}" if abs(value) < 1e6 else f"{value:.3e}"


def _decimals(unit: str) -> int:
    """Decimals of a read-out value: temperatures to 0.1 K, heat to 0.01 W."""
    return 1 if unit == "°C" else 2


def _axis_name(title: str) -> str:
    """The x axis's quantity: "Time" or "Orbits" (its title before the unit)."""
    words = title.split(" [")[0].split()
    return words[0] if words else title


def _axis_unit(title: str) -> str:
    """The x axis's unit from its title ("[h]" gives "h"; "[-]" none)."""
    unit = title.rsplit("[", 1)[-1].rstrip("]") if "[" in title else ""
    return "" if unit == "-" else unit
