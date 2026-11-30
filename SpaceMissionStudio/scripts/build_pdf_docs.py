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
"""Build the PDF editions of the documents (decision PDF-1).

The pipeline:

1. Markdown to HTML with pandoc (GitHub-flavoured Markdown, tables,
   footnotes). The document's front lines (``DRD:``, ``Document:``,
   ``**Status:**``) and its ``## Change record`` section go to the
   document control page; the rest is the body. Generated annexes (for
   the ICD: RD1 and RD5) follow the body.
2. The page: a cover, a document control page, the contents with page
   numbers, the body and the annexes, styled by ``scripts/pdf/document.css``
   (A4, Inter and JetBrains Mono from the app's bundled fonts, a running
   header and footer with "Page X of Y" from CSS paged media).
3. HTML to PDF with Chromium through Playwright
   (``scripts/pdf/render_pdf.js``), with bookmarks from the headings and
   clickable internal links. The build renders twice: the first PDF gives
   the page of each heading (its named destination, read with poppler's
   ``pdfinfo -dests``), the second prints those page numbers in the
   contents. The page-number boxes have a fixed width, so the layout does
   not move; the build checks that the pages are the same.

Links to other documents of the repository become links to their page on
GitHub (branch ``develop``); links inside the PDF stay internal. Nothing is
fetched from the network: Chromium may load only ``file:`` and ``data:``
URLs.

Needs pandoc, Node.js with the ``playwright`` package and its Chromium,
and poppler's ``pdfinfo``. Usage::

    python scripts/build_pdf_docs.py --doc icd
    python scripts/build_pdf_docs.py --all [--out DIR] [--keep-html]
    python scripts/build_pdf_docs.py --list

The PDFs go to ``build/pdf/`` (ignored by git) unless ``--out`` says
otherwise.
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
}


@dataclass(frozen=True)
class Annex:
    """A generated document printed as an annex of another."""

    letter: str
    source: str  # relative to the SpaceMissionStudio folder
    title: str
    reference: str = ""  # the document's own name for it, for example "RD1"


@dataclass(frozen=True)
class Document:
    """One PDF: its Markdown source and how to print it."""

    key: str
    source: str  # relative to the SpaceMissionStudio folder
    doc_id: str
    kind: str  # the line above the title on the cover
    annexes: tuple[Annex, ...] = ()
    toc_depth: int = 3  # heading levels of the body in the contents (1 = the source's "##")
    wide_table_columns: int = 8  # a table with this many columns or more goes on a landscape page

    @property
    def output_name(self) -> str:
        return f"{self.doc_id}.pdf"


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


def read_source(path: Path) -> Source:
    """Split ``path`` into its title, front lines, change record and body."""
    lines = path.read_text(encoding="utf-8").splitlines()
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
            source.status, source.date, source.note = match["status"] or "", match["date"], match["note"].strip()
        else:
            front.append(line)
    source.front = "\n".join(front).strip()
    body = lines[start:]
    for i, line in enumerate(body):
        if line.strip().lower() == "## change record":
            end = next((j for j in range(i + 1, len(body)) if body[j].startswith("## ")), len(body))
            source.change_record = "\n".join(body[i + 1:end]).strip()
            body = body[:i] + body[end:]
            break
    source.body = "\n".join(body).strip() + "\n"
    return source


def software_version() -> str:
    text = (TOOL / "spacemissionstudio" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    return match.group(1) if match else "unknown"


def git_state(paths: list[Path]) -> str:
    """The commit the sources are from: short hash, commit date, and a note
    when the sources have changes that are not committed."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(TOOL), *args], capture_output=True, text=True,
                              check=True).stdout.strip()
    try:
        commit = git("rev-parse", "--short=12", "HEAD")
        date = git("log", "-1", "--format=%cs")
        changed = git("status", "--porcelain", "--", *(str(p) for p in paths))
    except (OSError, subprocess.CalledProcessError):
        return "not a git checkout"
    return f"{commit} ({date})" + (", with changes that are not committed" if changed else "")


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
    """The body or an annex: its HTML and its headings."""

    anchor: str
    html: str
    headings: list[Heading] = field(default_factory=list)
    toc_depth: int = 1


