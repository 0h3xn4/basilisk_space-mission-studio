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
"""Every GUI test that compares a width, a height or a line count with a
limit measures in the app's own look (fixture ``app_look``, decision
STUDY-2). Without it the test measures the font and style that earlier
tests in its worker left, and it fails only in some orders of the tests
(Windows, develop on f8bbff7 and fa7022d, 2026-12-26)."""

import ast
import re
from pathlib import Path

_GUI_TESTS = Path(__file__).resolve().parent / "gui"
_LOOKS = {"app_look"}  # a fixture that gives the app's look; others that use it are found below
_SIZE = re.compile(r"(minimumSizeHint|sizeHint\(\)|\.width\(\)|\.height\(\)|fontMetrics|horizontalAdvance|"
                   r"boundingRect|geometry\(\)|\.size\(\)|lines\(\))")
# A check that holds or not by the look alone: a scroll bar with room to scroll, a text cut short.
_FIT = re.compile(r"ScrollBar\(\)\.(maximum|isVisible)\(\)|elided|[Ss]crolls?_?[Ss]ideways|scrolling")
_CHECK = re.compile(r"^\s*(assert\b|return\b|pytest\.fail|.*waitUntil)")
# Tests that measure no look-dependent size: a height above 0, a pixel's colour, or a list that lines up
# with the Scenario tree (row heights compared with each other, left edges compared with each other).
_NOT_LOOK_DEPENDENT = {
    "test_orbit_workspace.py::test_the_orbit_list_has_the_scenario_trees_rows_and_edge",
    "test_workspace_kit.py::test_every_workspace_list_has_the_scenario_trees_rows_and_edge",
    "test_formation_diagram_widget.py::test_setting_a_diagram_gives_the_widget_real_height",
    "test_formation_diagram_widget.py::test_constructor_accepts_an_initial_diagram",
    "test_scenario_explainer_widget.py::test_rich_scenario_renders_a_formation_diagram",
    "test_sky_view_widget.py::test_the_sky_view_shows_the_run_and_follows_the_time_cursor",
}


def _is_fixture(node: ast.FunctionDef) -> bool:
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if (isinstance(target, ast.Attribute) and target.attr == "fixture") or \
                (isinstance(target, ast.Name) and target.id == "fixture"):
            return True
    return False


def _fixtures(source: str) -> dict[str, tuple[str, set[str]]]:
    """Name: (source, the fixtures it asks for), for each fixture in ``source``."""
    tree = ast.parse(source)
    return {node.name: (ast.get_source_segment(source, node) or "", {a.arg for a in node.args.args})
            for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and _is_fixture(node)}


def _themed(fixtures: dict[str, tuple[str, set[str]]]) -> set[str]:
    """The fixtures that apply the theme or ask for one that does."""
    themed = set(_LOOKS)
    grew = True
    while grew:
        grew = False
        for name, (source, wants) in fixtures.items():
            if name not in themed and ("apply_theme" in source or wants & themed):
                themed.add(name)
                grew = True
    return themed


def _measures(body: str) -> bool:
    """A check in ``body`` compares a size with a limit, or asks whether something scrolls or is cut."""
    return any(_CHECK.match(line) and ((_SIZE.search(line) and re.search(r"[<>]", line)) or _FIT.search(line))
               for line in body.splitlines()[1:])


def _measuring_helpers(helpers: dict[str, str]) -> set[str]:
    """The module's helper functions that measure, or call one that does."""
    found = {name for name, body in helpers.items() if _measures(body)}
    grew = True
    while grew:
        grew = False
        for name, body in helpers.items():
            if name not in found and any(re.search(rf"\b{other}\(", body) for other in found):
                found.add(name)
                grew = True
    return found


def _measuring_tests_without_the_look() -> list[str]:
    conftest = _fixtures((_GUI_TESTS / "conftest.py").read_text(encoding="utf-8"))
    found = []
    for path in sorted(_GUI_TESTS.glob("test_*.py")):
        source = path.read_text(encoding="utf-8")
        themed = _themed({**conftest, **_fixtures(source)})
        functions = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)]
        bodies = {node.name: ast.get_source_segment(source, node) or "" for node in functions}
        measuring = _measuring_helpers({name: body for name, body in bodies.items() if not name.startswith("test_")})
        for node in functions:
            if not node.name.startswith("test_"):
                continue
            body = bodies[node.name]
            measures = _measures(body) or any(re.search(rf"\b{helper}\(", body) for helper in measuring)
            if measures and not ({a.arg for a in node.args.args} & themed) and "apply_theme" not in body:
                found.append(f"{path.name}::{node.name}")
    return found


def test_each_gui_test_that_measures_a_size_takes_the_app_s_look():
    """A test listed here compares a size with a limit in whatever look
    the tests before it left: give it ``app_look``."""
    missing = [name for name in _measuring_tests_without_the_look() if name not in _NOT_LOOK_DEPENDENT]
    assert not missing, "\n".join(missing)


def test_the_tests_left_out_still_exist_and_still_measure():
    """No stale entry: each test left out above is still found by the scan."""
    assert _NOT_LOOK_DEPENDENT <= set(_measuring_tests_without_the_look())
