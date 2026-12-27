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
"""docs/DESIGN.md against the code: its colour token table is the theme
package's, its shortcut table the menus', and no GUI module outside
gui/theme/ writes a colour, a font family or a pixel size of its own
(docs/ui/UI_OVERHAUL.md, "Tokens": "No hex colour, font family or pixel
size appears anywhere else in GUI code; a test enforces this")."""

import io
import re
import tokenize
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_DESIGN = _ROOT / "docs" / "DESIGN.md"
_GUI = _ROOT / "spacemissionstudio" / "gui"
_COLOUR = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b|\brgba?\(")
# A CSS size or font in a string, and a font family by name.
_SIZE = re.compile(r"\b\d+(?:\.\d+)?(?:px|pt)\b|font-size|font-weight|font-family")
_FAMILY = re.compile(r"\b(?:Inter|JetBrains|Plex|monospace|sans-serif|Helvetica|Arial|Segoe|Consolas|Courier)\b")
# Code that sets a font size or family, or a style sheet, itself.
_CALLS = re.compile(r"\.(?:setPointSize|setPointSizeF|setPixelSize|setFamily|setFamilies|setStyleSheet)\(|"
                    r"\bQFont\(\s*['\"]")
_NAMED = re.compile(r"\bQt\.(?:GlobalColor\.)?(?!transparent\b)(?:red|green|blue|black|white|gray|darkGray|lightGray|"
                    r"yellow|cyan|magenta|darkRed|darkGreen|darkBlue)\b")

# The colours a GUI module may write itself, with why: data or an image,
# never the UI's own chrome.
# A string's text: a STRING token, or an f-string's literal parts.
_TEXT_TOKENS = {tokenize.STRING, tokenize.FSTRING_MIDDLE}
_ALLOWED = {
    "model_view_widget.py": {"rgb("},  # a 3D part's own colour (data, picked by the user)
    "native_model_view.py": {"rgb("},  # the same colours, handed to the C++ view
}
# Lines that may set a style sheet themselves, with why.
_ALLOWED_CALLS = {
    "model_editor_dialog.py": {"swatch_style("},  # the swatch of a user-picked colour (theme.palettes.swatch_style)
}


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:end if end >= 0 else len(text)]


@pytest.mark.requires_gui
def test_the_token_table_matches_the_theme():
    """Each token of the theme is one row of DESIGN.md's token table, with
    its light and dark values; no row names a token the theme does not
    have."""
    from spacemissionstudio.gui.theme import tokens

    light, dark = tokens.tokens("light"), tokens.tokens("dark")
    rows = re.findall(r"^\| `([a-z][a-z0-9_.]*)` \| `(#[0-9A-F]{6})` \| `(#[0-9A-F]{6})` \|", _DESIGN.read_text(),
                      re.MULTILINE)
    assert {key: (lt, dk) for key, lt, dk in rows} == {key: (light[key], dark[key]) for key in light}
    assert len(rows) == len(light)


@pytest.mark.requires_gui
def test_the_shortcut_table_matches_the_registry(qtbot, monkeypatch):
    """Every command of the action registry with a shortcut is a row of
    DESIGN.md's shortcut table ("Category > Command") with its first
    shortcut; every row is such a command. A row naming a standard key has
    that key's first binding on the running platform (none: no shortcut),
    whatever its Keys column says (Redo is Ctrl+Y offscreen)."""
    from PySide6.QtGui import QKeySequence
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    found = {f"{command.category} > {command.label}": command.action.shortcuts()[0].toString()
             for command in window.commands if command.action.shortcuts()}
    table = _section(_DESIGN.read_text(), "| Command | Keys | Standard key |").split("\n\n")[0]  # this table only
    rows = re.findall(r"^\| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|$", table, re.MULTILINE)[1:]  # past the header
    expected = {}
    for command, keys, standard in rows:
        if command == "---":
            continue
        if standard != "-":
            bindings = QKeySequence.keyBindings(getattr(QKeySequence.StandardKey, standard))
            keys = bindings[0].toString() if bindings else None
        if keys is not None:
            expected[command] = keys
    assert expected == found
    assert {command for command, _keys, standard in rows if standard == "-"} <= set(found)