_HEADING = re.compile(r"<h([1-6])((?:\s+[a-z-]+=\"[^\"]*\")*)>(.*?)</h\1>", re.DOTALL)
_DRD_TAG = re.compile(r"\s*\(([A-Z]\.2\.1&lt;[0-9.]+&gt;)\)\s*$")
_SECTION_NUMBER = re.compile(r"^(\d+(?:\.\d+)*)\s+")


def mark_headings(part_html: str) -> tuple[str, list[Heading]]:
    """Put each heading's own section number and DRD tag in their own
    elements; return the headings."""
    headings = []

    def replace(match: re.Match) -> str:
        level, attributes, inner = int(match[1]), match[2], match[3].strip()
        anchor = re.search(r'id="([^"]*)"', attributes)
        drd = ""
        if tag := _DRD_TAG.search(inner):
            drd = f'<span class="drd" aria-hidden="true">{tag[1]}</span>'
            inner = inner[:tag.start()].rstrip()
        number = ""
        if found := _SECTION_NUMBER.match(inner):
            number = found[1]
            inner = inner[found.end():]
        if anchor:
            headings.append(Heading(level, anchor[1], number, inner))
        label = f'<span class="num">{number}</span> ' if number else ""  # the space: "1 Introduction" in the bookmarks
        return f"<h{level}{attributes}>{drd}{label}{inner}</h{level}>"

    return _HEADING.sub(replace, part_html), headings


def rewrite_links(part_html: str, source: Path, internal: dict[Path, str]) -> str:
    """Links to files: to their place in this PDF when they are part of it,
    else to their page on GitHub. Images: to local files only."""
    def target(match: re.Match) -> str:
        url = html.unescape(match[2])
        parts = urlsplit(url)
        if parts.scheme or url.startswith("#") or not parts.path:
            return match[0]
        path = (source.parent / parts.path).resolve()
        if path in internal:
            anchor = internal[path]
            if parts.fragment:
                anchor += parts.fragment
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


def shape_blocks(part_html: str, wide_columns: int) -> str:
    """Tables without pandoc's fixed column widths (the browser sizes the
    columns by their content), very wide tables on a landscape page, a
    table without rows as "None.", and short tables and code blocks kept
    on one page.
    A short code span in a table does not break; a long one gets break
    points after its separators,
    and may break anywhere when a part is still long, so that it does not
    widen its column past the page. The tables of :data:`COLUMN_WIDTHS`
    get their fixed widths."""
    part_html = re.sub(r"<colgroup>.*?</colgroup>\s*", "", part_html, flags=re.DOTALL)

    def code(match: re.Match) -> str:
        text = html.unescape(match[1])
        if "<" in match[1]:
            return match[0]
        if len(text) <= BREAK_CODE:
            return f'<code class="nowrap">{match[1]}</code>'
        inner = re.sub(r"([._/,(=\[])", r"\1<wbr>", match[1])
        long = max(len(piece) for piece in re.split(r"[._/,(=\[]", text)) > LONG_CODE
        return f'<code class="long">{inner}</code>' if long else f"<code>{inner}</code>"

    def table(match: re.Match) -> str:
        rows = len(re.findall(r"<tr\b", match[0]))
        if rows <= 1:
            return '<p class="empty-table">None.</p>'
        text = re.sub(r"<code>(.*?)</code>", code, match[0], flags=re.DOTALL)
        head = re.search(r"<tr\b.*?</tr>", text, re.DOTALL)
        cells = re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", head[0], re.DOTALL) if head else []
        names = tuple(html.unescape(re.sub(r"<[^>]*>", "", cell)).strip() for cell in cells)
        classes, columns = [], ""
        if rows <= SHORT_TABLE_ROWS and len(re.sub(r"<[^>]*>", "", text)) <= SHORT_TABLE_TEXT:
            classes.append("short")
        if names in COLUMN_WIDTHS:
            classes.append("fixed")
            columns = "<colgroup>" + "".join(f'<col style="width: {width}%">' for width in COLUMN_WIDTHS[names])
            columns += "</colgroup>"
        opening = "<table" + (f' class="{" ".join(classes)}"' if classes else "") + ">" + columns
        text = re.sub(r"<table\b[^>]*>", opening, text, count=1)
        return f'<div class="wide-page">{text}</div>' if len(cells) >= wide_columns else text

    def pre(match: re.Match) -> str:
        lines = match[0].count("\n")
        return match[0].replace("<pre", '<pre class="short"', 1) if lines <= 30 else match[0]

    part_html = re.sub(r"<table\b.*?</table>", table, part_html, flags=re.DOTALL)
    part_html = re.sub(r"<pre\b.*?</pre>", pre, part_html, flags=re.DOTALL)
    return keep_identifiers_whole(part_html)


