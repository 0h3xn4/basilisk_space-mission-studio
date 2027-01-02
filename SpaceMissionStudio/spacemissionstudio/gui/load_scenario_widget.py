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

"""Home (UI overhaul plan §7, M3): where a mission starts.

Above them, while it asks, the reference-data card: it replaced the
start-up dialog (``gui.startup_fetch_dialog.ReferenceDataCard``). Then
three columns:

* **Start** (home screen review 2026-12, ``gui.home_start``): after a
  crash the Recovered work card; **Continue** with the scenario opened
  or saved last, or at first start **Start here** with the starter
  template, its button the one accent; "New blank scenario" and "Open a
  scenario file..." as secondary buttons; the recent scenarios
  (``gui.recent_files``: the pinned ones, then the last 10, a missing
  file marked), each opened by one click, with a filter; Learn, folded.
* **Templates**: a card per built-in template
  (``spacemissionstudio/scenarios/templates/``) with its mission type,
  orbit summary and one line, all three read from the template file
  itself (:func:`mission_type`, :func:`orbit_summary`,
  :func:`first_sentence`). Text only, no thumbnails (plan §9, Q4). The
  cards are in groups under the headings of their categories, in the
  order of ``scenarios/catalog.py`` (decision TC-1): the template numbers
  are identifiers, not an order. Two filters narrow the cards: the
  category and the text; a card must pass both.
* **Details**: the selected template's whole description, with Open
  template and Customize and open....

The page only picks: a path (:attr:`path_chosen`), a customized scenario
(:attr:`scenario_customized`) or a blank one (:attr:`blank_requested`);
``MainWindow`` opens it, so one place knows how to open a scenario.

One way to open a template (UI audit UI-38): select its card (a click,
the arrow keys), then Open template in the details, or double-click the
card or press Enter on it. A card has no buttons of its own: they showed
on the card under the pointer and kept their room on every other card,
so the lower third of each card was blank, and they repeated the details'
buttons. Customize and open... does something else: a short wizard over
the template's key settings first, then the result opens as a new,
unsaved scenario. The keyboard: Tab reaches the cards once, the arrow
keys move between them (Left and Right in reading order, Up and Down by a
row on the screen, across the headings), Enter opens one; the details'
buttons are the next Tab stops. A heading is not a Tab stop.

The recent scenarios are the files opened or saved (decision B12-2 in
``docs/DECISIONS.md``): a template opens unsaved, so it is listed once it
is saved; its card stays on Home.
"""

from __future__ import annotations

import html
import logging
import re
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPixmap, QShortcut, QTextLayout
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

import spacemissionstudio

from ..engine import small_bodies
from ..engine.scenario_explainer import _BODY_RADIUS_KM, _EARTH_REQUATOR_KM, _is_sun_synchronous, _mode_name
from ..scenarios import catalog
from ..schema import load_scenario, load_scenario_summary
from . import home_settings, recent_files
from .feedback import report
from .flow_layout import FlowLayout
from .home_start import (MISSING_ROLE, PATH_ROLE, PINNED_ROLE, STARTER_TEMPLATE, SUMMARY_ROLE, LearnSection,
                         RecentDelegate, RecoveredWorkCard, StartCard, is_pin_click)
from .mission_guide import StartFromScratchCard
from .startup_fetch_dialog import ReferenceDataCard
from .template_wizard import TemplateCustomizeWizard, get_wizard_spec
from .shell import INSET_INSIDE
from .theme import PAGE_INSET, SPACE, TOKENS, icon, items, set_role, ui_font
from .value_sheet import FoldSection
from .widgets import ComboBox, EmptyState, paint_picture_ground
from .theme.richtext import css

_logger = logging.getLogger(__name__)

# Where scripts/_generate_templates.py writes the built-in templates, and
# where setuptools package-data (see pyproject.toml's own comment on
# this) copies them to in an installed wheel -- spacemissionstudio.__file__ is
# <install>/spacemissionstudio/__init__.py either way (a checkout or a real
# install), so this resolves correctly in both.
TEMPLATES_DIR = Path(spacemissionstudio.__file__).resolve().parent / "scenarios" / "templates"
ALL_CATEGORIES = "All categories"  # the category filter's first entry: no category filter
# The cards' empty state: what the two filters ask for, and the action that clears them.
FILTER_EMPTY = ("No template matches the filters",
                "A template must be in the category picked, and every word must be in its name, its mode, "
                "its orbit or its description.", "Show all templates")

_FILE_FILTER = "SpaceMissionStudio scenario (*.json)"

CARD_MIN_WIDTH_PX = 264  # [px] a card's least width; the columns follow the pane
_PICTURE_PX = (96, 64)  # [px] the satellite on a card: the gallery's pictures are 480 x 320
_CARD_LINES = 4  # the one line wraps to at most this many lines, then elides
_START_WIDTH_PX = 360  # [px] the Start column's width in a new window (review 2026-12: names not cut)
_DETAILS_WIDTH_PX = 320  # [px] the details column's width in a new window
# Home's recent list while it is empty: the rule of what it lists (UI audit UI-32, decision B12-2).
RECENT_EMPTY = ("No recent scenario files",
                "A scenario file you open or save is listed here. A template opens unsaved: save it "
                "(Ctrl+S) to list it.")
_FILTER_FROM = 3  # [-] the recent scenarios' filter shows when more than this many are listed
_REPEAT_S = 0.6  # [s] a second open of the same file within this is the double-click's, not a new one
_CIRCULAR_BELOW = 0.01  # [-] an eccentricity below this is shown as a circular orbit

# A double hyphen on its own, between spaces or at a line's ends, is a dash; "bus--avionics" and "--out" are not.
_DOUBLE_HYPHEN = re.compile(r"(?<!\S)--(?!\S)")
# A sentence ends at ".", "!" or "?" before a space; "e.g." and the like do not end one.
_SENTENCE_END = re.compile(r"(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bvs\.)(?<=[.!?])\s+")


def shown_dashes(text: str) -> str:
    """A template's text as the window writes it: "--" used as a dash is
    "–" (UI audit B4, UI-34). The template files keep their text: their
    golden outputs and the command line read it."""
    return _DOUBLE_HYPHEN.sub("–", text)


def description_html(text: str) -> str:
    """A template description as rich text: paragraphs separated by a
    blank line, a paragraph whose first line ends with ":" as a heading,
    and "- " lines as a bullet list (see scripts/_template_descriptions.py).
    A real user called the old plain-text block "just awful UI/UX"."""
    parts = []
    for paragraph in text.strip().split("\n\n"):
        lines = paragraph.splitlines()
        heading = lines[0] if lines and lines[0].endswith(":") and not lines[0].startswith("- ") else None
        body = lines[1:] if heading else lines
        if heading:
            parts.append(f"<p style='{css('heading-p')}'><b>{html.escape(heading[:-1])}</b></p>")
        bullets = [line[2:] for line in body if line.startswith("- ")]
        prose = [line for line in body if not line.startswith("- ")]
        if prose:
            parts.append(f"<p style='{css('prose-p')}'>{html.escape(' '.join(prose))}</p>")
        if bullets:
            parts.append(f"<ul style='{css('list')}'>"
                         + "".join(f"<li>{html.escape(item)}</li>" for item in bullets) + "</ul>")
    return "".join(parts)


