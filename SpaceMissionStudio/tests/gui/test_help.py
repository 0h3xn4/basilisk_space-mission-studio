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
"""The user manual and keyboard shortcuts in the Help menu, offline
(UX/UI guidelines, "help and examples built in")."""

import re
from pathlib import Path

from PySide6.QtCore import QUrl

_TOOL = Path(__file__).resolve().parents[2]


def test_the_bundled_manual_is_the_current_manual():
    """The package copy matches USER_MANUAL.md and its images (run scripts/sync_help.py after edits)."""
    from spacemissionstudio.gui.help_dialog import HELP_DIR

    text = (_TOOL / "USER_MANUAL.md").read_bytes()
    assert (HELP_DIR / "USER_MANUAL.md").read_bytes() == text
    for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text.decode("utf-8")):
        assert (HELP_DIR / image).read_bytes() == (_TOOL / image).read_bytes(), image


def test_the_bundled_model_pages_are_the_current_pages():
    """The package holds a copy of each page of docs/models/, for the Trace
    panel's Open model page (run scripts/sync_help.py after edits)."""
    from spacemissionstudio.gui.help_dialog import MODELS

    pages = sorted(page.name for page in (_TOOL / "docs" / "models").glob("*.md"))
    assert pages and sorted(page.name for page in MODELS.glob("*.md")) == pages
    for name in pages:
        assert (MODELS / name).read_bytes() == (_TOOL / "docs" / "models" / name).read_bytes(), name


def test_the_other_bundled_pages_are_the_current_pages():
    """The same for the two pages of Help › Disclaimer and Sources (CRD-6) and the how-tos that Run › Run opens."""
    from spacemissionstudio.gui.help_dialog import HELP_DIR

    for name in ("docs/disclaimer.md", "docs/sources.md", "docs/user-manual/ground-link.md", "docs/user-manual/cfs.md"):
        assert (HELP_DIR / name).read_bytes() == (_TOOL / name).read_bytes(), name


def test_each_picture_of_a_bundled_page_is_in_the_package():
    """The app has the pictures of the how-tos that it opens, not only
    those of the manual: a page without its picture shows an empty box."""
    from spacemissionstudio.gui.help_dialog import HELP_DIR

    shown = [(page, link) for page in HELP_DIR.rglob("*.md")
             for link in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", page.read_text(encoding="utf-8"))
             if not link.startswith(("http://", "https://"))]
    assert any(page.name != "USER_MANUAL.md" for page, _link in shown)
    assert [f"{page.name}: {link}" for page, link in shown if not (page.parent / link).is_file()] == []


def test_a_link_to_another_model_page_opens_it(qtbot):
    """On a model page, a link to another bundled page opens that page."""
    from spacemissionstudio.gui.help_dialog import MODELS, ManualDialog

    dialog = ManualDialog(manual=MODELS / "README.md", title="Model page")
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("lifetime.md"))
    assert dialog.path == MODELS / "lifetime.md"


def test_every_contents_link_of_the_manual_finds_its_section(qtbot):
    """Each in-manual link (the table of contents) jumps to a heading."""
    from spacemissionstudio.gui.help_dialog import ManualDialog

    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    text = (_TOOL / "USER_MANUAL.md").read_text(encoding="utf-8")
    anchors = re.findall(r"\]\(#([^)]+)\)", text)
    assert anchors
    for anchor in anchors:
        assert dialog.show_section(anchor), anchor


def test_links_to_other_sites_are_not_opened(qtbot, monkeypatch):
    """The dialog shows the address instead of opening a browser."""
    from PySide6.QtGui import QDesktopServices

    from spacemissionstudio.gui.help_dialog import ManualDialog

    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("https://example.org/page"))
    assert opened == []
    assert "not opened" in dialog.link_note.text() and "example.org" in dialog.link_note.text()


