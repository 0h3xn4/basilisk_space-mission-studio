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
"""Rules for the tests themselves (coding standard C-9, audit F12).

- Every subprocess that a test starts has a time limit, so a child that
  hangs fails its test in minutes instead of holding a CI shard until the
  job's own timeout (a Windows runner waited 75 minutes, 2026-12-13).
- Every test has a docstring that says what it checks (C-9). The tests
  that had none when this rule became a test (CQ-16) are listed in
  ``tests/data/tests_without_docstring.txt``; the list can only get
  shorter."""

from __future__ import annotations

import ast
import functools
from pathlib import Path

_TESTS = Path(__file__).resolve().parent
_UNDOCUMENTED = _TESTS / "data" / "tests_without_docstring.txt"
_SUBPROCESS_CALLS = {"run", "call", "check_call", "check_output"}


@functools.cache
def _modules() -> list[tuple[str, ast.Module]]:
    """Every Python file under ``tests/``, parsed, with its path relative
    to ``tests/`` (forward slashes)."""
    return [(path.relative_to(_TESTS).as_posix(), ast.parse(path.read_text(encoding="utf-8")))
            for path in sorted(_TESTS.rglob("*.py")) if "__pycache__" not in path.parts]


def subprocess_calls_without_timeout(name: str, tree: ast.Module) -> list[str]:
    """``file:line`` of each ``subprocess.run`` (``call``, ``check_call``,
    ``check_output``) in ``tree`` that passes no ``timeout``."""
    found = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"
                and node.func.attr in _SUBPROCESS_CALLS
                and not any(keyword.arg in ("timeout", None) for keyword in node.keywords)):  # None: **kwargs
            found.append(f"{name}:{node.lineno}")
    return found


def undocumented_tests(name: str, tree: ast.Module) -> list[str]:
    """``file::test`` of each test function in a ``test_*.py`` file (also
    in a class) that has no docstring."""
    if not Path(name).name.startswith("test_"):
        return []
    return [f"{name}::{node.name}" for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")
            and not ast.get_docstring(node)]


def _listed() -> list[str]:
    """The entries of the list, without its comment lines."""
    return [line.strip() for line in _UNDOCUMENTED.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]


def test_every_subprocess_a_test_starts_has_a_time_limit():
    """No ``subprocess.run``, ``call``, ``check_call`` or ``check_output``
    in the tests is without ``timeout=``."""
    missing = [where for name, tree in _modules() for where in subprocess_calls_without_timeout(name, tree)]
    assert not missing, "give these subprocess calls a timeout:\n" + "\n".join(missing)


def test_the_subprocess_rule_finds_a_call_without_timeout_and_accepts_one_with():
    """The finder of the rule above, on a small module: a call without a
    limit is found, one with ``timeout=`` or ``**kwargs`` is not."""
    tree = ast.parse("import subprocess\n"
                     "subprocess.run(['a'])\n"
                     "subprocess.check_output(['b'], timeout=5)\n"
                     "subprocess.run(['c'], **options)\n"
                     "other.run(['d'])\n")
    assert subprocess_calls_without_timeout("x.py", tree) == ["x.py:2"]


def test_every_new_test_has_a_docstring():
    """Coding standard C-9: a test without a docstring fails this test
    unless it is in the list of those that had none in December 2026."""
    allowed = set(_listed())
    missing = [test for name, tree in _modules() for test in undocumented_tests(name, tree)
               if test not in allowed]
    assert not missing, "C-9: give these tests a docstring that says what they check:\n" + "\n".join(missing)


def test_the_list_of_tests_without_docstring_only_gets_shorter():
    """Each entry of the list is a test that still exists and still has
    no docstring, listed once and in order: a test that got a docstring,
    was renamed or was removed leaves the list."""
    listed = _listed()
    assert listed == sorted(set(listed)), "keep the list sorted, each test once"
    current = {test for name, tree in _modules() for test in undocumented_tests(name, tree)}
    stale = [test for test in listed if test not in current]
    assert not stale, f"remove these from {_UNDOCUMENTED.name} (documented, renamed or gone):\n" + "\n".join(stale)


def test_the_docstring_rule_finds_only_tests_without_one():
    """The finder of the rule above: a test function or method without a
    docstring is found; a documented test, a helper and a file that is not
    a test file are not."""
    tree = ast.parse("def test_a():\n    pass\n"
                     "def test_b():\n    '''Checks b.'''\n"
                     "def helper():\n    pass\n"
                     "class TestC:\n    def test_d(self):\n        pass\n")
    assert undocumented_tests("test_x.py", tree) == ["test_x.py::test_a", "test_x.py::test_d"]
    assert undocumented_tests("helpers.py", tree) == []
