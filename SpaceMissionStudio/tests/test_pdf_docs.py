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
"""The PDF editions of the documents (``scripts/build_pdf_docs.py``,
decisions PDF-1, PDF-8, PDF-14 and PDF-20 to PDF-22), the committed
editions in ``docs/pdf``, and the ICD's examples.

The PDF tests build the ICD, the user, reference and developer
documents and the other ECSS documents, and read them back with poppler
(``pdfinfo``, ``pdftotext``, ``pdfimages``). They are skipped when
pandoc, Node.js with Playwright, poppler or qpdf is missing. The tests of
the documents' text, of the builder's parts and of the committed PDFs
need none of them.
"""

import html
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

_TOOL = Path(__file__).resolve().parent.parent
_ICD = _TOOL / "compliance" / "docs" / "ICD.md"
_CLI = _TOOL / "compliance" / "docs" / "ICD_cli.md"


def _builder():
    spec = importlib.util.spec_from_file_location("build_pdf_docs", _TOOL / "scripts" / "build_pdf_docs.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the module up
    spec.loader.exec_module(module)
    return module


build_pdf_docs = _builder()


def _section(text: str, heading: str) -> str:
    """The Markdown of one section, from its heading to the next heading."""
    start = text.index(heading)
    end = re.search(r"^#", text[start + len(heading):], re.MULTILINE)
    return text[start:start + len(heading) + end.start()] if end else text[start:]


def _code_blocks(section: str, language: str) -> list[str]:
    return re.findall(rf"^```{language}\n(.*?)^```", section, re.MULTILINE | re.DOTALL)


# ---- The ICD's text --------------------------------------------------------------------------------

def test_the_icd_lists_every_command_of_the_cli():
    """5.3.2 groups every command of RD5, and no other."""
    text = _ICD.read_text(encoding="utf-8")
    table = _section(text, "#### 5.3.2 Command-line interface (ICD-02)").split("| Group | Commands |")[1]
    table = table.split("\n\n")[0]
    listed = set(re.findall(r"`([a-z][a-z-]+)`", table))
    commands = set(re.findall(r"^## `([a-z-]+)`", _CLI.read_text(encoding="utf-8"), re.MULTILINE))
    assert commands and listed == commands


def test_the_minimal_scenario_example_of_the_icd_is_valid(tmp_path):
    """The JSON example of 5.3.1.1 loads and validates with the app's schema."""
    from spacemissionstudio.schema.scenario import CURRENT_SCHEMA_VERSION, load_scenario

    [example] = _code_blocks(_section(_ICD.read_text(encoding="utf-8"), "##### 5.3.1.1 Key items"), "json")
    path = tmp_path / "example.json"
    path.write_text(example, encoding="utf-8")
    scenario = load_scenario(path)
    scenario.validate()
    assert json.loads(example)["schema_version"] == CURRENT_SCHEMA_VERSION
    assert scenario.spacecraft[0].name == "sat-1"


def test_the_mass_property_examples_of_the_icd_are_read(tmp_path):
    """The JSON and the CSV examples of 5.3.11.3 give the same mass
    properties."""
    from spacemissionstudio.model3d.mass_import import read_mass_properties

    section = _section(_ICD.read_text(encoding="utf-8"), "##### 5.3.11.3 Mass-property files")
    [as_json], [as_csv] = _code_blocks(section, "json"), _code_blocks(section, "csv")
    (tmp_path / "m.json").write_text(as_json, encoding="utf-8")
    (tmp_path / "m.csv").write_text(as_csv, encoding="utf-8")
    from_json, from_csv = read_mass_properties(tmp_path / "m.json")[0], read_mass_properties(tmp_path / "m.csv")[0]
    assert from_json.mass_kg == from_csv.mass_kg == 152.4
    assert from_json.inertia_kg_m2 == from_csv.inertia_kg_m2


def test_the_project_configuration_example_of_the_icd_is_valid(tmp_path):
    """The YAML example of 5.3.1.3 changes one known parameter."""
    from spacemissionstudio.schema.scenario import load_scenario

    text = _ICD.read_text(encoding="utf-8")
    [config] = _code_blocks(_section(text, "##### 5.3.1.3 Project configuration"), "yaml")
    [example] = _code_blocks(_section(text, "##### 5.3.1.1 Key items"), "json")
    (tmp_path / "project.yaml").write_text(config, encoding="utf-8")
    scenario = dict(json.loads(example), config_file="project.yaml")
    (tmp_path / "scenario.json").write_text(json.dumps(scenario), encoding="utf-8")
    loaded = load_scenario(tmp_path / "scenario.json")
    loaded.validate()
    assert loaded.configuration.overrides == {"propellant_budget.cam_count_factor": 5.0}
    assert loaded.configuration.error == ""


# ---- The builder without the tools -----------------------------------------------------------------

def test_the_source_is_split_into_front_lines_change_record_and_body():
    """The ICD's front lines and change record go to the document control
    page; the body starts at section 1."""
    source = build_pdf_docs.read_source(_ICD)
    assert (source.doc_id, source.issue, source.status, source.date) == ("SMS-ICD", "1", "draft", "2026-10-08")
    assert source.drd == "ECSS-E-ST-40C Annex E"
    assert source.front.startswith("**Status:**")
    assert source.change_record.count("\n| 2.") >= 20
    assert source.body.startswith("## 1 Introduction")
    assert "## Change record" not in source.body


def test_links_to_other_documents_go_to_github_and_links_inside_stay_internal():
    """A link to a file of the PDF becomes an anchor; a link to another
    document becomes its page on GitHub; an image becomes a local file."""
    source = _TOOL / "compliance" / "docs" / "ICD.md"
    internal = {source.resolve(): ("part-body", ""),
                (_TOOL / "compliance/docs/ICD_cli.md").resolve(): ("annex-b", "annex-b-")}
    page = ('<a href="ICD_cli.md">B</a> <a href="SRS.md#x">S</a> <a href="#y">Y</a> '
            '<a href="https://example.org/">E</a> <img src="../../docs/images/app_icon.png">')
    out = build_pdf_docs.rewrite_links(page, source, internal)
    assert '<a href="#annex-b">B</a>' in out
    assert (f'<a href="{build_pdf_docs.GITHUB_BLOB}SpaceMissionStudio/compliance/docs/SRS.md#x">S</a>'
            in out)
    assert '<a href="#y">Y</a>' in out and 'href="https://example.org/"' in out
    assert 'src="file://' in out
    with pytest.raises(build_pdf_docs.BuildError):
        build_pdf_docs.rewrite_links('<img src="https://example.org/a.png">', source, internal)


def test_headings_keep_their_own_number_and_lose_the_drd_marker():
    """A heading's own number is not numbered again, and its DRD marker
    becomes a tag that is not part of the bookmark."""
    out, headings = build_pdf_docs.mark_headings('<h2 id="a">5.3 Interface design (E.2.1&lt;5.3&gt;)</h2>')
    assert headings[0].number == "5.3" and headings[0].text == "Interface design"
    assert '<span class="drd" aria-hidden="true">E.2.1&lt;5.3&gt;</span>' in out
    assert '<span class="num">5.3</span> Interface design' in out


def test_a_bundle_chapter_numbers_its_sections_and_keeps_the_files_own_numbers():
    """In a bundle, the chapter number goes before the file's own section
    numbers; a file without numbers gets them for its "##" sections only,
    and an overview without a number numbers nothing."""
    plain = '<h1 id="t">Run a template</h1><h2 id="a">Open it</h2><h3 id="b">Detail</h3><h2 id="c">Run it</h2>'
    _out, headings = build_pdf_docs.mark_headings(plain, "3", auto=1)
    assert [h.number for h in headings] == ["3", "3.1", "", "3.2"]
    own = '<h1 id="t">Guide</h1><h2 id="a">1. Prepare</h2><h2 id="b">2. Test</h2><h3 id="c">2.1 Fast</h3>'
    _out, headings = build_pdf_docs.mark_headings(own, "1", auto=1)
    assert [(h.number, h.text) for h in headings] == [("1", "Guide"), ("1.1", "Prepare"), ("1.2", "Test"),
                                                     ("1.2.1", "Fast")]
    _out, headings = build_pdf_docs.mark_headings(plain, "", auto=1)
    assert [h.number for h in headings] == ["", "", "", ""]


def test_the_web_page_only_parts_are_left_out_of_the_print():
    """The file's own contents and its closing "Next:" links are not
    printed; a "Next:" in the text stays."""
    text = ("# T\n\nIntro.\n\n## Contents\n\n- [A](#a)\n- [B](#b)\n\n## A\n\nSee **Next:** below.\n\n"
            "**Contents**\n\n1. [x](#x)\n2. [y](#y)\n\n## B\n\nText.\n\n---\n\n**Next:** [B](b.md) ·\n[C](c.md)\n")
    out = build_pdf_docs.printable(text)
    assert "## Contents" not in out and "**Contents**" not in out and "[x](#x)" not in out
    assert "See **Next:** below." in out and "## B\n\nText." in out
    assert out.endswith("Text.\n")


def test_an_image_alone_in_its_paragraph_is_a_numbered_figure():
    """The alternative text is the caption; an image inside a sentence is
    not a figure."""
    page = ('<p><img src="a.png" alt="the Home page" /></p><p>Text <img src="b.png" alt="icon" /> here.</p>'
            '<p><img src="c.png" alt="The plot." /></p>')
    out, count = build_pdf_docs.make_figures(page)
    assert count == 2
    assert '<span class="label">Figure 1.</span> The Home page.</figcaption>' in out
    assert '<span class="label">Figure 2.</span> The plot.</figcaption>' in out
    assert "<p>Text <img" in out


def test_a_link_inside_a_chapter_goes_to_that_chapter():
    """A link to a heading of the same file gets the file's prefix; a link
    to another file of the bundle goes to that chapter; an internal link
    without a target stops the build."""
    source = _TOOL / "docs" / "user-manual" / "run-a-template.md"
    internal = {source.resolve(): ("chapter-2", "c2-"),
                (_TOOL / "docs/user-manual/read-the-results.md").resolve(): ("chapter-5", "c5-")}
    page = '<a href="#steps">S</a> <a href="read-the-results.md">R</a> <a href="read-the-results.md#plots">P</a>'
    out = build_pdf_docs.rewrite_links(page, source, internal, "c2-")
    assert '<a href="#c2-steps">S</a> <a href="#chapter-5">R</a> <a href="#c5-plots">P</a>' == out
    assert build_pdf_docs.missing_targets('<h2 id="c2-steps">S</h2>' + out) == ["c5-plots", "chapter-5"]


def test_each_document_names_files_that_exist_once():
    """Every source of every PDF exists, and no file is in two PDFs (the
    io-formats page is its own PDF, not in the Reference Guide)."""
    seen = {}
    for key, document in build_pdf_docs.DOCUMENTS.items():
        for source in document.sources:
            assert (_TOOL / source).is_file(), source
            assert source not in seen, f"{source} is in {seen.get(source)} and {key}"
            seen[source] = key
    assert seen["docs/reference/io-formats.md"] == "io-formats"


def test_each_page_of_the_document_folders_is_in_a_pdf_or_left_out_with_a_reason():
    """A new page of the user, model, reference or developer folders goes
    into a PDF or into ``LEFT_OUT``, so that none is forgotten."""
    printed = {s for document in build_pdf_docs.DOCUMENTS.values() for s in document.sources}
    for folder in ("docs/user-manual", "docs/models", "docs/reference", "docs/developer"):
        for page in sorted((_TOOL / folder).glob("*.md")):
            name = page.relative_to(_TOOL).as_posix()
            assert (name in printed) != (name in build_pdf_docs.LEFT_OUT), name


# ---- The PDF ---------------------------------------------------------------------------------------

def _tools_missing() -> str:
    for tool in ("pandoc", "node", "pdfinfo", "pdftotext", "qpdf"):
        if shutil.which(tool) is None:
            return f"{tool} is missing"
    probe = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, timeout=600)
    return "the Node package playwright is missing" if probe.returncode else ""


