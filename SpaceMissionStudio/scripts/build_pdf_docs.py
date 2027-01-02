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
"""Build the PDF editions of the documents (decisions PDF-1, PDF-8 and PDF-14).

The pipeline:

1. Markdown to HTML with pandoc (GitHub-flavoured Markdown, tables,
   footnotes). A document is one Markdown file, whose ``##`` sections are
   its chapters, or a bundle of several files in a set order, one chapter
   each (decision PDF-8). The front lines of a file (``DRD:``,
   ``Document:``, ``**Status:**``) and its ``## Change record`` section go
   to the document control page; a document without them takes its cover
   from :data:`DOCUMENTS` (title, subtitle, ID, audience). Annexes follow
   the body: generated files (for the ICD: RD1 and RD5; for the SDD, the
   SUITP and the SVS: RD1), printed as they are, or other documents (for
   the User Manual: Getting started and the others).
2. The page: a cover, a document control page, the contents with page
   numbers, the body and the annexes, styled by ``scripts/pdf/document.css``
   (A4, Inter and JetBrains Mono from the app's bundled fonts, a running
   header and footer with "Page X of Y" from CSS paged media). An image
   alone in its paragraph is a numbered figure with its alternative text
   as the caption.
3. HTML to PDF with Chromium through Playwright
   (``scripts/pdf/render_pdf.js``), with bookmarks from the headings and
   clickable internal links. The build renders twice: the first PDF gives
   the page of each heading (its named destination, read with poppler's
   ``pdfinfo -dests``), the second prints those page numbers in the
   contents. The page-number boxes have a fixed width, so the layout does
   not move; the build checks that the pages are the same.
4. qpdf compresses the PDF (decision PDF-20): Chromium writes the tagged
   structure tree as plain objects, which qpdf puts in compressed object
   streams. The tags stay. ``qpdf --check`` must pass, and the build
   refuses a PDF of :data:`MAX_PDF_KB` or more: the PDFs are committed in
   ``docs/pdf/``, and the repository refuses larger files.

Links to other documents of the repository become links to their page on
GitHub (branch ``develop``); links inside the PDF stay internal, and the
build stops on an internal link without a target. Nothing is fetched from
the network: Chromium may load only ``file:`` and ``data:`` URLs.

Needs pandoc, Node.js with the ``playwright`` package and its Chromium,
poppler's ``pdfinfo`` and qpdf. Usage::

    python scripts/build_pdf_docs.py --doc icd
    python scripts/build_pdf_docs.py --doc srs --doc sreld
    python scripts/build_pdf_docs.py --all [--out DIR] [--keep-html]
    python scripts/build_pdf_docs.py --list

The PDFs go to ``build/pdf/`` (ignored by git) unless ``--out`` says
otherwise. The committed editions are in ``docs/pdf/`` (decision PDF-21);
each release rebuilds them with ``--all --out docs/pdf``, which also
writes their page counts into ``docs/pdf/README.md`` (decision PDF-22).
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

TOOL = Path(__file__).resolve().parent.parent  # the SpaceMissionStudio folder
REPO = TOOL.parent
PDF_DIR = Path(__file__).resolve().parent / "pdf"
FONTS = TOOL / "spacemissionstudio" / "gui" / "assets" / "fonts"
ICON = TOOL / "docs" / "images" / "app_icon.png"
DEFAULT_OUT = TOOL / "build" / "pdf"
COMMITTED = TOOL / "docs" / "pdf"  # the PDF editions in the repository (decision PDF-21)
MAX_PDF_KB = 10_000  # [KiB] a PDF this large or larger is refused: the repository's
# check-added-large-files hook refuses a file over 10 000 KiB
QPDF_OPTIONS = ("--object-streams=generate", "--compress-streams=y", "--recompress-flate",
                "--compression-level=9")
GITHUB_BLOB = "https://github.com/0h3xn4/basilisk_space-mission-studio/blob/develop/"
TAGLINE = "Satellite mission analysis, built on the Basilisk astrodynamics framework"
MAX_PASSES = 4
SHORT_TABLE_ROWS = 9  # a table with this many rows or fewer (header included) ...
SHORT_TABLE_TEXT = 1200  # [characters] ... and this much text or less is kept on one page
BREAK_CODE = 16  # [characters] a longer code span in a table gets break points after its separators
LONG_CODE = 24  # [characters] a code span in a table with a longer part may break anywhere
# Tables whose header is one of these get fixed column widths [%], so that
# the many tables of a generated annex line up.
COLUMN_WIDTHS = {
    ("Field", "Type", "Default", "Unit / note"): (27, 19, 20, 34),
    ("Argument", "Help"): (34, 66),
    ("Test design (file)", "Description", "Cases", "Level", "Needs"): (24, 42, 8, 12, 14),
    ("Test case", "Purpose", "Requirements", "Level"): (33, 40, 15, 12),
    ("#", "Problem", "Effect", "Ref."): (7, 55, 21, 17),  # the SRelD's known problems
}


@dataclass(frozen=True)
class Annex:
    """A document printed as an annex of another."""

    letter: str
    source: str  # relative to the SpaceMissionStudio folder
    title: str
    reference: str = ""  # the document's own name for it, for example "RD1"
    generated: bool = True  # a generated file, printed as it is (with a note that says so)
    toc_depth: int = 1  # heading levels in the contents (1 = the annex title only)
    auto_number: bool = False  # number its "##" sections (A.1, A.2, ...) when it has no numbers of its own


@dataclass(frozen=True)
class Chapter:
    """One Markdown file of a bundle (decision PDF-8)."""

    source: str  # relative to the SpaceMissionStudio folder
    title: str = ""  # replaces the file's own title ("# ...") in the PDF
    numbered: bool = True  # False: an overview before chapter 1, without a number


@dataclass(frozen=True)
class Document:
    """One PDF: its Markdown sources and how to print it.

    ``source`` is one Markdown file, whose ``##`` sections are the
    chapters; ``chapters`` is a bundle of files, one chapter each, in this
    order. A document without ``Document:`` lines takes its cover from
    ``title``, ``subtitle`` and ``audience``."""

    key: str
    doc_id: str
    kind: str  # the line above the title on the cover
    source: str = ""  # relative to the SpaceMissionStudio folder
    chapters: tuple[Chapter, ...] = ()
    title: str = ""
    subtitle: str = ""
    audience: str = ""
    intro_title: str = "About this document"  # the heading of a file's text before its first section
    annexes: tuple[Annex, ...] = ()
    toc_depth: int = 3  # heading levels of the body in the contents (1 = a chapter)
    wide_table_columns: int = 8  # a table with this many columns or more goes on a landscape page
    chapter_pages: bool = False  # each chapter starts on a new page (a bundle's always do)

    @property
    def output_name(self) -> str:
        return f"{self.doc_id}.pdf"

    @property
    def body_sources(self) -> list[str]:
        return [self.source] if self.source else [chapter.source for chapter in self.chapters]

    @property
    def sources(self) -> list[str]:
        """Every Markdown file of the PDF, in order."""
        return self.body_sources + [annex.source for annex in self.annexes]


_USER = "Users of the app: mission analysts, engineers and students"
_DEVELOPER = "Developers and maintainers of SpaceMissionStudio"

DOCUMENTS = {
    "icd": Document(
        key="icd",
        source="compliance/docs/ICD.md",
        doc_id="SMS-ICD",
        kind="Technical specification",
        annexes=(Annex("A", "compliance/docs/ICD_scenario_fields.md", "Scenario file fields", "RD1"),
                 Annex("B", "compliance/docs/ICD_cli.md", "Command-line interface", "RD5")),
        toc_depth=4,
    ),
    "user-manual": Document(
        key="user-manual",
        source="USER_MANUAL.md",
        doc_id="SMS-UM",
        kind="User documentation",
        title="User Manual",
        subtitle="How to use the app, from the first run to each feature",
        audience=_USER,
        intro_title="About this manual",
        toc_depth=2,
        chapter_pages=True,
        annexes=(Annex("A", "docs/getting-started.md", "Getting started", generated=False, toc_depth=2),
                 Annex("B", "docs/troubleshooting.md", "Troubleshooting", generated=False, toc_depth=2,
                       auto_number=True),
                 Annex("C", "docs/faq.md", "Frequently asked questions", generated=False, toc_depth=2,
                       auto_number=True),
                 Annex("D", "docs/tips.md", "Tips", generated=False, toc_depth=2, auto_number=True),
                 Annex("E", "docs/glossary.md", "Glossary", generated=False)),
    ),
    "how-to": Document(
        key="how-to",
        doc_id="SMS-HOWTO",
        kind="User documentation",
        title="How-to Guide",
        subtitle="One task at a time, with the clicks and the commands",
        audience=_USER,
        toc_depth=2,
        chapters=(Chapter("docs/user-manual/README.md", "Find your task", numbered=False),)
        + tuple(Chapter(f"docs/user-manual/{name}.md") for name in (
            "run-a-template", "customize-a-template", "build-your-own-scenario", "satellite-gallery", "read-the-results", "trace-a-number",
            "see-the-pipeline", "step-and-inspect",
            "command-line", "scripts", "project-configuration", "change-history", "project-file", "plugins", "overrides",
            "mission-sequence",
            "orbit-keeping-and-formations", "roe-formation", "optical-navigation", "small-body-navigation",
            "attitude-and-hardware", "3d-model", "idm-cic", "model-analyses", "power-link-and-data", "budgets",
            "thermal", "operations", "monte-carlo", "sweep", "solve", "lifetime-and-budget", "3d-view", "flight-software-and-sil", "flight-software-in-c", "ground-link", "cfs",
            "firmware-in-the-loop", "orbit-files", "reference-data")),
    ),
    "models": Document(
        key="models",
        doc_id="SMS-MMR",
        kind="Reference",
        title="Models and Methods Reference",
        subtitle="How each model calculates: its rules with value, unit and source, and its assumptions",
        audience="Users who check a result, reviewers and developers",
        toc_depth=2,
        chapters=(Chapter("docs/models/README.md", "Overview", numbered=False),)
        + tuple(Chapter(f"docs/models/{name}.md") for name in (
            "how-spacemissionstudio-computes", "propellant-budget", "lifetime", "link-data-and-power",
            "reading-results", "dynamics-run-control",
            "environment-and-data", "orbit-control", "finite-burns", "roe-formation", "flight-software-and-navigation",
            "pre-run-checks", "explain", "monte-carlo-statistics", "model-analyses", "wheel-jitter", "detumble", "arms-and-booms", "docking-and-separation", "contact", "payloads", "payload-camera", "payload-infrared", "payload-radar", "payload-receiver", "payload-occultation", "payload-altimeter", "payload-surveillance", "payload-broadband",
            "ground-link", "cfs",
            "orbit-design", "coverage", "tle-from-a-run", "orbit-knowledge", "sun-outages", "trapped-radiation", "radiation-dose", "reentry", "thermal", "firmware-in-the-loop", "operations", "materials",
            "scenario-limits", "value-marks", "constants")),
    ),
    "reference": Document(
        key="reference",
        doc_id="SMS-REF",
        kind="Reference",
        title="Reference Guide",
        subtitle="The Python API, where each feature is, what the app can do and does not do, "
                 "its network use, data and standards",
        audience="Users, integrators and reviewers",
        toc_depth=2,
        chapters=tuple(Chapter(source) for source in (
            "docs/api.md", "docs/reference/feature-access.md", "docs/reference/capabilities.md",
            "docs/reference/template-coverage.md", "docs/reference/limitations.md", "docs/reference/network.md",
            "docs/reference/data-and-standards.md")),
    ),
    "io-formats": Document(
        key="io-formats",
        source="docs/reference/io-formats.md",
        doc_id="SMS-IOF",
        kind="Reference",
        title="Input and Output Formats",
        subtitle="The files the app reads and writes: a summary for exchange with other tools, "
                 "the companion of the ICD (SMS-ICD)",
        audience="Engineers who exchange files between SpaceMissionStudio and other tools",
        toc_depth=2,
    ),
    "developer": Document(
        key="developer",
        doc_id="SMS-DEV",
        kind="Developer documentation",
        title="Developer Guide",
        subtitle="Set-up, tests, releases, the architecture and the design of the features",
        audience=_DEVELOPER,
        toc_depth=2,
        chapters=(Chapter("docs/developer/README.md", "Set up, test and check"),)
        + tuple(Chapter(f"docs/developer/{name}.md") for name in (
            "architecture", "releasing", "writing-style", "idm-cic-integration", "json-editor",
            "model-analyses-design", "model-analyses-sources", "monte-carlo-plan", "operations-planning-design",
            "thermal-design", "system-budget-phase1-design", "system-budget-merge-design",
            "pointing-error-budget-design", "windows-views-design", "transparency-design",
            "firmware-in-the-loop-design", "upstream-sync")),
    ),
}


def _ecss(key: str, name: str, kind: str, annex: Annex | None = None, **options) -> Document:
    """An ECSS document of ``compliance/docs`` (decision PDF-14): its cover
    comes from its own ``DRD:`` and ``Document:`` lines."""
    return Document(key=key, source=f"compliance/docs/{name}.md", doc_id=f"SMS-{name}", kind=kind,
                    annexes=(annex,) if annex else (), **options)


# The other ECSS documents (phase 2b), in the order of the life cycle: the
# specifications, the design, the plans, the reports and the release.
DOCUMENTS.update({document.key: document for document in (
    _ecss("srs", "SRS", "Technical specification"),
    _ecss("csd", "CSD", "Technical specification"),
    _ecss("sdd", "SDD", "Design document",
          Annex("A", "compliance/docs/SDD_components.md", "Component descriptions", "RD1")),
    _ecss("sum", "SUM", "User documentation"),
    _ecss("sdp", "SDP", "Plan"),
    _ecss("spap", "SPAP", "Plan"),
    _ecss("smp", "SMP", "Plan"),
    _ecss("sverp", "SVerP", "Plan"),
    _ecss("svalp", "SValP", "Plan"),
    _ecss("suitp", "SUITP", "Plan",
          Annex("A", "compliance/docs/SUITP_test_cases.md", "Unit and integration test cases", "RD1")),
    _ecss("svs", "SVS", "Technical specification",
          Annex("A", "compliance/docs/SVS_test_cases.md", "Validation test cases", "RD1")),
    _ecss("svr", "SVR", "Report"),
    _ecss("srf", "SRF", "Report"),
    _ecss("spamr", "SPAMR", "Report"),
    _ecss("sreld", "SRelD", "Release document", toc_depth=2),
)})

# The pages of the folders above that are in no PDF, with the reason (decision PDF-11).
LEFT_OUT = {
    "docs/reference/README.md": "a list of the pages of its folder, for GitHub",
    "docs/reference/validation-details.md": "a table with a line for each comparison and setting, made by a tool, for GitHub",
    **{f"docs/developer/{name}-decisions.md": "a decision log: a record, not a guide"
       for name in ("model-analyses", "operations-planning", "system-budget", "thermal")},
    **{f"docs/developer/{name}-progress.md": "a progress log: a record, not a guide"
       for name in ("model-analyses", "operations-planning", "thermal")},
    **{f"compliance/docs/{name}.md": "an analysis without a DRD, not one of the ECSS documents (decision PDF-14)"
       for name in ("coding_standard", "dependability_safety_analysis", "security_analysis")},
}


class BuildError(RuntimeError):
    """A PDF that cannot be built, with the reason."""


# ---- The source ---------------------------------------------------------------------------------------

@dataclass
class Source:
    """A Markdown document split into what the front pages show and the body."""

    title: str
    drd: str = ""
    doc_id: str = ""
    issue: str = ""
    status: str = ""
    date: str = ""
    note: str = ""
    front: str = ""  # Markdown between the front lines and the first section
    change_record: str = ""  # Markdown of the "## Change record" section, without its heading
    body: str = ""


_DOCUMENT_LINE = re.compile(r"^Document:\s*(?P<id>[A-Z][A-Za-z0-9-]*),\s*issue\s+(?P<issue>[^\s,(]+)"
                            r"(?:\s*\((?P<status>[^)]*)\))?,\s*(?P<date>\d{4}-\d{2}-\d{2})\.?\s*(?P<note>.*)$")


def printable(markdown: str) -> str:
    """The Markdown without what only the web page needs: the file's own
    contents (a ``## Contents`` section or a ``**Contents**`` list; the
    PDF has its own) and the closing "**Next:**" links."""
    markdown = re.sub(r"^## Contents[ \t]*\n.*?(?=^#{1,2} |\Z)", "", markdown, flags=re.MULTILINE | re.DOTALL)
    markdown = re.sub(r"^\*\*Contents\*\*[ \t]*\n\n(?:(?:\d+\.|[-*]) .*\n)+", "", markdown, flags=re.MULTILINE)
    markdown = re.sub(r"(?:^-{3,}[ \t]*\n\s*)?^\*\*Next:\*\*[^\n]*(?:\n[^\n]+)*\s*\Z", "", markdown, flags=re.MULTILINE)
    return markdown.rstrip() + "\n"


def read_source(path: Path) -> Source:
    """Split ``path`` into its title, front lines, change record and body."""
    lines = printable(path.read_text(encoding="utf-8")).splitlines()
    try:
        first = next(i for i, line in enumerate(lines) if line.startswith("# "))
    except StopIteration:
        raise BuildError(f"{path}: no title (a '# ' heading)") from None
    source = Source(title=lines[first][2:].strip())
    try:
        start = next(i for i in range(first + 1, len(lines)) if lines[i].startswith("## "))
    except StopIteration:
        start = len(lines)
    front = []
    for line in lines[first + 1:start]:
        if line.startswith("DRD:"):
            source.drd = line[4:].strip()
        elif match := _DOCUMENT_LINE.match(line):
            source.doc_id, source.issue = match["id"], match["issue"]
            source.status, source.date = match["status"] or "", match["date"]
            source.note = re.sub(r"^[;,]\s*", "", match["note"].strip())
            source.note = source.note[:1].upper() + source.note[1:]
        else:
            front.append(line)
    source.front = re.sub(r"\n-{3,}\s*\Z", "", "\n".join(front).strip()).strip()
    body = lines[start:]
    for i, line in enumerate(body):
        if line.strip().lower() == "## change record":
            end = next((j for j in range(i + 1, len(body)) if body[j].startswith("## ")), len(body))
            source.change_record = "\n".join(body[i + 1:end]).strip()
            body = body[:i] + body[end:]
            break
    source.body = "\n".join(body).strip() + "\n"
    return source


def split_status(front: str) -> tuple[str, str]:
    """The ``**Status:**`` paragraph with the list right after it, and the
    text that follows it (for the "About this document" section)."""
    if not front.startswith("**Status:**"):
        return "", front
    blocks = re.split(r"\n\s*\n", front)
    end = 1
    while end < len(blocks) and re.match(r"^(?:\s|[-*+] |\d+[.)] )", blocks[end]):
        end += 1
    return "\n\n".join(blocks[:end]).strip(), "\n\n".join(blocks[end:]).strip()


def software_version() -> str:
    text = (TOOL / "spacemissionstudio" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    return match.group(1) if match else "unknown"


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(TOOL), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def git_state(paths: list[Path]) -> str:
    """The commit the sources are from: short hash, commit date, and a note
    when the sources have changes that are not committed."""
    try:
        commit = _git("rev-parse", "--short=12", "HEAD")
        date = _git("log", "-1", "--format=%cs")
        changed = _git("status", "--porcelain", "--", *(str(p) for p in paths))
    except (OSError, subprocess.CalledProcessError):
        return "not a git checkout"
    return f"{commit} ({date})" + (", with changes that are not committed" if changed else "")


def sources_date(paths: list[Path]) -> str:
    """The date of the last commit that changed one of the sources."""
    try:
        return _git("log", "-1", "--format=%cs", "--", *(str(p) for p in paths)) or "-"
    except (OSError, subprocess.CalledProcessError):
        return "-"


# ---- Markdown to HTML ---------------------------------------------------------------------------------

def pandoc(markdown: str, *, shift: int = 0, prefix: str = "") -> str:
    """HTML of a Markdown text (GitHub-flavoured, with footnotes)."""
    command = ["pandoc", "--from=gfm+footnotes", "--to=html5", "--wrap=none", "--columns=100000",
               "--no-highlight", f"--shift-heading-level-by={shift}"]
    if prefix:
        command.append(f"--id-prefix={prefix}")
    result = subprocess.run(command, input=markdown, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise BuildError(f"pandoc failed: {result.stderr.strip()}")
    return result.stdout


@dataclass
class Heading:
    level: int  # 1 = a top section of the part
    anchor: str
    number: str
    text: str  # inner HTML without the number and the DRD tag


@dataclass
class Part:
    """The body, a chapter or an annex: its HTML and its headings."""

    anchor: str
    html: str
    headings: list[Heading] = field(default_factory=list)
    toc_depth: int = 1
    path: Path | None = None  # the Markdown file
    prefix: str = ""  # the prefix of its element IDs
    classes: str = "part"


_HEADING = re.compile(r"<h([1-6])((?:\s+[a-z-]+=\"[^\"]*\")*)>(.*?)</h\1>", re.DOTALL)
_DRD_TAG = re.compile(r"\s*\(([A-Z]\.2\.1&lt;[0-9.]+&gt;)\)\s*$")
_SECTION_NUMBER = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+")


def mark_headings(part_html: str, chapter: str | None = None, auto: int = 0) -> tuple[str, list[Heading]]:
    """Put each heading's section number and DRD tag in their own elements;
    return the headings.

    ``chapter`` is None for the body of one Markdown file, whose ``<h1>``
    are its sections; else the number of a chapter or an annex ("" for one
    without a number), whose ``<h1>`` is its title, and which goes before
    the file's own section numbers ("3" and "2.1" give "3.2.1"). ``auto``
    numbers this many levels below the title (``<h1>`` of one file,
    ``<h2>`` of a chapter) when the file has no section numbers of its
    own, and the chapter has a number."""
    headings = []
    own = any(_SECTION_NUMBER.match(match[3].strip()) for match in _HEADING.finditer(part_html))
    first = 1 if chapter is None else 2
    counters: list[int] = []

    def replace(match: re.Match) -> str:
        level, attributes, inner = int(match[1]), match[2], match[3].strip()
        anchor = re.search(r'id="([^"]*)"', attributes)
        drd = ""
        if tag := _DRD_TAG.search(inner):
            drd = f'<span class="drd" aria-hidden="true">{tag[1]}</span>'
            inner = inner[:tag.start()].rstrip()
        number = ""
        if found := _SECTION_NUMBER.match(inner):
            number = f"{chapter}.{found[1]}" if chapter else found[1]
            inner = inner[found.end():]
        elif chapter is not None and level == 1:
            number = chapter
        elif not own and auto and chapter != "" and first <= level < first + auto:
            depth = level - first
            del counters[depth + 1:]
            counters.extend([0] * (depth + 1 - len(counters)))
            counters[depth] += 1
            number = ".".join(([chapter] if chapter else []) + [str(c) for c in counters])
        if anchor:
            headings.append(Heading(level, anchor[1], number, inner))
        label = f'<span class="num">{number}</span> ' if number else ""  # the space: "1 Introduction" in the bookmarks
        return f"<h{level}{attributes}>{drd}{label}{inner}</h{level}>"

    return _HEADING.sub(replace, part_html), headings


def rewrite_links(part_html: str, source: Path, internal: dict[Path, tuple[str, str]], prefix: str = "") -> str:
    """Links to files: to their place in this PDF when they are part of it
    (``internal`` gives the anchor of each file's part and the prefix of its
    element IDs), else to their page on GitHub. A link inside the file gets
    the file's ``prefix``. Images: to local files only."""
    def target(match: re.Match) -> str:
        url = html.unescape(match[2])
        parts = urlsplit(url)
        if url.startswith("#"):
            if not prefix or url[1:].startswith(prefix):  # pandoc gives footnotes the prefix itself
                return match[0]
            return f"{match[1]}#{html.escape(prefix + url[1:])}{match[3]}"
        if parts.scheme or not parts.path:
            return match[0]
        path = (source.parent / parts.path).resolve()
        if path in internal:
            anchor, id_prefix = internal[path]
            if parts.fragment:
                anchor = id_prefix + parts.fragment
            return f'{match[1]}#{html.escape(anchor)}{match[3]}'
        try:
            relative = path.relative_to(REPO).as_posix()
        except ValueError:
            raise BuildError(f"{source}: link outside the repository: {url}") from None
        new = GITHUB_BLOB + relative + (f"#{parts.fragment}" if parts.fragment else "")
        return f"{match[1]}{html.escape(new)}{match[3]}"

    def image(match: re.Match) -> str:
        url = html.unescape(match[2])
        if url.startswith("data:"):
            return match[0]
        if urlsplit(url).scheme:
            raise BuildError(f"{source}: image from the network (the build is offline): {url}")
        path = (source.parent / url).resolve()
        if not path.is_file():
            raise BuildError(f"{source}: image not found: {url}")
        return f"{match[1]}{html.escape(path.as_uri())}{match[3]}"

    part_html = re.sub(r'(<a\b[^>]*?\bhref=")([^"]*)(")', target, part_html)
    return re.sub(r'(<img\b[^>]*?\bsrc=")([^"]*)(")', image, part_html)