def split_description(text: str) -> tuple[str, list[tuple[str, str]]]:
    """``(gist, [(heading, body), ...])``: the paragraphs before the first
    heading ("What to look at:"), then each headed part, for showing the
    gist and folding the rest."""
    gist: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    for paragraph in text.strip().split("\n\n"):
        lines = paragraph.splitlines()
        if lines and lines[0].endswith(":") and not lines[0].startswith("- "):
            sections.append((lines[0][:-1], ["\n".join(lines[1:])] if len(lines) > 1 else []))
        elif sections:
            sections[-1][1].append(paragraph)
        else:
            gist.append(paragraph)
    return "\n\n".join(gist), [(heading, "\n\n".join(body)) for heading, body in sections]


# -- what a card says, read from the template ---------------------------------------

def first_sentence(description: str) -> str:
    """The description's first sentence: the card's one line, a dash
    written as the window writes it (:func:`shown_dashes`)."""
    paragraph = " ".join(shown_dashes(description).strip().split("\n\n", 1)[0].split())
    return _SENTENCE_END.split(paragraph, 1)[0] if paragraph else ""


def mission_type(scenario) -> str:
    """The attitude mode (and pointing mode), and how many spacecraft."""
    parts = ["Orbit only" if scenario.simulation_mode == "orbit_only" else "Full attitude"]
    first = scenario.spacecraft[0] if scenario.spacecraft else None
    if scenario.simulation_mode != "orbit_only" and first is not None and first.fsw_mode:
        parts.append(_mode_name(first.fsw_mode))
    count = len(scenario.spacecraft)
    parts.append(f"{count} spacecraft")
    return " · ".join(parts)


def _body_name(central_body: str) -> str:
    return central_body.replace(" barycenter", "").title()


def orbit_summary(scenario) -> str:
    """The central body and the first spacecraft's orbit: altitude (or
    periapsis and apoapsis altitudes), inclination, Sun-synchronous where
    the explainer calls it so."""
    gravity = scenario.gravity
    body = getattr(gravity, "central_body", "earth")
    parts = [_body_name(body)]
    orbit = scenario.spacecraft[0].orbit if scenario.spacecraft else None
    if orbit is None:
        return parts[0]
    if orbit.type == "tle":
        return " · ".join(parts + ["TLE"])
    if orbit.type == "libration_point":
        from ..engine.libration_series import describe

        return " · ".join(parts + [describe(orbit)])
    if orbit.type != "classical_elements" or orbit.semi_major_axis_km is None:
        return " · ".join(parts + ["Cartesian state"])
    sma, ecc, inc = orbit.semi_major_axis_km, orbit.eccentricity or 0.0, orbit.inclination_deg
    if small_bodies.body(body) is not None:  # a small body has no single radius: from its centre
        parts.append(f"{sma:.0f} km from the centre")
    else:
        radius = _BODY_RADIUS_KM.get(body, _EARTH_REQUATOR_KM)  # [km]
        if ecc < _CIRCULAR_BELOW:
            parts.append(f"{sma - radius:.0f} km circular")
        else:
            parts.append(f"{sma * (1.0 - ecc) - radius:.0f} × {sma * (1.0 + ecc) - radius:.0f} km")
    if inc is not None:
        parts.append(f"i {inc:.1f}°")
    if _is_sun_synchronous(orbit, gravity):
        parts.append("Sun-synchronous")
    return " · ".join(parts)


def scenario_summary(path: Path) -> str:
    """What the scenario file ``path`` is, as a template card says it: its
    mode and spacecraft, then its orbit; "" when the file does not read."""
    try:
        scenario = load_scenario(path)
    except Exception:  # noqa: BLE001 -- a recent file that does not read is still listed, without a summary
        _logger.info("Could not read %s for its summary on Home", path, exc_info=True)
        return ""
    return f"{mission_type(scenario)} · {orbit_summary(scenario)}"


# -- the cards -------------------------------------------------------------------

class _ClampedLabel(QWidget):
    """Wrapped text cut to ``lines`` lines, the last one elided with "...";
    the whole text is the tooltip."""

    def __init__(self, text: str, lines: int, parent: QWidget | None = None):
        super().__init__(parent)
        self._text = text
        self._lines = lines
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def text(self) -> str:
        return self._text

    def sizeHint(self) -> QSize:
        return QSize(CARD_MIN_WIDTH_PX, self._lines * self.fontMetrics().lineSpacing())

    def minimumSizeHint(self) -> QSize:
        return QSize(0, self.sizeHint().height())

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setPen(self.palette().color(self.foregroundRole()))
        metrics = self.fontMetrics()
        layout = QTextLayout(self._text, self.font())
        layout.beginLayout()
        y = 0.0
        shown = 0
        while shown < self._lines:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(self.width())
            start, length = line.textStart(), line.textLength()
            if shown == self._lines - 1 and start + length < len(self._text):
                rest = metrics.elidedText(self._text[start:], Qt.TextElideMode.ElideRight, self.width())
                painter.drawText(0, int(y + metrics.ascent()), rest)
            else:
                painter.drawText(0, int(y + metrics.ascent()), self._text[start:start + length].rstrip())
            y += metrics.lineSpacing()
            shown += 1
        layout.endLayout()


class _CardText(QWidget):
    """Wrapped plain text in one colour token, painted directly. A card
    has three of these: as word-wrapped labels (``QLabel``), their
    height-for-width made Home's first show take 108-193 ms
    (``docs/DECISIONS.md``, M3)."""

    def __init__(self, text: str, token: str, font, parent: QWidget | None = None):
        super().__init__(parent)
        self._text = text
        self._token = token
        self._heights: dict[int, int] = {}
        self.setFont(font)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def text(self) -> str:
        return self._text

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        if width not in self._heights:
            bounds = self.fontMetrics().boundingRect(QRect(0, 0, max(width, 1), 1 << 20),
                                                     int(Qt.TextFlag.TextWordWrap), self._text)
            self._heights[width] = bounds.height()
        return self._heights[width]

    def sizeHint(self) -> QSize:
        return QSize(CARD_MIN_WIDTH_PX, self.heightForWidth(CARD_MIN_WIDTH_PX))

    def minimumSizeHint(self) -> QSize:
        return QSize(0, self.fontMetrics().lineSpacing())

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.FontChange:
            self._heights.clear()
        super().changeEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setPen(QColor(TOKENS[self._token]))  # read at each paint: a theme switch needs nothing else
        painter.drawText(self.rect(), int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft
                                          | Qt.AlignmentFlag.AlignTop), self._text)


class _CardPicture(QWidget):
    """The satellite that a template flies, as the satellite gallery shows
    it (LK-10). Read when it is first painted, so the cards below the fold
    cost Home's first show nothing."""

    def __init__(self, number: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._number = number
        self._pixmap: QPixmap | None = None
        self._ratio = 0.0
        self.setFixedSize(*_PICTURE_PX)

    def pixmap(self) -> QPixmap:
        """The picture at this widget's size and its screen's scale; null without one."""
        ratio = self.devicePixelRatioF()
        if self._pixmap is None or self._ratio != ratio:
            from ..engine.satellite_gallery import mission_picture

            path = mission_picture(self._number)
            self._pixmap, self._ratio = QPixmap(str(path)) if path is not None else QPixmap(), ratio
            if not self._pixmap.isNull():
                self._pixmap = self._pixmap.scaled(self.size() * ratio, Qt.AspectRatioMode.KeepAspectRatio,
                                                   Qt.TransformationMode.SmoothTransformation)
                self._pixmap.setDevicePixelRatio(ratio)
        return self._pixmap

    def paintEvent(self, _event) -> None:
        pixmap = self.pixmap()
        if not pixmap.isNull():
            size = pixmap.deviceIndependentSize()
            painter = QPainter(self)
            paint_picture_ground(painter, self.rect())
            painter.drawPixmap(QPointF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2), pixmap)