_MISSING = _tools_missing()
needs_tools = pytest.mark.skipif(bool(_MISSING), reason=f"PDF build tools: {_MISSING}")


@pytest.fixture(scope="module")
def icd_pdf(tmp_path_factory) -> Path:
    if _MISSING:
        pytest.skip(_MISSING)
    return build_pdf_docs.build(build_pdf_docs.DOCUMENTS["icd"], tmp_path_factory.mktemp("pdf"))


def _pages(pdf: Path) -> int:
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True, timeout=600).stdout
    return int(re.search(r"^Pages:\s+(\d+)", info, re.MULTILINE)[1])


def _text(pdf: Path, page: int | None = None, layout: bool = False) -> str:
    command = ["pdftotext"] + (["-layout"] if layout else [])
    if page:
        command += ["-f", str(page), "-l", str(page)]
    return subprocess.run(command + [str(pdf), "-"], capture_output=True, text=True, check=True, timeout=600).stdout


def _plain(text: str) -> str:
    return " ".join(text.split())


def _contents(pdf: Path) -> list[tuple[str, int]]:
    """The contents' lines: (number and title, page). The contents start
    after the change record, which grows by a row with each release."""
    entries = []
    for page in range(2, _pages(pdf) + 1):
        text = _text(pdf, page, layout=True)
        if "Contents" not in text and not entries:
            continue
        lines = [re.match(r"^\s*(\S.*?\S)\s{2,}(\d+)\s*$", line) for line in text.splitlines()]
        found = [(_plain(m[1]), int(m[2])) for m in lines if m and "Page " not in m[0]]
        if entries and not found:
            break
        entries += found
        if "Annex B" in text:
            break
    return entries


