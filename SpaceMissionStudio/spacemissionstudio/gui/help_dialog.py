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
"""The user manual, shown from Help (the rail's last button, F1) without
a network (UX/UI guidelines, "help and examples built in"). The keyboard
shortcuts are a section of Settings (``gui.settings_page``) since M2a.

The manual is the copy shipped as package data (``spacemissionstudio/help/``,
kept current by ``scripts/sync_help.py``). The window reads like a
documentation site:

* at the left, the contents: one row per chapter (``## N. Title``),
  opened to its sections (``### Title``), the one in view highlighted;
  above it one field searches the manual: it filters the contents by
  heading and lists every section whose text has the words, with its
  chapter;
* at the right, one chapter at a time in a reading column
  (``theme.READING_WIDTH_PX``) centred in the space, with links to the
  previous and the next chapter at its end; Back and Forward
  (Alt+Left, Alt+Right) and Find in page (Ctrl+F) above it.

A chapter is Qt's Markdown import of its text, restyled from the theme
(``theme.manual_style``), built when it is first shown and kept; a theme
change styles it again. Screenshots are decoded and scaled in a worker
thread, fitted to the column at the screen's pixel ratio; a click shows
one at full size.

Links inside the manual jump to their section, in any chapter; links to
other sites are not opened (the tool works offline) -- the address is
shown instead, for the user to open elsewhere if they wish.

Links to pages of the repository that are not bundled (the how-to guides,
troubleshooting, the reference) go to the PDF edition that holds the page
(:func:`link_target`, audit 2026-12 BLD-03): where the installers put
the PDFs (``pdf_documents.installed_folder``) the PDF opens in the
system's viewer, and the note under the page names the document, the
chapter or annex and the section to read. A page in no PDF shows its
address on GitHub, as the PDFs link it. ``help/page_map.json``, written
by ``scripts/sync_help.py`` from ``scripts/build_pdf_docs.py``, holds
where each page is.

The model pages of ``docs/models/`` are package data too
(``spacemissionstudio/help/models/``, the same script): the Trace panel's
**Open model page** shows one at the anchor of its equation
(:func:`model_page`), and a link from one page to another opens it. So
are the disclaimer and the sources (``docs/disclaimer.md`` and
``docs/sources.md``), for Help › Disclaimer and Sources.
"""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QRect, QSize, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import (QDesktopServices, QFontMetrics, QImage, QImageReader, QKeySequence, QPixmap, QShortcut,
                           QTextCursor, QTextDocument)
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QScrollArea, QSplitter, QStyle, QStyledItemDelegate, QTextBrowser,
                               QTextEdit, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import theme
from .theme import HELP_NAV_WIDTH_PX, READING_WIDTH_PX, SPACE, icon, set_role, ui_font
from .theme import manual_style
from .widgets import make_window, show_window

HELP_DIR = Path(__file__).resolve().parent.parent / "help"
MANUAL = HELP_DIR / "USER_MANUAL.md"
MODELS = HELP_DIR / "models"  # the copy of docs/models/
PAGE_MAP = HELP_DIR / "page_map.json"  # where the pages that are not bundled are in the PDF editions
_MODELS_SOURCE = posixpath.join("docs", MODELS.name)  # where the model pages live in the repository (never shown)
DISCLAIMER_DOCS = posixpath.join("docs", "disclaimer.md")  # Help › Disclaimer and Sources (never shown)
GROUND_LINK_DOCS = posixpath.join("docs", "user-manual", "ground-link.md")  # the how-to that Run › Run opens (never shown)
CFS_DOCS = posixpath.join("docs", "user-manual", "cfs.md")  # the same for a run with NASA cFS (never shown)
#: The other bundled pages, each at its repository path under ``help/``.
_SINGLE_PAGES = (DISCLAIMER_DOCS, posixpath.join("docs", "sources.md"), GROUND_LINK_DOCS, CFS_DOCS)

