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
"""The type check's own logic (audit CQ-14, ``compliance/tools/type_check.py``)
and, where mypy is installed (CI's quality job installs it), the check
itself against its baseline."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "compliance" / "tools"))
import type_check  # noqa: E402

_OUTPUT = """\
spacemissionstudio/engine/a.py:10: error: Incompatible types in assignment  [assignment]
spacemissionstudio/engine/a.py:12:5: error: Incompatible types in assignment  [assignment]
spacemissionstudio\\schema\\b.py:3: error: Item "None" of "X | None" has no attribute "y"  [union-attr]
spacemissionstudio/engine/a.py:11: note: See https://mypy.rtfd.io
"""


def test_errors_are_counted_per_file_and_code_without_lines():
    """Two errors of one code in one file count 2 whatever their lines; a
    Windows path reads with forward slashes; notes are not errors."""
    assert type_check.counts(_OUTPUT) == {"spacemissionstudio/engine/a.py [assignment]": 2,
                                          "spacemissionstudio/schema/b.py [union-attr]": 1}


def test_a_new_error_and_a_fixed_one_each_give_a_message():
    """A count above the baseline asks to fix the new error, one below asks
    to write the baseline again, an unchanged one gives nothing."""
    found = type_check.findings({"a [x]": 3, "b [y]": 1, "c [z]": 2}, {"a [x]": 2, "b [y]": 1, "c [z]": 4})
    assert len(found) == 2
    assert "a [x]: 3" in found[0] and "fix the new" in found[0]
    assert "c [z]: 2" in found[1] and "write the baseline" in found[1]


@pytest.mark.skipif(importlib.util.find_spec("mypy") is None, reason="mypy is not installed (CI's quality job has it)")
def test_schema_and_engine_have_no_type_error_beyond_the_baseline():
    """mypy on ``schema/`` and ``engine/`` finds exactly the errors the
    baseline counts: none new, none fixed without the baseline written
    again."""
    problems = type_check.findings(type_check.counts(type_check.run_mypy()), type_check.read_baseline())
    assert not problems, "\n".join(problems)