_FIGURE = re.compile(r'<p>\s*(<img\b[^>]*?\balt="([^"]*)"[^>]*>)\s*</p>')


def make_figures(page_html: str) -> tuple[str, int]:
    """Each image alone in its paragraph becomes a numbered figure, with its
    alternative text as the caption; return the HTML and the number of
    figures."""
    count = 0

    def figure(match: re.Match) -> str:
        nonlocal count
        count += 1
        caption = match[2].strip()
        caption = caption[:1].upper() + caption[1:]
        if caption and caption[-1] not in ".!?":
            caption += "."
        return (f'<figure id="figure-{count}">{match[1]}<figcaption><span class="label">Figure {count}.</span> '
                f"{caption}</figcaption></figure>")

    return _FIGURE.sub(figure, page_html), count


def shape_blocks(part_html: str, wide_columns: int) -> str:
    """Tables without pandoc's fixed column widths (the browser sizes the
    columns by their content), very wide tables on a landscape page, a
    table without rows as "None.", and short tables and code blocks kept
    on one page.
    A short code span in a table does not break; a long one gets break
    points after its separators,
    and may break anywhere when a part is still long, so that it does not
    widen its column past the page. The tables of :data:`COLUMN_WIDTHS`
    get their fixed widths; their code spans get no break points, as
    they may break anywhere already (each break point splits the span
    into tagged pieces of the structure tree, decision PDF-30). A rule
    just before a heading goes: the heading starts a new section anyway."""
    part_html = re.sub(r"<colgroup>.*?</colgroup>\s*", "", part_html, flags=re.DOTALL)
    part_html = re.sub(r"<hr\s*/?>\s*(?=<h[1-6]\b|\Z)", "", part_html)

    def code(match: re.Match, fixed: bool = False) -> str:
        text = html.unescape(match[1])
        if "<" in match[1]:
            return match[0]
        if len(text) <= BREAK_CODE:
            return f'<code class="nowrap">{match[1]}</code>'
        if fixed:
            return f"<code>{match[1]}</code>"
        inner = re.sub(r"([._/,(=\[])", r"\1<wbr>", match[1])
        long = max(len(piece) for piece in re.split(r"[._/,(=\[]", text)) > LONG_CODE
        return f'<code class="long">{inner}</code>' if long else f"<code>{inner}</code>"

    def table(match: re.Match) -> str:
        rows = len(re.findall(r"<tr\b", match[0]))
        if rows <= 1:
            return '<p class="empty-table">None.</p>'
        head = re.search(r"<tr\b.*?</tr>", match[0], re.DOTALL)
        cells = re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", head[0], re.DOTALL) if head else []
        names = tuple(html.unescape(re.sub(r"<[^>]*>", "", cell)).strip() for cell in cells)
        fixed = names in COLUMN_WIDTHS
        text = re.sub(r"<code>(.*?)</code>", lambda m: code(m, fixed), match[0], flags=re.DOTALL)
        classes, columns = [], ""
        if rows <= SHORT_TABLE_ROWS and len(re.sub(r"<[^>]*>", "", text)) <= SHORT_TABLE_TEXT:
            classes.append("short")
        if fixed:
            classes.append("fixed")
            columns = "<colgroup>" + "".join(f'<col style="width: {width}%">' for width in COLUMN_WIDTHS[names])
            columns += "</colgroup>"
        opening = "<table" + (f' class="{" ".join(classes)}"' if classes else "") + ">" + columns
        text = re.sub(r"<table\b[^>]*>", opening, text, count=1)
        text = continued_rows(text)
        return f'<div class="wide-page">{text}</div>' if len(cells) >= wide_columns else text

    def pre(match: re.Match) -> str:
        lines = match[0].count("\n")
        return match[0].replace("<pre", '<pre class="short"', 1) if lines <= 30 else match[0]

    part_html = re.sub(r"<table\b.*?</table>", table, part_html, flags=re.DOTALL)
    part_html = re.sub(r"<pre\b.*?</pre>", pre, part_html, flags=re.DOTALL)
    return keep_identifiers_whole(part_html)