def test_help_offers_the_manual_on_f1_and_the_shortcuts(qtbot):
    """F1, and the rail's Help button, open the manual; the shortcut list
    includes Run (Ctrl+R)."""
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.manual_action.shortcut().toString() == "F1"
    assert window.shell.areas["help"].action is window.manual_action
    window.on_keyboard_shortcuts()
    table = window.settings_page.shortcuts_table
    shortcuts = {table.cell(r, 2) for r in range(table.row_count())}
    assert "Ctrl+R" in shortcuts and "F1" in shortcuts


def test_how_spacemissionstudio_computes_opens_its_page_with_links_to_the_models(qtbot, monkeypatch, tmp_path):
    """Help › How SpaceMissionStudio Computes (TR-R1a-26) opens its help
    page: the scenario, the build, the run and the results, each with
    links to the model pages, every link to a page that is bundled."""
    import re

    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.help_dialog import model_page
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.commands["help.how_computes"].action.trigger()
    dialog = window._model_dialog
    assert dialog is not None and dialog.windowTitle() == "How SpaceMissionStudio computes"
    from spacemissionstudio.engine.equations import HOW_COMPUTES_DOCS

    path, _anchor = model_page(HOW_COMPUTES_DOCS)
    text = path.read_text(encoding="utf-8")
    for heading in ("## 1. The scenario", "## 2. The build", "## 3. The run", "## 4. The results"):
        assert heading in text
    links = re.findall(r"\]\(([\w-]+\.md)\)", text)
    assert len(links) >= 10 and all(model_page(f"docs/models/{link}") is not None for link in links)


# ---- the help window's redesign (2026-12-09): chapters, contents, search, the reading column ----

def _manual_text() -> str:
    return (_TOOL / "USER_MANUAL.md").read_text(encoding="utf-8")


def _shown(qtbot, width=1280, height=820):
    """The manual's window, shown at a laptop window's size [px]."""
    from spacemissionstudio.gui.help_dialog import ManualDialog

    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    dialog.resize(width, height)
    with qtbot.waitActive(dialog):
        dialog.show()
        dialog.activateWindow()
    return dialog


def test_the_manual_splits_into_its_chapters_and_sections():
    """One page per "## N." chapter (the introduction first; the manual's
    own Contents left out), each "###" heading a section of its chapter;
    a heading inside a code block is no heading."""
    from spacemissionstudio.gui.help_dialog import heading_slug, split_chapters

    text = _manual_text()
    chapters = split_chapters(text)
    expected = [m.group(1) for m in re.finditer(r"^## (\d+\..+?)\s*$", text, re.MULTILINE)]
    assert [chapter.title for chapter in chapters[1:]] == expected
    assert "contents" not in [chapter.slug for chapter in chapters]
    sections = [m.group(1) for m in re.finditer(r"^### (.+?)\s*$", text, re.MULTILINE)]
    assert [s.title for chapter in chapters for s in chapter.sections if s.level == 3] == sections
    assert all(chapter.slug == heading_slug(chapter.title) for chapter in chapters)
    fenced = split_chapters("## 1. One\n\ntext\n\n```\n## not a chapter\n```\n\n## 2. Two\n\nmore\n")
    assert [chapter.title for chapter in fenced] == ["1. One", "2. Two"]


