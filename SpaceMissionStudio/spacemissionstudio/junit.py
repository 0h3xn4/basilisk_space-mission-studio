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
"""Test results as JUnit XML and as a Markdown summary, for CI systems
(FSW review slice SW-13; ``sil --junit`` and ``fil test --junit`` share
it, as the review's FIL plan change 4 asks).

The XML follows the common JUnit schema that GitLab, Jenkins, GitHub
actions and Azure read: one ``testsuite`` in a ``testsuites`` root, one
``testcase`` per check, with ``failure``, ``error`` or ``skipped`` and
the case's own output in ``system-out``.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

PASSED, FAILED, ERROR, SKIPPED = "passed", "failed", "error", "skipped"


@dataclass
class TestCase:
    """One check: its name and group (``classname``), its time, and the
    message of a failure, an error or a skip (none: it passed)."""

    __test__ = False  # not a pytest test class

    name: str
    classname: str
    time_s: float = 0.0  # [s]
    failure: str | None = None
    error: str | None = None
    skipped: str | None = None
    output: str = ""

    @property
    def outcome(self) -> str:
        if self.error is not None:
            return ERROR
        if self.failure is not None:
            return FAILED
        return SKIPPED if self.skipped is not None else PASSED


def _clean(text: str) -> str:
    """``text`` without the characters XML 1.0 cannot hold."""
    return "".join(c for c in text if c in "\t\n\r" or ord(c) >= 0x20)


def junit_xml(suite: str, cases: Sequence[TestCase], properties: dict[str, str] | None = None) -> str:
    """The cases as JUnit XML (UTF-8 text with its declaration)."""
    counts = {kind: sum(1 for c in cases if c.outcome == kind) for kind in (FAILED, ERROR, SKIPPED)}
    total = f"{sum(c.time_s for c in cases):.3f}"
    root = ET.Element("testsuites", name=suite, tests=str(len(cases)), failures=str(counts[FAILED]),
                      errors=str(counts[ERROR]), skipped=str(counts[SKIPPED]), time=total)
    element = ET.SubElement(root, "testsuite", name=suite, tests=str(len(cases)), failures=str(counts[FAILED]),
                            errors=str(counts[ERROR]), skipped=str(counts[SKIPPED]), time=total)
    if properties:
        props = ET.SubElement(element, "properties")
        for key, value in properties.items():
            ET.SubElement(props, "property", name=key, value=_clean(str(value)))
    for case in cases:
        item = ET.SubElement(element, "testcase", name=_clean(case.name), classname=_clean(case.classname),
                             time=f"{case.time_s:.3f}")
        for tag in ("failure", "error", "skipped"):
            message = getattr(case, tag)
            if message is not None:
                first = message.splitlines()[0] if message else ""
                node = ET.SubElement(item, tag, message=_clean(first))
                node.text = _clean(message)
        if case.output:
            ET.SubElement(item, "system-out").text = _clean(case.output)
    ET.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def markdown_summary(title: str, cases: Sequence[TestCase]) -> str:
    """The cases as a Markdown table under a heading with the counts (for a
    CI job summary, such as ``$GITHUB_STEP_SUMMARY``)."""
    counts = {kind: sum(1 for c in cases if c.outcome == kind) for kind in (PASSED, FAILED, ERROR, SKIPPED)}
    verdict = "FAILED" if counts[FAILED] or counts[ERROR] else "PASSED"
    lines = [f"## {title}: {verdict}", "",
             f"{counts[PASSED]} passed, {counts[FAILED]} failed, {counts[ERROR]} errors, {counts[SKIPPED]} skipped.",
             "", "| Result | Check | Group | Message |", "|---|---|---|---|"]
    for case in cases:
        message = case.error or case.failure or case.skipped or ""
        lines.append(f"| {case.outcome} | {_cell(case.name)} | {_cell(case.classname)} | "
                     f"{_cell(message.splitlines()[0] if message else '')} |")
    return "\n".join(lines) + "\n"


def write(path: str | Path, text: str) -> None:
    """Writes ``text`` (UTF-8), making the folder."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