_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^[ \t]{0,3}(```|~~~)")
_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)[^)]*\)")
_CONTENTS_TITLES = ("contents", "table of contents")  # the manual's own list of chapters: the pane replaces it
SEARCH_DELAY_MS = 250  # [ms] typing in the search field, then the search runs
MAX_RESULTS = 200  # sections listed for one search
MAX_FIND_MATCHES = 1000  # matches highlighted in one chapter
SNIPPET_CHARS = 90  # around the first match in a result


def model_page(docs: str) -> tuple[Path, str] | None:
    """The bundled file and the anchor of a catalogue entry's ``docs``
    ("docs/models/<page>.md#<anchor>") or of a page of
    :data:`_SINGLE_PAGES`, or None when it is not bundled."""
    page, _, anchor = docs.partition("#")
    if page in _SINGLE_PAGES:
        return (HELP_DIR / page, anchor) if (HELP_DIR / page).is_file() else None
    if Path(page).parent.name != MODELS.name:
        return None
    path = MODELS / Path(page).name
    return (path, anchor) if path.is_file() else None


def source_of(page: Path) -> str | None:
    """The repository file a bundled page is a copy of, relative to the
    SpaceMissionStudio folder (``scripts/sync_help.py``), or None."""
    page = page.resolve()
    if page == MANUAL.resolve():
        return MANUAL.name
    if page.parent == MODELS.resolve():
        return posixpath.join(_MODELS_SOURCE, page.name)
    return next((source for source in _SINGLE_PAGES if page == (HELP_DIR / source).resolve()), None)


def bundled_copy(source: str) -> Path | None:
    """The bundled copy of a repository file (relative to the
    SpaceMissionStudio folder), or None when it is not bundled."""
    if source == MANUAL.name:
        return MANUAL
    if source in _SINGLE_PAGES and (HELP_DIR / source).is_file():
        return HELP_DIR / source
    folder, _, name = source.rpartition("/")
    if folder == _MODELS_SOURCE and (MODELS / name).is_file():
        return MODELS / name
    return None


_page_map: dict | None = None


def page_map() -> dict:
    """``help/page_map.json``: the address of the repository's files on
    GitHub, the SpaceMissionStudio folder in it and, for each page of a PDF
    edition, its PDF, document, part and sections.
    Read once; empty when the file cannot be read."""
    global _page_map
    if _page_map is None:
        try:
            _page_map = json.loads(PAGE_MAP.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _page_map = {}
    return _page_map


@dataclass(frozen=True)
class LinkTarget:
    """Where a link of the help to a file leads (:func:`link_target`):
    a bundled ``page``; a page of a PDF edition (``pdf``, its entry of
    ``help/page_map.json``); or, for a file in neither, its ``online``
    address. ``source`` is the file relative to the SpaceMissionStudio
    folder ("" when the page is not a copy of a repository file)."""

    source: str = ""
    fragment: str = ""
    page: Path | None = None
    pdf: dict | None = None
    online: str = ""

    def place(self) -> str:
        """The PDF place in words: "the How-to Guide (SMS-HOWTO.pdf),
        chapter 7, Use the command line, section “Reproduce a result”"."""
        if self.pdf is None:
            return ""
        words = f"the {self.pdf['document']} ({self.pdf['pdf']})"
        if self.pdf.get("part"):
            words += f", {self.pdf['part']}"
        section = self.pdf.get("sections", {}).get(self.fragment)
        if section and not self.pdf.get("part", "").endswith(section):  # not the chapter's own title again
            words += f", section “{section}”"
        return words


def link_target(page: Path, path: str, fragment: str = "") -> LinkTarget:
    """Where the link ``path`` (a relative path, as written in the
    Markdown) of the bundled ``page`` leads. The path is taken from where
    the page lives in the repository: the model pages are bundled one
    folder down from ``docs/models/``."""
    source = source_of(page)
    if source is None:  # a page that is no copy (a test's manual): relative to the file only
        target = (page.parent / path).resolve()
        inside = target.is_file() and HELP_DIR.resolve() in target.parents
        return LinkTarget(fragment=fragment, page=target if inside else None)
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
    copy = bundled_copy(joined)
    if copy is not None:
        return LinkTarget(joined, fragment, page=copy)
    mapped = page_map()
    if joined in mapped.get("pages", {}):
        return LinkTarget(joined, fragment, pdf=mapped["pages"][joined])
    in_repository = posixpath.normpath(posixpath.join(mapped.get("folder", ""), joined))
    if not mapped.get("online") or in_repository.startswith(".."):
        return LinkTarget(joined, fragment)
    return LinkTarget(joined, fragment, online=mapped["online"] + in_repository + (f"#{fragment}" if fragment else ""))


def heading_slug(text: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation dropped,
    spaces to hyphens (the manual's table of contents uses these)."""
    slug = re.sub(r"[^\w\- ]", "", text.strip().lower())
    return slug.replace(" ", "-")


def inline_text(markdown: str) -> str:
    """A heading's words without inline markup (code, emphasis, links)."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", markdown).replace("`", "")
    return re.sub(r"(\*\*|__|\*|_)(?=\S)(.+?)(?<=\S)\1", r"\2", text).strip()


def plain_text(markdown: str) -> str:
    """The words of a piece of Markdown, without its markup (for search)."""
    text = _IMAGE.sub(r"\1", markdown)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^[ \t]*(?:#{1,6}[ \t]+|[-*+][ \t]+|\d+\.[ \t]+|>[ \t]?)", "", text, flags=re.MULTILINE)
    text = re.sub(r"^[ \t]*\|?[ \t:|-]+\|[ \t:|-]*$", "", text, flags=re.MULTILINE)  # a table's rule
    text = text.replace("|", " ").replace("`", "")
    text = re.sub(r"(\*\*|__|\*|_)(?=\S)(.+?)(?<=\S)\1", r"\2", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Section:
    """A heading of a chapter (``###`` or deeper) and its text up to the next one."""

    title: str
    slug: str
    level: int
    markdown: str = ""
    _text: str | None = field(default=None, repr=False)

    @property
    def text(self) -> str:
        """Its words without markup (for search), made when first asked for."""
        if self._text is None:
            self._text = plain_text(self.markdown)
        return self._text


@dataclass
class Chapter:
    """One page of the window: a ``##`` heading and what follows it, or
    the text before the first one (the introduction)."""

    title: str
    slug: str
    markdown: str
    sections: list[Section] = field(default_factory=list)
    intro: str = ""  # its Markdown before the first section
    _text: str | None = field(default=None, repr=False)

    @property
    def text(self) -> str:
        """The words before its first section, without markup (for search)."""
        if self._text is None:
            self._text = plain_text(self.intro)
        return self._text

    @property
    def captions(self) -> list[str]:
        """The alternative texts of its images, in order."""
        return [alt for alt, _path in _IMAGE.findall(self.markdown)]


def split_chapters(markdown: str) -> list[Chapter]:
    """The chapters of a Markdown page: the text before the first ``##``
    heading (when it holds more than a title), then one per ``##``
    heading. A chapter called Contents (the manual's own list of
    chapters) is left out: the contents pane shows it."""
    chapters: list[Chapter] = []
    lines: list[str] = []
    fenced = False
    title = None
    current: tuple[str, int] | None = None  # the open section's title and level
    sections: list[Section] = []
    texts: dict[int, list[str]] = {}  # section index (-1: the chapter's own text) -> lines

    def close() -> None:
        body = "\n".join(lines).strip()
        if not body:
            return
        heading = title or _first_title(lines) or "Introduction"
        chapter = Chapter(inline_text(heading), heading_slug(heading), body + "\n", list(sections), "\n".join(texts.get(-1, [])))
        for index, section in enumerate(chapter.sections):
            section.markdown = "\n".join(texts.get(index, []))
        if heading.strip().lower() not in _CONTENTS_TITLES:
            chapters.append(chapter)

    for line in markdown.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        match = None if fenced else _HEADING.match(line)
        if match and len(match.group(1)) == 2:
            close()
            lines, sections, texts, current = [], [], {}, None
            title = match.group(2).strip()
        elif match and len(match.group(1)) >= 3:
            sections.append(Section(inline_text(match.group(2)), heading_slug(match.group(2)), len(match.group(1))))
            current = (sections[-1].title, len(sections) - 1)
        lines.append(line)
        texts.setdefault(current[1] if current else -1, []).append(line)
    close()
    return chapters


def _first_title(lines: list[str]) -> str | None:
    for line in lines:
        match = _HEADING.match(line)
        if match:
            return match.group(2).strip()
    return None


@dataclass
class Hit:
    """A section whose text has every word of a search."""

    chapter: int
    title: str
    slug: str
    chapter_title: str
    snippet: str
    in_title: bool


def search(chapters: list[Chapter], query: str, limit: int = MAX_RESULTS) -> list[Hit]:
    """The sections (and chapter introductions) that hold every word of
    ``query``, ignoring case: those with the words in their title first,
    then in the order of the manual."""
    words = [word for word in query.lower().split() if word]
    if not words:
        return []
    hits = []
    for index, chapter in enumerate(chapters):
        parts = [(chapter.title, chapter.slug, chapter.text)]
        parts += [(section.title, section.slug, section.text) for section in chapter.sections]
        for title, slug, text in parts:
            haystack = f"{title} {text}".lower()
            if all(word in haystack for word in words):
                hits.append(Hit(index, title, slug, chapter.title, _snippet(text, words[0]),
                                all(word in title.lower() for word in words)))
    hits.sort(key=lambda hit: not hit.in_title)  # stable: the manual's order within each group
    return hits[:limit]


def _snippet(text: str, word: str) -> str:
    at = text.lower().find(word)
    if at < 0:
        return text[:SNIPPET_CHARS]
    start = max(0, at - SNIPPET_CHARS // 3)
    if start:  # from the start of a word
        start = min(at, text.find(" ", start) + 1 or start)
    snippet = text[start:start + SNIPPET_CHARS]
    return ("…" if start else "") + snippet + ("…" if start + SNIPPET_CHARS < len(text) else "")


class _Images(QObject):
    """Decodes and scales a page's screenshots in a worker thread, and
    keeps them as pixmaps (Qt's rich text draws a pixmap resource, not an
    image): ``ready(key, image)`` on the GUI thread, then :meth:`store`."""

    ready = Signal(object, object)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._cache: dict[tuple, QPixmap] = {}
        self._pending: set[tuple] = set()

    def get(self, key: tuple) -> QPixmap | None:
        """The image of ``(path, width, height, ratio)`` if it is ready;
        else None, and it is made (``ready`` follows)."""
        image = self._cache.get(key)
        if image is None and key not in self._pending:
            self._pending.add(key)
            self._pool.start(lambda: self._load(key))
        return image

    def wait(self) -> None:
        self._pool.waitForDone()

    def _load(self, key: tuple) -> None:
        path, width, height, ratio = key
        image = QImage(str(path))
        if not image.isNull():
            image = image.scaled(round(width * ratio), round(height * ratio), Qt.AspectRatioMode.IgnoreAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
            image.setDevicePixelRatio(ratio)
        try:
            self.ready.emit(key, image)
        except RuntimeError:  # the window was closed meanwhile
            pass

    def store(self, key: tuple, image: QImage) -> QPixmap | None:
        """Keep a decoded image, as a pixmap (made on the GUI thread)."""
        self._pending.discard(key)
        if image.isNull():
            return None
        self._cache[key] = QPixmap.fromImage(image)
        return self._cache[key]


class _Reader(QTextBrowser):
    """The reading column: the page centred, at most
    ``READING_WIDTH_PX`` wide, whatever the window's width."""

    def __init__(self) -> None:
        super().__init__()
        set_role(self, role="reading")
        self.setOpenLinks(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        # Always there: a scroll bar coming and going would move the column and lay the page out again.
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)

    def center(self) -> None:
        document = self.document()
        side = max(SPACE["xl"], (self.viewport().width() - READING_WIDTH_PX) // 2)  # [px]
        root = document.rootFrame()
        fmt = root.frameFormat()
        if fmt.leftMargin() != side or fmt.rightMargin() != side:
            fmt.setLeftMargin(side)
            fmt.setRightMargin(side)
            root.setFrameFormat(fmt)

    def setDocument(self, document: QTextDocument) -> None:  # noqa: N802 -- Qt's name
        super().setDocument(document)
        self.center()

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        self.center()
        super().resizeEvent(event)

    def viewportEvent(self, event) -> bool:  # noqa: N802 -- Qt's name
        if event.type() == QEvent.Type.Resize:
            self.center()
        return super().viewportEvent(event)


class _ResultDelegate(QStyledItemDelegate):
    """A search result: the section's title, and under it its chapter
    and the words around the match in the secondary tone."""

    def sizeHint(self, option, index) -> QSize:  # noqa: N802 -- Qt's name
        lines = ui_font("body").pixelSize() + ui_font("small").pixelSize() * 2  # title, chapter, snippet
        return QSize(option.rect.width(), round(lines * 1.4) + 2 * SPACE["sm"])

    def paint(self, painter, option, index) -> None:
        hit: Hit = index.data(Qt.ItemDataRole.UserRole)
        self.initStyleOption(option, index)
        option.text = ""
        option.widget.style().drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
        rect = option.rect.adjusted(SPACE["sm"], SPACE["sm"] // 2, -SPACE["sm"], -SPACE["sm"] // 2)
        painter.save()
        lines = ((hit.title, ui_font("body", "medium"), "text.primary"),
                 (hit.chapter_title, ui_font("small"), "text.secondary"),
                 (hit.snippet, ui_font("small"), "text.secondary"))
        top = rect.top()
        for text, font, token in lines:
            height = round(font.pixelSize() * 1.4)  # [px]
            painter.setFont(font)
            painter.setPen(theme.colour(token))
            line = QRect(rect.left(), top, rect.width(), height)
            painter.drawText(line, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                             painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, line.width()))
            top += height
        painter.restore()


class _WrapDelegate(QStyledItemDelegate):
    """A contents entry: a long chapter or section title takes as many
    lines as the pane needs, never an ellipsis."""

    def sizeHint(self, option, index) -> QSize:  # noqa: N802 -- Qt's name
        hint = super().sizeHint(option, index)
        view = self.parent()
        depth = 0
        parent = index.parent()
        while parent.isValid():
            depth += 1
            parent = parent.parent()
        width = view.viewport().width() - view.indentation() * (depth + 1) - 2 * SPACE["sm"]  # [px]
        if width <= 0:
            return hint
        metrics = QFontMetrics(index.data(Qt.ItemDataRole.FontRole) or view.font())
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        wrapped = metrics.boundingRect(0, 0, width, 10 * metrics.height(), Qt.TextFlag.TextWordWrap, text)  # [px]
        return QSize(hint.width(), hint.height() + max(0, wrapped.height() - metrics.height()))


class _WrapTree(QTreeWidget):
    """The contents: rows grow with the wrapped titles when the pane
    changes width."""

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self.scheduleDelayedItemsLayout()


class ImageViewer(QDialog):
    """A screenshot of the manual at its full size, in a window of its own."""

    def __init__(self, path: Path, caption: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        make_window(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(caption or path.name)
        label = QLabel()
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        image = reader.read()
        label.setPixmap(QPixmap.fromImage(image))
        label.setToolTip(caption)
        area = QScrollArea()
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setWidget(label)
        area.setWidgetResizable(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(area)
        screen = self.screen().availableGeometry()
        self.resize(min(image.width() + SPACE["xl"], screen.width() * 9 // 10),
                    min(image.height() + SPACE["xl"], screen.height() * 9 // 10))


class ManualDialog(QDialog):
    """The bundled user manual, in a window of its own
    (``widgets.show_window``): the contents and search at the left, one
    chapter at a time at the right."""

    def __init__(self, parent: QWidget | None = None, manual: Path = MANUAL,
                 title: str = "SpaceMissionStudio User Manual"):
        super().__init__(parent)
        make_window(self)
        self.setWindowTitle(title)
        self.resize(1200, 820)  # [px] a laptop screen's window
        self.chapters: list[Chapter] = []
        self.current = -1  # the chapter shown
        self._documents: dict[int, QTextDocument] = {}
        self._building: dict[int, Iterator[None]] = {}  # pages begun in idle time
        self._unfinished: dict[int, QTextDocument] = {}  # their documents
        self._anchors: dict[str, int] = {}  # heading slug -> chapter
        self._back: list[tuple[int, int]] = []  # (chapter, scroll position) [-, px]
        self._forward: list[tuple[int, int]] = []
        self._jump: int | None = None  # the heading block jumped to, kept in view while the window settles
        self._scrolling = False
        self._images = _Images(self)
        self._images.ready.connect(self._on_image)
        self._prebuild = QTimer(self)
        self._prebuild.setSingleShot(True)
        self._prebuild.setInterval(0)
        self._prebuild.timeout.connect(self._prebuild_next)

        self.search_field = QLineEdit()
        self.search_field.setPlaceholderText("Search the manual")
        self.search_field.setToolTip("Search the manual (Ctrl+Shift+F): the headings and the text")
        self.search_field.setClearButtonEnabled(True)
        self.search_field.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.search_field.setAccessibleName("Search the manual")
        self.contents = set_role(_WrapTree(), role="help-contents")
        self.contents.setHeaderHidden(True)
        self.contents.setAccessibleName("Contents")
        self.contents.setIndentation(SPACE["md"])
        self.contents.setWordWrap(True)  # a long chapter or section title takes a second line, never "..."
        self.contents.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.contents.header().setStretchLastSection(True)
        self.contents.setItemDelegate(_WrapDelegate(self.contents))
        self.contents.itemClicked.connect(self._on_contents_item)
        self.contents.itemActivated.connect(self._on_contents_item)
        self.results_title = set_role(QLabel(""), role="caption")
        self.results = set_role(QListWidget(), role="help-results")
        self.results.setAccessibleName("Search results")
        self.results.setItemDelegate(_ResultDelegate(self.results))
        self.results.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.results.itemClicked.connect(self._on_result)
        self.results.itemActivated.connect(self._on_result)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(SEARCH_DELAY_MS)
        self._search_timer.timeout.connect(self._run_search)
        self.search_field.textChanged.connect(lambda _text: self._search_timer.start())
        self.search_field.returnPressed.connect(self._run_search)

        nav = set_role(QFrame(), role="help-nav")
        nav_layout = QVBoxLayout(nav)
        nav_layout.setContentsMargins(SPACE["md"], SPACE["md"], SPACE["sm"], SPACE["md"])
        nav_layout.setSpacing(SPACE["sm"])
        nav_layout.addWidget(self.search_field)
        nav_layout.addWidget(self.contents, 3)
        nav_layout.addWidget(self.results_title)
        nav_layout.addWidget(self.results, 4)
        self.results_title.hide()
        self.results.hide()

        self.back_button = self._tool_button("arrow-left", "Back (Alt+Left)", self.go_back)
        self.forward_button = self._tool_button("arrow-right", "Forward (Alt+Right)", self.go_forward)
        self.chapter_label = set_role(QLabel(""), tone="secondary")
        self.find_button = self._tool_button("search", "Find in page (Ctrl+F)", self.open_find)
        bar = QHBoxLayout()
        bar.setContentsMargins(SPACE["sm"], SPACE["sm"], SPACE["md"], SPACE["xs"])
        bar.setSpacing(SPACE["xs"])
        bar.addWidget(self.back_button)
        bar.addWidget(self.forward_button)
        bar.addSpacing(SPACE["sm"])
        bar.addWidget(self.chapter_label, 1)
        bar.addWidget(self.find_button)

        self.find_field = QLineEdit()
        self.find_field.setPlaceholderText("Find in page")
        self.find_field.setAccessibleName("Find in page")
        self.find_field.setClearButtonEnabled(True)
        self.find_count = set_role(QLabel(""), tone="secondary")
        self.find_field.textChanged.connect(lambda _text: self._find(0))
        self.find_field.returnPressed.connect(lambda: self._find(1))
        find_previous = self._tool_button("chevron-up", "Previous match (Shift+Enter)", lambda: self._find(-1))
        find_next = self._tool_button("chevron-down", "Next match (Enter)", lambda: self._find(1))
        find_close = self._tool_button("x", "Close (Esc)", self.close_find)
        QShortcut(QKeySequence("Shift+Return"), self.find_field, lambda: self._find(-1))
        self.find_bar = QWidget()
        find_layout = QHBoxLayout(self.find_bar)
        find_layout.setContentsMargins(SPACE["md"], 0, SPACE["md"], SPACE["xs"])
        find_layout.setSpacing(SPACE["xs"])
        find_layout.addStretch(1)
        find_layout.addWidget(self.find_field)
        find_layout.addWidget(self.find_count)
        find_layout.addWidget(find_previous)
        find_layout.addWidget(find_next)
        find_layout.addWidget(find_close)
        self.find_field.setMinimumWidth(READING_WIDTH_PX // 3)
        self.find_bar.hide()
        self._matches: list[QTextCursor] = []
        self._match = -1

        self.browser = _Reader()
        self.browser.anchorClicked.connect(self._on_link)
        self.browser.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self.link_note = set_role(QLabel(""), tone="secondary")
        self.link_note.setWordWrap(True)
        self.link_note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.link_note.setContentsMargins(SPACE["md"], SPACE["xs"], SPACE["md"], SPACE["sm"])
        self.link_note.hide()

        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)
        page_layout.addLayout(bar)
        page_layout.addWidget(self.find_bar)
        page_layout.addWidget(self.browser, 1)
        page_layout.addWidget(self.link_note)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(nav)
        self.splitter.addWidget(page)
        self.splitter.setCollapsible(1, False)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([HELP_NAV_WIDTH_PX, self.width() - HELP_NAV_WIDTH_PX])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.splitter)

        for keys, slot in ((QKeySequence.StandardKey.Find, self.open_find),
                           (QKeySequence.StandardKey.Back, self.go_back),
                           (QKeySequence.StandardKey.Forward, self.go_forward),
                           (QKeySequence("Ctrl+Shift+F"), self.focus_search)):
            QShortcut(QKeySequence(keys), self, slot)
        theme.on_change(self._on_theme)
        self.load(manual)

    # ---- building -------------------------------------------------------
    def _tool_button(self, name: str, tip: str, slot) -> QToolButton:
        button = QToolButton()
        button.setIcon(icon(name))
        button.setToolTip(tip)
        button.setAccessibleName(tip.split(" (")[0])
        button.setAutoRaise(True)
        button.clicked.connect(slot)
        return button

    def load(self, path: Path) -> None:
        """Show the Markdown file ``path`` (the manual or a model page) at
        its first chapter."""
        self.path = path
        self.browser.setSearchPaths([str(path.parent)])
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            text = (f"## {path.name}\n\nThe page {path.name} could not be read ({exc}). Installing "
                    "SpaceMissionStudio again restores it.\n")
        self.chapters = split_chapters(text) or [Chapter(path.stem, heading_slug(path.stem), text)]
        self._documents.clear()
        self._building.clear()
        self._unfinished.clear()
        self._anchors = {}
        for index, chapter in enumerate(self.chapters):
            for slug in [chapter.slug] + [section.slug for section in chapter.sections]:
                self._anchors.setdefault(slug, index)
        for title in _CONTENTS_TITLES:  # a link to the list of chapters: the first page
            self._anchors.setdefault(heading_slug(title), 0)
        self._back.clear()
        self._forward.clear()
        self._fill_contents()
        self.current = -1
        self._show_chapter(0)
        self._set_note("")
        self._prebuild.start()
        if self.search_field.text():
            self._run_search()

    def _fill_contents(self) -> None:
        self.contents.clear()
        for index, chapter in enumerate(self.chapters):
            item = QTreeWidgetItem([chapter.title])
            item.setData(0, Qt.ItemDataRole.UserRole, (index, chapter.slug))
            item.setToolTip(0, chapter.title)
            for section in chapter.sections:
                if section.level == 3:
                    child = QTreeWidgetItem([section.title])
                    child.setData(0, Qt.ItemDataRole.UserRole, (index, section.slug))
                    child.setToolTip(0, section.title)
                    item.addChild(child)
            self.contents.addTopLevelItem(item)

    def _document(self, index: int) -> QTextDocument:
        """Chapter ``index``'s page, built now if it is not yet."""
        while index not in self._documents:
            self._build_step(index)
        return self._documents[index]

    def _build_step(self, index: int) -> None:
        """One step (a few milliseconds) of building chapter ``index``'s
        page (``manual_style.style_steps``); a build begun in idle time
        goes on where it stopped."""
        if index not in self._building:
            self._building[index] = self._build_steps(index)
        next(self._building[index], None)

    def _build_steps(self, index: int) -> Iterator[None]:
        chapter = self.chapters[index]
        document = QTextDocument(self)
        self._unfinished[index] = document  # an image decoded meanwhile goes to it too
        document.setMarkdown(chapter.markdown)
        ratio = self.devicePixelRatioF()
        yield from manual_style.style_steps(document, lambda name: self._image(document, name, ratio),
                                            chapter.captions)
        previous = self.chapters[index - 1] if index > 0 else None
        following = self.chapters[index + 1] if index + 1 < len(self.chapters) else None
        manual_style.add_pager(document, previous and (f"#{previous.slug}", previous.title),
                               following and (f"#{following.slug}", following.title))
        self._documents[index] = document
        self._building.pop(index, None)
        self._unfinished.pop(index, None)

    def _image(self, document: QTextDocument, name: str, ratio: float) -> tuple[QUrl, QSize] | None:
        """Where a page's image is drawn from and its size at the column's
        width; the pixels follow from the worker (``_on_image``)."""
        path = (self.path.parent / name).resolve()
        size = QImageReader(str(path)).size()
        if not path.is_file() or not size.isValid():
            return None
        width = min(size.width(), READING_WIDTH_PX)  # [px]
        height = round(size.height() * width / size.width())  # [px]
        key = (path, width, height, ratio)
        url = QUrl(f"{manual_style.IMAGE_SCHEME}:{path.name}?{width}x{height}@{ratio:g}")
        image = self._images.get(key)
        if image is None:  # until it is decoded: nothing, not Qt's "missing file" icon stretched to the column
            image = QPixmap(1, 1)
            image.fill(Qt.GlobalColor.transparent)
        document.addResource(QTextDocument.ResourceType.ImageResource, url, image)
        return url, QSize(width, height)

    def _on_image(self, key: tuple, image: QImage) -> None:
        pixmap = self._images.store(key, image)
        if pixmap is None:
            return
        path, width, height, ratio = key
        url = QUrl(f"{manual_style.IMAGE_SCHEME}:{path.name}?{width}x{height}@{ratio:g}")
        for document in list(self._documents.values()) + list(self._unfinished.values()):  # laid out: drawn at the next paint
            document.addResource(QTextDocument.ResourceType.ImageResource, url, pixmap)
        self.browser.viewport().update()

    def wait_for_images(self) -> None:
        """Until every screenshot asked for is decoded (tests, screenshots)."""
        self._images.wait()
        from PySide6.QtCore import QCoreApplication

        QCoreApplication.processEvents()

    def _on_theme(self, _mode: str) -> None:
        """A page holds the colours it was styled in: style them again."""
        scroll = self.browser.verticalScrollBar().value()  # [px]
        index = self.current
        self._documents.clear()
        self._building.clear()
        self._unfinished.clear()
        self.current = -1
        if index >= 0:
            self._show_chapter(index)
            self.browser.verticalScrollBar().setValue(scroll)
        self._prebuild.start()
        if self.find_bar.isVisible():
            self._find(0)

    # ---- navigation -----------------------------------------------------
    def _show_chapter(self, index: int) -> None:
        if index == self.current:
            return
        self.current = index
        self._jump = None
        self.browser.setDocument(self._document(index))
        self.chapter_label.setText(self.chapters[index].title)
        for row in range(self.contents.topLevelItemCount()):
            item = self.contents.topLevelItem(row)
            item.setExpanded(row == index or (bool(self.search_field.text()) and not item.isHidden()))
        self._sync_contents()
        self._update_buttons()
        if self.find_bar.isVisible():
            self._find(0)

    def _navigate(self, index: int, slug: str | None = None, record: bool = True) -> bool:
        if record and self.current >= 0:
            self._back.append((self.current, self.browser.verticalScrollBar().value()))
            self._forward.clear()
        self._show_chapter(index)
        if slug is None or slug == self.chapters[index].slug:
            self._scroll_to(None)
        else:
            self._scroll_to(slug)
        self._update_buttons()
        return True

    def _heading_blocks(self) -> list[tuple[str, int]]:
        """(slug, block position) of each heading of the chapter shown."""
        found = []
        block = self.browser.document().begin()
        while block.isValid():
            if block.blockFormat().headingLevel() > 0:
                found.append((heading_slug(block.text()), block.position()))
            block = block.next()
        return found

    def _scroll_to(self, slug: str | None) -> bool:
        if slug is None:
            position = 0
        else:
            positions = dict(reversed(self._heading_blocks()))  # the first of equal slugs
            if slug not in positions:
                return False
            position = positions[slug]
        cursor = QTextCursor(self.browser.document())
        cursor.setPosition(position)
        self.browser.setTextCursor(cursor)
        self._jump = position
        self._apply_jump()
        return True

    def _apply_jump(self) -> None:
        if self._jump is None:
            return
        self._scrolling = True
        self.browser.verticalScrollBar().setValue(self._jump_value())
        self._scrolling = False
        self._sync_contents()

    def _jump_value(self) -> int:
        """The scroll position that puts the heading jumped to at the top [px]."""
        document = self.browser.document()
        block = document.findBlock(self._jump)
        top = 0 if self._jump == 0 else document.documentLayout().blockBoundingRect(block).top()  # [px]
        return max(0, round(top) - SPACE["md"])

    def show_section(self, slug: str) -> bool:
        """Show the heading with this anchor (a chapter's or a section's,
        in any chapter) at the top; False when there is none."""
        index = self._anchors.get(slug)
        if index is None:
            if self.current >= 0 and slug in dict(self._heading_blocks()):  # a deeper heading of this page
                index = self.current
            else:
                for number, chapter in enumerate(self.chapters):
                    if any(section.slug == slug for section in chapter.sections):
                        index = number
                        break
        if index is None:
            return False
        if index != self.current:
            self._navigate(index, None)
        if slug == self.chapters[index].slug or slug in {heading_slug(title) for title in _CONTENTS_TITLES}:
            self._scroll_to(None)
            return True
        return self._scroll_to(slug)

    def go_back(self) -> None:
        """Back to the page and place read before (Alt+Left)."""
        if not self._back:
            return
        self._forward.append((self.current, self.browser.verticalScrollBar().value()))
        index, scroll = self._back.pop()
        self._show_chapter(index)
        self.browser.verticalScrollBar().setValue(scroll)
        self._update_buttons()

    def go_forward(self) -> None:
        """Forward again (Alt+Right)."""
        if not self._forward:
            return
        self._back.append((self.current, self.browser.verticalScrollBar().value()))
        index, scroll = self._forward.pop()
        self._show_chapter(index)
        self.browser.verticalScrollBar().setValue(scroll)
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.back_button.setEnabled(bool(self._back))
        self.forward_button.setEnabled(bool(self._forward))

    def _on_scroll(self, _value: int) -> None:
        bar = self.browser.verticalScrollBar()
        if not self._scrolling and not (self._jump is not None and bar.value() == min(self._jump_value(), bar.maximum())):
            self._jump = None  # the user scrolled: the place is theirs (not the page end's clamp as the layout settles)
        self._sync_contents()

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().resizeEvent(event)
        QTimer.singleShot(0, self._apply_jump)  # after the column's new layout

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        QTimer.singleShot(0, self._apply_jump)
        if not event.spontaneous() and self.focusWidget() in (None, self.search_field) \
                and not self.search_field.text():
            self.browser.setFocus()  # the page scrolls with the keys at once; Ctrl+Shift+F searches
        self._prebuild.start()

    def _prebuild_next(self) -> None:
        """While the window is open, build the chapters not yet shown, one
        per pass of the event loop (the largest takes about 40 ms), nearest
        to the one read first, so a click only swaps the page."""
        if not self.isVisible():
            return
        missing = sorted((index for index in range(len(self.chapters)) if index not in self._documents),
                         key=lambda index: (index not in self._building, abs(index - self.current)))
        if missing:
            self._build_step(missing[0])
            self._prebuild.start()

    def _sync_contents(self) -> None:
        """Highlight the chapter shown, and the section at the top of the view."""
        if self.current < 0:
            return
        document = self.browser.document()
        layout = document.documentLayout()
        top = self.browser.verticalScrollBar().value() + SPACE["xl"]  # [px]
        current = self.chapters[self.current].slug
        sections = {section.slug for section in self.chapters[self.current].sections if section.level == 3}
        for slug, position in self._heading_blocks():  # in order: lay out no further than the view
            if layout.blockBoundingRect(document.findBlock(position)).top() > top:
                break
            if slug in sections:
                current = slug
        if self._jump is not None:  # a section near the page end cannot scroll to the top: keep the one chosen
            jumped = heading_slug(document.findBlock(self._jump).text())
            if jumped in sections:
                current = jumped
        chapter_item = self.contents.topLevelItem(self.current)
        if chapter_item is None:
            return
        target = chapter_item
        for row in range(chapter_item.childCount()):
            if chapter_item.child(row).data(0, Qt.ItemDataRole.UserRole)[1] == current:
                target = chapter_item.child(row)
        if self.contents.currentItem() is not target:
            self.contents.blockSignals(True)
            self.contents.setCurrentItem(target)
            self.contents.blockSignals(False)
            self.contents.scrollToItem(target)

    def _on_contents_item(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        index, slug = item.data(0, Qt.ItemDataRole.UserRole)
        self._navigate(index, slug)

    def _on_link(self, url: QUrl) -> None:
        if url.scheme() in ("http", "https", "mailto", "ftp"):
            self._set_note(f"Links to other sites are not opened (SpaceMissionStudio works offline): "
                           f"{url.toString()}")
            return
        if url.scheme() == "image":
            self._show_image(url.path())
            return
        if url.path() and not url.scheme():  # a file: a bundled page, a page of a PDF, or one online
            target = link_target(self.path, url.path(), url.fragment())
            if target.page is not None:
                self.load(target.page)
                if target.fragment:
                    self.show_section(target.fragment)
                return
            if target.pdf is not None:
                self._open_pdf(target)
                return
            if target.online:
                self._set_note(f"This page is not part of the help or of the PDF documents. SpaceMissionStudio "
                               f"works offline, so it does not open it; its address: {target.online}")
                return
        if url.hasFragment() and self.show_section(url.fragment()):
            self._set_note("")
            return
        self._set_note(f"Not found in the manual: {url.toString()}")

    def _open_pdf(self, target: LinkTarget) -> None:
        """A link to a page that is in a PDF edition: the PDF in the
        system's viewer where the installer put it, and a note that names
        the chapter and the section."""
        from ..pdf_documents import installed_folder

        folder = installed_folder()
        pdf = folder / target.pdf["pdf"] if folder is not None else None
        if pdf is not None and pdf.is_file() and QDesktopServices.openUrl(QUrl.fromLocalFile(str(pdf))):
            self._set_note(f"This page is not part of the help in the app: it opened in your PDF viewer. "
                           f"Read {target.place()}.")
        elif folder is not None:
            self._set_note(f"This page is not part of the help in the app. Read {target.place()}; "
                           f"Help › PDF documents opens the folder of the PDFs: {folder}")
        else:
            self._set_note(f"This page is not part of the help in the app. Read {target.place()}. This "
                           f"installation has no PDF documents: the .deb and the Windows setup install them.")

    def _set_note(self, text: str) -> None:
        self.link_note.setText(text)
        self.link_note.setVisible(bool(text))

    def _show_image(self, name: str) -> None:
        path = (self.path.parent / name).resolve()
        if not path.is_file():
            return
        captions = {path_: alt for alt, path_ in _IMAGE.findall(self.chapters[self.current].markdown)}
        show_window(ImageViewer(path, captions.get(name, ""), self))

    # ---- search ---------------------------------------------------------
    def focus_search(self) -> None:
        """Ctrl+Shift+F: to the search field."""
        self.search_field.setFocus()
        self.search_field.selectAll()

    def _run_search(self) -> None:
        self._search_timer.stop()
        query = self.search_field.text().strip()
        words = query.lower().split()
        for row in range(self.contents.topLevelItemCount()):
            item = self.contents.topLevelItem(row)
            shown_children = 0
            for child_row in range(item.childCount()):
                child = item.child(child_row)
                match = all(word in child.text(0).lower() for word in words)
                child.setHidden(not match)
                shown_children += match
            own = all(word in item.text(0).lower() for word in words)
            item.setHidden(not (own or shown_children))
            if own and words:
                for child_row in range(item.childCount()):
                    item.child(child_row).setHidden(False)
            item.setExpanded(bool(words) and shown_children > 0 or row == self.current)
        self.results.clear()
        headings = any(not self.contents.topLevelItem(row).isHidden()
                       for row in range(self.contents.topLevelItemCount()))
        self.contents.setVisible(headings)  # none matches: the results take the pane
        if not words:
            self.results_title.hide()
            self.results.hide()
            return
        hits = search(self.chapters, query)
        for hit in hits:
            item = QListWidgetItem(hit.title)
            item.setData(Qt.ItemDataRole.UserRole, hit)
            item.setToolTip(f"{hit.title} ({hit.chapter_title})\n{hit.snippet}")
            self.results.addItem(item)
        count = len(hits)
        self.results_title.setText(f"In the text: {count} section{'s' if count != 1 else ''}"
                                   + (f" (the first {MAX_RESULTS})" if count >= MAX_RESULTS else "")
                                   if hits else f"No section has the words “{query}”.")
        self.results_title.show()
        self.results.setVisible(bool(hits))

    def _on_result(self, item: QListWidgetItem) -> None:
        hit: Hit = item.data(Qt.ItemDataRole.UserRole)
        self._navigate(hit.chapter, hit.slug)
        words = self.search_field.text().split()
        if words:
            self.open_find(words[0])

    # ---- find in page ---------------------------------------------------
    def open_find(self, text: str | None = None) -> None:
        """Ctrl+F: the find bar, its field focused."""
        self.find_bar.show()
        if isinstance(text, str) and text:
            self.find_field.setText(text)
        self.find_field.setFocus()
        self.find_field.selectAll()
        self._find(0)

    def close_find(self) -> None:
        self.find_bar.hide()
        self.browser.setExtraSelections([])
        self._matches = []
        self.browser.setFocus()

    def _find(self, step: int) -> None:
        """Highlight every match in the page; ``step`` 1 or -1 moves to the
        next or previous one, 0 to the first at or after the view's top."""
        text = self.find_field.text()
        document = self.browser.document()
        if step == 0:
            self._matches = []
            cursor = QTextCursor(document)
            while text and len(self._matches) < MAX_FIND_MATCHES:
                cursor = document.find(text, cursor)
                if cursor.isNull():
                    break
                self._matches.append(QTextCursor(cursor))
            top = self.browser.cursorForPosition(self.browser.viewport().rect().topLeft()).position()
            self._match = next((i for i, match in enumerate(self._matches) if match.position() >= top), 0)
        elif self._matches:
            self._match = (self._match + step) % len(self._matches)
        selections = []
        for index, match in enumerate(self._matches):
            selection = QTextEdit.ExtraSelection()
            selection.cursor = match
            selection.format = manual_style.highlight_format(index == self._match)
            selections.append(selection)
        self.browser.setExtraSelections(selections)
        if self._matches:
            self.find_count.setText(f"{self._match + 1} of {len(self._matches)}")
            if step or not self._match_visible():
                self._scrolling = True
                self.browser.setTextCursor(QTextCursor(self._matches[self._match]))
                self.browser.ensureCursorVisible()
                self._scrolling = False
                self._jump = None
        else:
            self.find_count.setText("No match" if text else "")

    def _match_visible(self) -> bool:
        rect = self.browser.cursorRect(self._matches[self._match])
        return self.browser.viewport().rect().contains(rect)

    def keyPressEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        if event.key() == Qt.Key.Key_Escape and self.find_bar.isVisible():
            self.close_find()
            return
        super().keyPressEvent(event)