def continued_rows(table_html: str) -> str:
    """A body row whose first cell is empty continues the row above it (a
    long requirement or list of evidence, one sentence or item per row):
    no rule between them, so that they read as one entry."""
    rows = re.split(r"(?=<tr\b)", table_html)
    empty = [bool(re.match(r"<tr\b[^>]*>\s*<td\b[^>]*>\s*</td>", row)) for row in rows]
    for index, row in enumerate(rows):
        classes = (["cont"] if empty[index] else []) + (["has-cont"] if index + 1 < len(rows) and empty[index + 1]
                                                         else [])
        if classes and row.startswith("<tr"):
            rows[index] = re.sub(r"^<tr\b(?: class=\"([^\"]*)\")?",
                                 lambda m: f'<tr class="{" ".join(filter(None, [m[1], *classes]))}"', row, count=1)
    return "".join(rows)


_IDENTIFIER = re.compile(r"(?<![\w-])([A-Z]{1,6}(?:-[A-Z]{1,3})*-\d{1,3}|\d{4}-\d{2}-\d{2})(?![\w-])")


def keep_identifiers_whole(part_html: str) -> str:
    """Identifiers such as ICD-01, SRS-I-01 and SHA-256, and dates such as
    2026-11-30, never break at their hyphens (text outside tags only)."""
    pieces = re.split(r"(<[^>]+>)", part_html)
    in_pre = False
    for index, piece in enumerate(pieces):
        if piece.startswith("<"):
            in_pre = piece.startswith("<pre") or (in_pre and not piece.startswith("</pre"))
        elif not in_pre:
            pieces[index] = _IDENTIFIER.sub(r'<span class="id">\1</span>', piece)
    return "".join(pieces)


