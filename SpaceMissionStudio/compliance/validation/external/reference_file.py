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
"""One file per reference result of the external validation
(docs/validation.md): what program gave it, in which version, from which
inputs, and its numbers. The generators in this folder write the files into
``tests/data/validation/external/``; the tests only read them, so a
reference program is needed only to make them again."""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "tests" / "data" / "validation" / "external"
DIGITS = 12  # [-] significant digits kept of each number


def _rounded(value):
    if isinstance(value, dict):
        return {str(k): _rounded(v) for k, v in value.items()}
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, (list, tuple)):
        return [_rounded(v) for v in value]
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("a reference number is not finite")
    return float(f"{value:.{DIGITS}g}")


def write(name: str, program: str, script: str, inputs, results, note: str = "") -> Path:
    """Write the reference ``name``: ``program`` with its version, the
    ``script`` of this folder that made it, its inputs and its results."""
    DATA.mkdir(parents=True, exist_ok=True)
    record = {"reference": name, "program": program, "made_with": f"compliance/validation/external/{script}",
              "made_on": date.today().isoformat(), "note": note, "inputs": _rounded(inputs), "results": _rounded(results)}
    path = DATA / f"{name}.json"
    head = {k: v for k, v in record.items() if k not in ("inputs", "results")}
    lines = [f" {json.dumps(k)}: {json.dumps(v)}" for k, v in head.items()]
    for part in ("inputs", "results"):
        body = record[part]
        if isinstance(body, dict):
            rows = [f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in body.items()]
            lines.append(f' "{part}": {{\n' + ",\n".join(rows) + "\n }")
        else:
            lines.append(f' "{part}": {json.dumps(body)}')
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    print(f"{name}: {path.stat().st_size / 1024:.1f} KiB")
    return path