class TemplateCard(QFrame):
    """One template: its title and mission type (its orbit and one line are
    read for the filter and the details). No buttons: a double-click or
    Enter opens it, the details hold Open template and Customize and open...
    (UI audit UI-38). ``customizable``: it has a wizard."""

    selected = Signal(object)  # this card, when clicked or focused
    open_requested = Signal(object)  # Path

    def __init__(self, scenario, path: Path, customizable: bool, parent: QWidget | None = None,
                 category: catalog.Category | None = None):
        super().__init__(parent)
        self.setObjectName("templateCard")
        set_role(self, role="card")
        self.name = scenario.name
        self.path = path
        self.category = category if category is not None else catalog.category_of(path.name)
        self.description = scenario.description or ""
        self.setAccessibleName(scenario.name)
        self.setAccessibleDescription(first_sentence(self.description))
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(CARD_MIN_WIDTH_PX)

        across = QHBoxLayout(self)
        across.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["sm"], SPACE["sm"])
        across.setSpacing(SPACE["sm"])
        layout = QVBoxLayout()
        layout.setContentsMargins(0, SPACE["xs"], 0, SPACE["xs"])
        layout.setSpacing(SPACE["xs"])
        across.addLayout(layout, 1)
        self.picture = _CardPicture(path.name[:2])
        across.addWidget(self.picture, 0, Qt.AlignmentFlag.AlignVCenter)
        self.title_label = _CardText(scenario.name, "text.primary", ui_font("body", "semibold"))
        self.title_label.setProperty("role", "heading")  # what it is, as a QLabel would say
        self.type_label = _CardText(mission_type(scenario), "text.secondary", ui_font("body"))
        self.orbit_label = _CardText(orbit_summary(scenario), "text.secondary", ui_font("body"))
        self.line_label = _ClampedLabel(first_sentence(self.description), _CARD_LINES)
        layout.addWidget(self.title_label)
        layout.addWidget(self.type_label)
        # Calm by default (the owner, 2026-11-12: "a user easily could get
        # overwhelmed"): a card shows its title and kind; the orbit and the
        # description are in the details of the card picked. The filter
        # still reads them.
        self.orbit_label.hide()
        self.line_label.hide()
        self.customizable = customizable
        # Sized to its content: the title and the kind, at the top of the grid's row (UI audit UI-38).
        layout.addStretch(1)

    def text_for_filter(self) -> str:
        return " ".join((self.name, self.type_label.text(), self.orbit_label.text(), self.description)).casefold()

    def set_selected(self, selected: bool) -> None:
        """Mark the card selected: the theme's selected surface and its accent edge (``theme/qss.py``)."""
        set_role(self, selected="true" if selected else None)

    def is_selected(self) -> bool:
        return self.property("selected") == "true"

    def mousePressEvent(self, event) -> None:
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.selected.emit(self)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        self.open_requested.emit(self.path)
        super().mouseDoubleClickEvent(event)

    def focusInEvent(self, event) -> None:
        self.selected.emit(self)
        super().focusInEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.open_requested.emit(self.path)
            return
        super().keyPressEvent(event)


class _LineText(QWidget):
    """One line of plain text in one colour token, painted directly and
    elided with "..." when the width is short (the whole text is then the
    tooltip). Its height is the font's line, whatever the width: no
    height-for-width, so it adds nothing to the grid's layout passes."""

    def __init__(self, text: str, token: str, font, parent: QWidget | None = None):
        super().__init__(parent)
        self._text = text
        self._token = token
        self.setFont(font)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def text(self) -> str:
        return self._text

    def sizeHint(self) -> QSize:
        return QSize(self.fontMetrics().horizontalAdvance(self._text), self.fontMetrics().height())

    def minimumSizeHint(self) -> QSize:
        return QSize(0, self.fontMetrics().height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.setToolTip(self._text if self.fontMetrics().horizontalAdvance(self._text) > self.width() else "")

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setPen(QColor(TOKENS[self._token]))  # read at each paint: a theme switch needs nothing else
        shown = self.fontMetrics().elidedText(self._text, Qt.TextElideMode.ElideRight, self.width())
        painter.drawText(self.rect(), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), shown)


class CategoryHeading(QWidget):
    """A category's heading above its cards: its title and its one line
    (``scenarios/catalog.py``). Text only: not a Tab stop, no frame; the
    title is a heading for a screen reader. Both lines are painted single
    lines (:class:`_LineText`), so nine headings add no word-wrap layout
    to Home's first show."""

    def __init__(self, category: catalog.Category, parent: QWidget | None = None):
        super().__init__(parent)
        self.category = category
        self.setObjectName("templateCategory")
        self.setAccessibleName(category.title)
        self.setAccessibleDescription(category.description)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["xs"])
        # Below the column's title (15 px) in rank: the body size, semibold, and its line in the small size.
        self.title_label = _LineText(category.title, "text.primary", ui_font("body", "semibold"))
        self.title_label.setProperty("role", "heading")  # what it is, as a QLabel would say
        self.description_label = _LineText(category.description, "text.secondary", ui_font("small"))
        layout.addWidget(self.title_label)
        layout.addWidget(self.description_label)

    def set_first(self, first: bool) -> None:
        """The first heading shown sits at the top; each later one has a
        gap above it, so a group reads apart from the cards before it."""
        self.layout().setContentsMargins(0, 0 if first else SPACE["lg"], 0, 0)

    def text(self) -> str:
        return self.category.title