def test_one_chapter_at_a_time_with_its_sections_in_the_contents(qtbot):
    """The contents list each chapter with its sections; choosing a section
    shows that chapter alone, the section at the top, highlighted."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.help_dialog import heading_slug

    dialog = _shown(qtbot)
    assert dialog.contents.topLevelItemCount() == len(dialog.chapters)
    row = next(i for i, chapter in enumerate(dialog.chapters) if len(chapter.sections) >= 2)
    item = dialog.contents.topLevelItem(row).child(1)
    dialog.contents.itemClicked.emit(item, 0)
    _index, slug = item.data(0, Qt.ItemDataRole.UserRole)
    assert dialog.current == row
    page = dialog.browser.document().toPlainText()
    assert dialog.chapters[row].title in page
    assert dialog.chapters[row + 1].title not in page.split("Next")[0]  # only the pager names the next one
    assert heading_slug(dialog.browser.textCursor().block().text()) == slug
    qtbot.waitUntil(lambda: dialog.contents.currentItem() is item)
    assert dialog.chapter_label.text() == dialog.chapters[row].title


def test_the_reading_column_is_centred_and_never_wider_than_its_measure(app_look, qtbot, monkeypatch):
    """At a wide window the page keeps READING_WIDTH_PX and sits in the
    middle of the space beside the contents; at a narrow one it fills it."""
    from PySide6.QtCore import QRect

    from spacemissionstudio.gui.theme import READING_WIDTH_PX, SPACE, dialogs

    # A screen the 1600 px window fits on: a dialog is kept within the screen (audit 2026-12 VC-02), and the
    # offscreen screen is 800 px wide.
    monkeypatch.setattr(dialogs, "available", lambda _widget: QRect(0, 0, 1920, 1080))
    dialog = _shown(qtbot, 1600)
    root = dialog.browser.document().rootFrame().frameFormat()
    width = dialog.browser.viewport().width()
    assert root.leftMargin() == root.rightMargin() == (width - READING_WIDTH_PX) // 2
    dialog.resize(700, 600)
    qtbot.waitUntil(lambda: dialog.browser.viewport().width() < READING_WIDTH_PX)
    assert dialog.browser.document().rootFrame().frameFormat().leftMargin() == SPACE["xl"]


def _blocks(document):
    block = document.begin()
    while block.isValid():
        yield block
        block = block.next()


def test_the_page_is_styled_from_the_theme(app_look, qtbot):
    """Inter 13 px body at 150 % line height with space under each
    paragraph; headings 22/18 px semibold with space above; tables without
    a grid (a header on bg.raised, a line under each row, numbers
    right-aligned); code in a frame on bg.raised; lists at most two
    levels; images at most the column wide."""
    from PySide6.QtGui import QTextBlockFormat, QTextFrameFormat, QTextTable

    from spacemissionstudio.gui.theme import READING_WIDTH_PX, SIZE, TOKENS
    from spacemissionstudio.gui.theme import manual_style

    dialog = _shown(qtbot)
    seen = {"table": 0, "code": 0, "image": 0}
    for index in range(len(dialog.chapters)):
        document = dialog._document(index)
        assert document.defaultFont().family() == "Inter" and document.defaultFont().pixelSize() == SIZE["body"]
        for block in _blocks(document):
            fmt = block.blockFormat()
            if fmt.headingLevel() in (2, 3):
                size = SIZE["display"] if fmt.headingLevel() == 2 else SIZE["page"]
                assert all(f.charFormat().property(0x2009) == size for f in _fragments(block)
                           if not f.charFormat().fontFixedPitch())
                if fmt.headingLevel() == 3:
                    assert fmt.topMargin() == manual_style.HEADINGS[3][1]
            elif block.textList() is not None:
                assert block.textList().format().indent() <= manual_style.LIST_LEVELS
            elif fmt.lineHeightType() == QTextBlockFormat.LineHeightTypes.ProportionalHeight.value \
                    and fmt.lineHeight() == manual_style.LINE_HEIGHT["body"]:
                assert fmt.bottomMargin() == manual_style.PARAGRAPH_GAP
            for fragment in _fragments(block):
                if fragment.charFormat().isImageFormat():
                    seen["image"] += 1
                    assert 0 < fragment.charFormat().toImageFormat().width() <= READING_WIDTH_PX
                    assert fragment.charFormat().anchorHref().startswith("image:")
        for frame in _all_frames(document.rootFrame()):
            fmt = frame.frameFormat()
            if isinstance(frame, QTextTable):
                if frame.rows() > 1 and frame.format().headerRowCount() == 1:
                    seen["table"] += 1
                    assert frame.format().border() == 0 and frame.format().cellSpacing() == 0
                    header, body = frame.cellAt(0, 0).format(), frame.cellAt(1, 0).format().toTableCellFormat()
                    assert header.background().color().name().upper() == TOKENS["bg.raised"]
                    assert body.bottomBorder() == 1 and body.topBorderStyle() == \
                        QTextFrameFormat.BorderStyle.BorderStyle_None
                    assert body.bottomBorderBrush().color().name().upper() == TOKENS["border.subtle"]
            elif fmt.background().color().name().upper() == TOKENS["bg.raised"]:
                seen["code"] += 1
                assert fmt.padding() == manual_style.CODE_PADDING
                assert all(f.charFormat().fontFixedPitch() for b in _blocks_in(frame) for f in _fragments(b))
    assert all(seen.values()), seen


def _fragments(block):
    iterator = block.begin()
    while not iterator.atEnd():
        if iterator.fragment().isValid():
            yield iterator.fragment()
        iterator += 1


def _all_frames(frame):
    for child in frame.childFrames():
        yield child
        yield from _all_frames(child)


def _blocks_in(frame):
    block = frame.firstCursorPosition().block()
    while block.isValid() and block.position() < frame.lastPosition():
        yield block
        block = block.next()


def test_number_columns_are_right_aligned(qtbot):
    """A column whose every value is a number (with or without a unit) is
    right-aligned; a column of words is not."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextDocument

    from spacemissionstudio.gui.theme import manual_style

    document = QTextDocument()
    document.setMarkdown("| Name | Mass | Note |\n|---|---|---|\n| a | 12.5 kg | light |\n| b | 1 200 kg | - |\n")
    manual_style.style_document(document, lambda name: None)
    table = next(_all_frames(document.rootFrame()))
    assert manual_style.numeric_columns(table) == {1}
    assert table.cellAt(1, 1).firstCursorPosition().blockFormat().alignment() & Qt.AlignmentFlag.AlignRight
    assert not table.cellAt(1, 0).firstCursorPosition().blockFormat().alignment() & Qt.AlignmentFlag.AlignRight