def missing_targets(page_html: str) -> list[str]:
    """The internal links of the page whose target is not an element ID."""
    ids = set(re.findall(r'\bid="([^"]*)"', page_html))
    targets = (html.unescape(t) for t in re.findall(r'\bhref="#([^"]*)"', page_html))
    return sorted({t for t in targets if t not in ids})


# ---- The pages ----------------------------------------------------------------------------------------

def _css_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def font_faces() -> str:
    faces = [("Inter", "inter/Inter-Regular.ttf", 400), ("Inter", "inter/Inter-Medium.ttf", 500),
             ("Inter", "inter/Inter-SemiBold.ttf", 600),
             ("JetBrains Mono", "jetbrains-mono/JetBrainsMono-Regular.ttf", 400),
             ("JetBrains Mono", "jetbrains-mono/JetBrainsMono-Medium.ttf", 500)]
    rules = []
    for family, file, weight in faces:
        path = FONTS / file
        if not path.is_file():
            raise BuildError(f"bundled font missing: {path}")
        rules.append(f'@font-face {{ font-family: "{family}"; font-weight: {weight}; font-style: normal; '
                     f'src: url("{path.as_uri()}") format("truetype"); }}')
    return "\n".join(rules)


def page_style(header: str, footer: str) -> str:
    """The running header and footer (CSS margin boxes); none on the cover."""
    box = 'font-family: "Inter", sans-serif; font-size: 7.5pt; color: #50565F;'
    return f"""@page {{
  @top-left {{ content: {_css_string(header)}; {box} vertical-align: bottom; padding-bottom: 4mm; }}
  @top-right {{ content: "SpaceMissionStudio"; {box} vertical-align: bottom; padding-bottom: 4mm; }}
  @bottom-left {{ content: {_css_string(footer)}; {box} vertical-align: top; padding-top: 4mm; }}
  @bottom-right {{ content: "Page " counter(page) " of " counter(pages); {box} vertical-align: top;
                   padding-top: 4mm; }}
}}
@page cover {{
  @top-left {{ content: none; }} @top-right {{ content: none; }}
  @bottom-left {{ content: none; }} @bottom-right {{ content: none; }}
}}"""


