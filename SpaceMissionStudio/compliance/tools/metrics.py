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
"""Collect the product metrics of ECSS-Q-ST-80C 7.1.5a and write
``compliance/metrics.json`` and ``compliance/metrics.md`` (remediation R11):

1. size: source lines of code per package (non-blank, non-comment lines);
2. complexity: McCabe cyclomatic complexity of every function, measured
   by ruff's C901 rule (mccabe), with the functions above the coding
   standard's limit (``docs/coding_standard.md`` rule C-7);
3. fault density: corrective commits touching the tool per thousand SLOC
   (a proxy: commit subjects starting with "Fix"; the problem reports of a
   nonconformance system would replace it, human action H05);
4. test coverage: statement and branch coverage from ``coverage.json``
   (``pytest --cov=spacemissionstudio --cov-branch --cov-report=json``);
5. number of failures: failed and errored tests from a JUnit XML report
   (``pytest --junitxml=...``), when given.

Rule C-7 is enforced against ``compliance/complexity_baseline.json`` (audit
CQ-03): the functions above the limit when the check began, with their
complexity. ``--check-complexity`` fails when a function not listed goes
above the limit, a listed one gets more complex, or a listed one got
simpler (then the baseline is written again with
``--write-complexity-baseline``, so it only shrinks).

Usage::

    python compliance/tools/metrics.py [--coverage coverage.json] [--junit report.xml] [--fail-under 90]
                                       [--fail-under-branch 80] [--check-complexity]
                                       [--write-complexity-baseline]
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT.parent
PACKAGE = TOOL / "spacemissionstudio"
TESTS = TOOL / "tests"
COMPLEXITY_LIMIT = 15  # coding_standard.md rule C-7
COMPLEXITY_BASELINE = ROOT / "complexity_baseline.json"


def sloc(path: Path) -> int:
    """Non-blank lines that are not ``#`` comments."""
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.strip().startswith("#"))


def complexities():
    """``[(location and name, complexity)]`` of every function, from ruff's
    mccabe rule C901 with a zero threshold (every function is reported);
    None when ruff is not installed."""
    command = [sys.executable, "-m", "ruff"] if _has_ruff_module() else ["ruff"]
    try:
        out = subprocess.run(command + ["check", str(PACKAGE), "--select", "C901", "--config",
                                        "lint.mccabe.max-complexity=0", "--output-format", "json", "--exit-zero"],
                             capture_output=True, text=True, check=True, cwd=TOOL).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    result = []
    for item in json.loads(out):
        match = re.match(r"`(.+)` is too complex \((\d+) > 0\)", item["message"])
        if match:
            where = f"{Path(item['filename']).relative_to(TOOL).as_posix()}:{item['location']['row']}"  # one key on Windows too
            result.append((f"{where} {match.group(1)}", int(match.group(2))))
    return result