def test_every_colour_pair_of_the_page_is_a_checked_contrast_pair():
    """The text and background pairs a help page draws are in
    tokens.CONTRAST_PAIRS (checked for WCAG 2.2 AA in both themes)."""
    from spacemissionstudio.gui.theme import manual_style, tokens

    checked = {(fg, bg) for fg, bg, _ratio in tokens.CONTRAST_PAIRS}
    assert set(manual_style.PAIRS) <= checked
    for mode in tokens.MODES:
        values = tokens.tokens(mode)
        for fg, bg in manual_style.PAIRS:
            assert tokens.contrast(values[fg], values[bg]) >= 4.5, (mode, fg, bg)


def test_a_theme_change_restyles_the_page(qtbot, restored_theme):
    """The page's colours follow a live theme switch: the code frame and a
    table header take the dark tokens, the place read is kept."""
    from spacemissionstudio.gui.theme import TOKENS, apply_theme

    dialog = _shown(qtbot)
    index = next(i for i, chapter in enumerate(dialog.chapters) if "```" in chapter.markdown)
    dialog._navigate(index)
    apply_theme(restored_theme, "dark")
    document = dialog.browser.document()
    backgrounds = {frame.frameFormat().background().color().name().upper() for frame in _all_frames(document.rootFrame())
                   if frame.frameFormat().hasProperty(0x820)}
    assert TOKENS["bg.raised"] in backgrounds and dialog.current == index