@needs_tools
def test_the_pdf_opens_and_is_a4(icd_pdf):
    """poppler opens the PDF: A4, more than 20 pages, the title in its metadata."""
    info = subprocess.run(["pdfinfo", str(icd_pdf)], capture_output=True, text=True, check=True, timeout=600).stdout
    assert "A4" in info and _pages(icd_pdf) > 20
    assert "Interface Control Document" in info


@needs_tools
def test_the_cover_names_the_document_its_issue_and_version(icd_pdf):
    """Page 1: title, ID, issue, date, software version and DRD; no page
    number."""
    cover = _plain(_text(icd_pdf, 1))
    version = build_pdf_docs.software_version()
    for item in ("SpaceMissionStudio", "Interface Control Document", "SMS-ICD", "1 (draft)", "2026-10-08",
                 version, "ECSS-E-ST-40C Annex E"):
        assert item in cover
    assert "Page 1 of" not in cover


@needs_tools
def test_the_document_control_page_has_the_commit_and_the_change_record(icd_pdf):
    """Page 2: the document control page, with the commit and the change record."""
    control = _plain(_text(icd_pdf, 2))
    assert "Document control" in control and "Built from commit" in control
    assert "Change record" in control and "2.1.0" in control


@needs_tools
def test_every_page_after_the_cover_says_page_x_of_y(icd_pdf):
    """Each page but the cover has the running header and the footer with
    "Page X of Y"."""
    total = _pages(icd_pdf)
    for page in range(2, total + 1):
        text = _plain(_text(icd_pdf, page))
        assert f"Page {page} of {total}" in text
        assert "SMS-ICD" in text and "Interface Control Document (ICD)" in text


@needs_tools
def test_the_contents_page_numbers_are_the_pages_of_the_headings(icd_pdf):
    """Every line of the contents names a page that holds that heading."""
    entries = _contents(icd_pdf)
    titles = [title for title, _page in entries]
    assert "1 Introduction" in titles and "7 Traceability" in titles
    assert any(title.startswith("Annex A") for title in titles) and any(t.startswith("Annex B") for t in titles)
    for title, page in entries:
        assert title in _plain(_text(icd_pdf, page, layout=True)), f"{title!r} is not on page {page}"
    pages = [page for _title, page in entries]
    assert pages == sorted(pages)


