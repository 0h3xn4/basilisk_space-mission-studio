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
"""The script export and the import of its values (release R3,
``docs/developer/transparency-design.md`` "R3: Exact script export,
values back"; slices TR-R3-01 to TR-R3-03, decisions TR-108 to TR-111).

:func:`export` writes a scenario as one Python file:

1. the marked block ``# >>> SCENARIO VALUES >>>`` ...
   ``# <<< SCENARIO VALUES <<<`` with ``SCENARIO = {...}`` (the scenario
   file's content as a Python literal) and ``PARAMETERS = {...}`` (the
   values its project configuration changes, ``config.registry``);
2. one marked block ``# >>> SCRIPT BLOCK <name> >>>`` ...
   ``# <<< SCRIPT BLOCK <name> <<<`` for each ``script_block`` command of
   the mission sequence, ``<name>`` its item path
   (``mission_sequence[2].children[0]``). In ``SCENARIO`` its ``code`` is
   the placeholder ``"<SCRIPT BLOCK name>"``;
3. the code that runs the values (the build and run part);
4. a footer with the SHA-256 of the generated text outside the marked
   blocks (:func:`frame_sha256`).

:func:`read_values` reads a script back. It never runs the file: it
parses the marked blocks with :mod:`ast` and reads each value with
:func:`ast.literal_eval`. A script whose text outside the marked blocks
differs from what was generated (the footer's SHA-256 differs) is refused
with :data:`EDITED_OUTSIDE`: custom code goes into a plugin or a script
block (TR-5). :func:`import_values` validates the values against the
scenario they go into and lists the differences
(``engine.scenario_diff``).

Reading a script back runs without Basilisk; writing one builds the scenario
(``engine.script_calls``).
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

FORMAT = 1
FORMAT_LINE = f"# SpaceMissionStudio script, format {FORMAT}"
VALUES_START = "# >>> SCENARIO VALUES >>>"
VALUES_END = "# <<< SCENARIO VALUES <<<"
BLOCK_START = "# >>> SCRIPT BLOCK {name} >>>"
BLOCK_END = "# <<< SCRIPT BLOCK {name} <<<"
FOOTER = "# SHA-256 of the generated text outside the marked blocks: "
PLACEHOLDER = "<SCRIPT BLOCK {name}>"
EDITED_OUTSIDE = ("the script was changed outside its marked blocks; only the values between "
                  f"'{VALUES_START}' and '{VALUES_END}' and the code of a script block come back: "
                  "move custom code into a plugin or a script block")
MAX_SCRIPT_BYTES = 50_000_000  # as a scenario file (schema.scenario.MAX_SCENARIO_FILE_BYTES)
WIDTH = 100  # a list that fits in this many characters stays on one line

_START = re.compile(r"# >>> (SCENARIO VALUES|SCRIPT BLOCK (?P<name>\S.*?)) >>>")
_END = re.compile(r"# <<< (SCENARIO VALUES|SCRIPT BLOCK (?P<name>\S.*?)) <<<")
_PLACEHOLDER = re.compile(r"<SCRIPT BLOCK (?P<name>\S.*?)>")


class ScriptError(ValueError):
    """A script that cannot be read back: not one that SpaceMissionStudio
    wrote, edited outside its marked blocks, or with values that are not a
    valid scenario. The message says what and where."""


# -- Python literals -----------------------------------------------------------


def literal(value, indent: int = 0) -> str:
    """``value`` as Python source that :func:`ast.literal_eval` reads back to
    an equal value: a dictionary one key per line, a list on one line when
    it fits in :data:`WIDTH` characters, text in double quotes, numbers as
    :func:`repr` gives them (exact), an infinity as ``1e999``. A tuple is
    written as a list (a scenario file is JSON, which has no tuples). NaN
    and other types are a :class:`ValueError`."""
    if value is None or isinstance(value, bool):
        return repr(value)
    if isinstance(value, int):
        return repr(value)
    if isinstance(value, float):
        if math.isnan(value):
            raise ValueError("NaN has no Python literal; a scenario value cannot be NaN")
        if math.isinf(value):
            return "1e999" if value > 0 else "-1e999"
        return repr(value)
    if isinstance(value, str):
        return _text(value)
    if isinstance(value, (list, tuple)):
        if not value:
            return "[]"
        inline = "[" + ", ".join(literal(item) for item in value) + "]"
        if "\n" not in inline and indent + len(inline) <= WIDTH:
            return inline
        inner = " " * (indent + 4)
        return "[\n" + "".join(f"{inner}{literal(item, indent + 4)},\n" for item in value) + " " * indent + "]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        inner = " " * (indent + 4)
        lines = []
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"a scenario key must be text, got {key!r}")
            lines.append(f"{inner}{_text(key)}: {literal(item, indent + 4)},\n")
        return "{\n" + "".join(lines) + " " * indent + "}"
    raise ValueError(f"{type(value).__name__} {value!r} has no Python literal in a scenario")


def _text(value: str) -> str:
    """Text as a double-quoted Python literal. JSON's escapes are Python's;
    the line and paragraph separators are escaped too, so each line of the
    file is a line for every reader."""
    return json.dumps(value, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _code_literal(code: str) -> str:
    """A script block's code as a literal that shows it as written: a
    raw triple-quoted string with one added line break before and after
    (:func:`_code_value` takes them off again), or a plain literal for code
    that a raw string cannot hold."""
    if "'''" in code or "\r" in code or code.endswith("\\") or "\u2028" in code or "\u2029" in code:
        return _text(code)
    return "r'''\n" + code + "\n'''"


def _code_value(text: str) -> str:
    """The code written by :func:`_code_literal`: its first and last line
    break taken off."""
    if len(text) >= 2 and text.startswith("\n") and text.endswith("\n"):
        return text[1:-1]
    return text


# -- the parts of a script -------------------------------------------------------


@dataclass(frozen=True)
class ScriptBlock:
    """One ``script_block`` command: ``name`` its item path, ``label`` its
    label (or ``""``), ``code`` its Python."""

    name: str
    label: str
    code: str


def script_blocks(sequence: list, path: str = "mission_sequence") -> list[ScriptBlock]:
    """Every ``script_block`` of a mission sequence as saved (a list of
    command dictionaries, ``Scenario.to_dict()["mission_sequence"]``), with
    its children's, in the order of the sequence. Unlike
    ``schema.command.script_blocks`` a disabled one is included: the file
    keeps it."""
    found: list[ScriptBlock] = []
    for index, command in enumerate(sequence or []):
        item = f"{path}[{index}]"
        if command.get("kind") == "script_block":
            found.append(ScriptBlock(item, command.get("label") or "", (command.get("params") or {}).get("code", "")))
        found += script_blocks(command.get("children") or [], f"{item}.children")
    return found


def _with_placeholders(sequence: list, path: str = "mission_sequence") -> list:
    """``sequence`` with each script block's code replaced by its
    placeholder (a copy)."""
    out = []
    for index, command in enumerate(sequence or []):
        item = f"{path}[{index}]"
        command = copy.deepcopy(command)
        if command.get("kind") == "script_block":
            command.setdefault("params", {})["code"] = PLACEHOLDER.format(name=item)
        if command.get("children"):
            command["children"] = _with_placeholders(command["children"], f"{item}.children")
        out.append(command)
    return out


def with_script_blocks(scenario: dict, blocks: dict) -> dict:
    """``scenario`` (``SCENARIO`` of a script) with each script block's
    placeholder replaced by its code from ``blocks`` (``SCRIPT_BLOCKS``), a
    copy. A placeholder whose block is missing is a :class:`ScriptError`.
    Code written in ``SCENARIO`` itself, not a placeholder, stays."""
    scenario = copy.deepcopy(scenario)

    def fill(sequence, path):
        for index, command in enumerate(sequence or []):
            if not isinstance(command, dict):
                continue
            item = f"{path}[{index}]"
            params = command.get("params")
            code = params.get("code") if isinstance(params, dict) else None
            if command.get("kind") == "script_block" and isinstance(code, str):
                found = _PLACEHOLDER.fullmatch(code.strip())
                if found:
                    name = found.group("name")
                    if name not in blocks:
                        raise ScriptError(f"SCENARIO {item}: the script block {name!r} is not in the script "
                                          f"(no '{BLOCK_START.format(name=name)}')")
                    params["code"] = blocks[name]
            fill(command.get("children"), f"{item}.children")

    fill(scenario.get("mission_sequence"), "mission_sequence")
    return scenario


def parameters_of(scenario) -> dict:
    """The values the project configuration of ``scenario`` changes
    (``{name: value}``), as plain data: a tuple is a list."""
    configuration = getattr(scenario, "configuration", None)
    overrides = configuration.overrides if configuration is not None else {}
    return {name: list(value) if isinstance(value, tuple) else value for name, value in sorted(overrides.items())}


# -- export -------------------------------------------------------------------------


def export(scenario, base_dir=None, source: str = "", service=None, warnings: list | None = None) -> str:
    """The script of ``scenario`` (a ``schema.scenario.Scenario``) as text.
    ``base_dir``: the scenario file's folder, where its relative paths
    (configuration, model meshes, tables) are read when the script runs;
    ``source``: the file's name for the header; ``service``: the app's
    build of ``scenario`` with its journal (``engine.script_calls.app_build``,
    made here when ``None``; needs Basilisk), from which the script's
    Basilisk calls are written. The text ends with the footer that
    :func:`read_values` checks.

    A build that fails still gives the script, with its values: its
    ``build_basilisk()`` then raises ``script_calls.CallsUnavailable`` with
    the reason, and the reason is added to ``warnings`` (decision TR-118)."""
    from . import script_calls

    data = scenario.to_dict()
    parameters = parameters_of(scenario)
    try:
        if service is None:
            service = script_calls.app_build(scenario, base_dir)
        build = script_calls.calls(service.journal.entries, script_calls.app_layout(service), data, parameters)
    except Exception as error:  # noqa: BLE001 -- any build failure is reported with its message
        reason = f"the build failed when the script was written: {error or type(error).__name__}"
        build = script_calls.unavailable(reason)
        if warnings is not None:
            warnings.append(f"the script has no Basilisk calls ({reason})")
    blocks = script_blocks(data.get("mission_sequence") or [])
    data["mission_sequence"] = _with_placeholders(data.get("mission_sequence") or [])
    return _assemble(data, parameters, blocks, base_dir, source, build)


def _assemble(data: dict, parameters: dict, blocks: list[ScriptBlock], base_dir, source: str,
              build: list[str]) -> str:
    from .. import __version__

    folder = None if base_dir is None else str(Path(base_dir).resolve())
    lines = [
        "#!/usr/bin/env python3",
        FORMAT_LINE,
        f"# Made by SpaceMissionStudio {__version__}" + (f" from {source}" if source else "") + ".",
        "#",
        "# Run it with the Python that has SpaceMissionStudio and Basilisk:",
        "#     python <this file> <output folder>",
        "# It writes one CSV per series and provenance.json, as 'spacemissionstudio run --out' does.",
        "#     python <this file> --plan",
        "# prints how the app runs the values: the run loop and the mission sequence.",
        "# Running it runs the scenario's script blocks: they are Python code.",
        "#",
        "# Change the values between the marked lines, and the code of a script",
        "# block, then bring them back with 'spacemissionstudio import-script' or",
        "# File > Import Script Values in the app. Do not edit other lines: a script",
        "# changed outside its marked blocks is refused (the SHA-256 on the last line).",
        "# Custom code goes into a plugin or a script block.",
        "",
        VALUES_START,
        "SCENARIO = " + literal(data),
        "PARAMETERS = " + literal(parameters),
        VALUES_END,
        "",
        "SCRIPT_BLOCKS = {}",
    ]
    for block in blocks:
        lines += ["",
                  f"# The script block {block.label!r}:" if block.label else "# A script block:",
                  BLOCK_START.format(name=block.name),
                  f"SCRIPT_BLOCKS[{_text(block.name)}] = {_code_literal(block.code)}",
                  BLOCK_END.format(name=block.name)]
    lines += ["", f"SCENARIO_FOLDER = {literal(folder)}  # where the scenario's relative paths are read", ""]
    lines += _run_part(build)
    body = "\n".join(lines) + "\n"
    return body + FOOTER + frame_sha256(body) + "\n"


def _run_part(build: list[str]) -> list[str]:
    """The code that builds and runs the values: ``parameter()``, the
    Basilisk calls ``build`` (``engine.script_calls.calls``), the scenario
    from the values, and ``main()``, which checks the calls against the
    app's build and then runs the values with the app's runner (decision
    TR-115)."""
    return [
        "",
        "def parameter(name):",
        '    """The value of the parameter name in effect with the changes of PARAMETERS."""',
        "    from spacemissionstudio.config import registry",
        "",
        "    return registry.effective(name, PARAMETERS)",
        "",
        "",
        *build,
        "",
        "",
        "def scenario_from_values():",
        '    """The scenario of the values above, validated."""',
        "    from spacemissionstudio.engine import script_export",
        "",
        "    return script_export.scenario_from_values(SCENARIO, PARAMETERS, SCRIPT_BLOCKS, SCENARIO_FOLDER)",
        "",
        "",
        "def main(argv=None):",
        "    import argparse",
        "    import sys",
        "",
        "    from spacemissionstudio import api",
        "    from spacemissionstudio.engine import script_calls, script_run",
        "",
        '    parser = argparse.ArgumentParser(description="Run the scenario of this SpaceMissionStudio script.")',
        '    parser.add_argument("out_dir", nargs="?", help="the folder for the results")',
        '    parser.add_argument("--plan", action="store_true",',
        '                        help="print how the app runs the values (the run loop and the mission sequence) "',
        '                             "and stop")',
        '    parser.add_argument("--skip-check", action="store_true",',
        '                        help="run without comparing the Basilisk calls above with the app\'s build")',
        "    args = parser.parse_args(argv)",
        "    scenario = scenario_from_values()",
        "    if args.plan:",
        "        print(\"\\n\".join(script_run.run_plan(scenario)))",
        "        outline = script_run.sequence_outline(scenario.mission_sequence)",
        "        if outline:",
        '            print("\\nThe mission sequence:")',
        '            print("\\n".join("    " + line if line else "" for line in outline))',
        "        return 0",
        "    if args.out_dir is None:",
        '        parser.error("the folder for the results is missing")',
        "    if not args.skip_check:",
        "        try:",
        "            built = build_basilisk()",
        "        except script_calls.CallsUnavailable as error:",
        '            print(f"{error}. Export the script again, or run it with --skip-check.", file=sys.stderr)',
        "            return 4",
        "        report = script_calls.check_build(built, scenario, SCENARIO_FOLDER)",
        "        print(report.summary)",
        "        if not report.ok:",
        "            for difference in report.differences:",
        '                print(f"  {difference}", file=sys.stderr)',
        '            print("The calls above are not the app\'s build: export the script again, "',
        '                  "or run it with --skip-check.", file=sys.stderr)',
        "            return 4",
        "    print(\"\\n\".join(script_run.run_plan(scenario)))",
        "    result = api.run(scenario, args.out_dir, allow_scripts=True)",
        '    print(f"{len(result.series)} series written to {args.out_dir}")',
        "    return 0",
        "",
        "",
        'if __name__ == "__main__":',
        "    raise SystemExit(main())",
    ]


def frame_sha256(text: str) -> str:
    """The SHA-256 of ``text`` outside its marked blocks: the lines between
    each start and end marker left out (the markers kept), the footer left
    out, line ends as ``\\n``. A :class:`ScriptError` when the markers do
    not pair."""
    frame, _values, _blocks = _split(text)
    return hashlib.sha256("".join(frame).encode("utf-8")).hexdigest()


def _lines(text: str) -> list[str]:
    """The lines of ``text`` with their ``\\n``; ``\\r\\n`` read as ``\\n``.
    Only ``\\n`` ends a line, as for Python (not ``str.splitlines``)."""
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    out = [line + "\n" for line in lines[:-1]]
    if lines[-1]:
        out.append(lines[-1])
    return out


def _split(text: str) -> tuple[list[str], list[str] | None, dict[str, list[str]]]:
    """``(frame lines, values block lines, {block name: lines})``. The footer
    is not in the frame."""
    frame: list[str] = []
    values: list[str] | None = None
    blocks: dict[str, list[str]] = {}
    inside: str | None = None  # None, "values" or a block's name
    current: list[str] = []
    for number, line in enumerate(_lines(text), start=1):
        bare = line.rstrip("\n").rstrip()
        if inside is None and bare.startswith(FOOTER.rstrip()):
            continue
        start, end = _START.fullmatch(bare), _END.fullmatch(bare)
        if start and inside is None:
            inside = "values" if start.group("name") is None else start.group("name")
            if inside == "values" and values is not None or inside != "values" and inside in blocks:
                raise ScriptError(f"line {number}: '{bare}' is there two times")
            frame.append(line)
            current = []
            continue
        if end and inside is not None:
            name = "values" if end.group("name") is None else end.group("name")
            if name != inside:
                raise ScriptError(f"line {number}: '{bare}' ends a block that was not started")
            if inside == "values":
                values = current
            else:
                blocks[inside] = current
            inside = None
            frame.append(line)
            continue
        if start or end:
            raise ScriptError(f"line {number}: '{bare}' inside another marked block, or an end without a start")
        if inside is None:
            frame.append(line)
        else:
            current.append(line)
    if inside is not None:
        raise ScriptError(f"the marked block '{inside}' has no end line")
    return frame, values, blocks


# -- read back ----------------------------------------------------------------------


@dataclass
class ScriptValues:
    """What a script gives back: ``scenario`` (the scenario file's content,
    with the script blocks' code in place), ``parameters`` (``{name:
    value}`` the project configuration changes) and ``script_blocks``
    (``{name: code}``)."""

    scenario: dict
    parameters: dict
    script_blocks: dict = field(default_factory=dict)


def read_values(text: str) -> ScriptValues:
    """The values of a script that :func:`export` wrote, never running it.
    Refused (:class:`ScriptError`) when the text is not such a script, when
    its frame differs from the footer's SHA-256 (:data:`EDITED_OUTSIDE`),
    or when a marked block is not what it may hold."""
    if len(text.encode("utf-8", "surrogatepass")) > MAX_SCRIPT_BYTES:
        raise ScriptError(f"larger than {MAX_SCRIPT_BYTES // 1_000_000} MB: not a SpaceMissionStudio script")
    lines = _lines(text)
    if not any(line.rstrip("\n").rstrip() == FORMAT_LINE for line in lines[:5]):
        found = next((line for line in lines[:5] if line.startswith("# SpaceMissionStudio script, format ")), None)
        if found:
            raise ScriptError(f"{found.strip()[2:]}: this version reads format {FORMAT}")
        raise ScriptError(f"not a SpaceMissionStudio script (no '{FORMAT_LINE}' line at the top)")
    footers = [line for line in lines if line.startswith(FOOTER.rstrip())]
    if len(footers) != 1:
        raise ScriptError("the last line, with the SHA-256 of the generated text, is missing or there more than "
                          "once: export the script again")
    expected = footers[0][len(FOOTER):].strip()
    frame, values, blocks = _split(text)
    if values is None:
        raise ScriptError(f"no marked block '{VALUES_START}'")
    if hashlib.sha256("".join(frame).encode("utf-8")).hexdigest() != expected:
        raise ScriptError(EDITED_OUTSIDE)
    assigned = _assignments("".join(values), "SCENARIO VALUES")
    unknown = sorted(set(assigned) - {"SCENARIO", "PARAMETERS"})
    if unknown or set(assigned) != {"SCENARIO", "PARAMETERS"}:
        raise ScriptError(f"the block '{VALUES_START}' must set SCENARIO and PARAMETERS and nothing else; "
                          f"it sets {', '.join(assigned) or 'nothing'}")
    scenario, parameters = assigned["SCENARIO"], assigned["PARAMETERS"]
    if not isinstance(scenario, dict):
        raise ScriptError("SCENARIO must be a dictionary")
    if not isinstance(parameters, dict) or not all(isinstance(key, str) for key in parameters):
        raise ScriptError("PARAMETERS must be a dictionary of parameter names and values")
    codes = {name: _block_code(name, "".join(content)) for name, content in blocks.items()}
    return ScriptValues(with_script_blocks(scenario, codes), parameters, codes)


def _assignments(source: str, where: str) -> dict:
    """``{name: value}`` of the simple assignments in ``source``, each value
    read with :func:`ast.literal_eval`. Anything else (a call, an import, an
    expression) is a :class:`ScriptError`: the file is never run."""
    try:
        tree = ast.parse(source, mode="exec")
    except SyntaxError as exc:
        raise ScriptError(f"the block '{where}' is not valid Python (line {exc.lineno} of the block: "
                          f"{exc.msg})") from None
    except (ValueError, RecursionError, MemoryError) as exc:
        raise ScriptError(f"the block '{where}' cannot be read ({type(exc).__name__})") from None
    found: dict = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1):
            raise ScriptError(f"the block '{where}' may hold only assignments of values (line {node.lineno} of "
                              "the block is not one)")
        target = node.targets[0]
        key: object
        if isinstance(target, ast.Name):
            key = target.id
        elif (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
              and isinstance(target.slice, ast.Constant)):
            key = (target.value.id, target.slice.value)
        else:
            raise ScriptError(f"the block '{where}' may assign only to a name (line {node.lineno} of the block)")
        try:
            found[key] = ast.literal_eval(node.value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            raise ScriptError(f"the block '{where}', line {node.lineno}: the value is not a plain Python literal "
                              "(numbers, text, True, False, None, lists and dictionaries only)") from None
    return found


def _block_code(name: str, source: str) -> str:
    assigned = _assignments(source, f"SCRIPT BLOCK {name}")
    key = ("SCRIPT_BLOCKS", name)
    if list(assigned) != [key] or not isinstance(assigned[key], str):
        raise ScriptError(f"the block 'SCRIPT BLOCK {name}' must set SCRIPT_BLOCKS[{_text(name)}] to the code, as "
                          "text, and nothing else")
    return _code_value(assigned[key])


# -- into a scenario ------------------------------------------------------------------


def scenario_from_values(scenario: dict, parameters: dict, blocks: dict | None = None, base_dir=None,
                         source: str = "the script's values"):
    """A validated ``Scenario`` from a script's values: migrated from an
    older schema as a file is, its project configuration from
    ``parameters`` (checked against the registry), its relative paths
    read from ``base_dir``. :class:`ScriptError` naming the field when the
    values are not a valid scenario."""
    from ..config.registry import ConfigError, Configuration, checked_overrides
    from ..schema.base import ScenarioValidationError
    from ..schema.scenario import parse_scenario_text

    data = with_script_blocks(scenario, blocks or {})
    try:
        text = json.dumps(data, allow_nan=True)
    except (TypeError, ValueError) as exc:
        raise ScriptError(f"{source}: SCENARIO cannot be a scenario file ({exc})") from None
    try:
        overrides = checked_overrides(parameters, "PARAMETERS")
        result = parse_scenario_text(text, source)
        result.configuration = Configuration(overrides, None) if overrides else None
        if base_dir is not None:
            vars(result)["_base_dir"] = Path(base_dir)  # not saved, as schema.load_scenario sets it
        result.validate()
    except ConfigError as exc:
        raise ScriptError(str(exc)) from None
    except ScenarioValidationError as exc:
        raise ScriptError(str(exc)) from None
    except (TypeError, KeyError, ValueError, AttributeError, OverflowError) as exc:
        raise ScriptError(f"{source}: malformed value ({exc})") from None
    return result


@dataclass
class ImportResult:
    """A script's values checked against the scenario they go into:
    ``scenario`` the new ``Scenario`` (validated), ``parameters`` the
    configuration's new values, ``differences`` each ``(path, old, new)``
    (``engine.scenario_diff``; a parameter is ``parameters.<name>``,
    ``"(none)"`` where one side has none)."""

    scenario: object
    parameters: dict
    differences: list

    @property
    def parameter_differences(self) -> list:
        return [entry for entry in self.differences if entry[0].startswith("parameters.")]

    @property
    def changes_anything(self) -> bool:
        return bool(self.differences)


def import_values(text: str, current, base_dir=None) -> ImportResult:
    """The values of the script ``text`` for the scenario ``current``:
    read (:func:`read_values`, never run), validated with ``current``'s
    folder ``base_dir``, and compared with ``current``. The scenario ID
    stays ``current``'s: a script brings values, not another study."""
    from . import scenario_diff

    values = read_values(text)
    data = copy.deepcopy(values.scenario)
    data.pop("scenario_id", None)
    if getattr(current, "scenario_id", ""):
        data["scenario_id"] = current.scenario_id
    new = scenario_from_values(data, values.parameters, None, base_dir)
    differences = scenario_diff.diff(current.to_dict(), new.to_dict())
    old_parameters = parameters_of(current)
    new_parameters = parameters_of(new)
    for name in sorted(set(old_parameters) | set(new_parameters)):
        old, new_value = old_parameters.get(name, "(none)"), new_parameters.get(name, "(none)")
        if old != new_value:
            differences.append((f"parameters.{name}", old, new_value))
    return ImportResult(new, new_parameters, differences)