def _row(name: str, value: str) -> str:
    return f"<tr><th>{html.escape(name)}</th><td>{value}</td></tr>"


@dataclass
class Facts:
    """What the cover and the document control page say about the document."""

    title: str
    kind: str
    doc_id: str
    issue: str  # "" for a document without an issue (decision PDF-9)
    status: str
    date: str  # the date of issue, or the date of the sources' last change
    drd: str
    version: str
    built_from: str
    sources: list[str]
    note: str = ""
    subtitle: str = ""
    audience: str = ""

    @property
    def issue_text(self) -> str:
        return self.issue + (f" ({self.status})" if self.status else "")

    @property
    def footer(self) -> str:
        return f"{self.doc_id} · " + (f"Issue {self.issue_text}" if self.issue else f"Version {self.version}")

    def rows(self) -> list[tuple[str, str]]:
        """The facts that the cover and the control page both show."""
        if self.issue:
            rows = [("Document ID", self.doc_id), ("Issue", self.issue_text), ("Date of issue", self.date),
                    ("Software version", self.version)]
            return rows + ([("Follows the DRD", self.drd)] if self.drd else [])
        rows = [("Document ID", self.doc_id), ("Software version", self.version),
                ("Sources last changed", self.date)]
        return rows + ([("Audience", self.audience)] if self.audience else [])


