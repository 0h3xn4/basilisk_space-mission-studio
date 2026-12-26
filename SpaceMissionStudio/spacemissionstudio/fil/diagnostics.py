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

"""Compiler diagnostics as findings (slice FIL-05; design
``docs/developer/firmware-in-the-loop-design.md`` section 11.3,
"Warnings are findings").

GCC, Clang and zig write ``file:line:column: warning: text [-Wflag]``;
MSVC and clang-cl write ``file(line): warning C4100: text`` or
``file(line,column): error C2065: text``. Each line of that form becomes
a :class:`Finding`, with the file, the line, the column, the severity,
the text and the flag or code. A finding in a file that the app wrote
(``generated``) is a bug of the app, and :func:`note_text` says so.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass

SEVERITIES = ("error", "warning", "note")

_GNU = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:\n]+?):(?P<line>\d+):(?:(?P<column>\d+):)?\s*"
                  r"(?P<severity>fatal error|error|warning|note):\s*(?P<text>.*?)\s*(?:\[(?P<flag>-W[^\]]+)\])?$")
_MSVC = re.compile(r"^(?P<file>[^()\n]+?)\((?P<line>\d+)(?:,(?P<column>\d+))?\)\s*:\s*"
                   r"(?P<severity>fatal error|error|warning|note)\s+(?P<flag>[A-Z]+\d+)\s*:\s*(?P<text>.*)$")
_LINKER = re.compile(r"(undefined reference to|unresolved external symbol|multiple definition of|"
                     r"duplicate symbol|ld returned|LNK\d{4})")


@dataclass(frozen=True)
class Finding:
    """One diagnostic of a compile or a link."""

    severity: str  # "error", "warning" or "note"
    text: str
    file: str = ""  # as the compiler wrote it: relative to the snapshot's folder for the app's own builds
    line: int = 0
    column: int = 0
    flag: str = ""  # "-Wshadow", "C4100"; "" when the compiler names none
    generated: bool = False  # in a file the app wrote: a bug of the app, not of the user's code

    def where(self) -> str:
        if not self.file:
            return ""
        return f"{self.file}:{self.line}" + (f":{self.column}" if self.column else "")


def parse(output: str, generated: Sequence[str] = ()) -> list[Finding]:
    """The findings in a compiler's or linker's ``output``, in order, each
    once. ``generated``: path prefixes (``"generated/"``) of the files the
    app wrote."""
    found: list[Finding] = []
    seen = set()
    for raw in output.splitlines():
        line = raw.rstrip()
        match = _MSVC.match(line.strip()) or _GNU.match(line.strip())
        if match is None:
            if _LINKER.search(line) and ("error" in line.lower() or "undefined" in line.lower()):
                finding = Finding("error", line.strip())
                if finding not in seen:
                    seen.add(finding)
                    found.append(finding)
            continue
        severity = match.group("severity").removeprefix("fatal ")
        file = match.group("file").strip().replace("\\", "/")
        finding = Finding(severity, match.group("text").strip(), file, int(match.group("line")),
                          int(match.group("column") or 0), match.group("flag") or "",
                          any(file.startswith(prefix) or f"/{prefix}" in file for prefix in generated))
        if finding not in seen:
            seen.add(finding)
            found.append(finding)
    return found


def note_text(finding: Finding) -> str:
    """The finding as one line of a NoteList: where, what, the flag; a
    finding in a generated file says it is the app's."""
    where = finding.where()
    text = f"{where}: {finding.text}" if where else finding.text
    if finding.flag:
        text += f" [{finding.flag}]"
    if finding.generated:
        text += " (in a file the app wrote: a bug of SpaceMissionStudio, please report it)"
    return text


def counts(findings: Iterable[Finding]) -> dict[str, int]:
    """How many findings of each severity."""
    result = {severity: 0 for severity in SEVERITIES}
    for finding in findings:
        result[finding.severity] = result.get(finding.severity, 0) + 1
    return result


def build_summary(result) -> str:
    """One line on a build: what, with which compiler, how long, how many
    findings; or why it failed."""
    found = counts(result.findings)
    issues = ", ".join(f"{n} {kind}{'s' if n != 1 else ''}" for kind, n in found.items() if n and kind != "note")
    if not result.succeeded:
        return f"Build failed: {result.error}"
    name = result.record.get("compiler", {}).get("name") or "the compiler"
    programs = " and ".join(sorted(result.programs))
    if result.reused:
        return f"Up to date: {programs} were built from these same files and flags with {name}."
    return f"Built {programs} with {name} in {result.seconds:.1f} s: {issues or 'no warnings'}."


def record(findings: Iterable[Finding]) -> list[dict]:
    """The findings as JSON data, for ``build.json``."""
    return [asdict(f) for f in findings]
