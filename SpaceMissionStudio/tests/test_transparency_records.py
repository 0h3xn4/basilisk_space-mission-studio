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
"""The records of the transparency design, part 2 (decisions TR-1 to
TR-7): the design page, the owner's decisions, the backlog items and the
audit's header agree."""

import re
from pathlib import Path

_TOOL = Path(__file__).resolve().parent.parent
_DESIGN = _TOOL / "docs" / "developer" / "transparency-design.md"


def test_the_audit_header_does_not_say_that_nothing_was_done():
    """The Phase 0 audit's status line says that 2.0.0 implemented most of
    its plan and points to the CHANGELOG and the design (TR-7)."""
    header = (_TOOL / "docs" / "transparency_audit.md").read_text(encoding="utf-8").split("## Contents")[0]
    assert "Nothing in this document has been implemented" not in header
    assert "2.0.0" in header and "CHANGELOG.md" in header and "developer/transparency-design.md" in header


def test_each_owner_decision_is_recorded_and_named_in_the_design():
    """TR-1 to TR-5 (the owner's answers of 2026-12-01) each have a
    decisions entry and a row in the design's first section."""
    decisions = (_TOOL / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    design = _DESIGN.read_text(encoding="utf-8")
    first_section = design.split("## 1. The owner's decisions", 1)[1].split("\n## ", 1)[0]
    for number in range(1, 6):
        assert f"**Decision TR-{number}:" in decisions
        assert f"| TR-{number} |" in first_section


def _next_release() -> str:
    backlog = (_TOOL / "BACKLOG.md").read_text(encoding="utf-8")
    return backlog.split("## Next release", 1)[1].split("\n## ", 1)[0]


def _done() -> str:
    backlog = (_TOOL / "BACKLOG.md").read_text(encoding="utf-8")
    return backlog.split("## Done", 1)[1].split("\n## ", 1)[0]


# The slices of each release, in the releases' order (transparency-design.md, section 9).
_SLICE_COUNTS = {"R1a": 28, "R1b": 17, "R2": 22, "R3": 22, "R4": 21, "R5": 21, "R6": 21}


def _slices(text: str) -> dict[str, str]:
    """{slice id: its item text} of the transparency slices."""
    found = {}
    for item in re.split(r"\n- ", "\n" + text):
        match = re.search(r"\*\*(TR-R\d[ab]?-\d\d): ", item)
        if match:
            found[match.group(1)] = item
    return found


def test_every_release_is_in_the_backlog_as_slices_of_at_most_8_hours():
    """R1a to R6 are under "Next release" as slices (TR-8), in the
    releases' order, each of at most about 8 hours, with a goal, files,
    tests, done criteria, and "After:" ids that exist (a done slice is
    named in "Done"). A release whose slices are all done leaves the list;
    the releases still to do, if any, are the last ones of the order. No
    slice is lost: each is under "Next release" or in "Done"."""
    slices = _slices(_next_release())
    done = set(re.findall(r"TR-R\d[ab]?-\d\d", _done()))
    releases = [re.match(r"TR-(R\d[ab]?)-", sid).group(1) for sid in slices]
    order = list(_SLICE_COUNTS)
    left = sorted(set(releases), key=order.index)
    assert left == order[len(order) - len(left):], "only finished releases leave the list"
    every_slice = {f"TR-{name}-{n:02d}" for name, count in _SLICE_COUNTS.items() for n in range(1, count + 1)}
    assert done | set(slices) == every_slice, "each slice is under Next release or in Done"
    assert releases == sorted(releases, key=order.index), "the releases are in order"
    for sid, item in slices.items():
        hours = int(re.search(r"About\s+(\d+)\s+hours", item).group(1))
        assert hours <= 8, sid
        for part in ("Goal:", "Files:", "Tests:", r"Done\s+when:"):
            assert re.search(part, item), (sid, part)
        after = re.search(r"After:\s+(.*?)\.\s", item, re.S).group(1)
        for name in re.split(r",\s+", after):
            assert name == "none" or name in slices or name in done, (sid, name)
            if name.startswith("TR-") and name not in done:
                assert name in slices and list(slices).index(name) < list(slices).index(sid), (sid, name)


def test_the_transparency_slices_come_after_every_other_item():
    """The owner's order (TR-8): every other item of "Next release" comes
    before the first transparency slice; a slice marked as in progress
    names its branch and date, so that the weekly run skips it. With every
    slice done, the sentence about the slices below is gone too."""
    text = _next_release()
    match = re.search(r"\*\*TR-R\d[ab]?-\d\d", text)
    if match is None:
        assert "come after every item above" not in text
        return
    first = match.start()  # the first slice still to do
    assert "come after every item above" in text[:first]
    for sid, item in _slices(text).items():
        if "**In progress**" in item:  # a slice in work names its branch, so the weekly run skips it
            assert re.search(r"\*\*In progress\*\* \(branch [\w./-]+, \d{4}-\d\d-\d\d\)", item), sid
    rest = text[text.rindex("\n- ", 0, first):]
    assert all(m.startswith("**") for m in re.findall(r"^- (\S+)", rest, re.M))
    assert not re.search(r"^- (?!\*\*)", rest, re.M), "only slices after the first transparency slice"


def test_the_design_holds_no_local_paths():
    """The design is a repository document: no path of a developer's
    machine or session."""
    design = _DESIGN.read_text(encoding="utf-8")
    assert not re.search(r"/tmp/|/home/|/root/|[A-Z]:\\\\", design)
