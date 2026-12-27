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

"""The pages Sources and credits and Disclaimer (decisions CRD-1 to CRD-7):
the front pages link to both, the sources page has each source of data and
each library that the package declares, and the disclaimer has the owner's
approved sentences word for word, here, in the app and in the installers.
"""

import json
import re
import tomllib
from pathlib import Path

import pytest

from spacemissionstudio import legal

_APP = Path(__file__).resolve().parent.parent
_SOURCES = _APP / "docs" / "sources.md"
_DISCLAIMER = _APP / "docs" / "disclaimer.md"
_COMPONENTS = _APP / "packaging" / "legal" / "components.json"


def _text(path: Path) -> str:
    """The text of ``path`` on one line, without the comments."""
    return " ".join(re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S).split())


def _data_sources() -> list:
    """The fonts, images and data sets of the licence records that have a source."""
    components = json.loads(_COMPONENTS.read_text(encoding="utf-8"))["components"]
    return [pytest.param(item["url"], id=item["name"]) for item in components
            if item["type"] == "data" and "url" in item]


@pytest.mark.parametrize("url", _data_sources())
def test_each_data_source_is_credited(url):
    """A new data set in ``components.json`` needs a row on the page. A link to
    a folder of a repository counts when the page links to the repository."""
    assert url.split("/tree/")[0] in _text(_SOURCES), f"docs/sources.md has no link to {url}"


def test_each_declared_library_is_credited():
    """The libraries that ``pyproject.toml`` asks for, without the ones of the developers."""
    project = tomllib.loads((_APP / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    declared = project["dependencies"] + [item for group, items in project["optional-dependencies"].items()
                                          if group != "dev" for item in items]
    names = {re.match(r"[A-Za-z0-9_.-]+", item).group() for item in declared}
    page = _text(_SOURCES).lower()
    assert not sorted(name for name in names if name.lower() not in page)


def test_the_disclaimer_is_the_same_everywhere():
    """The approved sentences of ``docs/legal/WORDING_DRAFTS.md``, unchanged:
    in the app, on the page, in the setup program and, for affiliation,
    warranty and use, in the About window and the text for software centres."""
    drafts = (_APP / "docs" / "legal" / "WORDING_DRAFTS.md").read_text(encoding="utf-8")
    approved = []
    for heading in ("## W1", "## W2", "## W4", "## W5", "## W6"):
        quoted = re.search(r"(?:^> .*\n)+", drafts[drafts.index(heading):], flags=re.M).group()
        approved.append(" ".join(re.sub(r"^> ", "", quoted, flags=re.M).split()))
    assert approved == list(legal.DISCLAIMER)
    page, setup = _text(_DISCLAIMER), _text(_APP / "packaging" / "windows" / "disclaimer.txt")
    assert not [sentence for sentence in approved if sentence not in page or sentence not in setup]
    metainfo = _text(next((_APP / "packaging" / "linux").glob("*.metainfo.xml.in")))
    about = legal.about_html()
    assert not [sentence for sentence in approved[:3] if sentence not in metainfo or sentence not in about]
    script = (_APP / "packaging" / "windows" / "spacemissionstudio.iss").read_text(encoding="utf-8")
    assert "InfoBeforeFile=disclaimer.txt" in script


@pytest.mark.parametrize("page", ["../README.md", "README.md", "docs/README.md"])
def test_the_front_pages_link_to_both_pages(page):
    """A reader finds the sources and the disclaimer from each front page."""
    if not (_APP / page).is_file():
        pytest.skip("needs the repository, not only the SpaceMissionStudio folder")
    text = (_APP / page).read_text(encoding="utf-8")
    assert re.search(r"\]\([^)]*sources\.md\)", text) and re.search(r"\]\([^)]*disclaimer\.md\)", text)
