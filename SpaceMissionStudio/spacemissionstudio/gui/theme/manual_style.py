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
"""The look of a help page (``gui.help_dialog``): a ``QTextDocument``
made by Qt's Markdown import, restyled from the tokens and the type
scale.

Qt's Markdown import gives the structure (headings, paragraphs, lists,
tables, code, images, links) with Qt's defaults: no paragraph spacing,
a grid around every table cell, lists indented per level, images at
their file size. :func:`style_document` sets the formats themselves
(block margins and line height, fonts, table and cell borders, frames),
not CSS: Qt's rich-text CSS subset ignores ``line-height`` on most
elements and borders on single cells, and the formats render the same
in the window, in a PDF and in a grab.

The page sits on ``bg.canvas``; code and table headers on ``bg.raised``;
a matched word of a search on ``bg.selected``, the current one on
``accent.soft``. Every text and background pair it draws is in
:data:`PAIRS`, each one of ``tokens.CONTRAST_PAIRS``
(``tests/gui/test_help.py`` checks it). A page holds the colours of the
theme it was styled in: the window styles it again on ``on_change``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import (QBrush, QColor, QFont, QTextBlockFormat, QTextCharFormat, QTextCursor,
                           QTextDocument, QTextFormat, QTextFrameFormat, QTextImageFormat, QTextLength,
                           QTextListFormat, QTextTable, QTextTableCellFormat, QTextTableFormat)

from .state import TOKENS
from .typography import MONO_FONT_FAMILY, SIZE, SPACE, UI_FONT_FAMILY, WEIGHT

# The text and background pairs a help page draws (all in tokens.CONTRAST_PAIRS).
PAIRS = (
    ("text.primary", "bg.canvas"), ("text.secondary", "bg.canvas"), ("text.link", "bg.canvas"),
    ("text.primary", "bg.raised"), ("text.secondary", "bg.raised"), ("text.link", "bg.raised"),
    ("text.primary", "bg.selected"), ("text.primary", "accent.soft"),
)
# A heading level -> (size, space above, space below) [px]. A chapter is
# level 2 ("## 3. Starting the app"), its sections level 3.
HEADINGS = {
    1: ("display", 0, SPACE["lg"]),
    2: ("display", 0, SPACE["lg"]),
    3: ("page", SPACE["xxl"], SPACE["sm"]),
    4: ("section", SPACE["xl"], SPACE["sm"]),
}
DEEPER_HEADING = ("body", SPACE["lg"], SPACE["xs"])  # [px] levels 5 and 6
LINE_HEIGHT = {"body": 150, "heading": 125, "table": 140, "code": 140}  # [%] of the font's line spacing
PARAGRAPH_GAP = SPACE["md"]  # [px] below a paragraph, a list, a table, a code block or an image
ITEM_GAP = SPACE["xs"]  # [px] between two list items
INDENT = SPACE["xl"]  # [px] per list level
LIST_LEVELS = 2  # lists deeper than this are drawn at this level
CELL_PADDING = (SPACE["xs"] + 2, SPACE["sm"])  # [px] vertical, horizontal: a 26 px row at 12 px text
CODE_PADDING = SPACE["md"]  # [px]
STEP_BLOCKS = 200  # blocks styled per step of style_steps (about 5 ms)
IMAGE_SCHEME = "help-image"  # the resource URL of a fitted image; its link is "image:<file>"
_CAPTION = QTextFormat.Property.UserProperty + 1  # a block holding an image's caption
_CODE = QTextFormat.Property.UserProperty + 2  # a code block, before it gets its frame
_LIST_DONE = QTextFormat.Property.UserProperty + 3  # a list already styled
_QT_WEIGHT = {400: QFont.Weight.Normal, 500: QFont.Weight.Medium, 600: QFont.Weight.DemiBold}
# A table cell that holds a number, with an optional sign or comparison and a short unit.
_NUMBER = re.compile(r"^[<>≈~±+\-−]?\s*\d[\d,.\s]*(?:[eE][+\-−]?\d+)?\s*(?:[%°]|[A-Za-zµ°/²³·^\-]{1,10})?$")


def _brush(token: str) -> QBrush:
    return QBrush(QColor(TOKENS[token]))


def _char(size: str, weight: str = "regular", mono: bool = False) -> QTextCharFormat:
    font = QFont(MONO_FONT_FAMILY if mono else UI_FONT_FAMILY)
    if mono:
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setFixedPitch(True)
        if hasattr(QFont, "setFeature"):  # Qt 6.7: JetBrains Mono would draw "|-" as one glyph
            for feature in ("calt", "liga"):
                font.setFeature(QFont.Tag(feature), 0)
    font.setPixelSize(SIZE[size])
    font.setWeight(_QT_WEIGHT[WEIGHT[weight]])
    fmt = QTextCharFormat()
    fmt.setFont(font, QTextCharFormat.FontPropertiesInheritanceBehavior.FontPropertiesSpecifiedOnly)
    return fmt


def body_font() -> QFont:
    """The page's base font: Inter at the body size."""
    font = QFont(UI_FONT_FAMILY)
    font.setPixelSize(SIZE["body"])
    return font


