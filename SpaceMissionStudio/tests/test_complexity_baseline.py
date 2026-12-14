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
"""Coding standard rule C-7 (complexity <= 15 for new or changed
functions) as a test, against ``compliance/complexity_baseline.json``
(audit CQ-03: the rule was not enforced and the metrics record was two
months and four times the code size behind)."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "compliance" / "tools"))
import metrics  # noqa: E402

_HAS_RUFF = importlib.util.find_spec("ruff") is not None


@pytest.fixture(scope="module")
def every_function():
    """Every function's complexity, measured once (ruff C901)."""
    if not _HAS_RUFF:
        pytest.skip("ruff is not installed")
    return metrics.qualified(metrics.complexities())


def test_no_function_is_more_complex_than_the_baseline_allows(every_function):
    """No function is above complexity 15 unless the baseline lists it,
    none is more complex than listed, and the baseline lists none that got
    simpler or is gone (the list only shrinks)."""
    findings = metrics.complexity_findings(every_function, metrics.read_baseline())
    assert not findings, "\n".join(findings) + (
        "\n\nAfter a split or a justified change: python compliance/tools/metrics.py --write-complexity-baseline")


def test_the_rule_finds_each_kind_of_breach():
    """The check on made-up numbers: a new function above the limit, a
    listed one more complex, a listed one simpler and a listed one gone
    each give one message; a function at the limit and a listed one
    unchanged give none."""
    current = {"a.py::new": 16, "a.py::at_limit": 15, "a.py::same": 20, "a.py::worse": 21, "a.py::better": 17}
    baseline = {"a.py::same": 20, "a.py::worse": 20, "a.py::better": 19, "a.py::gone": 30}
    found = metrics.complexity_findings(current, baseline)
    assert len(found) == 4
    assert [key for key in ("new", "worse", "better", "gone") if any(f"a.py::{key} " in m for m in found)] == [
        "new", "worse", "better", "gone"]


def test_a_qualified_name_tells_methods_of_one_name_apart(tmp_path, monkeypatch):
    """Two methods named ``validate`` in two classes keep one key each,
    and the key does not hold the line number."""
    module = tmp_path / "m.py"
    module.write_text("class A:\n    def validate(self):\n        pass\n\n\n"
                      "class B:\n    def validate(self):\n        def inner():\n            pass\n",
                      encoding="utf-8")
    monkeypatch.setattr(metrics, "TOOL", tmp_path)
    keys = metrics.qualified([("m.py:2 validate", 3), ("m.py:7 validate", 4), ("m.py:8 inner", 1)])
    assert keys == {"m.py::A.validate": 3, "m.py::B.validate": 4, "m.py::B.validate.inner": 1}


def test_the_metrics_record_is_current(every_function):
    """``compliance/metrics.md`` lists the functions the baseline allows
    above the limit, and its package size is within 10 % of the code's:
    the record is written again (``metrics.py``) when the code moves on."""
    text = (metrics.ROOT / "metrics.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| `([^`]+)` \| \d+ \|$", text, flags=re.MULTILINE))
    assert listed == set(metrics.read_baseline()), "write compliance/metrics.md again (compliance/tools/metrics.py)"
    recorded = int(re.search(r"^\| Size \(SLOC, package\) \| (\d+) \|$", text, flags=re.MULTILINE).group(1))
    measured = sum(metrics.sloc(path) for path in metrics.PACKAGE.rglob("*.py"))
    assert abs(measured - recorded) <= 0.1 * recorded, (
        f"compliance/metrics.md records {recorded} SLOC, the package has {measured}: write it again")