def _docstring(previous_type) -> bool:
    """A string token that is a statement of its own: a docstring."""
    return previous_type in (None, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)


def test_no_hard_coded_style_outside_the_theme():
    """No string in gui/ outside gui/theme/ holds a colour (#rrggbb, #rgb,
    rgb()/rgba()), a CSS size, weight or font family, or a font family by
    name; no code names a Qt colour or sets a font size, a font family or
    a style sheet itself; beyond the listed exceptions. Widgets take the
    theme's tokens, fonts and roles."""
    found = {}
    for path in sorted(_GUI.rglob("*.py")):
        if path.relative_to(_GUI).parts[0] == "theme":
            continue
        name = path.relative_to(_GUI).as_posix()
        source = path.read_text(encoding="utf-8")
        previous = None
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type in (tokenize.COMMENT, tokenize.NL):
                continue
            if token.type in _TEXT_TOKENS and not (token.type == tokenize.STRING and _docstring(previous)):
                hits = {m for rx in (_COLOUR, _SIZE, _FAMILY) for m in rx.findall(token.string)}
                extra = hits - _ALLOWED.get(name, set())
                if extra:
                    found.setdefault(name, set()).update(extra)
            previous = token.type
        for match in _NAMED.finditer(source):
            found.setdefault(name, set()).add(match.group(0))
        for line in source.splitlines():
            code = line.split("#", 1)[0]
            if _CALLS.search(code) and not any(ok in code for ok in _ALLOWED_CALLS.get(name, ())):
                found.setdefault(name, set()).add(code.strip())
    assert found == {}


def test_every_graphics_scene_restyles_on_a_theme_change():
    """A GUI module that draws a ``QGraphicsScene`` (the Pipeline lane
    graph, TR-R2-14) paints its colours itself, so it restyles on
    ``theme.on_change`` (CLAUDE.md, "Live theme switch") and takes its
    colours from ``theme.TOKENS``."""
    found = []
    for path in sorted(_GUI.rglob("*.py")):
        if path.relative_to(_GUI).parts[0] == "theme":
            continue
        source = path.read_text(encoding="utf-8")
        if "QGraphicsScene(" in source:
            found.append(path.name)
            assert "theme.on_change(" in source, path.name
            assert "theme.TOKENS[" in source, path.name
    assert "pipeline_view.py" in found


_SPACING_CALLS = {"addSpacing", "setSpacing", "setHorizontalSpacing", "setVerticalSpacing", "setContentsMargins"}


def _bare_number(node) -> bool:
    """A literal pixel count other than 0 (``8``, ``-4``), not one worked
    out from a token (``SPACE["xs"] // 2``)."""
    import ast

    if isinstance(node, ast.UnaryOp):
        node = node.operand
    return (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool) and node.value != 0)


def test_layout_gaps_come_from_the_spacing_tokens():
    """Every gap and margin a GUI layout sets outside gui/theme/ comes from
    the spacing tokens (theme.SPACE, theme.FORM_SPACING and the tokens built
    on them), never a bare number: the 4 px grid of CLAUDE.md's design rule
    3 holds, and one change in typography.py moves every page at once
    (UX/UI review 2026-12). 0 is allowed: no gap is not a size."""
    import ast

    found = []
    for path in sorted(_GUI.rglob("*.py")):
        if path.relative_to(_GUI).parts[0] == "theme":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in _SPACING_CALLS and any(_bare_number(arg) for arg in node.args)):
                found.append(f"{path.relative_to(_GUI).as_posix()}:{node.lineno}: {ast.unparse(node)}")
    assert found == []


def test_every_spacing_token_is_on_the_grid():
    """The spacing scale and the form gaps are multiples of 4 px."""
    from spacemissionstudio.gui.theme import FORM_SPACING, SPACE

    assert all(value % 4 == 0 for value in (*SPACE.values(), *FORM_SPACING.values()))