def style_document(document: QTextDocument, image: Callable[[str], tuple[QUrl, QSize] | None],
                   captions: list[str] | None = None) -> None:
    """Restyle ``document`` (just made by ``setMarkdown``) in place, at once
    (:func:`style_steps` does it in steps)."""
    for _step in style_steps(document, image, captions):
        pass


def style_steps(document: QTextDocument, image: Callable[[str], tuple[QUrl, QSize] | None],
                captions: list[str] | None = None) -> Iterator[None]:
    """Restyle ``document`` (just made by ``setMarkdown``) in place, a few
    milliseconds per step: the caller may run the event loop between two
    steps, and must not change the document meanwhile.

    :param document: the page.
    :param image: for the path of a Markdown image, the resource URL the
        page draws it from and its size in the column (at most the
        column wide), or None to leave the image as it is. The caller adds
        the resource, at the screen's pixel ratio, when it is decoded.
    :param captions: the images' alternative texts, in order: each is set
        under its image as a caption.
    """
    document.setUndoRedoEnabled(False)
    document.setDefaultFont(body_font())
    document.setIndentWidth(INDENT)
    document.setDocumentMargin(SPACE["xl"])
    image_blocks = _fit_images(document, image, list(captions or []))
    yield
    yield from _style_blocks(document, image_blocks)
    for table in _tables(document.rootFrame()):
        _style_table(table)
    yield
    _frame_code_blocks(document)


def _fragments(block):
    iterator = block.begin()
    while not iterator.atEnd():
        fragment = iterator.fragment()
        if fragment.isValid():
            yield fragment
        iterator += 1


def _select(document: QTextDocument, start: int, end: int) -> QTextCursor:
    cursor = QTextCursor(document)
    cursor.setPosition(start)
    cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
    return cursor


def _fit_images(document, image, captions: list[str]) -> set[int]:
    """Each image at the size and from the resource ``image`` gives, a link
    to the full-size image, its caption under it. Returns the numbers of
    the blocks that hold an image."""
    found, block_numbers = [], []
    block = document.begin()
    while block.isValid():
        for fragment in _fragments(block):
            if fragment.charFormat().isImageFormat():
                found.append((fragment.position(), fragment.length(), block.position() + block.length() - 1))
                block_numbers.append(block.blockNumber())
        block = block.next()
    for index in reversed(range(len(found))):  # from the end: an inserted caption moves what follows
        position, length, block_end = found[index]
        cursor = _select(document, position, position + length)
        if not cursor.charFormat().isImageFormat():
            continue
        name = cursor.charFormat().toImageFormat().name()
        fitted = image(name)
        if fitted is not None:
            url, size = fitted
            fmt = QTextImageFormat()
            fmt.setName(url.toString())
            fmt.setWidth(size.width())
            fmt.setHeight(size.height())
            fmt.setAnchor(True)
            fmt.setAnchorHref(f"image:{name}")
            fmt.setToolTip("Click to view it full size")
            cursor.setCharFormat(fmt)
        caption = captions[index] if index < len(captions) else ""
        if caption:
            end = QTextCursor(document)
            end.setPosition(block_end)
            block_format = QTextBlockFormat()
            block_format.setProperty(_CAPTION, True)
            end.insertBlock(block_format, QTextCharFormat())
            end.insertText(caption)
    # A caption is a block more before every later image.
    numbers, captioned = set(), 0
    for index, number in enumerate(block_numbers):
        numbers.add(number + captioned)
        captioned += bool(index < len(captions) and captions[index])
    return numbers


