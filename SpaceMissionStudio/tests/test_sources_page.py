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

"""The pages Sources and credits and Disclaimer (decisions SRC-1 to SRC-4):
the front pages link to both, the sources page has each source of data and
each library that the package declares, and the disclaimer has the owner's
approved sentences word for word.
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


def test_the_disclaimer_has_the_approved_sentences():
    """W1 and W2 of ``docs/legal/WORDING_DRAFTS.md``, unchanged."""
    drafts = (_APP / "docs" / "legal" / "WORDING_DRAFTS.md").read_text(encoding="utf-8")
    page = _text(_DISCLAIMER)
    for heading in ("## W1", "## W2"):
        quoted = re.search(r"(?:^> .*\n)+", drafts[drafts.index(heading):], flags=re.M).group()
        assert " ".join(re.sub(r"^> ", "", quoted, flags=re.M).split()) in page
    assert legal.NO_WARRANTY in page


@pytest.mark.parametrize("page", ["../README.md", "README.md", "docs/README.md"])
def test_the_front_pages_link_to_both_pages(page):
    if not (_APP / page).is_file():
        pytest.skip("needs the repository, not only the SpaceMissionStudio folder")
    text = (_APP / page).read_text(encoding="utf-8")
    assert re.search(r"\]\([^)]*sources\.md\)", text) and re.search(r"\]\([^)]*disclaimer\.md\)", text)