@needs_tools
def test_the_pdf_has_bookmarks_and_internal_links(icd_pdf):
    """The outline holds the main headings and the annexes; every contents
    line has its named destination. The objects are read from the
    compressed object streams too, where qpdf puts them (decision PDF-20)."""
    assert b"/Outlines" in _pdf_objects(icd_pdf)
    titles = _outline_titles(icd_pdf)
    for title in ("Document control", "Contents", "1 Introduction", "5.3.1 Scenario file (ICD-01)",
                  "Annex A Scenario file fields (RD1)", "Annex B Command-line interface (RD5)"):
        assert title in titles
    dests = subprocess.run(["pdfinfo", "-dests", str(icd_pdf)], capture_output=True, text=True, check=True,
                           timeout=600).stdout
    assert len(_contents(icd_pdf)) <= len(dests.splitlines())


@needs_tools
def test_every_section_of_the_icd_is_in_the_pdf(icd_pdf):
    """Each heading of ICD.md, with its own number, and each class and
    command of the annexes, on the pages after the contents."""
    first = dict(_contents(icd_pdf))["1 Introduction"]
    text = _plain(" ".join(_text(icd_pdf, page, layout=True) for page in range(first, _pages(icd_pdf) + 1)))
    for line in _ICD.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^#{2,6} (.+?)(?: \([A-Z]\.2\.1<[0-9.]+>\))?$", line)
        if match and match[1] != "Change record":  # on the document control page (its own test)
            assert _plain(match[1].replace("`", "")) in text
    for annex in ("ICD_scenario_fields.md", "ICD_cli.md"):
        for heading in re.findall(r"^## (.+)$", (_ICD.parent / annex).read_text(encoding="utf-8"), re.MULTILINE):
            assert heading.replace("`", "") in text


