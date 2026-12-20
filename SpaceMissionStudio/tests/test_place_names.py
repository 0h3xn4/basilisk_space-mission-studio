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

"""The texts of the window name a place as the window does (decisions
DOC-48 and DOC-49): the Reference data window, Scenario › Environment and
the spacecraft's page with its sections, never "Reference data dialog",
"Propagation Setup dialog" or "Spacecraft editor". The flight-software
export's TRACEABILITY.md names each section and group that is in the
spacecraft's page."""

import ast
import re
from pathlib import Path

from spacemissionstudio.fsw_export import traceability

_PACKAGE = Path(__file__).resolve().parents[1] / "spacemissionstudio"
_OLD_NAMES = ("Reference data dialog", "Propagation Setup dialog", "Spacecraft editor",
              # the spacecraft page's sections before they were cut by subject (workspaces review W0-1)
              "Orbit / mass", "Power / propulsion", "Power/propulsion", "Sensors / actuators", "Sensors/actuators tab",
              "Budget (AD10)", "Attitude control tab", "Attitude control section", "› Attitude control",
              "> Attitude control")


def _texts(path: Path) -> list[str]:
    """The string constants of ``path`` that are no docstring."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.body and isinstance(node.body[0], ast.Expr)
                  and isinstance(node.body[0].value, ast.Constant)}
    return [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)
            and isinstance(node.value, str) and id(node) not in docstrings]


def test_no_text_of_the_app_names_an_old_place():
    """A text the app shows or writes (a tooltip, a message, a generated
    file) names no dialog or editor that the window does not have."""
    found = [(path.relative_to(_PACKAGE).as_posix(), old) for path in sorted(_PACKAGE.rglob("*.py"))
             for text in _texts(path) for old in _OLD_NAMES if old in " ".join(text.split())]
    assert found == []


def test_no_template_description_names_an_old_place():
    """The bundled templates' descriptions name the spacecraft page's
    sections as the window does (workspaces review W0-1)."""
    import json

    found = [(path.name, old) for path in sorted((_PACKAGE / "scenarios" / "templates").glob("*.json"))
             for old in _OLD_NAMES if old in json.loads(path.read_text(encoding="utf-8")).get("description", "")]
    assert found == []


def test_traceability_names_the_sections_and_groups_of_the_spacecraft_page():
    """Each GUI place of TRACEABILITY.md is "Scenario > Spacecraft >
    (name) > <section> > <group>", a section of the spacecraft's page and
    a group of that page (the momentum management is in Attitude, not in
    Sensors and actuators)."""
    editor = (_PACKAGE / "gui" / "spacecraft_editor.py").read_text(encoding="utf-8")
    sections = ast.literal_eval(re.search(r"^TAB_TITLES = (\(.*?\))$", editor, re.MULTILINE | re.DOTALL).group(1))
    groups = re.findall(r'QGroupBox\(\s*"([^"]+)"', editor)
    places = [source.gui for source in [*traceability.MODULE_FIELDS.values(),
                                        *traceability.CONSTANT_MESSAGES.values()] if source.gui != "-"]
    assert places
    for place in places:
        parts = place.split(":")[0].split(" > ")
        assert parts[:3] == ["Scenario", "Spacecraft", "(name)"], place
        assert parts[3] in sections, place
        assert all(any(group.startswith(part) for group in groups) for part in parts[4:]), place
