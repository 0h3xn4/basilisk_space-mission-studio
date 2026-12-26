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
"""A report as a PDF through Qt (decision B-39): A4, landscape for
the budgets' wide tables, a page number on each page. No dependency beyond
PySide6; without a running app (the command line) it starts a Qt
application with no window."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter, QTextDocument
from PySide6.QtWidgets import QApplication

from ..engine.trace_report import blocks_html
from .theme.fonts import load_fonts
from .theme.print_style import print_font, print_style

MARGIN_MM = 12.0  # [mm]
FOOTER_PT = 14.0  # [pt] the page number's room at the foot of a page
RESOLUTION_DPI = 300  # [dot/inch]
_application = None  # keeps the application this module started


def _ensure_application() -> None:
    global _application
    if QApplication.instance() is None:
        if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # no screen: draw off screen
        _application = QApplication([])  # not a QGuiApplication: a window may open later in this process


def pdf_bytes(blocks: list[tuple], title: str) -> bytes:
    """The PDF file of a report's ``blocks`` (``engine.trace_report.blocks``)."""
    _ensure_application()
    load_fonts()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setTitle(title)
    writer.setCreator("SpaceMissionStudio")
    writer.setResolution(RESOLUTION_DPI)
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Landscape,
                                     QMarginsF(MARGIN_MM, MARGIN_MM, MARGIN_MM, MARGIN_MM),
                                     QPageLayout.Unit.Millimeter))
    page = QSizeF(writer.width(), writer.height() - FOOTER_PT / 72.0 * RESOLUTION_DPI)  # [dot]
    document = QTextDocument()
    document.documentLayout().setPaintDevice(writer)  # points become the PDF's dots, not the screen's
    document.setDefaultFont(print_font())
    document.setDocumentMargin(0.0)
    document.setHtml(blocks_html(blocks, title, print_style()))
    document.setPageSize(page)
    painter = QPainter(writer)
    for number in range(document.pageCount()):
        if number:
            writer.newPage()
        painter.save()
        painter.translate(0.0, -number * page.height())
        document.drawContents(painter, QRectF(0.0, number * page.height(), page.width(), page.height()))
        painter.restore()
        painter.setFont(document.defaultFont())
        painter.drawText(QRectF(0.0, page.height(), page.width(), writer.height() - page.height()),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
                         f"{number + 1} / {document.pageCount()}")
    painter.end()  # ends the file
    return bytes(buffer.data())
