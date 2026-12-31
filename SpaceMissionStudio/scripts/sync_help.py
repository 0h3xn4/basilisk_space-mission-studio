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
"""Copy the user manual and its images into the package, so installs carry
the help the app shows offline (UX/UI guidelines, "help built in"). The
model pages of ``docs/models/`` go with them: the Trace panel's **Open
model page** shows them (slice TR-R1a-11). So do the disclaimer and the
sources, for Help › Disclaimer and Sources (CRD-6), and the how-to of the
ground link, which Run › Run opens (GL-58).

The help links to pages of the repository that are not bundled (the
how-to guides, troubleshooting, the reference). ``help/page_map.json``
says where each linked page is in the PDF editions the installers carry
(``scripts/build_pdf_docs.py``): the PDF, its chapter or annex and the
titles of the sections the links name, so the help window can open the PDF and name
the place (audit 2026-12, BLD-03). A page in no PDF gets its address on
GitHub, as in the PDFs.

``USER_MANUAL.md``, ``docs/images/`` and ``docs/models/`` stay the source;
the copy in ``spacemissionstudio/help/`` is package data.
``tests/gui/test_help.py`` and ``tests/gui/test_help_links.py`` fail when
the copy or the map is out of date: run this script after editing the
manual, a model page, a page the help links to or the list of PDFs.

Usage::

    python scripts/sync_help.py
"""

import importlib.util
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent
MANUAL = TOOL / "USER_MANUAL.md"
HELP = TOOL / "spacemissionstudio" / "help"
MODELS = TOOL / "docs" / "models"
SINGLE_PAGES = (TOOL / "docs" / "disclaimer.md", TOOL / "docs" / "sources.md",
                TOOL / "docs" / "user-manual" / "ground-link.md", TOOL / "docs" / "user-manual" / "cfs.md")
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
PAGE_MAP = HELP / "page_map.json"
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE = re.compile(r"^[ \t]{0,3}(```|~~~)")


def images() -> list:
    """The images that the manual and the single pages show, relative to
    the SpaceMissionStudio folder. (The model pages have none.)"""
    return sorted({posixpath.normpath(posixpath.join(posixpath.dirname(page.relative_to(TOOL).as_posix()), path))
                   for page in (MANUAL, *SINGLE_PAGES) for path in IMAGE.findall(page.read_text(encoding="utf-8"))
                   if not path.startswith(("http://", "https://"))})


def _build_pdf_docs():
    """``scripts/build_pdf_docs.py`` as a module (standard library only)."""
    spec = importlib.util.spec_from_file_location("build_pdf_docs", TOOL / "scripts" / "build_pdf_docs.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # the dataclasses look their module up
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def heading_text(markdown: str) -> str:
    """A heading's words without inline markup (code, emphasis, links)."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", markdown).replace("`", "")
    return re.sub(r"(\*\*|__|\*|_)(?=\S)(.+?)(?<=\S)\1", r"\2", text).strip()


def sections(markdown: str) -> dict:
    """The anchor GitHub gives each heading (the links use these) and the
    heading's words; a repeated heading gets "-1", "-2", ... as on GitHub."""
    found, fenced = {}, False
    for line in markdown.splitlines():
        if FENCE.match(line):
            fenced = not fenced
        match = None if fenced else HEADING.match(line)
        if match:
            text = heading_text(match.group(2))
            slug = re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")
            anchor, count = slug, 0
            while anchor in found:
                count += 1
                anchor = f"{slug}-{count}"
            found[anchor] = text
    return found


LINK = re.compile(r"(?<!!)\[[^\]]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")


def help_links() -> dict:
    """The files that the bundled help links to and that are not bundled, relative to the
    SpaceMissionStudio folder, each with the anchors its links name. A link
    is taken from where its page lives in the repository (the manual and
    ``docs/models/`` and the two single pages), as ``gui.help_dialog.link_target`` does."""
    targets: dict = {}
    for page in [MANUAL, *sorted(MODELS.glob("*.md")), *SINGLE_PAGES]:
        source = page.relative_to(TOOL).as_posix()
        fenced = False
        for line in page.read_text(encoding="utf-8").splitlines():
            if FENCE.match(line):
                fenced = not fenced
            if fenced:
                continue
            for link in LINK.findall(re.sub(r"`[^`]*`", "", line)):
                path, _, fragment = link.partition("#")
                if not path or re.match(r"^[a-z]+:", link):
                    continue
                target = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
                if (target == MANUAL.name or posixpath.dirname(target) == "docs/models"
                        or TOOL / target in SINGLE_PAGES):
                    continue  # bundled: the window opens it
                anchors = targets.setdefault(target, set())
                if fragment:
                    anchors.add(fragment)
    return targets


def page_map() -> dict:
    """Where each page that the help links to is in the PDF editions: its
    PDF, the document's title, its chapter or annex ("" for a PDF of one
    page) and the titles of the sections the links name; the address of
    the repository's files on GitHub and the folder of SpaceMissionStudio
    in the repository. Only the linked pages and sections, so an edit
    elsewhere in the documents leaves the map as it is."""
    build = _build_pdf_docs()
    linked = help_links()
    pages = {}
    for document in build.DOCUMENTS.values():
        title = ""
        parts, number = [], 0
        if document.source:
            parts.append((document.source, ""))
        for chapter in document.chapters:
            number += chapter.numbered
            name = chapter.title or build.read_source(TOOL / chapter.source).title
            parts.append((chapter.source, f"chapter {number}, {name}" if chapter.numbered
                          else f"the part “{name}” before chapter {number + 1}"))
        parts += [(annex.source, f"Annex {annex.letter}, {annex.title}") for annex in document.annexes]
        for source, part in parts:
            if source not in linked or source in pages:
                continue
            title = title or document.title or build.read_source(TOOL / document.sources[0]).title
            found = sections(build.printable((TOOL / source).read_text(encoding="utf-8")))
            pages[source] = {"pdf": document.output_name, "document": title, "part": part,
                             "sections": {anchor: found[anchor] for anchor in sorted(linked[source])
                                          if anchor in found}}
    return {"online": build.GITHUB_BLOB, "folder": TOOL.relative_to(build.REPO).as_posix(),
            "pages": dict(sorted(pages.items()))}


def main() -> int:
    if HELP.exists():
        shutil.rmtree(HELP)
    HELP.mkdir(parents=True)
    shutil.copyfile(MANUAL, HELP / MANUAL.name)
    shown = images()
    for relative in shown:
        target = HELP / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TOOL / relative, target)
    (HELP / "models").mkdir()
    pages = sorted(MODELS.glob("*.md"))
    for page in pages:
        shutil.copyfile(page, HELP / "models" / page.name)
    for page in SINGLE_PAGES:
        (HELP / page.relative_to(TOOL)).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(page, HELP / page.relative_to(TOOL))
    mapped = page_map()
    PAGE_MAP.write_text(json.dumps(mapped, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"copied {MANUAL.name}, {len(shown)} image(s) and {len(pages)} model page(s) to {HELP}; "
          f"mapped the {len(mapped['pages'])} linked page(s) of the PDF editions in {PAGE_MAP.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
