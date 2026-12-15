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
"""Generate the test-case lists of the SUITP and the SVS (ECSS-E-ST-40C
K.2.1<8>, <9>, <11> and L.2.1<6>, <7>, <11>; remediation R14):

* ``compliance/docs/SUITP_test_cases.md``: the unit and integration tests
  (``tests/`` except ``tests/validation``);
* ``compliance/docs/SVS_test_cases.md``: the validation tests
  (``tests/validation``).

Read from the test sources with :mod:`ast` (nothing is imported or run).
A test design is a test file (its docstring describes it); a test case is a
test function (identifier ``<file>::<function>``, purpose from its
docstring, requirements from its ``requirement`` markers, level from its
markers and location). Usage::

    python compliance/tools/build_test_specs.py            # write both
    python compliance/tools/build_test_specs.py --check    # compare only

Both change with nearly every new test, so pull requests do not commit
them: the release regenerates them (``packaging/records.py``, decision
REC-4) and the release check runs ``--check``.
"""

from __future__ import annotations

import ast
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT.parent / "tests"


def _mark(node: ast.AST) -> tuple:
    """``(marker name, [string arguments])`` of a ``pytest.mark.<name>(...)`` node."""
    call = node if isinstance(node, ast.Call) else None
    target = call.func if call else node
    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Attribute) and \
            target.value.attr == "mark":
        args = [a.value for a in (call.args if call else []) if isinstance(a, ast.Constant)
                and isinstance(a.value, str)]
        return target.attr, args
    return None, []


def _module_marks(tree: ast.Module) -> list:
    marks = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets):
            values = node.value.elts if isinstance(node.value, (ast.List, ast.Tuple)) else [node.value]
            marks += [_mark(v) for v in values]
    return marks


def _first_sentence(doc: str) -> str:
    """The docstring's first sentence, at most 220 characters, as one
    table cell: a "|" becomes "/", and a "<" outside a code span becomes
    "&lt;", so that "<template name>" is not read as an HTML element
    (an unknown element hid the rest of the file in the PDF, decision
    PDF-15)."""
    text = " ".join((doc or "").split())
    end = text.find(". ")
    text = (text if end < 0 else text[:end + 1])[:220].replace("|", "/")
    pieces = re.split(r"((`+).*?\2)", text)  # code spans of one or more backticks, each with its backticks
    return "".join(piece if index % 3 == 1 else "" if index % 3 == 2 else piece.replace("<", "&lt;")
                   for index, piece in enumerate(pieces))


def collect() -> list:
    """Every test function, as a dict."""
    cases = []
    for path in sorted(TESTS.rglob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        module_marks = _module_marks(tree)
        rel = path.relative_to(TESTS.parent).as_posix()
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith("test_"):
                continue
            marks = module_marks + [_mark(d) for d in node.decorator_list]
            names = {name for name, _args in marks if name}
            requirements = [arg for name, args in marks if name == "requirement" for arg in args]
            if "validation" in path.parts:
                level = "validation"
            elif "requires_basilisk" in names or "gui" in path.parts:
                level = "integration"
            else:
                level = "unit"
            needs = [n for n, flag in (("Basilisk", "requires_basilisk" in names),
                                       ("Qt (offscreen)", "gui" in path.parts)) if flag]
            cases.append({"file": rel, "design_doc": _first_sentence(ast.get_docstring(tree) or ""),
                          "id": f"{rel}::{node.name}", "name": node.name,
                          "purpose": _first_sentence(ast.get_docstring(node) or ""),
                          "requirements": requirements, "level": level,
                          "parametrized": "parametrize" in names, "needs": needs})
    return cases


def _write(out: Path, title: str, intro: list, cases: list, check: bool = False) -> bool:
    """Write one test-case list; with ``check``, write nothing and return
    whether the file is current."""
    by_file = collections.OrderedDict()
    for case in cases:
        by_file.setdefault(case["file"], []).append(case)
    documented = sum(1 for c in cases if c["purpose"])
    traced = sum(1 for c in cases if c["requirements"])
    levels = collections.Counter(c["level"] for c in cases)
    lines = [f"# {title} (generated)", "", *intro, "",
             f"**{len(cases)} test functions in {len(by_file)} test designs** "
             f"({', '.join(f'{n} {k}' for k, n in sorted(levels.items()))}). "
             f"{documented} have a docstring stating their purpose; {len(cases) - documented} do not "
             f"(their purpose is their name). {traced} name the requirements they verify with a "
             "`requirement` marker; the others trace through the SRS validation matrix (SRS section 6).", "",
             "## Test designs", "", "| Test design (file) | Description | Cases | Level | Needs |",
             "|---|---|---|---|---|"]
    for file, file_cases in by_file.items():
        file_levels = sorted({c["level"] for c in file_cases})
        needs = sorted({n for c in file_cases for n in c["needs"]})
        lines.append(f"| `{file}` | {file_cases[0]['design_doc'] or '-'} | {len(file_cases)} | "
                     f"{', '.join(file_levels)} | {', '.join(needs) or '-'} |")
    lines += ["", "## Test cases", ""]
    for file, file_cases in by_file.items():
        lines += [f"### `{file}`", "", "| Test case | Purpose | Requirements | Level |", "|---|---|---|---|"]
        for c in file_cases:
            name = f"`{c['name']}`" + (" (parametrized)" if c["parametrized"] else "")
            lines.append(f"| {name} | {c['purpose'] or '-'} | {', '.join(c['requirements']) or '-'} | "
                         f"{c['level']} |")
        lines.append("")
    text = "\n".join(lines).rstrip("\n") + "\n"  # one final newline (pre-commit end-of-file-fixer)
    if check:
        current = out.is_file() and out.read_text(encoding="utf-8") == text
        print(f"{out.name}: {'current' if current else 'out of date'}")
        return current
    out.write_text(text, encoding="utf-8")
    print(f"{out.name}: {len(cases)} test cases, {len(by_file)} designs")
    return True


def build(check: bool = False) -> int:
    """Write both lists (or, with ``check``, only compare them: exit status 1
    when one is out of date; the release refreshes them, decision REC-4)."""
    cases = collect()
    common = ("Generated by `compliance/tools/build_test_specs.py` from the test sources (read with `ast`), at each "
              "release (decision REC-4). "
              "Identifier of a test case: `<file>::<function>`; a parametrized case runs once per parameter set. "
              "Inputs, expected outputs and the pass criterion of each case are its code: the fixtures and data "
              "it uses, and its assertions. A case passes when it runs to the end with every assertion true.")
    current = _write(ROOT / "docs" / "SUITP_test_cases.md", "Unit and integration test cases",
           [common, "", "Levels: *unit* runs without Basilisk or Qt; *integration* runs a Basilisk simulation or "
                        "the Qt GUI (offscreen)."],
           [c for c in cases if c["level"] != "validation"], check)
    current &= _write(ROOT / "docs" / "SVS_test_cases.md", "Validation test cases",
                      [common, "", "The validation cases V-01 to V-08 and their references are specified in "
                                   "`SVS.md`."],
                      [c for c in cases if c["level"] == "validation"], check)
    return 0 if current else 1


if __name__ == "__main__":
    sys.exit(build(check="--check" in sys.argv[1:]))
