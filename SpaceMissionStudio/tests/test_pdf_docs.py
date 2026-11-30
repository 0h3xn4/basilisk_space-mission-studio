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
decision PDF-1) and the ICD's examples.

The PDF tests build the ICD and read it back with poppler (``pdfinfo``,
``pdftotext``). They are skipped when pandoc, Node.js with Playwright or
poppler is missing. The tests of the ICD's text need none of them.
"""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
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
    internal = {source.resolve(): "part-body", (_TOOL / "compliance/docs/ICD_cli.md").resolve(): "annex-b"}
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


# ---- The PDF ---------------------------------------------------------------------------------------

def _tools_missing() -> str:
    for tool in ("pandoc", "node", "pdfinfo", "pdftotext"):
        if shutil.which(tool) is None:
            return f"{tool} is missing"
    probe = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True)
    return "the Node package playwright is missing" if probe.returncode else ""


_MISSING = _tools_missing()
needs_tools = pytest.mark.skipif(bool(_MISSING), reason=f"PDF build tools: {_MISSING}")


@pytest.fixture(scope="module")
def icd_pdf(tmp_path_factory) -> Path:
    if _MISSING:
        pytest.skip(_MISSING)
    return build_pdf_docs.build(build_pdf_docs.DOCUMENTS["icd"], tmp_path_factory.mktemp("pdf"))


def _pages(pdf: Path) -> int:
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", info, re.MULTILINE)[1])


def _text(pdf: Path, page: int | None = None, layout: bool = False) -> str:
    command = ["pdftotext"] + (["-layout"] if layout else [])
    if page:
        command += ["-f", str(page), "-l", str(page)]
    return subprocess.run(command + [str(pdf), "-"], capture_output=True, text=True, check=True).stdout


def _plain(text: str) -> str:
    return " ".join(text.split())


def _contents(pdf: Path) -> list[tuple[str, int]]:
    """The contents' lines: (number and title, page)."""
    entries = []
    for page in range(2, 8):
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
    info = subprocess.run(["pdfinfo", str(icd_pdf)], capture_output=True, text=True, check=True).stdout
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
    line has its named destination."""
    raw = icd_pdf.read_bytes()
    assert b"/Outlines" in raw
    titles = {re.sub(rb"\\(.)", rb"\1", t).decode("latin-1") for t in re.findall(rb"/Title \(((?:[^()\\]|\\.)*)\)", raw)}
    for title in ("Document control", "Contents", "1 Introduction", "5.3.1 Scenario file (ICD-01)",
                  "Annex A Scenario file fields (RD1)", "Annex B Command-line interface (RD5)"):
        assert title in titles
    dests = subprocess.run(["pdfinfo", "-dests", str(icd_pdf)], capture_output=True, text=True, check=True).stdout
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
                          check=True).stdout
    margin = 10 / 25.4 * 72  # [pt]
    outside = []
    for number, page in enumerate(re.findall(r"<page (.*?)</page>", bbox, re.DOTALL), start=1):
        width, height = (float(v) for v in re.match(r'width="([\d.]+)" height="([\d.]+)"', page).groups())
        for x0, y0, x1, y1, word in re.findall(
                r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>', page):
            if float(x0) < margin or float(y0) < margin or float(x1) > width - margin or float(y1) > height - margin:
                outside.append((number, word))
    assert outside == []
