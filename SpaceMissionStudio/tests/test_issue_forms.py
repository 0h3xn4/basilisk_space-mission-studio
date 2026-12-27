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

"""The issue forms of the repository work (decisions ISS-1 to ISS-5):
GitHub accepts each of them, they are the only templates, the pages of
this repository that they link to exist, and they name the areas of the
window and the groups of templates as the app does. GitHub shows no form at all
for a file with an error, and says so only on the page of the file.
"""

import re
from pathlib import Path

import pytest
import yaml

from spacemissionstudio.scenarios import catalog

_REPO = Path(__file__).resolve().parents[2]
_FOLDER = _REPO / ".github" / "ISSUE_TEMPLATE"
_BLOB = "https://github.com/0h3xn4/basilisk_space-mission-studio/blob/develop/"
_FORMS = ("1-problem.yml", "2-wrong-result.yml", "3-idea.yml", "4-guide.yml", "5-mission-help.yml")
# The labels of the repository that the forms use: a form with a label that
# does not exist opens an issue without it.
_LABELS = {"bug", "wrong result", "enhancement", "documentation", "mission help"}
# The keys of GitHub's form syntax that an element can have here.
_ATTRIBUTES = {
    "markdown": {"value"},
    "input": {"label", "description", "placeholder", "value"},
    "textarea": {"label", "description", "placeholder", "value", "render"},
    "dropdown": {"label", "description", "options", "multiple", "default"},
}

pytestmark = pytest.mark.skipif(not (_REPO / ".github").is_dir(),
                                reason="needs the repository, not only the SpaceMissionStudio folder")


def _load(name: str) -> dict:
    """The YAML file ``name`` of the folder of the issue forms."""
    return yaml.safe_load((_FOLDER / name).read_text(encoding="utf-8"))


def test_the_forms_are_the_only_templates():
    """No Basilisk template came back with a merge (ISS-4)."""
    assert sorted(path.name for path in _FOLDER.iterdir()) == sorted((*_FORMS, "config.yml"))


@pytest.mark.parametrize("name", _FORMS)
def test_github_accepts_the_form(name):
    """The form has the keys, the element types, the unique identifiers and
    the unique options that GitHub's form syntax asks for."""
    form = _load(name)
    assert set(form) == {"name", "description", "labels", "body"}
    assert all(isinstance(form[key], str) and form[key] for key in ("name", "description"))
    assert form["labels"] and set(form["labels"]) <= _LABELS
    fields = [element for element in form["body"] if element["type"] != "markdown"]
    for element in form["body"]:
        assert set(element) <= {"type", "id", "attributes", "validations"}
        assert set(element["attributes"]) <= _ATTRIBUTES[element["type"]]
        # A text that YAML reads as something else (a number, a date) is an error on GitHub.
        assert all(isinstance(value, str) for key, value in element["attributes"].items()
                   if key not in ("options", "multiple", "default"))
    for key in ("id", "label"):
        values = [element["id"] if key == "id" else element["attributes"]["label"] for element in fields]
        assert len(values) == len(set(values)), key
    assert all(re.fullmatch(r"[A-Za-z0-9_-]+", element["id"]) for element in fields)
    assert any(element.get("validations", {}).get("required") for element in fields)
    for element in fields:
        if element["type"] == "dropdown":
            options = element["attributes"]["options"]
            assert all(isinstance(option, str) for option in options)
            assert len(options) == len(set(options)) and "none" not in {option.lower() for option in options}


def test_the_names_of_the_forms_differ():
    """GitHub refuses two forms with one name."""
    names = [_load(name)["name"] for name in _FORMS]
    assert len(names) == len(set(names))


def test_the_page_new_issue_offers_the_private_security_report():
    """A person with a security problem finds the private way first, and
    nobody starts from an empty issue (ISS-3)."""
    config = _load("config.yml")
    assert set(config) == {"blank_issues_enabled", "contact_links"}
    assert config["blank_issues_enabled"] is False
    assert all(set(link) == {"name", "url", "about"} for link in config["contact_links"])
    assert config["contact_links"][0]["url"].endswith("/security/advisories/new")


@pytest.mark.parametrize("name", (*_FORMS, "config.yml"))
def test_the_linked_pages_exist(name):
    """Each link into this repository names a file of it."""
    text = (_FOLDER / name).read_text(encoding="utf-8")
    pages = re.findall(re.escape(_BLOB) + r"([^)\s#]+)", text)
    assert pages or name == "4-guide.yml"  # the one form that sends nobody to a page first
    assert [page for page in pages if not (_REPO / page).is_file()] == []


def _options(name: str, element_id: str) -> list[str]:
    """The options of the dropdown ``element_id`` of the form ``name``."""
    return next(element["attributes"]["options"] for element in _load(name)["body"]
                if element.get("id") == element_id)


def test_the_problem_form_names_the_areas_of_the_window():
    """Each area of the navigation rail is an option, under its name on the
    rail and in the rail's order (ISS-5)."""
    pytest.importorskip("PySide6")
    from spacemissionstudio.gui.shell import RAIL_AREAS  # imported here: needs the GUI packages

    areas = [slot.label for slot in RAIL_AREAS]
    options = [option.split(" (")[0] for option in _options("1-problem.yml", "area")]
    assert [option for option in options if option in areas] == areas


def test_the_mission_form_names_the_groups_of_templates():
    """The groups are the ones of Home, in the same order (ISS-5)."""
    groups = _options("5-mission-help.yml", "template")
    assert groups[1:] == [category.title for category in catalog.CATEGORIES]