_IDENTIFIER = re.compile(r"(?<![\w-])([A-Z]{1,6}(?:-[A-Z]{1,3})*-\d{1,3})(?![\w-])")


def keep_identifiers_whole(part_html: str) -> str:
    """Identifiers such as ICD-01, SRS-I-01 and SHA-256 never break at
    their hyphens (text outside tags only)."""
    pieces = re.split(r"(<[^>]+>)", part_html)
    in_pre = False
    for index, piece in enumerate(pieces):
        if piece.startswith("<"):
            in_pre = piece.startswith("<pre") or (in_pre and not piece.startswith("</pre"))
        elif not in_pre:
            pieces[index] = _IDENTIFIER.sub(r'<span class="id">\1</span>', piece)
    return "".join(pieces)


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
    issue: str
    status: str
    date: str
    drd: str
    version: str
    built_from: str
    sources: list[str]
    note: str = ""


def display_title(title: str) -> str:
    """The title without the leading product name (the cover shows it)."""
    return re.sub(r"^SpaceMissionStudio\s*[:\-–]\s*", "", title)


def cover_html(facts: Facts) -> str:
    issue = facts.issue + (f" ({facts.status})" if facts.status else "")
    rows = [("Document ID", facts.doc_id), ("Issue", issue), ("Date of issue", facts.date),
            ("Software version", facts.version)]
    if facts.drd:
        rows.append(("Follows the DRD", facts.drd))
    title = display_title(facts.title)
    subtitle = ""
    if match := re.match(r"^(.*?)\s*\(([A-Z]{2,})\)$", title):
        title, subtitle = match[1], match[2]
    return f"""<section class="cover">
<div class="brand"><img src="{ICON.as_uri()}" alt="">
<div><div class="wordmark">SpaceMissionStudio</div><div class="tagline">{html.escape(TAGLINE)}</div></div></div>
<div class="title-block"><div class="kind">{html.escape(facts.kind)}</div>
<div class="title">{html.escape(title)}</div>
{f'<div class="subtitle">{html.escape(subtitle)}</div>' if subtitle else ''}</div>
<table class="facts"><tbody>{''.join(_row(name, html.escape(value)) for name, value in rows)}</tbody></table>
<div class="notice">Printed from the Markdown source at commit {html.escape(facts.built_from)}.
The source in the repository is the reference.</div>
</section>"""


def control_html(facts: Facts, status: str, change_record: str) -> str:
    issue = facts.issue + (f" ({facts.status})" if facts.status else "")
    sources = "<br>".join(f'<a href="{html.escape(GITHUB_BLOB + s)}"><code>{html.escape(s)}</code></a>'
                          for s in facts.sources)
    rows = [_row("Title", html.escape(display_title(facts.title))), _row("Document ID", html.escape(facts.doc_id)),
            _row("Issue", html.escape(issue)), _row("Date of issue", html.escape(facts.date))]
    if facts.drd:
        rows.append(_row("Follows the DRD", html.escape(facts.drd)))
    rows += [_row("Software version", html.escape(facts.version)), _row("Source", sources),
             _row("Built from commit", html.escape(facts.built_from))]
    if facts.note:
        rows.append(_row("Note", html.escape(facts.note)))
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
    missing = [name for name in ("pandoc", "node", "pdfinfo") if shutil.which(name) is None]
    if missing:
        raise BuildError(f"missing: {', '.join(missing)} (pandoc; Node.js with the playwright package; "
                         "poppler-utils for pdfinfo)")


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


