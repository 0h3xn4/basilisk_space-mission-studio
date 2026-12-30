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
"""``fil``: build and test the scenario's firmware projects (slice FIL-21,
design sections 9.5 and 12.1, decisions FC-1 to FC-8).

* ``fil build SCENARIO`` builds a project's firmware for one wheel and
  prints the build key, the program and its SHA-256.
* ``fil test SCENARIO`` builds (or reuses the build) and runs the bench
  cases; ``--out DIR`` writes the evidence folder.
* ``fil report REPORT`` prints a ``fil_report.json``; ``--html FILE``
  writes its offline page.

The command line is the user's consent to build and run the code
(design section 12.1, rule 4). A project's own build commands need
``--run-build-commands`` too (slice SW-20). ``--expect-sources build.json`` refuses
a snapshot whose files differ from that build record, before anything
is compiled. Exit status 5 when a case fails or ends in an error, or
when the sources differ.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .support import EXIT_CHECK_FAILED, _load_hashed

#: Exit statuses (ICD-02): an input refused, a part missing, a build that failed.
_INVALID, _MISSING, _FAILED = 1, 2, 3


def add_fil_command(subparsers) -> None:
    """``fil build``, ``fil test``, ``fil size`` and ``fil report``."""
    p_fil = subparsers.add_parser("fil", help="firmware in the loop: build the scenario's firmware projects and test "
                                              "them on the wheel bench (needs a C compiler and Basilisk)")
    actions = p_fil.add_subparsers(dest="action", required=True)
    p_build = actions.add_parser("build", help="build a firmware project; prints the build key, the program and "
                                               "its SHA-256 (the command line is your consent to build the code)")
    p_test = actions.add_parser("test", help="build (or reuse the build) and run the project's bench cases; exit "
                                             "status 5 when a case fails")
    for parser in (p_build, p_test):
        parser.add_argument("scenario", type=Path)
        parser.add_argument("--project", help="the project's id (needed when the scenario has more than one)")
        parser.add_argument("--device", help="the wheel to build for and run on (default: the project's first)")
        parser.add_argument("--compiler", help="the C compiler: a command or path (default: the one chosen in "
                                               "Settings › Firmware, else the first that works)")
        parser.add_argument("--expect-sources", type=Path, metavar="BUILD_JSON",
                            help="refuse the build, before compiling, when the source files differ from those of "
                                 "this build record (exit status 5)")
        parser.add_argument("--run-build-commands", action="store_true",
                            help="run the project's own build commands (source.build), if it has any, with your "
                                 "rights; without it they run only when you agreed to them in the app")
    p_test.add_argument("--case", action="append", default=[], metavar="ID",
                        help="run only this case (repeat for more); default: every case of the project, or the "
                             "interface's standard cases when it has none")
    p_test.add_argument("--seed", type=int, default=0, help="the seed of the sensor noise (default 0)")
    p_test.add_argument("--out", type=Path, metavar="DIR",
                        help="write the evidence folder here: fil_report.json, fil_report.html, cases/<id>.csv, "
                             "build.json, interface/, provenance.json, scenario_as_run.json")
    p_test.add_argument("--junit", type=Path, metavar="PATH",
                        help="write each case as a JUnit XML test case (for CI), as `sil --junit` does")
    p_test.add_argument("--summary-md", type=Path, metavar="PATH",
                        help="write the cases as a Markdown table (for a CI job summary)")
    p_test.add_argument("--also-32-bit", action="store_true",
                        help="also build a 32-bit program and run the same cases with it; the report shows its "
                             "verdicts beside the others (needs zig, or GCC or Clang with 32-bit libraries)")
    _add_size_command(actions)
    p_report = actions.add_parser("report", help="print a fil_report.json (reads only)")
    p_report.add_argument("report", type=Path)
    p_report.add_argument("--html", type=Path, metavar="FILE", help="also write the report's offline HTML page")
    p_fil.set_defaults(func=cmd_fil)


def _add_size_command(actions) -> None:
    from ..fil.target_size import DEFAULT_TARGET, FIXED_POINT_TARGET, TARGETS

    p_size = actions.add_parser("size", help="the firmware's code and data size on a microcontroller: its own C "
                                             "files compiled with zig for the target, not linked (slice FIL-41)")
    p_size.add_argument("scenario", type=Path)
    p_size.add_argument("--project", help="the project's id (needed when the scenario has more than one)")
    p_size.add_argument("--device", help="the wheel the interface header is made for (default: the project's first)")
    p_size.add_argument("--target", choices=sorted(TARGETS), default=None,
                        help=f"the microcontroller (default {DEFAULT_TARGET}; {FIXED_POINT_TARGET}, which has no "
                             "floating-point unit, with --fixed-point)")
    p_size.add_argument("--zig", help="the zig to compile with (default: the chosen compiler when it is zig, else zig "
                                      "on the PATH, else the installers' own)")
    p_size.add_argument("--max-flash", type=int, default=None, metavar="BYTES",
                        help="exit status 5 when code, constants and initial data need more flash than this")
    p_size.add_argument("--fixed-point", action="store_true",
                        help="also list the implicit conversions (-Wconversion -Wdouble-promotion) and each "
                             "floating-point function the code calls; exit status 5 when there is any (slice FIL-40)")


def cmd_fil(args: argparse.Namespace) -> int:
    if args.action == "report":
        return _report(args)
    if args.action == "size":
        return _size(args)
    return _build_and_test(args)


def _size(args: argparse.Namespace) -> int:
    """``fil size``: the project's own files measured on ``--target``."""
    from ..fil import codegen
    from ..fil.compilers import chosen_compiler
    from ..fil.project import ProjectError, entry_points, flag_options, selected_sources
    from ..fil.target_size import DEFAULT_TARGET, FIXED_POINT_TARGET, TargetSizeError, find_zig, measure
    from ..schema import firmware as firmware_schema

    prepared = _prepare(args)
    if isinstance(prepared, int):
        return prepared
    _, _, project, where, interface = prepared
    if where is None:
        print("ERROR: fil size measures device firmware; the attitude flight software is the export's",
              file=sys.stderr)
        return _INVALID
    try:
        folder = firmware_schema.source_folder(project, args.scenario)
        options = flag_options(project.source)
        files = codegen.device_files(interface, entry_points(project, interface), where.rate_ns, where.device,
                                     codegen.GENERATED_FOLDER)
        target = args.target or (FIXED_POINT_TARGET if args.fixed_point else DEFAULT_TARGET)
        size = measure(folder, selected_sources(folder, project.source), target=target,
                       zig=find_zig(args.zig, chosen_compiler()), standard=options.standard, defines=options.defines,
                       include_dirs=options.include_dirs, extra_files=files, fixed_point=args.fixed_point)
    except (ProjectError, TargetSizeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return _MISSING if "needs zig" in str(exc) else _FAILED
    print("\n".join(size.lines() + size.fixed_point_lines()))
    status = 0
    if args.max_flash is not None and size.total.flash > args.max_flash:
        print(f"FAIL: {size.total.flash} B of flash is over --max-flash {args.max_flash} B", file=sys.stderr)
        status = EXIT_CHECK_FAILED
    if args.fixed_point and not size.fixed_point_passed:
        print("FAIL: the code converts implicitly or uses floating point: see the lists above", file=sys.stderr)
        status = EXIT_CHECK_FAILED
    return status


def _report(args: argparse.Namespace) -> int:
    from ..fil import report as fil_report

    try:
        report = fil_report.read(args.report)
    except fil_report.ReportError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return _INVALID
    print(summary_text(report))
    if args.html is not None:
        args.html.write_text(fil_report.html(report), encoding="utf-8")
        print(f"wrote {args.html}")
    failed = report["summary"]["counts"]["failed"] + report["summary"]["counts"]["error"]
    return EXIT_CHECK_FAILED if failed else 0


def summary_text(report: dict) -> str:
    """A report as lines of text: the summary, then one line per criterion."""
    from ..fil.report import fault_text

    summary = report["summary"]
    counts = summary["counts"]
    lines = [f"Project:   {summary['project_name']} ({summary['project_id']})",
             f"Interface: {summary['interface']['title']}",
             f"Device:    {summary['spacecraft']} / {summary['device']} at {summary['rate_hz']:g} Hz",
             f"Program:   SHA-256 {summary['program_sha256'] or '-'}",
             f"Build key: {summary['build_key'] or '-'}",
             f"Cases:     {counts['passed']} passed, {counts['failed']} failed, {counts['error']} with errors"]
    for case in report["cases"]:
        lines.append(f"{case['id']:<8} {case['verdict'].upper():<8} {case['title']}")
        if case["error"]:
            lines.append(f"         {case['error']}")
        lines += [f"         fault: {fault_text(fault)}" for fault in case.get("faults", [])]
        for row in (v for v in report["verdicts"] if v["case"] == case["id"]):
            value = "-" if row["value"] is None else f"{row['value']:.6g}"
            lines.append(f"         {row['metric']}({row['signal']}) = {value} {row['comparator']} "
                         f"{row['limit']:.6g} {row['unit']}  {row['verdict']}")
    return "\n".join(lines + _word_size_lines(report))


def _word_size_lines(report: dict) -> list[str]:
    """The other word size's build in a few lines (slice FIL-40)."""
    from ..fil.report import word_size_differences

    other = report.get("word_size")
    if not other:
        return []
    head = f"{other['bits']}-bit:    "
    if other["error"]:
        return [head + f"not run: {other['error']}"]
    passed = sum(case["verdict"] == "passed" for case in other["cases"])
    differences = word_size_differences(report)
    lines = [head + f"{passed} of {len(other['cases'])} cases passed; "
             + ("the verdicts differ:" if differences else "the same verdicts as above")]
    return lines + [f"         {line.strip()}" for line in differences]


def _compiler(choice: str | None):
    from ..fil.compilers import find_compilers

    finding = find_compilers(chosen=choice)
    if finding.selected is None:
        print(f"ERROR: no usable C compiler: {finding.summary}", file=sys.stderr)
    return finding.selected


def _prepare(args: argparse.Namespace):
    """(scenario, its file record, project, target, interface), or an exit status."""
    from ..fil.frames import project_interface
    from ..fil.interfaces import get
    from ..fil.project import ProjectError, find_project, target

    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    try:
        project = find_project(scenario, args.project)
        if project.is_attitude():
            return scenario, file_record, project, None, None
        where = target(scenario, project, args.device)
    except ProjectError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return _INVALID
    return scenario, file_record, project, where, project_interface(project, get(project.interface.kind,
                                                                                 project.interface.version))


def _build(args: argparse.Namespace, where, interface, run_build=None, word_bits: int = 0):
    """The build result, or an exit status. ``run_build(compiler, expect)``
    builds something else than ``where``'s device firmware; ``word_bits``
    32 a 32-bit program (slice FIL-40)."""
    from ..fil.build import BuildError, NotAgreed
    from ..fil.flags import FlagError
    from ..fil.project import ProjectError, build_project, expected_sources

    try:
        expect = expected_sources(args.expect_sources) if args.expect_sources is not None else None
    except ProjectError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return _INVALID
    compiler = _compiler(args.compiler)
    if compiler is None:
        return _MISSING
    try:
        result = (run_build(compiler, expect) if run_build is not None
                  else build_project(where, args.scenario, interface, compiler, expect=expect, word_bits=word_bits,
                                     run_commands=args.run_build_commands))
    except (ProjectError, FlagError, NotAgreed) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return _INVALID
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_CHECK_FAILED if "differ from the expected" in str(exc) else _FAILED
    for finding in result.findings:
        print(f"{finding.severity}: {finding.where()}: {finding.text}", file=sys.stderr)
    if not result.succeeded:
        print(f"ERROR: the build failed: {result.error}", file=sys.stderr)
        return _FAILED
    return result


def _build_and_test(args: argparse.Namespace) -> int:
    from ..hashing import file_sha256

    prepared = _prepare(args)
    if isinstance(prepared, int):
        return prepared
    scenario, _, project, where, interface = prepared
    if where is None:
        return _attitude(args, scenario, project)
    result = _build(args, where, interface)
    if isinstance(result, int):
        return result
    program = result.programs["fil_host"]
    sha = file_sha256(program)
    print(f"{'reused' if result.reused else 'built'} {project.id} for {where.device}: build key {result.key}")
    print(f"program {program}")
    print(f"SHA-256 {sha}")
    if args.action == "build":
        return 0
    return _test(args, scenario, where, interface, result, sha)


def _attitude(args: argparse.Namespace, scenario, project) -> int:
    """``fil build`` of the attitude flight software (slice FIL-08): the
    adapter's ``fsw_adapter_host``, run with ``sil --binary``."""
    from ..fil import attitude
    from ..hashing import file_sha256

    if args.action == "test":
        print(f"ERROR: project {project.id!r} is the attitude flight software: its closed-loop cases come with slice "
              "FIL-19. Build it with \"fil build\" and fly it with \"sil --binary\"", file=sys.stderr)
        return _INVALID
    if args.device is not None:
        print("ERROR: --device names a wheel of a device firmware; the attitude flight software runs on the "
              "spacecraft", file=sys.stderr)
        return _INVALID
    try:
        import Basilisk  # noqa: F401 -- the ports come from the scenario's flight software
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return _MISSING
    result = _build(args, None, None, lambda compiler, expect: attitude.build_attitude(
        scenario, project, args.scenario, compiler, expect=expect, run_commands=args.run_build_commands))
    if isinstance(result, int):
        return result
    program = result.programs[attitude.program_of(project)]
    print(f"{'reused' if result.reused else 'built'} {project.id} for {project.spacecraft}: build key {result.key}")
    print(f"program {program}")
    print(f"SHA-256 {file_sha256(program)}")
    print(f"fly it: spacemissionstudio sil {args.scenario} --spacecraft {project.spacecraft} --binary {program}")
    return 0


def _wheel_programs(args, scenario, where, interface, result, word_bits: int = 0):
    """{wheel: program} for a closed-loop case (slice FIL-19): ``where``'s
    build and one for each other wheel the project runs on; None when no
    case to run flies the scenario; an exit status when a build fails."""
    from ..fil.project import device_targets, needs_closed_loop

    if not needs_closed_loop(where, interface, args.case):
        return None
    programs = {where.device: result.programs["fil_host"]}
    for other in device_targets(scenario, where.project):
        if other.device in programs:
            continue
        built = _build(args, other, interface, word_bits=word_bits)
        if isinstance(built, int):
            return built
        programs[other.device] = built.programs["fil_host"]
        print(f"{'reused' if built.reused else 'built'} {where.project.id} for {other.device}: build key {built.key}")
    return programs


def wheel_sil_runner(args: argparse.Namespace, scenario):
    """``run_sil`` with the wheel firmware of ``--wheel-firmware`` on the
    spacecraft's wheels (slice FIL-19, owner answer Q4): the same call and
    the same errors. It builds the firmware for each wheel first."""
    from ..fil.build import BuildError
    from ..fil.closed_loop import ClosedLoopError, ClosedLoopSetup, Firmware, run_with_flight_software
    from ..fil.frames import project_interface
    from ..fil.interfaces import get
    from ..fil.project import ProjectError, build_project, device_targets, find_project, plant_source
    from ..sil.contract import SilError
    from ..sil.runner import SilRunError

    def run(scenario, spacecraft, options, on_started=None):
        try:
            project = find_project(scenario, args.wheel_firmware)
            if project.is_attitude() or project.group() is not None or project.spacecraft != spacecraft:
                raise ProjectError(f"project {project.id!r} is no wheel firmware of {spacecraft}")
            interface = project_interface(project, get(project.interface.kind, project.interface.version))
            compiler = _compiler(None)
            if compiler is None:
                raise SilError("the wheel firmware needs a C compiler")
            firmware, rate_ns = [], None
            for where in device_targets(scenario, project):
                built = build_project(where, args.scenario, interface, compiler,
                                      run_commands=args.run_build_commands)
                if not built.succeeded:
                    raise SilError(f"the firmware for {where.device} did not build: {built.error}")
                print(f"{'reused' if built.reused else 'built'} {project.id} for {where.device}: build key {built.key}")
                firmware.append(Firmware(where.device, built.programs["fil_host"]))
                rate_ns = where.rate_ns
            plant_path, plant_keys = plant_source(scenario, project)
            setup = ClosedLoopSetup(scenario, spacecraft, firmware, interface, rate_ns, project.drive_parameters(),
                                    model_base_dir=str(Path(args.scenario).resolve().parent), plant_path=plant_path,
                                    plant_keys=plant_keys)
            result, report = run_with_flight_software(setup, options)
        except (ProjectError, BuildError, ClosedLoopError) as exc:
            raise SilError(str(exc)) from None
        if result.error is not None:
            if report is not None:
                raise SilRunError(result.error, report, report.failure)
            raise SilError(result.error)
        return result.result, report

    return run


def _test(args, scenario, where, interface, result, sha) -> int:
    from .. import dependencies
    from ..fil import report as fil_report
    from ..fil.project import ProjectError, run_project
    from ..schema.scenario import scenario_text

    try:
        import Basilisk  # noqa: F401 -- the bench is a Basilisk simulation
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return _MISSING
    note = dependencies.basilisk_check()
    if note:
        print(f"WARNING: {note}", file=sys.stderr)

    def said(case_result) -> None:
        print(f"{case_result.case.id:<8} {case_result.verdict.upper()}", flush=True)

    try:
        programs = _wheel_programs(args, scenario, where, interface, result)
        if isinstance(programs, int):
            return programs
        results = run_project(where, result.programs["fil_host"], interface, case_ids=args.case, seed=args.seed,
                              on_case=said, scenario=scenario, programs=programs,
                              model_base_dir=str(Path(args.scenario).resolve().parent))
    except ProjectError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return _INVALID
    context = fil_report.ReportContext(where.project, where.device, interface, sha, result.record, scenario.name)
    report = fil_report.build(context, results)
    if args.also_32_bit:
        _run_32_bit(args, scenario, where, interface, report)
    print(summary_text(report))
    if args.out is not None:
        written = fil_report.write_evidence(args.out, report, results, interface, build_record=result.record,
                                            scenario_as_run=scenario_text(scenario),
                                            drive_current_max_A=getattr(where.project.plant_parameters(), "current_max_A", None))
        print(f"wrote {len(written)} files to {args.out}")
    _write_junit(args, where, results)
    counts = report["summary"]["counts"]
    return EXIT_CHECK_FAILED if counts["failed"] or counts["error"] or _word_size_failed(report) else 0


def _run_32_bit(args, scenario, where, interface, report: dict) -> None:
    """Build the firmware as a 32-bit program and run the same cases with
    it (slice FIL-40): the results go in ``report["word_size"]``."""
    from ..fil import report as fil_report
    from ..fil.project import ProjectError, run_project
    from ..hashing import file_sha256

    built = _build(args, where, interface, word_bits=32)
    if isinstance(built, int):
        fil_report.add_word_size(report, 32, [], None, "", "the 32-bit build failed: see the messages above")
        return
    program = built.programs["fil_host"]
    print(f"{'reused' if built.reused else 'built'} the 32-bit program: build key {built.key}")
    try:
        programs = _wheel_programs(args, scenario, where, interface, built, word_bits=32)
        if isinstance(programs, int):
            fil_report.add_word_size(report, 32, [], built.record, file_sha256(program),
                                     "a 32-bit build of another wheel failed: see the messages above")
            return
        results = run_project(where, program, interface, case_ids=args.case, seed=args.seed, scenario=scenario,
                              programs=programs, model_base_dir=str(Path(args.scenario).resolve().parent))
    except ProjectError as exc:
        fil_report.add_word_size(report, 32, [], built.record, file_sha256(program), str(exc))
        return
    fil_report.add_word_size(report, 32, results, built.record, file_sha256(program))


def _word_size_failed(report: dict) -> bool:
    """The other word size's build could not run, or one of its cases did not pass."""
    other = report.get("word_size")
    if not other:
        return False
    return bool(other["error"]) or any(case["verdict"] != "passed" for case in other["cases"])


def junit_cases(where, results) -> list:
    """Each case of a firmware test as a JUnit test case (FSW review slice
    SW-13 and the FIL plan change 4: one writer for ``sil`` and ``fil``)."""
    from ..fil.cases import ERROR, FAILED
    from ..junit import TestCase

    cases = []
    for result in results:
        name = result.case.id + (f" {result.case.title}" if result.case.title else "")
        case = TestCase(name, f"fil.{where.project.id}.{where.device}")
        if result.verdict == ERROR:
            case.error = result.error or "the case ended in an error"
        elif result.verdict == FAILED:
            case.failure = "; ".join(f"{c.criterion.metric}({c.criterion.signal}) {c.criterion.comparator} "
                                     f"{c.limit:g}: {c.verdict}, value {c.value}" for c in result.criteria
                                     if c.verdict != "passed") or "no criterion passed"
        case.output = (result.bench.program_output if result.bench is not None else "")[-4000:]
        cases.append(case)
    return cases


def _write_junit(args, where, results) -> None:
    from ..junit import junit_xml, markdown_summary, write

    title = f"Firmware tests of {where.project.id} on {where.device}"
    if getattr(args, "junit", None):
        write(args.junit, junit_xml(title, junit_cases(where, results)))
        print(f"wrote {args.junit}")
    if getattr(args, "summary_md", None):
        write(args.summary_md, markdown_summary(title, junit_cases(where, results)))