def display_title(title: str) -> str:
    """The title without the leading product name (the cover shows it)."""
    return re.sub(r"^SpaceMissionStudio\s*[:\-–]?\s*", "", title)


def cover_html(facts: Facts) -> str:
    title = display_title(facts.title)
    subtitle = facts.subtitle
    if not subtitle and (match := re.match(r"^(.*?)\s*\(([A-Z]{2,})\)$", title)):
        title, subtitle = match[1], match[2]
    return f"""<section class="cover">
<div class="brand"><img src="{ICON.as_uri()}" alt="">
<div><div class="wordmark">SpaceMissionStudio</div><div class="tagline">{html.escape(TAGLINE)}</div></div></div>
<div class="title-block"><div class="kind">{html.escape(facts.kind)}</div>
<div class="title">{html.escape(title)}</div>
{f'<div class="subtitle">{html.escape(subtitle)}</div>' if subtitle else ''}</div>
<table class="facts"><tbody>{''.join(_row(name, html.escape(value)) for name, value in facts.rows())}</tbody></table>
<div class="notice">Printed from the Markdown source{'s' if len(facts.sources) > 1 else ''} at commit
{html.escape(facts.built_from)}. The source in the repository is the reference.</div>
</section>"""


def control_html(facts: Facts, status: str, change_record: str) -> str:
    sources = "<br>".join(f'<a href="{html.escape(GITHUB_BLOB + s)}"><code>{html.escape(s)}</code></a>'
                          for s in facts.sources)
    rows = [_row("Title", html.escape(display_title(facts.title)))]
    rows += [_row(name, html.escape(value)) for name, value in facts.rows()]
    rows += [_row("Sources" if len(facts.sources) > 1 else "Source", sources),
             _row("Built from commit", html.escape(facts.built_from))]
    if facts.note:
        rows.append(_row("Note", html.escape(facts.note)))
    if not facts.issue:
        changelog = GITHUB_BLOB + "SpaceMissionStudio/CHANGELOG.md"
        rows.append(_row("Changes", "This document changes with the app. The changes of each release are in "
                                    f'<a href="{html.escape(changelog)}">CHANGELOG.md</a>.'))
    text = ['<section class="front"><h1 id="document-control">Document control</h1>',
            f'<table class="kv"><tbody>{"".join(rows)}</tbody></table>']
    if status:
        text += ['<h2 id="document-status">Status</h2>', status]
    if change_record:
        text += ['<h2 id="change-record">Change record</h2>', change_record]
    text.append("</section>")
    return "\n".join(text)