@needs_tools
def test_no_text_is_outside_the_page(icd_pdf):
    """Every word lies at least 10 mm inside the page edge: no table or
    code block runs past the margins."""
    bbox = subprocess.run(["pdftotext", "-bbox", str(icd_pdf), "-"], capture_output=True, text=True,
                          check=True, timeout=600).stdout
    margin = 10 / 25.4 * 72  # [pt]
    outside = []
    for number, page in enumerate(re.findall(r"<page (.*?)</page>", bbox, re.DOTALL), start=1):
        width, height = (float(v) for v in re.match(r'width="([\d.]+)" height="([\d.]+)"', page).groups())
        for x0, y0, x1, y1, word in re.findall(
                r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>', page):
            if float(x0) < margin or float(y0) < margin or float(x1) > width - margin or float(y1) > height - margin:
                outside.append((number, word))
    assert outside == []


# ---- The other documents (decision PDF-8) ----------------------------------------------------------

_NEW = [key for key, document in build_pdf_docs.DOCUMENTS.items()
        if not document.source.startswith("compliance/docs/")]


def _squeezed(text: str) -> str:
    """The text without white space: a heading or a contents line can wrap
    differently in the PDF."""
    return re.sub(r"\s+", "", text)


def _squeezed_html(text: str) -> str:
    """The same, for a heading's text as HTML."""
    return _squeezed(html.unescape(re.sub(r"<[^>]*>", "", text)))


def _source_headings(document) -> list[str]:
    """Every heading of the document's Markdown files, as the PDF prints it
    (without its own number), outside code blocks."""
    titles = {chapter.source: chapter.title for chapter in document.chapters}
    titles.update({annex.source: annex.title for annex in document.annexes})
    headings = []
    for source in document.sources:
        text = build_pdf_docs.printable((_TOOL / source).read_text(encoding="utf-8"))
        text = re.sub(r"^(```|~~~).*?^\1", "", text, flags=re.MULTILINE | re.DOTALL)
        for level, heading in re.findall(r"^(#{1,6}) (.+?)\s*$", text, re.MULTILINE):
            if len(level) == 1:
                if source == document.source:
                    continue  # the cover's title
                heading = titles.get(source) or heading
            if len(level) == 2 and source == document.source and heading.strip().lower() == "change record":
                continue  # on the document control page
            heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
            heading = re.sub(r"\s*\([A-Z]\.2\.1<[0-9.]+>\)$", "", heading)  # the DRD tag, a separate box
            heading = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", heading.replace("`", "").replace("**", ""))
            headings.append(heading)
    return headings


def _pdf_objects(pdf: Path) -> bytes:
    """The PDF's bytes with its compressed streams added, decompressed: a
    large PDF keeps some outline entries in object streams, and qpdf puts
    them all there (decision PDF-20). qpdf writes ``endstream`` right
    after the data, without a line break."""
    raw = pdf.read_bytes()
    parts = [raw]
    for stream in re.findall(rb"stream\r?\n(.*?)(?:\r?\n)?endstream", raw, re.DOTALL):
        # A stream whose data ends with the byte 0x0A loses it to the
        # optional line break of the pattern: try it with that byte again.
        for data in (stream, stream + b"\n"):
            try:
                parts.append(zlib.decompress(data))
                break
            except zlib.error:
                continue
    return b"\n".join(parts)


def _outline_titles(pdf: Path) -> set[str]:
    raw = _pdf_objects(pdf)
    titles = set()
    for literal in re.findall(rb"/Title \(((?:[^()\\]|\\.)*)\)", raw):
        value = re.sub(rb"\\([0-7]{1,3})", lambda m: bytes([int(m[1], 8)]), literal)
        value = re.sub(rb"\\(.)", rb"\1", value)
        titles.add(value[2:].decode("utf-16-be") if value.startswith(b"\xfe\xff") else value.decode("latin-1"))
    for hexa in re.findall(rb"/Title <([0-9A-Fa-f]+)>", raw):
        value = bytes.fromhex(hexa.decode())
        titles.add(value[2:].decode("utf-16-be") if value.startswith(b"\xfe\xff") else value.decode("latin-1"))
    return titles


def _words_outside(pdf: Path, margin_mm: float = 10) -> list[tuple[int, str]]:
    bbox = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True,
                          check=True, timeout=600).stdout
    margin = margin_mm / 25.4 * 72  # [pt]
    outside = []
    for number, page in enumerate(re.findall(r"<page (.*?)</page>", bbox, re.DOTALL), start=1):
        width, height = (float(v) for v in re.match(r'width="([\d.]+)" height="([\d.]+)"', page).groups())
        for x0, y0, x1, y1, word in re.findall(
                r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>', page):
            if float(x0) < margin or float(y0) < margin or float(x1) > width - margin or float(y1) > height - margin:
                outside.append((number, word))
    return outside


def _check_the_pages(document, built, pages: list[str], header: str) -> None:
    """The checks that every PDF passes after its cover and control page:
    the running header and footer, the contents with the right pages, the
    bookmarks, every heading and image of the sources, the margins. A
    heading's DRD tag (for example "B.2.1<8>") is taken out of the page
    text first: in the layout text it can fall between the words of a
    heading on two lines."""
    pdf = built.path
    pages = [re.sub(r"[A-Z]\.2\.1<[0-9.]+>", "", page) for page in pages]
    total = len(pages)
    contents_page = next(i for i, text in enumerate(pages) if re.search(r"^\s*Contents\s*$", text, re.MULTILINE))
    # The running header and the footer on every page but the cover.
    for number, text in enumerate(pages[1:], start=2):
        plain = _plain(text)
        assert f"Page {number} of {total}" in plain, number
        assert document.doc_id in plain and _squeezed(header) in _squeezed(plain), number

    # The contents: each line with its page, which holds that heading.
    first_body = min(page for _level, _number, _text, page in built.contents)
    toc = _squeezed(" ".join(pages[contents_page:first_body - 1]))
    position = 0
    for _level, number, text, page in built.contents:
        line = _squeezed_html(f"{number} {text} {page}")
        found = toc.find(line, position)
        assert found >= 0, f"contents line {number} {text} ({page}) not found in order"
        position = found + len(line)
        assert _squeezed_html(f"{number} {text}") in _squeezed(pages[page - 1]), f"{text!r} is not on page {page}"
    pages_in_order = [page for *_rest, page in built.contents]
    assert pages_in_order == sorted(pages_in_order)

    # The bookmarks: one for each heading, with its number.
    titles = {_squeezed(title) for title in _outline_titles(pdf)}
    for number, text in built.headings:
        assert _squeezed_html(f"{number} {text}") in titles, f"no bookmark for {number} {text}"

    # Every heading of the sources is in the body.
    body = _squeezed(" ".join(pages[first_body - 1:]))
    for heading in _source_headings(document):
        assert _squeezed(heading) in body, f"heading {heading!r} is not in the PDF"

    # Every image of the sources is a figure with its caption, and is in the PDF.
    images = sum(len(re.findall(r"!\[[^\]]*\]\(", build_pdf_docs.printable(
        (_TOOL / source).read_text(encoding="utf-8")))) for source in document.sources)
    assert built.figures == images
    for figure in range(1, images + 1):
        assert f"Figure{figure}." in body
    listed = subprocess.run(["pdfimages", "-list", str(pdf)], capture_output=True, text=True, check=True,
                            timeout=600).stdout
    placed = [line for line in listed.splitlines()[2:] if line.split()[2] == "image"]
    assert len(placed) == images + 1  # and the icon on the cover

    assert _words_outside(pdf) == []


@needs_tools
@pytest.mark.parametrize("key", _NEW)
def test_the_pdf_edition(key, tmp_path):
    """Each PDF (one test, so that it is built once): the cover, the
    document control page, "Page X of Y", the contents with the right
    pages, the bookmarks, every section and every image of the sources,
    and no text within 10 mm of the page edge."""
    document = build_pdf_docs.DOCUMENTS[key]
    built = build_pdf_docs.build_document(document, tmp_path)
    pdf = built.path
    pages = _text(pdf, layout=True).split("\f")[:-1]
    total = _pages(pdf)
    assert len(pages) == total and total > 5
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True, timeout=600).stdout
    assert "A4" in info and document.title in info

    # The cover: the title, the ID, the version and the audience; no page number.
    cover = _plain(pages[0])
    for item in ("SpaceMissionStudio", document.title, document.doc_id, build_pdf_docs.software_version(),
                 "Audience"):
        assert item in cover, item
    assert "Page 1 of" not in cover

    # The document control page: every source and the commit.
    contents_page = next(i for i, text in enumerate(pages) if re.search(r"^\s*Contents\s*$", text, re.MULTILINE))
    control = _squeezed(" ".join(pages[1:contents_page]))
    assert "Documentcontrol" in control and "Builtfromcommit" in control and "CHANGELOG.md" in control
    for source in document.sources:
        assert _squeezed(f"SpaceMissionStudio/{source}") in control, source

    _check_the_pages(document, built, pages, document.title)


# ---- The other ECSS documents (decisions PDF-14 to PDF-16) -----------------------------------------

_DOCS = _TOOL / "compliance" / "docs"
_ECSS = [key for key, document in build_pdf_docs.DOCUMENTS.items()
         if document.source.startswith("compliance/docs/") and key != "icd"]


def _has_drd(path: Path) -> bool:
    return bool(re.search(r"^DRD: ", path.read_text(encoding="utf-8")[:2000], re.MULTILINE))


def test_every_document_of_the_compliance_folder_is_in_a_pdf_or_left_out_with_a_reason():
    """Each of the 16 documents with a DRD is a PDF of its own, its
    generated parts are annexes, and the three analyses without a DRD
    are in ``LEFT_OUT``."""
    printed = {s for document in build_pdf_docs.DOCUMENTS.values() for s in document.sources}
    mains = {document.source for document in build_pdf_docs.DOCUMENTS.values()}
    drd = [page for page in sorted(_DOCS.glob("*.md")) if _has_drd(page)]
    assert len(drd) == 16 and len(_ECSS) == 15
    for page in sorted(_DOCS.glob("*.md")):
        name = page.relative_to(_TOOL).as_posix()
        assert (name in printed) != (name in build_pdf_docs.LEFT_OUT), name
        assert (name in mains) == _has_drd(page), name
    for key in _ECSS:
        document = build_pdf_docs.DOCUMENTS[key]
        assert document.doc_id == build_pdf_docs.read_source(_TOOL / document.source).doc_id
    annexes = {annex.source for key in ("sdd", "suitp", "svs") for annex in build_pdf_docs.DOCUMENTS[key].annexes}
    assert annexes == {f"compliance/docs/{name}.md" for name in ("SDD_components", "SUITP_test_cases",
                                                                  "SVS_test_cases")}


def test_the_status_is_split_from_the_text_after_it():
    """The status paragraph and its lists go to the document control
    page; the text after them is the "About this document" section."""
    front = "**Status:** draft.\n- one;\n  two.\n\n- three.\n\nThe frames are those of the code.\n\n**SCMP:** a note."
    status, rest = build_pdf_docs.split_status(front)
    assert status == "**Status:** draft.\n- one;\n  two.\n\n- three."
    assert rest == "The frames are those of the code.\n\n**SCMP:** a note."
    assert build_pdf_docs.split_status("Some text.") == ("", "Some text.")
    csd = build_pdf_docs.read_source(_DOCS / "CSD.md")
    assert build_pdf_docs.split_status(csd.front)[1].startswith("The frame definitions are those of")


def test_the_note_of_the_document_line_reads_as_a_sentence():
    """The text after the date ("; release lines updated ...") is the
    control page's note, without its leading semicolon."""
    source = build_pdf_docs.read_source(_DOCS / "SDP.md")
    assert (source.doc_id, source.issue, source.status, source.date) == ("SMS-SDP", "1", "draft", "2026-10-08")
    assert source.note.startswith("Release lines updated 2026-10-14; Python 3.14 only")
    assert build_pdf_docs.read_source(_DOCS / "SRS.md").front.startswith("**Status:** draft")


def test_a_row_with_an_empty_first_cell_continues_the_row_above():
    """The two rows read as one entry: no rule between them."""
    table = ('<table><tr><th>ID</th><th>Text</th></tr><tr class="odd"><td>SRS-F-01</td><td>One.</td></tr>'
             '<tr class="even"><td></td><td>Two.</td></tr><tr><td>SRS-F-02</td><td>Three.</td></tr></table>')
    out = build_pdf_docs.continued_rows(table)
    assert '<tr class="odd has-cont"><td>SRS-F-01</td>' in out
    assert '<tr class="even cont"><td></td><td>Two.</td>' in out
    assert "<tr><td>SRS-F-02</td>" in out


def test_a_fixed_width_table_gives_its_code_no_break_points():
    """A long code span of a table with fixed column widths gets no
    ``<wbr>``: it may break anywhere already, and each break point splits
    it into tagged pieces that made the SUITP pass the size limit
    (decision PDF-30). A table that the browser sizes keeps them."""
    name = "test_the_window_fits_1280_by_720_with_the_pointing_tab"
    row = f"<tr><td><code>{name}</code></td><td>Why.</td><td>-</td><td>unit</td></tr>"
    fixed = ("<table><thead><tr><th>Test case</th><th>Purpose</th><th>Requirements</th><th>Level</th></tr>"
             f"</thead><tbody>{row}{row}</tbody></table>")
    out = build_pdf_docs.shape_blocks(fixed, 8)
    assert "fixed" in re.search(r"<table[^>]*>", out)[0]
    assert f"<code>{name}</code>" in out and "<wbr>" not in out
    sized = fixed.replace("<th>Level</th>", "<th>Kind</th>")
    out = build_pdf_docs.shape_blocks(sized, 8)
    assert "fixed" not in re.search(r"<table[^>]*>", out)[0] and "test_<wbr>the_<wbr>window" in out


def test_dates_and_identifiers_never_break():
    """A date and an identifier stay on one line: the PDF does not break
    them at their hyphens."""
    out = build_pdf_docs.keep_identifiers_whole("<p>Published 2026-11-30, SRS-F-01 and K-45.</p>")
    for item in ("2026-11-30", "SRS-F-01", "K-45"):
        assert f'<span class="id">{item}</span>' in out


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc is missing")
@pytest.mark.parametrize("key", _ECSS)
def test_no_table_of_the_document_falls_apart(key):
    """A blank line inside a table turns its rows into a paragraph of
    cells, on GitHub too (three such lines were in the SRelD's known
    problems)."""
    for source in build_pdf_docs.DOCUMENTS[key].sources:
        page = build_pdf_docs.pandoc((_TOOL / source).read_text(encoding="utf-8"))
        assert "<p>|" not in page, source


def test_the_srs_keeps_each_requirement_with_its_source():
    """Each requirement row of section 5 starts with its identifier and
    ends with its source; the rows below it with an empty first cell hold
    the rest of its text, one sentence each."""
    text = (_DOCS / "SRS.md").read_text(encoding="utf-8")
    section = text[text.index("## 5 Requirements"):text.index("## 6 Validation")]
    rows = [line for line in section.splitlines() if re.match(r"^\| SRS-[A-Z]+-\d+ \|", line)]
    assert len(rows) >= 70
    for row in rows:
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", row)[1:-1]]
        assert cells[1] and (len(cells) < 3 or cells[-1]), row
    assert "|  | The exported project shall include a host harness" in section


def test_the_sreld_change_record_lists_the_record_of_each_release():
    """The change record and section 8 name the same releases, newest
    first, and the status names the newest."""
    source = build_pdf_docs.read_source(_DOCS / "SRelD.md")
    listed = re.findall(r"^\| (\d+\.\d+\.\d+) \|", source.change_record, re.MULTILINE)
    records = source.body[source.body.index("## 8 Release records"):]
    recorded = []
    for heading in re.findall(r"^### Releases? (.+)$", records, re.MULTILINE):
        recorded += re.findall(r"\d+\.\d+\.\d+", heading)
    assert listed == recorded and len(listed) >= 28
    assert f"**{listed[0]}**" in source.front
    key = [tuple(int(n) for n in v.split(".")) for v in listed]
    assert key == sorted(key, reverse=True)


def test_the_csd_describes_each_coordinate_system_of_its_summary():
    """Section 9 has a sub-section for each frame of its summary table,
    with the same six items."""
    text = (_DOCS / "CSD.md").read_text(encoding="utf-8")
    section = text[text.index("## 9 Detailed description"):]
    frames = re.findall(r"^\| (N|P|B|H|L|TEME) \|", section, re.MULTILINE)
    assert frames == ["N", "P", "B", "H", "L", "TEME"]
    for number, frame in enumerate(frames, start=1):
        sub = section[section.index(f"### 9.{number} {frame}: "):]
        sub = sub[:sub.index("\n### ")] if "\n### " in sub else sub
        items = re.findall(r"^\| (Origin|Axes|Epoch and time scale|Realisation|Parent and transformation|Source) \|",
                           sub, re.MULTILINE)
        assert len(items) == 6, frame


@needs_tools
@pytest.mark.parametrize("key", _ECSS)
def test_the_ecss_pdf_edition(key, tmp_path):
    """Each ECSS document's PDF (one test, so that it is built once): the
    cover with its ID, issue, date and DRD; the control page with the
    status, the change record and the commit; then the checks of every
    PDF."""
    document = build_pdf_docs.DOCUMENTS[key]
    source = build_pdf_docs.read_source(_TOOL / document.source)
    built = build_pdf_docs.build_document(document, tmp_path)
    pdf = built.path
    pages = _text(pdf, layout=True).split("\f")[:-1]
    assert len(pages) == _pages(pdf) and len(pages) > 5
    title = build_pdf_docs.display_title(source.title)
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True, timeout=600).stdout
    assert "A4" in info and _squeezed(title) in _squeezed(info)

    cover = _squeezed(pages[0])
    for item in ("SpaceMissionStudio", re.sub(r"\s*\([A-Za-z]+\)$", "", title), source.doc_id,
                 f"{source.issue} ({source.status})" if source.status else source.issue, source.date,
                 build_pdf_docs.software_version(), source.drd):
        assert _squeezed(item) in cover, item
    assert "Page1of" not in cover

    contents_page = next(i for i, text in enumerate(pages) if re.search(r"^\s*Contents\s*$", text, re.MULTILINE))
    control = _squeezed(" ".join(pages[1:contents_page]))
    assert "Documentcontrol" in control and "Builtfromcommit" in control and "Status" in control
    for path in document.sources:
        assert _squeezed(f"SpaceMissionStudio/{path}") in control, path
    if source.change_record:
        first_row = re.findall(r"^\| ([^|-][^|]*?) \|", source.change_record, re.MULTILINE)[1]
        assert "Changerecord" in control and _squeezed(first_row) in control

    _check_the_pages(document, built, pages, title)


# ---- Compression and the committed editions (decisions PDF-20 to PDF-23) ---------------------------

def _released_version() -> str:
    import tomllib

    return tomllib.loads((_TOOL / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def _qt_pdf(pdf: Path):
    """The PDF opened with Qt's own PDF module (part of PySide6): it needs
    no poppler, so the checks of the committed PDFs run in CI too."""
    qtpdf = pytest.importorskip("PySide6.QtPdf")
    document = qtpdf.QPdfDocument()
    assert document.load(str(pdf)) == qtpdf.QPdfDocument.Error.None_, pdf.name
    return document


def test_without_qpdf_the_build_stops_with_a_message_that_names_it(monkeypatch):
    """qpdf is a tool of the developer's machine, like pandoc: the build
    says that it is missing and what it is for."""
    monkeypatch.setattr(build_pdf_docs.shutil, "which", lambda name: None if name == "qpdf" else f"/usr/bin/{name}")
    with pytest.raises(build_pdf_docs.BuildError, match=r"missing: qpdf .*qpdf, which compresses the PDF"):
        build_pdf_docs.check_tools()


@pytest.mark.skipif(shutil.which("qpdf") is None, reason="qpdf is missing")
def test_the_build_refuses_a_pdf_at_the_size_limit(icd_pdf, tmp_path, monkeypatch):
    """A compressed PDF of ``MAX_PDF_KB`` or more stops the build: the
    repository refuses files over 10 000 KiB (decision PDF-20)."""
    assert build_pdf_docs.MAX_PDF_KB == 10_000
    monkeypatch.setattr(build_pdf_docs, "MAX_PDF_KB", icd_pdf.stat().st_size // 1024)
    with pytest.raises(build_pdf_docs.BuildError, match="KiB after compression; the limit is"):
        build_pdf_docs.compress(icd_pdf, tmp_path / "again.pdf")


@needs_tools
def test_the_compressed_pdf_keeps_its_tags_and_passes_qpdf_check(icd_pdf):
    """qpdf's object streams keep the tagged structure (for screen
    readers), and ``qpdf --check`` finds no problem."""
    info = subprocess.run(["pdfinfo", str(icd_pdf)], capture_output=True, text=True, check=True, timeout=600).stdout
    assert re.search(r"^Tagged:\s+yes", info, re.MULTILINE)
    assert b"/Type /ObjStm" in icd_pdf.read_bytes()
    subprocess.run(["qpdf", "--check", str(icd_pdf)], capture_output=True, check=True, timeout=600)


def test_every_pdf_edition_is_committed_and_under_the_size_limit():
    """``docs/pdf`` holds one PDF for each document of the builder, no
    other, each a PDF under the repository's limit of 10 000 KiB
    (decision PDF-21)."""
    expected = {document.output_name for document in build_pdf_docs.DOCUMENTS.values()}
    committed = {path.name for path in build_pdf_docs.COMMITTED.glob("*.pdf")}
    assert committed == expected and len(expected) == 22
    for name in sorted(expected):
        path = build_pdf_docs.COMMITTED / name
        assert path.read_bytes()[:5] == b"%PDF-", name
        assert path.stat().st_size < build_pdf_docs.MAX_PDF_KB * 1024, name


def test_the_committed_pdfs_show_the_version_of_the_release():
    """The cover of each committed PDF shows the version in
    ``pyproject.toml``: a release that steps the version and does not
    rebuild the PDFs fails here (decision PDF-22). The README's table
    lists each PDF with its page count."""
    version = _released_version()
    readme = (build_pdf_docs.COMMITTED / "README.md").read_text(encoding="utf-8")
    rows = {match[1]: int(match[2]) for match in re.finditer(r"^\| \[[^\]]+\]\(([^)]+\.pdf)\) \|[^|]*\| (\d+) \|",
                                                             readme, re.MULTILINE)}
    for document in build_pdf_docs.DOCUMENTS.values():
        pdf = _qt_pdf(build_pdf_docs.COMMITTED / document.output_name)
        cover = _plain(pdf.getAllText(0).text())
        assert f"Software version {version}" in cover, (
            f"{document.output_name} shows another version; rebuild: python scripts/build_pdf_docs.py --all "
            "--out docs/pdf")
        assert document.doc_id in cover, document.output_name
        assert rows.get(document.output_name) == pdf.pageCount(), f"docs/pdf/README.md: {document.output_name}"


def test_a_build_into_docs_pdf_writes_the_page_counts_into_its_readme(tmp_path):
    """Only the Pages column of the rows of the PDFs just built changes; a
    PDF without a row stops the build."""
    index = tmp_path / "README.md"
    index.write_text("| Document | ID | Pages | Contents |\n|---|---|---|---|\n"
                     "| [ICD](SMS-ICD.pdf) | SMS-ICD | 70 | The interfaces. |\n"
                     "| [SRS](SMS-SRS.pdf) | SMS-SRS | 21 | The requirements, 12 of them. |\n", encoding="utf-8")
    build_pdf_docs.record_pages(index, {"SMS-ICD.pdf": 72})
    text = index.read_text(encoding="utf-8")
    assert "| SMS-ICD | 72 | The interfaces. |" in text and "| SMS-SRS | 21 | The requirements, 12" in text
    with pytest.raises(build_pdf_docs.BuildError, match="no row for SMS-UM.pdf"):
        build_pdf_docs.record_pages(index, {"SMS-UM.pdf": 90})


def test_the_style_sheet_has_no_transform():
    """No rule of the PDF style sheet uses ``transform``: Chromium paints a
    transformed element on every page of the PDF, also where it is out of
    sight, and the contents' dotted leaders made the SUITP too large
    (decision PDF-31)."""
    css = (_TOOL / "scripts" / "pdf" / "document.css").read_text(encoding="utf-8")
    rules = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    assert re.findall(r"^\s*transform\s*:.*$", rules, re.MULTILINE) == []
