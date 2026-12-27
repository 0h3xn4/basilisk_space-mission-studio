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
"""The checks of ``sil`` as test cases (FSW review slice SW-13): the
scenario's requirement criteria, ``--max-error`` and the functions of
``--tests FILE``, written as JUnit XML (``--junit``) and as a Markdown
summary (``--summary-md``). Both are written also when the run fails,
as one error.
"""

from __future__ import annotations

import argparse
import sys

from ..junit import ERROR, FAILED, TestCase, junit_xml, markdown_summary, write


def _properties(report) -> dict[str, str]:
    return {"spacecraft": report.spacecraft, "binary": report.binary, "binary_sha256": report.binary_sha256,
            "scenario_sha256": str(report.provenance.get("scenario_sha256", "")), "steps": str(report.steps)}


def write_outputs(args: argparse.Namespace, report, cases: list[TestCase]) -> None:
    """``--junit`` and ``--summary-md``, where asked for."""
    title = f"SIL run of {report.spacecraft}"
    if getattr(args, "junit", None):
        write(args.junit, junit_xml(title, cases, _properties(report)))
    if getattr(args, "summary_md", None):
        write(args.summary_md, markdown_summary(title, cases))


def failed_run(args: argparse.Namespace, report, message: str) -> None:
    """The outputs of a run that did not complete: one error case."""
    if report is not None:
        write_outputs(args, report, [TestCase("SIL run", f"sil.{report.spacecraft}", error=message)])


def _max_error_case(args: argparse.Namespace, report) -> list[TestCase]:
    if args.max_error is None:
        return []
    case = TestCase(f"largest residual <= {args.max_error:g}", f"sil.{report.spacecraft}")
    if report.max_abs_error > args.max_error:
        case.failure = f"largest residual {report.max_abs_error:.6g} is over {args.max_error:g}"
    elif report.signals_missing:
        case.failure = "some outputs were never written"
    return [case]


def checks(args: argparse.Namespace, scenario, result, report) -> list[TestCase]:
    """The run's checks as test cases; runs and prints the test files."""
    from ..sil.testing import criteria_cases, run_test_files, sil_run

    cases = []
    for flown in (report, *report.others):
        cases += _max_error_case(args, flown) + criteria_cases(flown)
    if getattr(args, "tests", None):
        tests = run_test_files(args.tests, sil_run(scenario, report.spacecraft, result, report))
        for case in tests:
            message = case.error or case.failure or ""
            print(f"  test {case.outcome.upper():<7} {case.classname}::{case.name}"
                  + (f": {message.splitlines()[0]}" if message else ""))
        cases += tests
    return cases


def failures(cases: list[TestCase]) -> list[str]:
    """What did not pass, one line per kind of check, for the FAIL lines."""
    lines = []
    bad = [c for c in cases if c.outcome in (FAILED, ERROR)]
    for case in bad:
        if case.classname.startswith("sil."):
            lines.append(case.failure or case.error or case.name)
    criteria = [c for c in bad if c.classname.startswith("criteria.")]
    if criteria:
        lines.append(f"{len(criteria)} requirement criteria did not pass")
    tests = [c for c in bad if not c.classname.startswith(("sil.", "criteria."))]
    if tests:
        lines.append(f"{len(tests)} test(s) of --tests did not pass")
    return lines


def print_failures(lines: list[str]) -> None:
    for line in lines:
        print(f"FAIL: {line}", file=sys.stderr)