def contents_html(entries: list[tuple[int, str, str, str]], pages: dict[str, int]) -> str:
    """The contents: one line per heading with its page number."""
    items = []
    for level, anchor, number, text in entries:
        page = pages.get(anchor, "")
        items.append(f'<li class="l{level}"><a href="#{html.escape(anchor)}"><span class="n">{number}</span>'
                     f'<span class="t">{text}</span><span class="leader"></span>'
                     f'<span class="p">{page}</span></a></li>')
    return ('<nav class="toc"><h1 id="contents">Contents</h1><ol>' + "\n".join(items) + "</ol></nav>")


# ---- HTML to PDF --------------------------------------------------------------------------------------

def check_tools() -> None:
    missing = [name for name in ("pandoc", "node", "pdfinfo", "qpdf") if shutil.which(name) is None]
    if missing:
        raise BuildError(f"missing: {', '.join(missing)} (pandoc; Node.js with the playwright package; "
                         "poppler-utils for pdfinfo; qpdf, which compresses the PDF)")


def render(page: Path, pdf: Path) -> None:
    result = subprocess.run(["node", str(PDF_DIR / "render_pdf.js"), str(page), str(pdf)],
                            capture_output=True, text=True)
    if result.returncode:
        raise BuildError(result.stderr.strip() or f"render_pdf.js exited with {result.returncode}")


def destinations(pdf: Path) -> dict[str, int]:
    """The page (from 1) of each named destination of the PDF."""
    result = subprocess.run(["pdfinfo", "-dests", str(pdf)], capture_output=True, text=True)
    if result.returncode:
        raise BuildError(f"pdfinfo failed: {result.stderr.strip()}")
    found = {}
    for line in result.stdout.splitlines():
        if match := re.match(r'^\s*(\d+)\s+\[.*\]\s+"(.*)"\s*$', line):
            found[match[2]] = int(match[1])
    return found


def compress(raw: Path, pdf: Path) -> None:
    """Write ``raw`` to ``pdf`` with its objects in compressed object
    streams (decision PDF-20), check the result with ``qpdf --check`` and
    refuse it when it is :data:`MAX_PDF_KB` or larger."""
    result = subprocess.run(["qpdf", *QPDF_OPTIONS, str(raw), str(pdf)], capture_output=True, text=True)
    if result.returncode:
        raise BuildError(f"qpdf failed on {raw.name}: {(result.stderr or result.stdout).strip()}")
    result = subprocess.run(["qpdf", "--check", str(pdf)], capture_output=True, text=True)
    if result.returncode:
        raise BuildError(f"qpdf --check found problems in {pdf.name}: {(result.stderr or result.stdout).strip()}")
    size = pdf.stat().st_size
    if size >= MAX_PDF_KB * 1024:
        raise BuildError(f"{pdf.name} is {size / 1024:,.0f} KiB after compression; the limit is "
                         f"{MAX_PDF_KB:,} KiB, as the repository's check-added-large-files hook refuses "
                         "larger files. Make the document shorter or split it.")


@dataclass
class Built:
    """A built PDF and what its pages hold, for the checks."""

    path: Path
    contents: list[tuple[int, str, str, int]]  # (level, number, text as HTML, page) of each contents line
    headings: list[tuple[str, str]]  # (number, text as HTML) of every heading of the body and the annexes
    figures: int


def _body_parts(document: Document, internal: dict[Path, tuple[str, str]]) -> tuple[list[Part], Source]:
    """The parts of the body: the intro and the sections of one file, or
    the chapters of a bundle; and the first file's front lines."""
    if document.source:
        path = TOOL / document.source
        source = read_source(path)
        internal[path.resolve()] = ("part-body", "")
        intro_html, intro = "", []
        _status, front = split_status(source.front)
        if front:  # the file's text before section 1, after its status
            intro_html, intro = mark_headings(
                f'<h1 id="intro">{html.escape(document.intro_title)}</h1>\n' + pandoc(front), chapter="")
        body_html, headings = mark_headings(pandoc(source.body, shift=-1), auto=2 if document.title else 0)
        classes = "part chapter-pages" if document.chapter_pages else "part"
        return [Part("part-body", intro_html + body_html, intro + headings, document.toc_depth, path,
                     classes=classes)], source
    parts, number = [], 0
    for index, chapter in enumerate(document.chapters, start=1):
        path = TOOL / chapter.source
        text = printable(path.read_text(encoding="utf-8"))
        if chapter.title:
            text = re.sub(r"\A\s*# [^\n]*", lambda _m: f"# {chapter.title}", text, count=1)
        number += chapter.numbered
        anchor, prefix = f"chapter-{index}", f"c{index}-"
        internal[path.resolve()] = (anchor, prefix)
        chapter_html, headings = mark_headings(pandoc(text, prefix=prefix), str(number) if chapter.numbered else "",
                                               auto=1)
        parts.append(Part(anchor, chapter_html, headings, document.toc_depth, path, prefix))
    first = read_source(TOOL / document.chapters[0].source)
    return parts, Source(title=document.title or first.title)


def _annex_part(annex: Annex, path: Path) -> Part:
    text = printable(path.read_text(encoding="utf-8"))
    text = re.sub(r"\A\s*# [^\n]*\n", "", text)  # its own title: the annex title replaces it
    prefix = f"annex-{annex.letter.lower()}-"
    annex_html, headings = mark_headings(pandoc(text, prefix=prefix), annex.letter, auto=int(annex.auto_number))
    anchor = f"annex-{annex.letter.lower()}"
    title = annex.title + (f" ({annex.reference})" if annex.reference else "")
    heading = Heading(1, anchor, f"Annex {annex.letter}", html.escape(title))
    note = (f'<p class="annex-note">Generated file <code>{html.escape(annex.source)}</code>, printed as it is.</p>'
            if annex.generated else "")
    annex_html = (f'<h1 id="{anchor}"><span class="num">Annex {annex.letter}</span> {html.escape(title)}</h1>'
                  f"\n{note}\n{annex_html}")
    return Part(anchor, annex_html, [heading] + headings, annex.toc_depth, path, prefix, "part annex")