def _qualnames(path: Path) -> dict[int, str]:
    """The qualified name (``Class.method``, ``outer.inner``) of each
    function in ``path``, by the line of its ``def``."""
    names: dict[int, str] = {}

    def visit(node, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{child.name}"
                if not isinstance(child, ast.ClassDef):
                    names[child.lineno] = name
                visit(child, name + ".")
            else:
                visit(child, prefix)

    visit(ast.parse(path.read_text(encoding="utf-8")), "")
    return names


def qualified(every_function) -> dict[str, int]:
    """``{"path::Qualified.name": complexity}`` from :func:`complexities`'
    ``("path:line name", complexity)`` pairs: a key that stays the same
    when lines move. Two functions with one qualified name (a property's
    getter and setter) keep the higher value."""
    cache: dict[str, dict[int, str]] = {}
    result: dict[str, int] = {}
    for where_name, value in every_function:
        where, name = where_name.split(" ", 1)
        path, line = where.rsplit(":", 1)
        if path not in cache:
            cache[path] = _qualnames(TOOL / path)
        key = f"{path}::{cache[path].get(int(line), name)}"
        result[key] = max(value, result.get(key, 0))
    return result


def above_limit(every_function, limit: int = COMPLEXITY_LIMIT) -> dict[str, int]:
    """The functions of :func:`qualified` above ``limit``."""
    return {key: value for key, value in qualified(every_function).items() if value > limit}


def complexity_findings(current: dict[str, int], baseline: dict[str, int],
                        limit: int = COMPLEXITY_LIMIT) -> list[str]:
    """Rule C-7 against the baseline. ``current`` is every function's
    complexity (:func:`qualified`); ``baseline`` the functions allowed above
    ``limit`` and their complexity. One message per function that is new
    above the limit, more complex than listed, simpler than listed (the
    baseline then shrinks) or listed but gone."""
    found = []
    for key, value in sorted(current.items()):
        allowed = baseline.get(key)
        if value > limit and allowed is None:
            found.append(f"C-7: {key} has complexity {value} > {limit}: split it, or justify it and list it in "
                         f"{COMPLEXITY_BASELINE.name}")
        elif allowed is not None and value > allowed:
            found.append(f"C-7: {key} has complexity {value}, more than the {allowed} in {COMPLEXITY_BASELINE.name}")
        elif allowed is not None and value < allowed:
            found.append(f"C-7: {key} has complexity {value}, less than the {allowed} in "
                         f"{COMPLEXITY_BASELINE.name}: write the baseline again (--write-complexity-baseline)")
    for key in sorted(set(baseline) - set(current)):
        found.append(f"C-7: {key} is in {COMPLEXITY_BASELINE.name} but no longer in the code: write the baseline "
                     "again (--write-complexity-baseline)")
    return found


def read_baseline(path: Path = COMPLEXITY_BASELINE) -> dict[str, int]:
    """The functions allowed above the limit and their complexity."""
    return json.loads(path.read_text(encoding="utf-8"))["functions"]


def write_baseline(every_function, path: Path = COMPLEXITY_BASELINE) -> dict[str, int]:
    """Write the functions above the limit today as the baseline."""
    allowed = dict(sorted(above_limit(every_function).items()))
    path.write_text(json.dumps({
        "note": "Functions allowed above complexity 15 (coding standard rule C-7) and their complexity; "
                "written by compliance/tools/metrics.py --write-complexity-baseline. The list only shrinks: "
                "metrics.py --check-complexity and tests/test_complexity_baseline.py fail for a function that "
                "is new above the limit or more complex than listed (audit CQ-03).",
        "limit": COMPLEXITY_LIMIT, "functions": allowed}, indent=1) + "\n", encoding="utf-8")
    return allowed


def _has_ruff_module() -> bool:
    import importlib.util

    return importlib.util.find_spec("ruff") is not None


def corrective_commits() -> int:
    """Commits touching the tool whose subject starts with "Fix"."""
    try:
        subjects = subprocess.run(["git", "log", "--format=%s", "--", str(TOOL)], capture_output=True, text=True,
                                  check=True, cwd=TOOL).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        return -1
    return sum(1 for s in subjects if s.lower().startswith("fix"))


def junit_failures(path: Path) -> dict:
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    return {key: sum(int(s.get(key, 0)) for s in suites) for key in ("tests", "failures", "errors", "skipped")}


def collect(coverage_json: Path = None, junit: Path = None) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_traceability import collect_markers

    size = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        part = path.relative_to(PACKAGE).parts[0] if len(path.relative_to(PACKAGE).parts) > 1 else "(top level)"
        size[part] = size.get(part, 0) + sloc(path)
    total_sloc = sum(size.values())
    every_function = complexities() or []
    values = sorted(value for _name, value in every_function)
    test_functions = sum(1 for path in TESTS.rglob("test_*.py")
                         for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                         if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"))
    fixes = corrective_commits()
    metrics = {
        "date": date.today().isoformat(),
        "size": {"sloc_total": total_sloc, "sloc_by_package": size, "test_sloc": sum(sloc(p) for p in
                                                                                   TESTS.rglob("*.py"))},
        "complexity": {"tool": "ruff C901 (mccabe)" if values else "not measured (ruff not installed)",
                       "functions": len(values), "median": values[len(values) // 2] if values else 0,
                       "max": values[-1] if values else 0, "limit": COMPLEXITY_LIMIT,
                       "above_limit": sorted(([n, v] for n, v in above_limit(every_function).items()),
                                             key=lambda item: (-item[1], item[0]))},
        "tests": {"test_functions": test_functions, "requirement_tagged_tests": len(collect_markers())},
        "fault_density": {"corrective_commits": fixes,
                          "per_ksloc": round(fixes / total_sloc * 1000, 2) if fixes >= 0 and total_sloc else None,
                          "note": "proxy: commit subjects starting with 'Fix' (no problem-report system yet, H05)"},
    }
    if coverage_json and coverage_json.exists():
        totals = json.loads(coverage_json.read_text())["totals"]
        metrics["coverage"] = {"statements": totals["num_statements"], "statement_percent":
                               round(100.0 * totals["covered_lines"] / max(totals["num_statements"], 1), 1),
                               "branches": totals.get("num_branches"),
                               "branch_percent": round(100.0 * totals["covered_branches"]
                                                       / max(totals["num_branches"], 1), 1)
                               if totals.get("num_branches") else None}
    if junit and junit.exists():
        metrics["failures"] = junit_failures(junit)
    return metrics


def report(metrics: dict) -> str:
    lines = [f"# Product metrics ({metrics['date']})", "",
             "Generated by `compliance/tools/metrics.py` (ECSS-Q-ST-80C 7.1.5a; remediation R11). "
             "Thresholds are those of `docs/coding_standard.md`, agreed with the customer (decision 15).", "",
             "| Metric | Value |", "|---|---|",
             f"| Size (SLOC, package) | {metrics['size']['sloc_total']} |",
             f"| Size (SLOC, tests) | {metrics['size']['test_sloc']} |",
             f"| Functions | {metrics['complexity']['functions']} |",
             f"| Cyclomatic complexity, median / max | {metrics['complexity']['median']} / "
             f"{metrics['complexity']['max']} |",
             f"| Functions above {metrics['complexity']['limit']} | {len(metrics['complexity']['above_limit'])} |",
             f"| Test functions / requirement-tagged | {metrics['tests']['test_functions']} / "
             f"{metrics['tests']['requirement_tagged_tests']} |",
             f"| Corrective commits (proxy) / per kSLOC | {metrics['fault_density']['corrective_commits']} / "
             f"{metrics['fault_density']['per_ksloc']} |"]
    if "coverage" in metrics:
        c = metrics["coverage"]
        lines.append(f"| Statement coverage | {c['statement_percent']} % of {c['statements']} |")
        if c["branch_percent"] is not None:
            lines.append(f"| Branch coverage | {c['branch_percent']} % of {c['branches']} |")
    else:
        lines.append("| Coverage | not measured in this run (no coverage.json) |")
    if "failures" in metrics:
        f = metrics["failures"]
        lines.append(f"| Tests run / failed / errors / skipped | {f['tests']} / {f['failures']} / {f['errors']} / "
                     f"{f['skipped']} |")
    lines += ["", "## Size by package", "", "| Package | SLOC |", "|---|---|"]
    lines += [f"| {name} | {value} |" for name, value in sorted(metrics["size"]["sloc_by_package"].items())]
    lines += ["", f"## Functions above complexity {metrics['complexity']['limit']}", "",
              "Each is a refactoring candidate or needs a justification under rule C-7.", "",
              "| Function | Complexity |", "|---|---|"]
    lines += [f"| `{name}` | {value} |" for name, value in metrics["complexity"]["above_limit"]]
    return "\n".join(lines) + "\n"


def coverage_gate(metrics: dict, statement: float = None, branch: float = None) -> list:
    """Check the coverage thresholds of coding standard rule C-10.

    :param metrics: the result of :func:`collect`.
    :param statement: minimum statement coverage in percent, or ``None`` for no check.
    :param branch: minimum decision (branch) coverage in percent, or ``None`` for no check.
    :return: one message per threshold not met; empty when all are met. A coverage
        value that was not measured fails its check.
    """
    coverage = metrics.get("coverage", {})
    failures = []
    for name, key, limit in (("statement", "statement_percent", statement),
                             ("branch", "branch_percent", branch)):
        percent = coverage.get(key)
        if limit is not None and (percent is None or percent < limit):
            failures.append(f"{name} coverage {percent} is below {limit} % (rule C-10)")
    return failures


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--coverage", type=Path, default=TOOL / "coverage.json")
    parser.add_argument("--junit", type=Path)
    parser.add_argument("--fail-under", type=float, metavar="PERCENT",
                        help="exit 1 if statement coverage is below PERCENT (coding standard rule C-10)")
    parser.add_argument("--fail-under-branch", type=float, metavar="PERCENT",
                        help="exit 1 if decision (branch) coverage is below PERCENT (coding standard rule C-10)")
    parser.add_argument("--check-complexity", action="store_true",
                        help=f"exit 1 if rule C-7 is broken against {COMPLEXITY_BASELINE.name}")
    parser.add_argument("--write-complexity-baseline", action="store_true",
                        help=f"write the functions above the limit today to {COMPLEXITY_BASELINE.name}")
    args = parser.parse_args(argv)
    if args.write_complexity_baseline:
        every_function = complexities()
        if every_function is None:
            print("ruff is not installed: the complexity cannot be measured", file=sys.stderr)
            return 1
        print(f"wrote {COMPLEXITY_BASELINE.name}: {len(write_baseline(every_function))} function(s)")
    metrics = collect(args.coverage, args.junit)
    (ROOT / "metrics.json").write_text(json.dumps(metrics, indent=1) + "\n", encoding="utf-8")
    (ROOT / "metrics.md").write_text(report(metrics), encoding="utf-8")
    print(f"metrics: {metrics['size']['sloc_total']} SLOC, {metrics['complexity']['functions']} functions "
          f"({len(metrics['complexity']['above_limit'])} above complexity {COMPLEXITY_LIMIT}), "
          f"coverage {metrics.get('coverage', {}).get('statement_percent', 'not measured')}")
    failures = coverage_gate(metrics, args.fail_under, args.fail_under_branch)
    if args.check_complexity:
        every_function = complexities()
        failures += (["ruff is not installed: rule C-7 cannot be checked"] if every_function is None
                     else complexity_findings(qualified(every_function), read_baseline()))
    for message in failures:
        print(message, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