def _style_blocks(document, image_blocks: set[int]) -> Iterator[None]:
    block = document.begin()
    while block.isValid():
        if block.blockNumber() % STEP_BLOCKS == STEP_BLOCKS - 1:
            yield
        cursor = QTextCursor(block)
        fmt = block.blockFormat()
        new = QTextBlockFormat()
        level = fmt.headingLevel()
        code = (fmt.hasProperty(QTextFormat.Property.BlockCodeFence)  # fenced
                or fmt.hasProperty(QTextFormat.Property.BlockCodeLanguage)  # indented
                or fmt.nonBreakableLines())
        in_table = cursor.currentTable() is not None
        text_list = block.textList()
        char = None
        size = "small"  # inline code's
        if block.blockNumber() in image_blocks:
            new.setTopMargin(SPACE["xs"])
            new.setBottomMargin(0 if block.next().blockFormat().hasProperty(_CAPTION) else PARAGRAPH_GAP)
            new.setLineHeight(100, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        elif level:
            size, above, below = HEADINGS.get(level, DEEPER_HEADING)
            new.setTopMargin(above if block.previous().isValid() else 0)
            new.setBottomMargin(below)
            new.setLineHeight(LINE_HEIGHT["heading"], QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            char = _char(size, "semibold")
            char.setForeground(_brush("text.primary"))
        elif code:
            new.setProperty(_CODE, True)
            new.setNonBreakableLines(True)
            new.setTopMargin(0)
            new.setBottomMargin(0)
            new.setLineHeight(LINE_HEIGHT["code"], QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            char = _char("small", mono=True)
            char.setForeground(_brush("text.primary"))
        elif fmt.hasProperty(_CAPTION):
            new.setTopMargin(SPACE["xs"])
            new.setBottomMargin(PARAGRAPH_GAP + SPACE["xs"])
            new.setLineHeight(LINE_HEIGHT["table"], QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            char = _char("small")
            char.setForeground(_brush("text.secondary"))
        elif in_table:
            new.setTopMargin(0)
            new.setBottomMargin(0)
            new.setLineHeight(LINE_HEIGHT["table"], QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            char = _char("small", "semibold" if _in_header(cursor) else "regular")
            char.setForeground(_brush("text.secondary" if _in_header(cursor) else "text.primary"))
        else:
            new.setTopMargin(0)
            last_item = text_list is not None and not (block.next().isValid() and block.next().textList())
            new.setBottomMargin(ITEM_GAP if text_list is not None and not last_item else PARAGRAPH_GAP)
            new.setLineHeight(LINE_HEIGHT["body"], QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cursor.mergeBlockFormat(new)
        if char is not None:
            for fragment in list(_fragments(block)):
                _set_char(document, fragment, char)
        if text_list is not None:
            _style_list(text_list)
        for fragment in list(_fragments(block)):
            _style_fragment(document, fragment, code, size)
        block = block.next()


def _set_char(document, fragment, change: QTextCharFormat) -> None:
    """Merge ``change`` into a fragment's format. Qt's import sizes a
    heading by a size adjustment, which the layout applies over any pixel
    size: it is cleared."""
    fmt = fragment.charFormat()
    if fmt.isImageFormat():
        return
    fmt.merge(change)
    fmt.clearProperty(QTextFormat.Property.FontSizeAdjustment)
    _select(document, fragment.position(), fragment.position() + fragment.length()).setCharFormat(fmt)


def _in_header(cursor: QTextCursor) -> bool:
    table = cursor.currentTable()
    return table is not None and table.cellAt(cursor).row() == 0


def _style_list(text_list) -> None:
    """At most :data:`LIST_LEVELS` levels: a deeper list is drawn at the
    last one; a disc on the first level, a circle on the second."""
    fmt = text_list.format()
    if fmt.property(_LIST_DONE):
        return
    new = QTextListFormat(fmt)
    new.setIndent(min(fmt.indent(), LIST_LEVELS))
    if fmt.style() in (QTextListFormat.Style.ListDisc, QTextListFormat.Style.ListCircle,
                       QTextListFormat.Style.ListSquare):
        new.setStyle(QTextListFormat.Style.ListDisc if new.indent() <= 1 else QTextListFormat.Style.ListCircle)
    new.setProperty(_LIST_DONE, True)
    text_list.setFormat(new)


def _style_fragment(document, fragment, in_code_block: bool, size: str) -> None:
    fmt = fragment.charFormat()
    if fmt.isImageFormat():
        return
    change = QTextCharFormat()
    if fmt.fontFixedPitch() and not in_code_block:  # `inline code`
        mono = _char(size, mono=True)
        change.merge(mono)
        change.setBackground(_brush("bg.raised"))
    if fmt.isAnchor() and fmt.anchorHref():
        change.setForeground(_brush("text.link"))
        change.setFontUnderline(True)
    if change.propertyCount():
        _set_char(document, fragment, change)


def _tables(frame):
    for child in frame.childFrames():
        if isinstance(child, QTextTable):
            yield child
        yield from _tables(child)


def _cell_text(table: QTextTable, row: int, column: int) -> str:
    cell = table.cellAt(row, column)
    first, last = cell.firstCursorPosition(), cell.lastCursorPosition()
    return _select(table.document(), first.position(), last.position()).selectedText().strip()


def numeric_columns(table: QTextTable) -> set[int]:
    """The columns whose every filled body cell is a number (with a unit):
    they are right-aligned."""
    columns = set()
    for column in range(table.columns()):
        texts = [_cell_text(table, row, column) for row in range(1, table.rows())]
        filled = [text for text in texts if text and text not in ("-", "–", "—")]
        if filled and all(_NUMBER.match(text) for text in filled):
            columns.add(column)
    return columns


def _style_table(table: QTextTable) -> None:
    """No grid: a header on bg.raised with a line under it, a subtle line
    under each row, numbers right-aligned."""
    fmt = QTextTableFormat(table.format())
    fmt.setBorder(0)
    fmt.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_None)
    fmt.setBorderCollapse(True)
    fmt.setCellSpacing(0)
    fmt.setCellPadding(0)
    fmt.setMargin(0)
    fmt.setTopMargin(SPACE["xs"])
    fmt.setBottomMargin(PARAGRAPH_GAP + SPACE["xs"])
    fmt.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
    fmt.setHeaderRowCount(1)
    table.setFormat(fmt)
    numbers = numeric_columns(table)
    for row in range(table.rows()):
        for column in range(table.columns()):
            cell = table.cellAt(row, column)
            cell_format = QTextTableCellFormat()
            vertical, horizontal = CELL_PADDING
            cell_format.setTopPadding(vertical)
            cell_format.setBottomPadding(vertical)
            cell_format.setLeftPadding(horizontal)
            cell_format.setRightPadding(horizontal)
            cell_format.setBorder(0)
            cell_format.setBottomBorder(1)  # [px]
            cell_format.setBottomBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
            cell_format.setBottomBorderBrush(_brush("border.strong" if row == 0 else "border.subtle"))
            for side in ("Top", "Left", "Right"):
                getattr(cell_format, f"set{side}BorderStyle")(QTextFrameFormat.BorderStyle.BorderStyle_None)
            if row == 0:
                cell_format.setBackground(_brush("bg.raised"))
            cell.setFormat(cell_format)
            if column in numbers:
                block_format = QTextBlockFormat()
                block_format.setAlignment(Qt.AlignmentFlag.AlignRight)
                _select(table.document(), cell.firstPosition(), cell.lastPosition()).mergeBlockFormat(block_format)


def _frame_code_blocks(document) -> None:
    """Each code block (its lines are blocks of their own, one after the
    other) in a frame of its own on bg.raised, with padding."""
    runs: list[list[int]] = []
    block = document.begin()
    previous_code = False
    while block.isValid():
        code = bool(block.blockFormat().property(_CODE))
        if code:
            end = block.position() + block.length() - 1
            if previous_code:
                runs[-1][1] = end
            else:
                runs.append([block.position(), end])
        previous_code = code
        block = block.next()
    for start, end in reversed(runs):
        frame = QTextFrameFormat()
        frame.setBackground(_brush("bg.raised"))
        frame.setPadding(CODE_PADDING)
        frame.setBorder(1)  # [px]
        frame.setBorderBrush(_brush("border.subtle"))
        frame.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
        frame.setMargin(0)
        frame.setBottomMargin(PARAGRAPH_GAP + SPACE["xs"])
        inserted = _select(document, start, end).insertFrame(frame)
        # Qt keeps an empty block before the frame and after it: drawn 1 px high, not a line.
        for block in (document.findBlock(inserted.firstPosition() - 1), document.findBlock(inserted.lastPosition() + 1)):
            if block.isValid() and block.length() == 1:
                _collapse(block)
        line_format = QTextBlockFormat()  # the frame's first line is a new block, without the code's format
        line_format.setNonBreakableLines(True)
        line_format.setTopMargin(0)
        line_format.setBottomMargin(0)
        line_format.setLeftMargin(0)  # a code block in a list item: the frame holds it, its lines line up
        line_format.setIndent(0)
        line_format.setTextIndent(0)
        line_format.setLineHeight(LINE_HEIGHT["code"], QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        _select(document, inserted.firstPosition(), inserted.lastPosition()).mergeBlockFormat(line_format)


def _collapse(block) -> None:
    fmt = QTextBlockFormat()
    fmt.setTopMargin(0)
    fmt.setBottomMargin(0)
    fmt.setLineHeight(1, QTextBlockFormat.LineHeightTypes.FixedHeight.value)  # [px]
    QTextCursor(block).mergeBlockFormat(fmt)


def add_pager(document: QTextDocument, previous: tuple[str, str] | None, following: tuple[str, str] | None) -> None:
    """Links to the previous and the next chapter at the end of the page:
    each ``(href, title)``, or None."""
    if previous is None and following is None:
        return
    cursor = QTextCursor(document)
    cursor.movePosition(QTextCursor.MoveOperation.End)
    fmt = QTextTableFormat()
    fmt.setBorder(0)
    fmt.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_None)
    fmt.setBorderCollapse(True)
    fmt.setCellSpacing(0)
    fmt.setCellPadding(0)
    fmt.setTopMargin(SPACE["xl"])
    fmt.setWidth(QTextLength(QTextLength.Type.PercentageLength, 100))
    table = cursor.insertTable(1, 2, fmt)
    for column, (link, label, align) in enumerate(((previous, "Previous", Qt.AlignmentFlag.AlignLeft),
                                                   (following, "Next", Qt.AlignmentFlag.AlignRight))):
        cell = table.cellAt(0, column)
        cell_format = QTextTableCellFormat()
        cell_format.setTopPadding(SPACE["md"])
        cell_format.setTopBorder(1)  # [px]
        cell_format.setTopBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid)
        cell_format.setTopBorderBrush(_brush("border.subtle"))
        for side in ("Bottom", "Left", "Right"):
            getattr(cell_format, f"set{side}BorderStyle")(QTextFrameFormat.BorderStyle.BorderStyle_None)
        cell.setFormat(cell_format)
        if link is None:
            continue
        inside = cell.firstCursorPosition()
        block_format = QTextBlockFormat()
        block_format.setAlignment(align)
        block_format.setLineHeight(LINE_HEIGHT["table"], QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        inside.setBlockFormat(block_format)
        caption = _char("small")
        caption.setForeground(_brush("text.secondary"))
        inside.insertText(label, caption)
        inside.insertBlock(block_format)
        href, title = link
        anchor = _char("body", "medium")
        anchor.setForeground(_brush("text.link"))
        anchor.setAnchor(True)
        anchor.setAnchorHref(href)
        inside.insertText(("← " if column == 0 else "") + title + (" →" if column == 1 else ""), anchor)


def highlight_format(current: bool) -> QTextCharFormat:
    """A word found by Find: every match on bg.selected, the current one
    on accent.soft."""
    fmt = QTextCharFormat()
    fmt.setBackground(_brush("accent.soft" if current else "bg.selected"))
    fmt.setForeground(_brush("text.primary"))
    return fmt