def build(document: Document, out_dir: Path = DEFAULT_OUT, keep_html: bool = False) -> Path:
    """Build one document's PDF; return its path."""
    check_tools()
    main_path = TOOL / document.source
    source = read_source(main_path)
    annex_paths = [TOOL / annex.source for annex in document.annexes]
    internal = {main_path.resolve(): "part-body"}
    internal.update({p.resolve(): f"annex-{a.letter.lower()}" for p, a in zip(annex_paths, document.annexes)})

    body_html, body_headings = mark_headings(pandoc(source.body, shift=-1))
    parts = [Part("part-body", body_html, body_headings, document.toc_depth)]
    for annex, path in zip(document.annexes, annex_paths):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"\A\s*# [^\n]*\n", "", text)  # its own title: the annex title replaces it
        prefix = f"annex-{annex.letter.lower()}-"
        annex_html, headings = mark_headings(pandoc(text, prefix=prefix))
        anchor = f"annex-{annex.letter.lower()}"
        title = annex.title + (f" ({annex.reference})" if annex.reference else "")
        heading = Heading(1, anchor, f"Annex {annex.letter}", html.escape(title))
        source_line = (f'<p class="annex-note">Generated file <code>{html.escape(annex.source)}</code>, '
                       "printed as it is.</p>")
        annex_html = (f'<h1 id="{anchor}"><span class="num">Annex {annex.letter}</span> {html.escape(title)}</h1>'
                      f"\n{source_line}\n{annex_html}")
        parts.append(Part(anchor, annex_html, [heading] + headings, 1))
    for part, path in zip(parts, [main_path] + annex_paths):
        part.html = shape_blocks(rewrite_links(part.html, path, internal), document.wide_table_columns)

    facts = Facts(title=source.title, kind=document.kind, doc_id=source.doc_id or document.doc_id,
                  issue=source.issue or "-", status=source.status, date=source.date or "-", drd=source.drd,
                  version=software_version(), built_from=git_state([main_path] + annex_paths),
                  sources=[(TOOL / s).relative_to(REPO).as_posix()
                           for s in [document.source] + [a.source for a in document.annexes]],
                  note=source.note)
    status = re.sub(r"^\*\*Status:\*\*\s*", "", source.front)
    status = status[:1].upper() + status[1:]
    status_html = rewrite_links(pandoc(status, prefix="front-"), main_path, internal) if status else ""
    change_html = (shape_blocks(rewrite_links(pandoc(source.change_record, prefix="change-"), main_path,
                                              internal), 99) if source.change_record else "")

    entries = [(h.level, h.anchor, h.number, h.text) for part in parts for h in part.headings
               if h.level <= part.toc_depth]
    issue = facts.issue + (f" ({facts.status})" if facts.status else "")
    template = (PDF_DIR / "template.html").read_text(encoding="utf-8")
    body = "\n".join(f'<section class="part" id="{p.anchor}">\n{p.html}\n</section>' for p in parts)

    def page_html(pages: dict[str, int]) -> str:
        values = {"title": html.escape(f"{display_title(facts.title)} ({facts.doc_id})"),
                  "fonts": font_faces(), "stylesheet": (PDF_DIR / "document.css").as_uri(),
                  "page_style": page_style(display_title(facts.title), f"{facts.doc_id} · Issue {issue}"),
                  "cover": cover_html(facts), "control": control_html(facts, status_html, change_html),
                  "contents": contents_html(entries, pages), "body": body}
        return re.sub(r"\$([a-z_]+)\$", lambda m: values[m[1]], template)

    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / document.output_name
    with tempfile.TemporaryDirectory(prefix=f"{document.key}-", dir=out_dir) as work:
        page, pdf = Path(work) / f"{facts.doc_id}.html", Path(work) / document.output_name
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
        shutil.move(str(pdf), target)
        if keep_html:
            shutil.copyfile(page, out_dir / page.name)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--doc", choices=sorted(DOCUMENTS), action="append", help="a document to build")
    which.add_argument("--all", action="store_true", help="build every document")
    which.add_argument("--list", action="store_true", help="list the documents")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="the output folder (default: build/pdf)")
    parser.add_argument("--keep-html", action="store_true", help="also keep the HTML page of each PDF")
    args = parser.parse_args(argv)
    if args.list:
        for key, document in DOCUMENTS.items():
            print(f"{key}: {document.source} -> {document.output_name}")
        return 0
    keys = sorted(DOCUMENTS) if args.all else args.doc
    try:
        for key in keys:
            path = build(DOCUMENTS[key], args.out, args.keep_html)
            print(f"{key}: {path}")
    except BuildError as exc:
        print(f"build_pdf_docs: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
