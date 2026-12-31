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


"""A reader finds the way through the documents (decision NAV-1): every
relative link and anchor in them resolves, each index page names every
page of its folder, the number of templates is the catalog's, and the
Basilisk README in the root README is upstream's text. The command line's
page has every command (decision NAV-7).
"""

import re
from pathlib import Path

import pytest

from spacemissionstudio.cli import build_parser
from spacemissionstudio.dependencies import QUALIFIED_BASILISK_VERSION
from spacemissionstudio.scenarios import catalog
from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION

_TOOL = Path(__file__).resolve().parent.parent
_REPO = _TOOL.parent

pytestmark = pytest.mark.skipif(not (_REPO / "docs" / "upstream").is_dir(),
                                reason="needs the repository, not only the SpaceMissionStudio folder")

_FENCE = re.compile(r"^\s*(```|~~~)")
_CODE_SPAN = re.compile(r"`[^`]*`")
_LINK = re.compile(r"\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)|(?:src|href)=\"([^\"]+)\"")
_HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
# Sphinx makes this page when it builds Basilisk's documentation: the link
# is broken on GitHub upstream too, and the text stays as upstream wrote it.
_GENERATED = {"docs/source/examples/index.rst"}


def _documents() -> list[Path]:
    """Every Markdown document of the app that a person reads. Not the copy
    of the manual inside the package: its links work in the app only."""
    pages = [_REPO / "README.md", _REPO / "SECURITY.md", _REPO / "docs" / "upstream" / "README.md",
             *(_REPO / ".github").glob("*.md"), *_TOOL.glob("*.md")]
    for folder in ("changes", "compliance", "docs", "examples", "packaging", "scripts"):
        pages += (_TOOL / folder).rglob("*.md")
    pages += (_TOOL / "cpp").glob("*.md")
    pages += (_TOOL / "tests").glob("*.md")
    pages += [_TOOL / "spacemissionstudio" / "README.md", catalog.TEMPLATES_DIR / "README.md"]
    return sorted(set(pages))


def _text_lines(page: Path):
    """The lines of ``page`` outside code blocks, with their numbers."""
    fenced = False
    for number, line in enumerate(page.read_text(encoding="utf-8").split("\n"), 1):
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            yield number, line


def _anchors(page: Path) -> set[str]:
    """The anchors that GitHub gives to the headings of ``page``."""
    anchors: set[str] = set()
    seen: dict[str, int] = {}
    for _, line in _text_lines(page):
        anchors.update(re.findall(r"(?:id|name)=\"([^\"]+)\"", line))
        heading = _HEADING.match(line)
        if not heading:
            continue
        text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading[1])
        text = re.sub(r"<[^>]+>|[*`]", "", text).lower()
        slug = re.sub(r"[^\w\- ]", "", text).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        anchors.add(f"{slug}-{count}" if count else slug)
    return anchors


def _links(page: Path) -> set[str]:
    """The files and folders that ``page`` links to, relative to it."""
    return {(first or second).partition("#")[0] for _, line in _text_lines(page)
            for first, second in _LINK.findall(line)}


def _broken_links(pages: list[Path]) -> list[str]:
    broken = []
    anchors: dict[Path, set[str]] = {}
    for page in pages:
        for number, line in _text_lines(page):
            for first, second in _LINK.findall(_CODE_SPAN.sub("", line)):
                link = first or second
                if re.match(r"[a-z]+:", link) or link in _GENERATED:
                    continue
                path, _, anchor = link.partition("#")
                target = (page.parent / path).resolve() if path else page
                if not target.exists():
                    broken.append(f"{page.name}:{number}: {link}: no such file")
                elif anchor and target.suffix == ".md":
                    if target not in anchors:
                        anchors[target] = _anchors(target)
                    if anchor not in anchors[target]:
                        broken.append(f"{page.name}:{number}: {link}: no such heading")
    return broken


def test_every_relative_link_of_the_documents_resolves():
    """A link to a file that moved or a heading that changed its words
    fails here, with the page and the line."""
    assert _broken_links(_documents()) == []


def test_the_link_check_finds_a_missing_file_and_a_missing_heading(tmp_path):
    """The check reports both kinds of broken link, and leaves code and
    links to the web alone."""
    (tmp_path / "other.md").write_text("# One: two\n\n## One: two\n", encoding="utf-8")
    page = tmp_path / "page.md"
    page.write_text("[a](other.md#one-two) [b](other.md#one-two-1) [c](https://example.org/x)\n"
                    "`[d](none.md)`\n```\n[e](none.md)\n```\n[f](none.md)\n[g](other.md#three)\n", encoding="utf-8")
    assert _broken_links([page]) == ["page.md:6: none.md: no such file", "page.md:7: other.md#three: no such heading"]


@pytest.mark.parametrize("index, folder", [
    ("docs/README.md", "docs"),
    ("docs/README.md", "docs/developer"),
    ("docs/user-manual/README.md", "docs/user-manual"),
    ("docs/reference/README.md", "docs/reference"),
    ("docs/models/README.md", "docs/models"),
    ("docs/ui/README.md", "docs/ui"),
])
def test_an_index_page_links_to_every_page_of_its_folder(index, folder):
    """A new page that no index names is a page that nobody finds. The older
    interface records are in the index of ``docs/ui/``."""
    page = _TOOL / index
    linked = {(page.parent / link).resolve() for link in _links(page)}
    if folder == "docs":
        interface = _TOOL / "docs" / "ui" / "README.md"
        linked |= {(interface.parent / link).resolve() for link in _links(interface)}
    missing = [path.name for path in sorted((_TOOL / folder).glob("*.md"))
               if path.resolve() not in linked and path != page]
    assert missing == [], f"{index} does not link to {missing}"


