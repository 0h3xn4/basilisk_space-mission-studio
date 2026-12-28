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
"""A test outside ``tests/gui`` that makes a picture asks for the
application object first (fixture ``qapp`` or ``qtbot``, decision QAPP-1).

Qt fills its list of image plugins once in a process, at the first
picture. The Qt of the Windows package finds its plugins through
``bin/qt.conf``, which Qt reads only when an application object exists. A
picture made before that left the list empty: every later JPEG in that
process was an "Unsupported image format". The Earth test of
``tests/gui/test_icons.py`` then failed when it ran in the same worker
(Windows, develop on d9cc93e and the 2.35.0 release run, 2026-12-28).

``tests/gui/conftest.py`` makes the application object for each test there.
"""

import ast
from pathlib import Path

_TESTS = Path(__file__).resolve().parent
_PICTURES = {"QIcon", "QImage", "QImageReader", "QImageWriter", "QMovie", "QPixmap"}
_APP = {"qapp", "qtbot"}


def _pictures_without_the_app(source: str) -> list[str]:
    """The functions of ``source``, or its module level, that name a class
    of ``_PICTURES`` and do not ask for a fixture of ``_APP``. Code in a
    string, which a child process runs, is not looked at."""
    found = []
    for node in ast.parse(source).body:
        for part in node.body if isinstance(node, ast.ClassDef) else [node]:
            if isinstance(part, (ast.Import, ast.ImportFrom)):
                continue
            is_function = isinstance(part, (ast.FunctionDef, ast.AsyncFunctionDef))
            if is_function and _APP & {argument.arg for argument in part.args.args}:
                continue
            names = {n.id for n in ast.walk(part) if isinstance(n, ast.Name)}
            names |= {n.attr for n in ast.walk(part) if isinstance(n, ast.Attribute)}
            if names & _PICTURES:
                found.append(part.name if is_function else f"line {part.lineno}")
    return found


def test_a_test_that_makes_a_picture_has_the_application_object():
    """Outside ``tests/gui``, each such test asks for ``qapp`` or ``qtbot``."""
    found = [f"{path.relative_to(_TESTS).as_posix()}: {name}"
             for path in sorted(_TESTS.rglob("*.py")) if _TESTS / "gui" not in path.parents
             for name in _pictures_without_the_app(path.read_text(encoding="utf-8"))]
    assert not found, "add the fixture qapp (decision QAPP-1): " + ", ".join(found)


def test_the_check_sees_a_picture_made_without_the_application_object():
    """The check names a test that reads a picture without the fixture, and
    accepts it with the fixture and in a child's code."""
    body = "    from PySide6.QtGui import QImage\n    assert not QImage.fromData(b'').isNull()\n"
    assert _pictures_without_the_app(f"def test_it():\n{body}") == ["test_it"]
    assert _pictures_without_the_app(f"def test_it(qapp):\n{body}") == []
    assert _pictures_without_the_app("def test_it():\n    run('QImage(1, 1)')\n") == []