def build_document(document: Document, out_dir: Path = DEFAULT_OUT, keep_html: bool = False) -> Built:
    """Build one document's PDF; return it with its contents."""
    check_tools()
    internal: dict[Path, tuple[str, str]] = {}
    parts, source = _body_parts(document, internal)
    annex_paths = [TOOL / annex.source for annex in document.annexes]
    for annex, path in zip(document.annexes, annex_paths):
        internal[path.resolve()] = (f"annex-{annex.letter.lower()}", f"annex-{annex.letter.lower()}-")
    parts += [_annex_part(annex, path) for annex, path in zip(document.annexes, annex_paths)]
    for part in parts:
        part.html = shape_blocks(rewrite_links(part.html, part.path, internal, part.prefix),
                                 document.wide_table_columns)

    all_paths = [TOOL / s for s in document.sources]
    configured = not source.doc_id
    facts = Facts(title=document.title or source.title, kind=document.kind, doc_id=source.doc_id or document.doc_id,
                  issue=source.issue, status=source.status,
                  date=source.date if source.date else sources_date(all_paths), drd=source.drd,
                  version=software_version(), built_from=git_state(all_paths),
                  sources=[p.relative_to(REPO).as_posix() for p in all_paths], note=source.note,
                  subtitle=document.subtitle if configured else "", audience=document.audience)
    main_path = all_paths[0]
    status_html = change_html = ""
    status, _front = split_status(source.front)
    if status:
        status = re.sub(r"^\*\*Status:\*\*\s*", "", status)
        status = status[:1].upper() + status[1:]
        status_html = rewrite_links(pandoc(status, prefix="front-"), main_path, internal)
    if source.change_record:
        change_html = shape_blocks(rewrite_links(pandoc(source.change_record, prefix="change-"), main_path,
                                                 internal), 99)

    entries = [(h.level, h.anchor, h.number, h.text) for part in parts for h in part.headings
               if h.level <= part.toc_depth]
    template = (PDF_DIR / "template.html").read_text(encoding="utf-8")
    body, figures = make_figures("\n".join(f'<section class="{p.classes}" id="{p.anchor}">\n{p.html}\n</section>'
                                           for p in parts))

    def page_html(pages: dict[str, int]) -> str:
        values = {"title": html.escape(f"{display_title(facts.title)} ({facts.doc_id})"),
                  "fonts": font_faces(), "stylesheet": (PDF_DIR / "document.css").as_uri(),
                  "page_style": page_style(display_title(facts.title), facts.footer),
                  "cover": cover_html(facts), "control": control_html(facts, status_html, change_html),
                  "contents": contents_html(entries, pages), "body": body}
        return re.sub(r"\$([a-z_]+)\$", lambda m: values[m[1]], template)

    if missing := missing_targets(page_html({})):
        raise BuildError(f"internal links without a target: {', '.join(missing[:8])}")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / document.output_name
    with tempfile.TemporaryDirectory(prefix=f"{document.key}-", dir=out_dir) as work:
        page, pdf = Path(work) / f"{facts.doc_id}.html", Path(work) / f"raw-{document.output_name}"
        pages: dict[str, int] = {}
        for _ in range(MAX_PASSES):
            page.write_text(page_html(pages), encoding="utf-8")
            render(page, pdf)
            found = destinations(pdf)
            missing = [anchor for _l, anchor, _n, _t in entries if anchor not in found]
            if missing:
                raise BuildError(f"headings without a page in the PDF: {', '.join(missing[:5])}")
            new = {anchor: found[anchor] for _l, anchor, _n, _t in entries}
            if new == pages:
                break
            pages = new
        else:
            raise BuildError(f"the contents' page numbers did not settle after {MAX_PASSES} passes")
        compressed = Path(work) / document.output_name
        compress(pdf, compressed)
        shutil.move(str(compressed), target)
        if keep_html:
            shutil.copyfile(page, out_dir / page.name)
    return Built(target, [(level, number, text, pages[anchor]) for level, anchor, number, text in entries],
                 [(h.number, h.text) for part in parts for h in part.headings], figures)


def page_count(pdf: Path) -> int:
    result = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
    match = re.search(r"^Pages:\s+(\d+)", result.stdout, re.MULTILINE)
    if result.returncode or not match:
        raise BuildError(f"pdfinfo failed: {result.stderr.strip()}")
    return int(match[1])


_INDEX_ROW = re.compile(r"^(\| \[[^\]]+\]\((?P<name>[^)]+\.pdf)\) \|[^|]*\| )(?P<pages>\d+)( \|)", re.MULTILINE)


def record_pages(index: Path, pages: dict[str, int]) -> None:
    """Write the page count of each PDF just built into the table of
    ``docs/pdf/README.md`` (decision PDF-22)."""
    text = index.read_text(encoding="utf-8")
    missing = set(pages) - {match["name"] for match in _INDEX_ROW.finditer(text)}
    if missing:
        raise BuildError(f"{index}: no row for {', '.join(sorted(missing))}")
    new = _INDEX_ROW.sub(lambda m: f"{m[1]}{pages.get(m['name'], m['pages'])}{m[4]}", text)
    if new != text:
        index.write_text(new, encoding="utf-8")


def build(document: Document, out_dir: Path = DEFAULT_OUT, keep_html: bool = False) -> Path:
    """Build one document's PDF; return its path."""
    return build_document(document, out_dir, keep_html).path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--doc", choices=list(DOCUMENTS), action="append", help="a document to build")
    which.add_argument("--all", action="store_true", help="build every document")
    which.add_argument("--list", action="store_true", help="list the documents")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="the output folder (default: build/pdf)")
    parser.add_argument("--keep-html", action="store_true", help="also keep the HTML page of each PDF")
    args = parser.parse_args(argv)
    if args.list:
        for key, document in DOCUMENTS.items():
            sources = document.sources
            more = f" and {len(sources) - 1} more" if len(sources) > 1 else ""
            print(f"{key}: {sources[0]}{more} -> {document.output_name}")
        return 0
    keys = list(DOCUMENTS) if args.all else args.doc
    pages = {}
    try:
        for key in keys:
            path = build(DOCUMENTS[key], args.out, args.keep_html)
            pages[path.name] = page_count(path)
            print(f"{key}: {path} ({pages[path.name]} pages, {path.stat().st_size / 1024:,.0f} KiB)")
        if args.out.resolve() == COMMITTED.resolve():
            record_pages(COMMITTED / "README.md", pages)
    except BuildError as exc:
        print(f"build_pdf_docs: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