def test_the_search_lists_sections_with_their_chapter_and_opens_one(qtbot):
    """Typing in the search field filters the contents by heading and
    lists every section whose text has the words, with its chapter;
    choosing one shows it with the word highlighted (Find in page)."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.help_dialog import search

    dialog = _shown(qtbot)
    hits = search(dialog.chapters, "monte carlo")
    assert hits and all(hit.chapter_title == dialog.chapters[hit.chapter].title for hit in hits)
    assert hits[0].in_title  # a heading with the words first
    dialog.search_field.setText("monte carlo")
    qtbot.waitUntil(lambda: dialog.results.count() == len(hits))
    assert "section" in dialog.results_title.text()
    shown = [dialog.contents.topLevelItem(row) for row in range(dialog.contents.topLevelItemCount())
             if not dialog.contents.topLevelItem(row).isHidden()]
    assert shown and all("monte carlo" in (item.text(0) + " ".join(item.child(i).text(0) for i in
                         range(item.childCount()))).lower() for item in shown)
    item = dialog.results.item(min(2, dialog.results.count() - 1))
    hit = item.data(Qt.ItemDataRole.UserRole)
    dialog.results.itemClicked.emit(item)
    assert dialog.current == hit.chapter
    assert dialog.find_bar.isVisible() and dialog.find_field.text().lower() == "monte"
    assert dialog.browser.extraSelections()
    dialog.search_field.setText("zzqqxx")
    qtbot.waitUntil(lambda: "No section" in dialog.results_title.text())
    assert dialog.results.isHidden()
    dialog.search_field.clear()
    qtbot.waitUntil(lambda: dialog.results_title.isHidden())
    assert all(not dialog.contents.topLevelItem(row).isHidden() for row in range(dialog.contents.topLevelItemCount()))


def test_find_in_page_counts_and_steps_through_the_matches(qtbot):
    """Ctrl+F opens the find bar; Enter goes to the next match and wraps;
    Esc closes the bar and clears the highlights."""
    from PySide6.QtCore import Qt

    dialog = _shown(qtbot)
    dialog.show_section(dialog.chapters[1].slug)
    qtbot.keyClick(dialog.browser, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
    assert dialog.find_bar.isVisible()
    dialog.find_field.setText("the")
    total = len(dialog._matches)
    assert total > 2 and dialog.find_count.text() == f"1 of {total}"
    qtbot.keyClick(dialog.find_field, Qt.Key.Key_Return)
    assert dialog.find_count.text() == f"2 of {total}"
    for _ in range(total - 1):
        dialog._find(1)
    assert dialog.find_count.text() == f"1 of {total}"
    qtbot.keyClick(dialog.find_field, Qt.Key.Key_Escape)
    assert not dialog.find_bar.isVisible() and dialog.browser.extraSelections() == []
    assert dialog.isVisible()


def test_back_forward_and_the_links_to_the_next_chapter(qtbot):
    """Each page ends with links to the previous and the next chapter;
    Back and Forward (Alt+Left, Alt+Right) return to the page and place
    read before."""
    from PySide6.QtCore import QUrl

    dialog = _shown(qtbot)
    assert not dialog.back_button.isEnabled() and not dialog.forward_button.isEnabled()
    text = dialog.browser.document().toPlainText()
    assert "Next" in text and dialog.chapters[1].title in text
    dialog.browser.anchorClicked.emit(QUrl(f"#{dialog.chapters[1].slug}"))
    assert dialog.current == 1 and "Previous" in dialog.browser.document().toPlainText()
    dialog.browser.anchorClicked.emit(QUrl(f"#{dialog.chapters[2].slug}"))
    assert dialog.current == 2 and dialog.back_button.isEnabled()
    dialog.go_back()
    assert dialog.current == 1 and dialog.forward_button.isEnabled()
    dialog.go_back()
    assert dialog.current == 0 and not dialog.back_button.isEnabled()
    dialog.go_forward()
    assert dialog.current == 1


def test_screenshots_are_crisp_and_open_at_full_size(app_look, qtbot, monkeypatch):
    """A screenshot is drawn from pixels at the screen's ratio, decoded in
    a worker; a click on it opens it at full size in a window of its own."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QPixmap, QTextDocument

    from spacemissionstudio.gui import help_dialog

    dialog = _shown(qtbot)
    index = next(i for i, chapter in enumerate(dialog.chapters) if chapter.captions)
    dialog._navigate(index)
    dialog.wait_for_images()
    document = dialog.browser.document()
    fragment = next(f for b in _blocks(document) for f in _fragments(b) if f.charFormat().isImageFormat())
    fmt = fragment.charFormat().toImageFormat()
    image = document.resource(QTextDocument.ResourceType.ImageResource, QUrl(fmt.name()))
    assert isinstance(image, QPixmap) and not image.isNull()  # what Qt's rich text draws (a QImage it does not)
    assert image.width() == round(fmt.width() * dialog.devicePixelRatioF())
    assert image.devicePixelRatio() == dialog.devicePixelRatioF()
    assert dialog.chapters[index].captions[0] in document.toPlainText()  # the caption under it
    opened = []
    monkeypatch.setattr(help_dialog, "show_window", lambda window: opened.append(window))
    dialog.browser.anchorClicked.emit(QUrl(fragment.charFormat().anchorHref()))
    assert opened and isinstance(opened[0], help_dialog.ImageViewer)
    assert opened[0].findChild(help_dialog.QLabel).pixmap().width() > fmt.width() or fmt.width() < 720


