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
"""The look of a report printed to PDF (:mod:`gui.report_pdf`): the light
theme's text and lines on white paper whatever the app's theme, Inter in
points, narrow table rows so that a budget's tables fit the page."""

from __future__ import annotations

from PySide6.QtGui import QFont

from .fonts import tabular_figures_supported, ui_font
from .tokens import tokens

BODY_PT = 8  # [pt] text and tables


def print_font() -> QFont:
    """The body's font. Without Inter's contextual shapes: a PDF reader
    would copy "12-26" or "SHA-256" as signs of the font's own."""
    font = ui_font()
    font.setPointSizeF(BODY_PT)
    if tabular_figures_supported():
        font.setFeature(QFont.Tag("calt"), 0)
    return font


def print_style() -> str:
    """The style sheet, in the part of CSS that ``QTextDocument`` reads."""
    t = tokens("light")
    line = f"1px solid {t['border.strong']}"
    return (f"body{{color:{t['text.primary']}}}"
            "h1{font-size:15pt;margin:0 0 8px 0}h2{font-size:12pt;margin:18px 0 6px 0}"
            "h3{font-size:9pt;margin:12px 0 4px 0}p{margin:4px 0}"
            f"table{{border-collapse:collapse;border:{line};margin:0 0 8px 0}}"
            f"th,td{{border:{line};padding:4px 12px;text-align:left}}td.number{{text-align:right}}")