@pytest.mark.parametrize("folder", ["spacemissionstudio", "scripts"])
def test_a_folder_guide_names_everything_in_its_folder(folder):
    """The code map names each package, and the guide of the scripts names
    each script (a pattern such as ``measure_*.py`` names a group)."""
    text = (_TOOL / folder / "README.md").read_text(encoding="utf-8")
    patterns = re.findall(r"`([\w*]*\*[\w*]*\.\w+)`", text)
    if folder == "scripts":
        names = [path for path in (_TOOL / folder).iterdir() if path.is_file() and path.name != "README.md"]
    else:
        names = [path for path in (_TOOL / folder).iterdir()
                 if path.is_dir() and path.name != "__pycache__" and any(path.rglob("*.*"))]
    missing = [path.name for path in sorted(names)
               if path.name not in text and not any(path.match(pattern) for pattern in patterns)]
    assert missing == [], f"{folder}/README.md does not name {missing}"


def test_the_guides_give_the_number_of_templates_of_the_catalog():
    """"51 templates" in a guide is the catalog's number. The count was
    wrong in four guides (47 and 48) when this test was written."""
    number = len(catalog.entries())
    pages = [_REPO / "README.md", _TOOL / "README.md", _TOOL / "USER_MANUAL.md", catalog.TEMPLATES_DIR / "README.md",
             *(_TOOL / "docs").glob("*.md"), *(_TOOL / "docs" / "user-manual").glob("*.md"),
             _TOOL / "docs" / "developer" / "writing-style.md"]
    records = {"DECISIONS.md", "DOCS_AUDIT.md", "changes.md", "transparency_audit.md", "ux-audit.md", "ux_audit.md",
               "ux_guidelines_gap.md", "ux_roadmap.md", "ux-standard.md", "LEGAL_AND_WEBSITE.md"}
    count = re.compile(r"\b(\d\d)\s+(?:templates|missions in|ready-made)|comes with the app \((\d\d),|app has (\d\d)\b")
    found = {}
    for page in pages:
        if page.name not in records:
            text = page.read_text(encoding="utf-8")
            found.update({f"{page.name}: {match[0]}": int(match[1] or match[2] or match[3])
                          for match in count.finditer(text)})
    assert len(found) >= 8, found
    assert {place: value for place, value in found.items() if value != number} == {}


@pytest.mark.parametrize("page", ["README.md", "SpaceMissionStudio/README.md"])
def test_the_badge_names_the_qualified_basilisk(page):
    """The badge at the top of both front pages names the version that the app installs."""
    badges = re.findall(r"badge/Basilisk-([\d.]+)-", (_REPO / page).read_text(encoding="utf-8"))
    assert badges == [QUALIFIED_BASILISK_VERSION]


def test_the_basilisk_readme_in_the_root_readme_is_upstreams_text():
    """Between the two markers is the untouched copy in ``docs/upstream/``,
    with each heading one level lower and nothing else changed."""
    readme = (_REPO / "README.md").read_text(encoding="utf-8")
    shown = readme.split("<!-- BEGIN UPSTREAM README -->\n")[1].split("<!-- END UPSTREAM README -->")[0]
    expected, fenced = [], False
    upstream = (_REPO / "docs" / "upstream" / "README.upstream.md").read_text(encoding="utf-8")
    for line in upstream.split("\n"):
        if line.startswith("```"):
            fenced = not fenced
        expected.append("#" + line if line.startswith("#") and not fenced else line)
    assert shown.rstrip("\n") == "\n".join(expected).rstrip("\n")


def _commands() -> set[str]:
    """The commands of ``spacemissionstudio``, without those inside a command."""
    return set(next(action.choices for action in build_parser()._actions if action.dest == "command"))


def test_the_page_of_the_command_line_has_every_command():
    """Each command has a row in a table of ``command-line.md``, and the
    capabilities page counts them."""
    page = (_TOOL / "docs" / "user-manual" / "command-line.md").read_text(encoding="utf-8")
    listed = {code.split()[0] for line in page.split("\n") if line.startswith("|")
              for code in re.findall(r"`([^`]+)`", re.split(r"(?<!\\)\|", line)[1]) if code.split()}
    assert _commands() - listed == set()
    capabilities = (_TOOL / "docs" / "reference" / "capabilities.md").read_text(encoding="utf-8")
    assert f"without a window: {len(_commands())} commands" in capabilities


def test_the_examples_of_the_guides_show_the_scenario_version_of_the_app():
    """The output of ``validate`` that a guide shows has today's schema version."""
    guides = [*(_TOOL / "docs").glob("*.md"), *(_TOOL / "docs" / "user-manual").glob("*.md"),
              *_TOOL.glob("*.md"), _TOOL / "examples" / "README.md"]
    shown = {(page.name, int(number)) for page in guides if page.name not in {"CHANGELOG.md", "HISTORY.md", "DECISIONS.md"}
             for number in re.findall(r"^OK: .*schema version (\d+)", page.read_text(encoding="utf-8"), re.MULTILINE)}
    assert shown and {number for _page, number in shown} == {CURRENT_SCHEMA_VERSION}, shown