class TemplateGrid(QWidget):
    """The cards in groups, one per category, each under its heading
    (:class:`CategoryHeading`), in as many columns as the width holds.
    One Tab stop: the current card; the arrow keys, Home and End move
    between cards. :attr:`cards` is in the order shown."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._grid = QGridLayout(self)
        # The layout must not hold the grid at its present columns' width
        # (it could never narrow to fewer columns): the width is free, and
        # the height is set from the width (_fit_height).
        self._grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(SPACE["md"])
        self.cards: list[TemplateCard] = []
        self.headings: list[CategoryHeading] = []
        self._group_of: dict[TemplateCard, CategoryHeading] = {}
        self._places: dict[TemplateCard, tuple[int, int]] = {}  # (grid row, column) of each card shown
        self._columns = 0
        self._current: TemplateCard | None = None
        self.empty_label = EmptyState(*FILTER_EMPTY, compact=True)
        self.empty_label.layout().setContentsMargins(0, 0, 0, 0)  # at the column's inset, as the headings
        self.empty_label.setVisible(False)

    def add_group(self, category: catalog.Category) -> CategoryHeading:
        """Start the group of ``category``: the cards :meth:`add` gets next go under its heading."""
        heading = CategoryHeading(category, self)
        self.headings.append(heading)
        return heading

    def add(self, card: TemplateCard) -> None:
        if not self.headings or self.headings[-1].category != card.category:
            self.add_group(card.category)
        card.setParent(self)
        card.installEventFilter(self)
        self.cards.append(card)
        self._group_of[card] = self.headings[-1]
        if self._current is None:
            self.set_current(card)

    def visible_cards(self) -> list[TemplateCard]:
        return [card for card in self.cards if not card.isHidden()]

    def visible_headings(self) -> list[CategoryHeading]:
        """The headings of the groups with a card shown, in order."""
        return [heading for heading in self.headings if not heading.isHidden()]

    def heading_of(self, card: TemplateCard) -> CategoryHeading:
        return self._group_of[card]

    def columns(self) -> int:
        return self._columns

    def set_current(self, card: TemplateCard | None) -> None:
        """The card Tab reaches (roving focus)."""
        for other in self.cards:
            other.setFocusPolicy(Qt.FocusPolicy.StrongFocus if other is card else Qt.FocusPolicy.ClickFocus)
        self._current = card

    def current(self) -> TemplateCard | None:
        return self._current

    def apply_filter(self, text: str, category: str | None = None) -> None:
        """Show the cards whose text has every word of ``text`` and, unless
        ``category`` (a category key) is None, that are in that category."""
        words = text.casefold().split()
        for card in self.cards:
            in_category = category is None or card.category.key == category
            card.setVisible(in_category and all(word in card.text_for_filter() for word in words))
        shown = self.visible_cards()
        if self._current not in shown:
            self.set_current(shown[0] if shown else None)
        self.relayout(force=True)

    def relayout(self, force: bool = False) -> None:
        spacing = self._grid.horizontalSpacing()
        columns = max(1, (self.width() + spacing) // (CARD_MIN_WIDTH_PX + spacing))
        if columns == self._columns and not force:
            return
        self._columns = columns
        while self._grid.count():
            self._grid.takeAt(0)
        for row in range(self._grid.rowCount()):
            self._grid.setRowStretch(row, 0)  # a row that held the stretch before may hold cards now
        self._places.clear()
        shown = self.visible_cards()
        row = 0
        for heading in self.headings:
            group = [card for card in shown if self._group_of[card] is heading]
            heading.setVisible(bool(group))
            if not group:
                continue
            heading.set_first(row == 0)
            self._grid.addWidget(heading, row, 0, 1, columns)
            row += 1
            for index, card in enumerate(group):
                place = (row + index // columns, index % columns)
                self._grid.addWidget(card, *place)
                self._places[card] = place
            row += (len(group) + columns - 1) // columns
        for column in range(self._grid.columnCount()):
            self._grid.setColumnStretch(column, 1 if column < columns else 0)
        if not shown:
            self._grid.addWidget(self.empty_label, 0, 0, 1, columns)
            row = 1
        self.empty_label.setVisible(not shown)
        self._grid.setRowStretch(row, 1)
        self._grid.activate()
        self._fit_height()

    def minimumSizeHint(self) -> QSize:
        return QSize(CARD_MIN_WIDTH_PX, self.minimumHeight())

    def _fit_height(self) -> None:
        """As tall as the cards need at this width, so the scroll area
        scrolls instead of squeezing them."""
        grid = self._grid
        height = grid.totalHeightForWidth(self.width()) if grid.hasHeightForWidth() else grid.totalMinimumSize().height()
        self.setMinimumHeight(max(height, grid.totalMinimumSize().height()))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.relayout()
        self._fit_height()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.relayout()

    def place(self, card: TemplateCard) -> tuple[int, int] | None:
        """The (row, column) of ``card`` in the grid, a heading counting as
        a row; None when it is not shown."""
        return self._places.get(card)

    def move(self, card: TemplateCard, key: int) -> TemplateCard | None:
        """The card ``key`` (an arrow, Home or End) leads to from ``card``:
        Left and Right the card before or after it in reading order, Up and
        Down the card in the row of cards above or below it on the screen
        (in another group too), in the same column or, when that row is
        shorter, its last card."""
        shown = self.visible_cards()
        if card not in shown or card not in self._places:
            return None
        index = shown.index(card)
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            row, column = self._places[card]
            rows = sorted({place[0] for place in self._places.values()})
            next_row = rows.index(row) + (1 if key == Qt.Key.Key_Down else -1)
            if not 0 <= next_row < len(rows):
                return None
            in_row = sorted((place[1], other) for other, place in self._places.items() if place[0] == rows[next_row])
            return [other for col, other in in_row if col <= column][-1]
        target = {Qt.Key.Key_Left: index - 1, Qt.Key.Key_Right: index + 1,
                  Qt.Key.Key_Home: 0, Qt.Key.Key_End: len(shown) - 1}.get(key)
        if target is None or not 0 <= target < len(shown):
            return None
        return shown[target]

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.KeyPress and isinstance(watched, TemplateCard):
            target = self.move(watched, event.key())
            if target is not None:
                self.set_current(target)
                target.setFocus(Qt.FocusReason.OtherFocusReason)
                return True
        return super().eventFilter(watched, event)


# -- Home ---------------------------------------------------------------------------

class LoadScenarioWidget(QWidget):
    """Home: start, recent scenarios, templates and the selected one's
    details (this module's docstring)."""

    path_chosen = Signal(object)  # pathlib.Path
    scenario_customized = Signal(object)  # schema.scenario.Scenario, built by TemplateCustomizeWizard
    blank_requested = Signal()  # "New blank scenario": MainWindow.on_new
    learn_hidden = Signal()  # Learn's Hide: Settings › Start and files follows

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._template_paths: dict[str, Path] = {}
        self._specs: dict[str, object] = {}
        self._template_files: list[Path] = []
        self.cards: list[TemplateCard] = []  # in file order; grid.cards in the order shown
        self._selected: TemplateCard | None = None
        self._primary = True  # no scenario open: Home's start action is the accent
        self._summaries: dict[tuple[str, int], str] = {}  # (file, mtime) -> what it is
        self._summary_queue: list[Path] = []
        self._summary_timer = QTimer(self)
        self._summary_timer.setSingleShot(True)
        self._summary_timer.setInterval(0)
        self._summary_timer.timeout.connect(self._fill_summaries)
        self._last_open: tuple[Path, float] | None = None  # the file a click opened, and when [s]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        # Its columns start at the page inset themselves, inside their scroll areas (UI audit UI-16).
        self.setProperty(INSET_INSIDE, True)
        # The reference-data question, across the page while it asks: it
        # replaced the start-up dialog (plan §5.2), so it is the first thing
        # seen, and its items keep their whole names.
        self.reference_card = ReferenceDataCard()
        # Its band takes no room while the card is hidden: the columns then start at the page inset.
        self.reference_band = QWidget()
        band = QHBoxLayout(self.reference_band)
        band.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, 0)
        band.addWidget(self.reference_card)
        self.reference_band.setVisible(not self.reference_card.isHidden())
        self.reference_card.installEventFilter(self)
        layout.addWidget(self.reference_band)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self._build_start())
        self.splitter.addWidget(self._build_templates())
        self.splitter.addWidget(self._build_details())
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([_START_WIDTH_PX, 2 * CARD_MIN_WIDTH_PX + SPACE["md"], _DETAILS_WIDTH_PX])
        layout.addWidget(self.splitter, 1)  # the columns take the height; the card only what it needs

        self._populate_templates()
        self.refresh_recent()
        self.set_primary(True)

    # -- Start: continue, new, open, recent, learn -----------------------------
    def _build_start(self) -> QWidget:
        """The Start column (home screen review 2026-12): after a crash the
        recovered work; Continue (or, with no recent scenario, Start here);
        New blank scenario and Open as secondary buttons; the recent
        scenarios, pinned first, with a filter; Learn, folded, at the foot."""
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(PAGE_INSET, PAGE_INSET, SPACE["sm"], PAGE_INSET)
        column.setSpacing(SPACE["md"])
        self.recovered_card = RecoveredWorkCard()
        column.addWidget(self.recovered_card)
        self.start_card = StartCard()
        self.start_card.open_requested.connect(self._on_start_card)
        # Enter on Home continues: the button has the focus when Home shows (showEvent).
        column.addWidget(self.start_card)
        # The secondary start actions, side by side while they fit.
        actions = QWidget()
        actions_flow = FlowLayout(actions, spacing=SPACE["xs"])
        # A blank mission (the user: "one of the most important features to have"; it was File > New only).
        self.start_from_scratch = StartFromScratchCard(compact=True)
        self.start_from_scratch.requested.connect(self.blank_requested)
        actions_flow.addWidget(self.start_from_scratch)
        self.browse_button = QPushButton("Open a scenario file...")
        self.browse_button.setIcon(icon("folder-open", "text.secondary"))
        self.browse_button.setToolTip("Open Scenario (Ctrl+O)")
        self.browse_button.clicked.connect(self._on_browse_clicked)
        actions_flow.addWidget(self.browse_button)
        column.addWidget(actions)

        header = QHBoxLayout()
        header.addWidget(set_role(QLabel("Recent scenarios"), role="section-title"), 1)
        self.clear_recent_button = QPushButton("Clear")
        set_role(self.clear_recent_button, variant="ghost")
        self.clear_recent_button.setToolTip("Empty the list but the pinned scenarios; the files stay where they are.")
        self.clear_recent_button.clicked.connect(self._on_clear_recent)
        header.addWidget(self.clear_recent_button)
        column.addLayout(header)
        self.recent_filter = QLineEdit()
        self.recent_filter.setPlaceholderText("Filter recent scenarios")
        self.recent_filter.setAccessibleName("Filter recent scenarios")
        self.recent_filter.setToolTip("Every word must be in the name, the folder or what the scenario is "
                                      "(Ctrl+F on Home)")
        self.recent_filter.setClearButtonEnabled(True)
        self.recent_filter.textChanged.connect(self._apply_recent_filter)
        column.addWidget(self.recent_filter)
        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recentScenarios")
        self.recent_list.setAccessibleName("Recent scenarios")
        self.recent_list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.recent_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.recent_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_list.setMouseTracking(True)  # the pin shows under the pointer
        self.recent_list.setToolTip("A click opens a scenario, and so do Enter and Alt+1 to Alt+9; the pin keeps it "
                                    "on top; Delete takes it off the list.")
        self.recent_delegate = RecentDelegate(self.recent_list)
        self.recent_list.setItemDelegate(self.recent_delegate)
        self.recent_list.itemActivated.connect(self._on_recent_activated)
        self.recent_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.recent_list.customContextMenuRequested.connect(self._on_recent_menu)
        self.recent_list.installEventFilter(self)
        self.recent_list.viewport().installEventFilter(self)
        column.addWidget(self.recent_list)
        self.recent_no_match = set_role(QLabel("No recent scenario matches the filter."), tone="secondary")
        self.recent_no_match.setWordWrap(True)
        column.addWidget(self.recent_no_match)
        # The empty state (CLAUDE.md, "Shell"): what it says is the rule (decision B12-2): a file opened or
        # saved is listed, a template once saved. Its actions are the buttons above it.
        self.recent_empty = EmptyState(*RECENT_EMPTY, compact=True)
        self.recent_empty.layout().setContentsMargins(0, 0, 0, 0)  # at the column's inset, as its title
        # As tall as its wrapped lines at the column's width: the compact form's Maximum height is its
        # height at its preferred, wider width, which cut the last line in this narrow column.
        self.recent_empty.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        column.addWidget(self.recent_empty)
        column.addStretch(1)
        # Tutorials and help, out of the way (rule 3); MainWindow gives it its commands (set_learn_actions).
        self.learn = LearnSection()
        self.learn.hide_requested.connect(self._on_hide_learn)
        column.addWidget(self.learn)  # parent it first: shown parentless it would be a window
        self.learn.setVisible(not home_settings.learn_hidden())
        # Users looked for the preferences and did not find the rail's gear (2027-01, decision PREF-1).
        self.settings_button = QPushButton("Settings")
        self.settings_button.setIcon(icon("settings", "text.secondary"))
        column.addWidget(self.settings_button, 0, Qt.AlignmentFlag.AlignLeft)

        self.start_scroll = QScrollArea()
        self.start_scroll.setObjectName("homeStart")
        self.start_scroll.setWidgetResizable(True)
        self.start_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # its contents take the focus, not the frame
        self.start_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.start_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.start_scroll.setWidget(body)
        self.start_scroll.setMinimumWidth(260)  # [px]

        # Keys on Home (rule 3): Alt+1 to Alt+9 open the recent scenarios shown, Ctrl+F goes to a filter.
        self.recent_shortcuts = []
        for number in range(1, 10):
            shortcut = QShortcut(QKeySequence(f"Alt+{number}"), self)
            shortcut.activated.connect(lambda row=number - 1: self.open_recent_row(row))
            self.recent_shortcuts.append(shortcut)
        self.filter_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self.filter_shortcut.activated.connect(self.focus_filter)
        return self.start_scroll

    def set_settings_action(self, action) -> None:
        """The command of Home's Settings button: MainWindow's."""
        self.settings_button.setToolTip(action.toolTip())
        self.settings_button.clicked.connect(action.trigger)

    def set_learn_actions(self, actions) -> None:
        """Learn's commands (the manual, the shortcuts, the palette): MainWindow's."""
        self.learn.set_actions(list(actions))

    def show_learn(self, shown: bool) -> None:
        """Show or hide Learn, and keep the choice (Settings › Start and files)."""
        home_settings.set_learn_hidden(not shown)
        self.learn.setVisible(shown)

    def _on_hide_learn(self) -> None:
        self.show_learn(False)
        self.learn_hidden.emit()

    def refresh_recent(self) -> None:
        """The list again from the settings, each file checked for whether
        it is still there; then the start card follows."""
        self.recent_list.clear()
        for path in recent_files.recent():
            missing = not path.is_file()
            # Two lines of text: the name, then the folder and the last save (audit UX-17); the delegate
            # draws what the scenario is under them, once read (_fill_summaries).
            item = QListWidgetItem((f"{path.name} (missing)" if missing else path.name) + "\n"
                                   + recent_files.describe(path))
            item.setData(PATH_ROLE, str(path))
            item.setData(MISSING_ROLE, missing)
            item.setData(PINNED_ROLE, recent_files.is_pinned(path))
            item.setData(SUMMARY_ROLE, "" if missing else self._summaries.get(self._summary_key(path), ""))
            item.setToolTip(f"{path}\nMissing: it was moved or deleted. Delete takes it off the list."
                            if missing else str(path))
            if missing:
                item.setIcon(icon("triangle-alert", "status.caution"))
                items.tint(item, foreground="text.secondary")
            else:
                item.setIcon(icon("file-text", "text.secondary"))
            self.recent_list.addItem(item)
        count = self.recent_list.count()
        self.recent_list.setVisible(count > 0)
        self.clear_recent_button.setVisible(bool(recent_files.unpinned()))
        self.recent_filter.setVisible(count > _FILTER_FROM)
        self.recent_empty.setVisible(count == 0)
        self._apply_recent_filter()
        self._refresh_start_card()
        self._queue_summaries()

    def _fit_recent_height(self) -> None:
        """As tall as the rows shown: the column scrolls, not the list."""
        rows = [row for row in range(self.recent_list.count()) if not self.recent_list.item(row).isHidden()]
        height = sum(self.recent_list.sizeHintForRow(row) for row in rows) + 2 * self.recent_list.frameWidth()
        self.recent_list.setFixedHeight(max(height, 2 * self.recent_list.frameWidth()))

    def _apply_recent_filter(self, _text: str = "") -> None:
        words = self.recent_filter.text().lower().split() if self.recent_filter.isVisibleTo(self) else []
        shown = 0
        for row in range(self.recent_list.count()):
            item = self.recent_list.item(row)
            haystack = f"{item.text()} {item.data(SUMMARY_ROLE) or ''}".lower()
            hidden = not all(word in haystack for word in words)
            item.setHidden(hidden)
            shown += not hidden
        count = self.recent_list.count()
        self.recent_no_match.setVisible(count > 0 and shown == 0)
        self.recent_list.setVisible(shown > 0)
        if count:
            self._fit_recent_height()

    def recent_paths(self) -> list[Path]:
        return [Path(self.recent_list.item(row).data(PATH_ROLE)) for row in range(self.recent_list.count())]

    def shown_recent_items(self) -> list[QListWidgetItem]:
        """The recent scenarios the filter shows, in order: what Alt+1 to Alt+9 open."""
        return [self.recent_list.item(row) for row in range(self.recent_list.count())
                if not self.recent_list.item(row).isHidden()]

    def open_recent_row(self, row: int) -> None:
        """Alt+1 to Alt+9: the recent scenario shown at ``row``."""
        shown = self.shown_recent_items()
        if 0 <= row < len(shown):
            self._on_recent_activated(shown[row])

    def focus_filter(self) -> None:
        """Ctrl+F on Home: the recent scenarios' filter when it shows, else the templates'."""
        target = self.recent_filter if self.recent_filter.isVisibleTo(self) else self.filter_edit
        target.setFocus(Qt.FocusReason.ShortcutFocusReason)
        target.selectAll()

    def _on_recent_activated(self, item: QListWidgetItem) -> None:
        path = Path(item.data(PATH_ROLE))
        now = time.monotonic()  # [s]
        if self._last_open is not None and self._last_open[0] == path and now - self._last_open[1] < _REPEAT_S:
            return  # the double-click after the click that opened it
        if not path.is_file():
            self.refresh_recent()
            report(self, f"{path} is missing: it was moved or deleted. Delete takes it off the list.",
                   kind="warning")
            return
        self._last_open = (path, now)
        self.path_chosen.emit(path)

    def _on_start_card(self, path: Path) -> None:
        """Continue (a recent scenario, checked as the list checks it) or Start here (the starter template)."""
        if self.start_card.mode == "continue":
            if not Path(path).is_file():
                self.refresh_recent()
                report(self, f"{path} is missing: it was moved or deleted.", kind="warning")
                return
        self.path_chosen.emit(Path(path))

    def continue_last(self) -> bool:
        """Continue (Ctrl+Shift+O): open the last scenario. False when there is none."""
        last = recent_files.last()
        if last is None:
            return False
        self.path_chosen.emit(last)
        return True

    def toggle_pin(self, item: QListWidgetItem) -> None:
        path = Path(item.data(PATH_ROLE))
        recent_files.set_pinned(path, not recent_files.is_pinned(path))
        self.refresh_recent()

    def _on_recent_menu(self, position) -> None:
        item = self.recent_list.itemFromIndex(self.recent_list.indexAt(position))
        if item is None:
            return
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self.recent_list)
        pinned = bool(item.data(PINNED_ROLE))
        menu.addAction(icon("pin-off" if pinned else "pin", "text.secondary"),
                       "Unpin" if pinned else "Pin to the top", lambda: self.toggle_pin(item))
        menu.addAction("Remove from the list", lambda: self._forget(item))
        menu.popup(self.recent_list.viewport().mapToGlobal(position))

    def _forget(self, item: QListWidgetItem) -> None:
        row = self.recent_list.row(item)
        recent_files.forget(Path(item.data(PATH_ROLE)))
        self.refresh_recent()
        if self.recent_list.count():
            self.recent_list.setCurrentRow(min(row, self.recent_list.count() - 1))
        else:
            self.browse_button.setFocus()

    def _on_clear_recent(self) -> None:
        recent_files.clear()
        self.refresh_recent()

    # -- what each recent scenario is: read one file per turn of the event loop --------
    @staticmethod
    def _summary_key(path: Path) -> tuple[str, int]:
        try:
            return str(path), Path(path).stat().st_mtime_ns
        except OSError:
            return str(path), -1

    def _queue_summaries(self) -> None:
        self._summary_queue = [Path(self.recent_list.item(row).data(PATH_ROLE))
                               for row in range(self.recent_list.count())
                               if not self.recent_list.item(row).data(MISSING_ROLE)
                               and not self.recent_list.item(row).data(SUMMARY_ROLE)]
        if self._summary_queue:
            self._summary_timer.start()

    def _fill_summaries(self) -> None:
        """One file read per call (design rule 6: the GUI thread is never held
        long); the timer calls again while files wait."""
        if not self._summary_queue:
            return
        path = self._summary_queue.pop(0)
        key = self._summary_key(path)
        if key not in self._summaries:
            self._summaries[key] = scenario_summary(path)
        summary = self._summaries[key]
        for row in range(self.recent_list.count()):
            item = self.recent_list.item(row)
            if item.data(PATH_ROLE) == str(path):
                item.setData(SUMMARY_ROLE, summary)
        if self.start_card.mode == "continue" and self.start_card.path == path:
            self.start_card.set_summary(summary)
        if self.recent_list.count():
            self._apply_recent_filter()
        if self._summary_queue:
            self._summary_timer.start()

    def _refresh_start_card(self) -> None:
        """Continue with the last scenario, else Start here with the starter template."""
        last = recent_files.last()
        if last is not None:
            self.start_card.show_continue(last, recent_files.describe(last),
                                          self._summaries.get(self._summary_key(last), ""))
        else:
            starter = next((card for card in self.cards if card.path.name == STARTER_TEMPLATE), None)
            if starter is not None:
                self.start_card.show_starter(starter.path, starter.name,
                                             f"{starter.type_label.text()} · {starter.orbit_label.text()}")
            self.start_card.setVisible(starter is not None)
        self._apply_primary()

    def _fit_template_header(self) -> None:
        """The filters beside the title when the column has room for all
        three whole, else under it; the category and the text filter one
        under the other when even they do not fit side by side."""
        margins = self._templates_holder.layout().contentsMargins()
        width = self._templates_holder.width() - margins.left() - margins.right()  # [px]
        gap = SPACE["sm"]
        filters = self.category_combo.sizeHint().width() + gap + self.filter_edit.minimumWidth()  # [px]
        title = self.templates_title.sizeHint().width() + gap + self.templates_count.sizeHint().width()  # [px]
        across, down = QBoxLayout.Direction.LeftToRight, QBoxLayout.Direction.TopToBottom
        self._template_header.setDirection(across if width >= title + gap + filters else down)
        self._template_filters.setDirection(across if width >= filters else down)

    def eventFilter(self, watched, event) -> bool:
        if watched is getattr(self, "_templates_holder", None) and event.type() == QEvent.Type.Resize:
            self._fit_template_header()
            return False
        # getattr: a card's events come before the reference card exists, and after Python's garbage collector
        # cleared this widget's attributes while Qt still deletes its children (the style-sheet test, Linux CI).
        if (watched is getattr(self, "reference_card", None)
                and event.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent)):
            self.reference_band.setVisible(event.type() == QEvent.Type.ShowToParent)
            return False
        if (watched is getattr(self, "recent_list", None) and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)):
            item = self.recent_list.currentItem()
            if item is not None:
                self._forget(item)
            return True
        recent = getattr(self, "recent_list", None)
        if (recent is not None and watched is recent.viewport() and event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton):
            # One click opens a recent scenario (rule 2 of the review); a click on its pin pins or unpins it.
            item = recent.itemFromIndex(recent.indexAt(event.position().toPoint()))
            if item is not None:
                if is_pin_click(self.recent_delegate, recent.visualItemRect(item), event):
                    self.toggle_pin(item)
                else:
                    self._on_recent_activated(item)
                return True
        return super().eventFilter(watched, event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh_recent()  # a file may have gone since the list was drawn
        # Enter continues (rule 3 of the review): the start action has the focus, unless Home already has it.
        focus = self.focusWidget()
        if self.start_card.isVisible() and (focus is None or not self.isAncestorOf(focus)):
            QTimer.singleShot(0, self, self._focus_start)

    def _focus_start(self) -> None:
        window = self.window()
        focus = window.focusWidget() if window is not None else None
        if self.isVisible() and (focus is None or not self.isAncestorOf(focus)):
            self.start_card.button.setFocus(Qt.FocusReason.OtherFocusReason)

    # -- after a crash: the recovered work ------------------------------------------
    def show_recovery(self, label: str, saved_at_utc: str) -> None:
        """The Recovered work card (it replaced the box at start-up): its Restore is the accent."""
        self.recovered_card.show_recovery(label, saved_at_utc)
        self._apply_primary()

    def hide_recovery(self) -> None:
        self.recovered_card.setVisible(False)
        self._apply_primary()

    # -- the templates -----------------------------------------------------------
    def _build_templates(self) -> QWidget:
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(SPACE["sm"], PAGE_INSET, SPACE["sm"], 0)
        column.setSpacing(SPACE["sm"])
        # The title and the two filters on one row, or the filters under
        # the title in a narrow column (audit 2026-12 VC-12: at 150 % the
        # category showed only "..."): _fit_template_header.
        header = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        header.setSpacing(SPACE["sm"])
        self._template_header = header
        title_row = QHBoxLayout()
        title_row.setSpacing(SPACE["sm"])
        self.templates_title = set_role(QLabel("Templates"), role="section-title")
        title_row.addWidget(self.templates_title)
        self.templates_count = set_role(QLabel(), tone="secondary")
        title_row.addWidget(self.templates_count, 1)
        header.addLayout(title_row, 1)
        filters = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        filters.setSpacing(SPACE["sm"])
        self._template_filters = filters
        # The category filter beside the text filter (decision TC-2): a
        # card shows when it passes both. Filled by _populate_templates.
        self.category_combo = ComboBox()  # the wheel scrolls the page, not the category
        self.category_combo.setAccessibleName("Template category")
        self.category_combo.setToolTip("Show the templates of one category")
        # As wide as its longest category, so the one picked is never cut short.
        self.category_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.category_combo.currentIndexChanged.connect(self._on_category_changed)
        filters.addWidget(self.category_combo)
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter templates")
        self.filter_edit.setAccessibleName("Filter templates")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setMinimumWidth(160)  # [px]
        self.filter_edit.setMaximumWidth(240)  # [px]
        self.filter_edit.textChanged.connect(self._on_filter_changed)
        filters.addWidget(self.filter_edit, 1)
        header.addLayout(filters)
        column.addLayout(header)
        holder.installEventFilter(self)
        self._templates_holder = holder
        self.grid = TemplateGrid()
        self.grid.empty_label.button.clicked.connect(self.clear_filters)
        self.grid_scroll = QScrollArea()
        self.grid_scroll.setObjectName("homeTemplates")
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # its contents take the focus, not the frame
        self.grid_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, SPACE["sm"], SPACE["lg"])
        inner_layout.addWidget(self.grid)
        self.grid_scroll.setWidget(inner)
        column.addWidget(self.grid_scroll, 1)
        holder.setMinimumWidth(CARD_MIN_WIDTH_PX + 2 * SPACE["md"])
        return holder

    def _populate_templates(self) -> None:
        """A card per template file, in groups by category in catalog
        order (``scenarios/catalog.py``); :attr:`cards` stays in file
        order, the index :meth:`select` takes."""
        self._template_files = catalog.template_files(TEMPLATES_DIR)
        self.category_combo.blockSignals(True)
        self.category_combo.addItem(ALL_CATEGORIES, None)
        for category, paths in catalog.grouped(self._template_files):
            self.category_combo.addItem(category.title, category.key)
            for path in paths:
                try:
                    # Only what a card shows: the whole model is checked when the template is opened (PERF-1).
                    scenario = load_scenario_summary(path)
                except Exception:  # noqa: BLE001 -- a malformed bundled template must never crash the GUI on open
                    _logger.exception("Skipping malformed bundled template %s", path)
                    continue
                spec = get_wizard_spec(path.name)
                self._template_paths[scenario.name] = path
                self._specs[scenario.name] = spec
                card = TemplateCard(scenario, path, spec is not None, category=category)
                card.selected.connect(self._select_card)
                card.open_requested.connect(self.path_chosen)
                self.grid.add(card)
                self.cards.append(card)
        self.category_combo.blockSignals(False)
        self.cards.sort(key=lambda card: card.path.name)
        self._update_count()

    def _update_count(self) -> None:
        """How many templates the folder holds; "n of N" while a filter hides some."""
        shown = len(self.grid.visible_cards())
        total = len(self._template_files)
        self.templates_count.setText(f"{total}" if shown == total else f"{shown} of {total}")
        self.templates_count.setAccessibleName(f"{shown} of {total} templates shown")

    def selected_category(self) -> str | None:
        """The key of the category the filter shows, None for all."""
        return self.category_combo.currentData()

    def set_category(self, key: str | None) -> None:
        """Show the templates of the category ``key`` only (None: all)."""
        self.category_combo.setCurrentIndex(max(0, self.category_combo.findData(key)))

    def clear_filters(self) -> None:
        """Both filters off: every template shown (the empty state's action)."""
        self.category_combo.blockSignals(True)
        self.category_combo.setCurrentIndex(0)
        self.category_combo.blockSignals(False)
        self.filter_edit.clear()
        self._apply_filters()

    def _on_filter_changed(self, _text: str) -> None:
        self._apply_filters()

    def _on_category_changed(self, _index: int) -> None:
        self._apply_filters()

    def _apply_filters(self) -> None:
        self.grid.apply_filter(self.filter_edit.text(), self.selected_category())
        self._update_count()

    def card(self, name: str) -> TemplateCard:
        """The card of the template named ``name``."""
        return next(card for card in self.cards if card.name == name)

    def select(self, index_or_name) -> TemplateCard:
        """Select a card by its index in file order (:attr:`cards`; the
        order shown is ``grid.cards``) or its template name."""
        card = self.cards[index_or_name] if isinstance(index_or_name, int) else self.card(index_or_name)
        self._select_card(card)
        return card

    def selected_card(self) -> TemplateCard | None:
        return self._selected

    def set_primary(self, primary: bool) -> None:
        """Home's own primary action is the accent while no scenario is open;
        with one open, the top bar's Run is the one accent (UI audit UI-03).
        That action is Restore while there is recovered work, else
        Continue or Start here (home screen review 2026-12, rule 4). Open
        template is always secondary: the start card is the one accent."""
        self._primary = primary
        self._apply_primary()

    def _apply_primary(self) -> None:
        if not hasattr(self, "open_template_button"):
            return  # the details are built after the Start column
        recovering = not self.recovered_card.isHidden()
        self.recovered_card.set_primary(self._primary and recovering)
        self.start_card.set_primary(self._primary and not recovering)
        set_role(self.open_template_button, variant="secondary")

    def _select_card(self, card: TemplateCard) -> None:
        if card is self._selected:
            return
        if self._selected is not None:
            self._selected.set_selected(False)
        self._selected = card
        card.set_selected(True)
        self.grid.set_current(card)
        self.grid_scroll.ensureWidgetVisible(card, 0, SPACE["md"])
        self._show_details(card)

    # -- the details ----------------------------------------------------------
    def _build_details(self) -> QWidget:
        card = QWidget()
        column = QVBoxLayout(card)
        column.setContentsMargins(SPACE["sm"], PAGE_INSET, PAGE_INSET, PAGE_INSET)
        column.setSpacing(SPACE["sm"])
        self.description_title = set_role(QLabel(), role="section-title")
        self.description_title.setWordWrap(True)
        self.description_meta = set_role(QLabel(), tone="secondary")
        self.description_meta.setWordWrap(True)
        self.description_meta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        # A flow, not a row: when the two buttons are wider than the column
        # (a larger font, a narrow column), Customize and open... goes
        # below Open template instead of past the column's edge, where the
        # scroll area (no horizontal scroll bar) hid it.
        button_row = QWidget()
        buttons = FlowLayout(button_row, spacing=SPACE["xs"])
        self.open_template_button = QPushButton("Open template")
        self.open_template_button.setEnabled(False)
        self.open_template_button.clicked.connect(self._on_open_template_clicked)
        # What it does differently from Open template is in its name (UI audit UI-38).
        self.customize_template_button = QPushButton("Customize and open...")
        self.customize_template_button.setEnabled(False)
        self.customize_template_button.setToolTip("Set this template's key values in a short wizard first; the "
                                                  "result opens as a new, unsaved scenario. The template file "
                                                  "stays as shipped.")
        self.customize_template_button.clicked.connect(self._on_customize_selected)
        buttons.addWidget(self.open_template_button)
        buttons.addWidget(self.customize_template_button)
        self.description_label = QLabel()
        self.description_label.setWordWrap(True)
        self.description_label.setTextFormat(Qt.TextFormat.RichText)
        self.description_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.description_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details_empty = set_role(QLabel("Pick a template to read what it shows. Enter or a double-click "
                                             "opens it."), tone="secondary")
        self.details_empty.setWordWrap(True)
        column.addWidget(self.details_empty)
        column.addWidget(self.description_title)
        column.addWidget(self.description_meta)
        column.addWidget(button_row)
        column.addWidget(self.description_label)
        # The headed parts ("What to look at", "Try changing"), folded.
        self.details_sections = QVBoxLayout()
        self.details_sections.setSpacing(SPACE["xs"])
        column.addLayout(self.details_sections)
        self.folds: list[FoldSection] = []
        column.addStretch(1)
        self.description_scroll = QScrollArea()
        self.description_scroll.setObjectName("homeDetails")
        self.description_scroll.setWidgetResizable(True)
        self.description_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # its contents take the focus, not the frame
        self.description_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.description_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.description_scroll.setWidget(card)
        self.description_scroll.setMinimumWidth(240)  # [px]
        return self.description_scroll

    def _show_details(self, card: TemplateCard | None) -> None:
        self.details_empty.setVisible(card is None)
        self.description_title.setText(card.name if card is not None else "")
        self.description_meta.setText(
            f"{card.type_label.text()}\n{card.orbit_label.text()}" if card is not None else "")
        gist, sections = split_description(shown_dashes(card.description)) if card is not None else ("", [])
        self.description_label.setText(description_html(gist) if gist else "")
        while self.folds:
            fold = self.folds.pop()
            self.details_sections.removeWidget(fold)
            fold.deleteLater()
        for heading, body in sections:
            text = QLabel(description_html(body))
            text.setWordWrap(True)
            text.setTextFormat(Qt.TextFormat.RichText)
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            fold = FoldSection(heading, text)
            self.details_sections.addWidget(fold)
            fold.show()  # at once, not when Qt gets round to it
            self.folds.append(fold)
        self.open_template_button.setEnabled(card is not None)
        self.customize_template_button.setEnabled(card is not None and card.customizable)
        if card is not None:
            self.open_template_button.setToolTip(f"Open '{card.name}' (Enter on its card)")

    # -- the commands ------------------------------------------------------------
    def _on_open_template_clicked(self) -> None:
        if self._selected is not None:
            self.path_chosen.emit(self._selected.path)

    def _on_customize_selected(self) -> None:
        if self._selected is not None:
            self._on_customize_card(self._selected.name)

    def _on_customize_card(self, name: str, _path=None) -> None:
        """Customize and open... for the template ``name``: its wizard, then
        :attr:`scenario_customized` with the result."""
        path, spec = self._template_paths[name], self._specs.get(name)
        if spec is None:
            return
        try:
            scenario = load_scenario(path)
        except Exception as exc:  # noqa: BLE001 -- surface ANY failure in a dialog, never crash the GUI
            _logger.exception("Could not load template %s for the customize wizard", path)
            report(self, f"Could not open the template {path.name}: {exc}")
            return
        wizard = TemplateCustomizeWizard(scenario, spec, self)
        accepted = wizard.exec() == TemplateCustomizeWizard.DialogCode.Accepted
        wizard.deleteLater()  # once this click is done (decision FAST-8)
        if accepted:
            self.scenario_customized.emit(wizard.result_scenario())

    def _on_browse_clicked(self) -> None:
        path_str, _selected_filter = QFileDialog.getOpenFileName(self, "Open scenario", "", _FILE_FILTER)
        if path_str:
            self.path_chosen.emit(Path(path_str))


HomePage = LoadScenarioWidget  # what the page is since M3; the old name stays for its callers