def test_a_chapter_is_built_in_short_steps(qtbot):
    """Rule 6 (never freeze): a page is styled in steps
    (manual_style.style_steps), so building the largest chapter in idle
    time never holds the GUI thread for long; the open window builds the
    others meanwhile."""
    from PySide6.QtGui import QTextDocument

    from spacemissionstudio.gui.theme import manual_style

    dialog = _shown(qtbot)
    largest = max(dialog.chapters, key=lambda chapter: chapter.markdown.count("\n"))
    document = QTextDocument()
    document.setMarkdown(largest.markdown)
    steps = sum(1 for _ in manual_style.style_steps(document, lambda name: None))
    assert steps >= document.blockCount() // manual_style.STEP_BLOCKS
    qtbot.waitUntil(lambda: len(dialog._documents) == len(dialog.chapters), timeout=20000)


def test_help_pdf_documents_opens_the_installed_folder_or_says_why_it_is_off(qtbot, monkeypatch, tmp_path):
    """Help › PDF documents (decision PDF-29): off, with the reason in its
    tooltip, where no installer put the PDF editions (a source checkout);
    on, and it opens the folder in the file manager, where one did. It is
    in the Help menu, after How SpaceMissionStudio Computes."""
    from PySide6.QtGui import QDesktopServices

    from spacemissionstudio import pdf_documents
    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.menu_bar import MENUS

    help_menu = dict(MENUS)["&Help"]
    assert help_menu.index("help.pdf_documents") == help_menu.index("help.how_computes") + 1
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    monkeypatch.setattr(pdf_documents, "installed_folder", lambda: None)
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    action = window.commands.action("help.pdf_documents")
    assert not action.isEnabled()
    assert pdf_documents.NOT_INSTALLED in action.toolTip()
    assert window.on_pdf_documents() is False and opened == []

    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "SMS-UM.pdf").write_bytes(b"%PDF-1.7\n")
    monkeypatch.setattr(pdf_documents, "installed_folder", lambda: folder)
    assert window.on_pdf_documents() is True
    assert action.isEnabled() and pdf_documents.NOT_INSTALLED not in action.toolTip()
    assert [Path(url.toLocalFile()) for url in opened] == [folder]


def test_a_long_contents_title_wraps_instead_of_an_ellipsis(app_look, qtbot):
    """A chapter title wider than the contents pane takes a taller row
    (a second line) than a short one; none ends in "..."."""
    dialog = _shown(qtbot)
    contents = dialog.contents
    metrics = contents.fontMetrics()
    width = contents.viewport().width()  # [px]
    items = [contents.topLevelItem(row) for row in range(contents.topLevelItemCount())]
    long = next(item for item in items if metrics.horizontalAdvance(item.text(0)) > width)
    short = min(items, key=lambda item: metrics.horizontalAdvance(item.text(0)))
    assert contents.visualItemRect(long).height() > contents.visualItemRect(short).height()


def test_the_capture_script_shows_headings_of_the_manual(qtbot):
    """scripts/capture_help_window.py opens a chapter and a heading that
    exist in the manual."""
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "scripts" / "capture_help_window.py"
    spec = importlib.util.spec_from_file_location("capture_help_window", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    dialog = _shown(qtbot)
    assert dialog.show_section(script.CHAPTER)
    assert dialog.show_section(script.IMAGE_HEADING)
