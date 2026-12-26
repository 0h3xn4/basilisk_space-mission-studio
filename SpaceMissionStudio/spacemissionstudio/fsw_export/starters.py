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
"""The parts of an export for flight software in Python or C++ (FSW
review slice SW-17): both sit behind the same ports as the exported
modules and speak ``SIL_CONTRACT.md``.

* ``python/fsw_starter.py`` (the file the user edits), ``fsw_ports.py``
  (generated: the ports and their payload layouts) and ``sms_sil.py``
  (the contract, the standard library only). No compiler: the SIL runner
  starts the ``.py`` file with Python (``sil.python_program``).
* ``cpp/fsw_starter.cpp`` (the file the user edits) and
  ``fsw_starter.hpp``: a class behind the C adapter's port glue, built as
  ``fsw_cpp_host`` when CMake runs with ``-DFSW_BUILD_CPP=ON``.
"""

from __future__ import annotations

from pathlib import Path

from .model import FswCapture, Port, leaves

_TEMPLATES = Path(__file__).resolve().parent / "templates"
#: The struct module's code of each scalar kind of a layout.
STRUCT_CODES = {"<f8": "d", "<f4": "f", "|i1": "b", "|u1": "B", "<i2": "h", "<u2": "H", "<i4": "i", "<u4": "I",
                "<i8": "q", "<u8": "Q"}


def _hash_comment(text: str) -> str:
    """``text`` as ``#`` lines (the licence, without its C comment marks)."""
    lines = text.strip().removeprefix("/*").removesuffix("*/").strip("\n").splitlines()
    return "\n".join(f"# {line.strip()}".rstrip() for line in lines)


def _plain(text) -> str:
    """User text (a spacecraft's name) for a comment: one line of printable ASCII."""
    return "".join(ch if 32 <= ord(ch) < 127 else "?" for ch in str(text))


def _python_port(cap: FswCapture, port: Port) -> list[str]:
    mtype = cap.message_types[port.message_type]
    lines = [f"    Port({port.name!r}, {port.message_type!r}, {mtype.size}, {mtype.hash!r}, ["]
    lines += [f"        ({name!r}, {STRUCT_CODES[kind]!r}, {offset}, {count})," for offset, count, kind, name in
              leaves(mtype.layout)]
    return [*lines, "    ]),"]


def python_ports(cap: FswCapture, licence: str) -> str:
    """``python/fsw_ports.py``: the ports as ``sms_sil.Port`` tables."""
    lines = [_hash_comment(licence), "",
             f"# Spacecraft: {_plain(cap.spacecraft)}",
             '"""The ports of the flight software.', "",
             "Generated with the export; re-export rather than edit. ICD.md describes",
             "each field with its unit. A field is (name, struct code, offset [byte],",
             'count)."""', "", "from sms_sil import Port", "",
             f"RATE_NS = {cap.rate_ns}  # [ns] the step; the simulation refuses a different one",
             "# 64 zeros: this flight software was not exported from a SpaceMissionStudio scenario.",
             'CONFIG_DIGEST = "0" * 64', ""]
    for name, ports in (("INPUTS", cap.inputs), ("OUTPUTS", cap.outputs), ("TELEMETRY", cap.telemetry)):
        lines.append(f"{name} = [")
        for port in ports:
            lines += _python_port(cap, port)
        lines += ["]", ""]
    return "\n".join(lines)


def _field_list(cap: FswCapture, ports: list[Port], indent: str) -> list[str]:
    """A line per port with its fields, for the starter's comments."""
    lines = []
    for port in ports:
        fields = ", ".join(f"{name}[{count}]" if count > 1 else name
                           for _, count, _, name in leaves(cap.message_types[port.message_type].layout))
        lines.append(f"{indent}{port.name}: {fields if len(fields) < 90 else fields[:87] + '...'}")
    return lines or [f"{indent}(none)"]


def python_starter(cap: FswCapture, licence: str) -> str:
    """``python/fsw_starter.py``: runs as generated and sets no command."""
    lines = [_hash_comment(licence), "",
             '"""Your own flight software in Python, behind the same ports as the export.',
             "",
             "As generated it runs and sets no command: the simulation then holds the",
             "actuators at zero and reports the outputs missing. ADAPTER_GUIDE.md",
             '("Python") walks through it.',
             "",
             "Inputs (read inputs[\"<port>\"].<field>; None until the simulation writes the port):",
             *_field_list(cap, cap.inputs, "    "),
             "Outputs (set outputs[\"<port>\"].<field>; the port then counts as written):",
             *_field_list(cap, cap.outputs, "    "),
             "Telemetry (optional, set as an output; compared with the built-in modules):",
             *_field_list(cap, cap.telemetry, "    "),
             '"""', "", "import fsw_ports", "import sms_sil", "", "",
             "class FlightSoftware:",
             '    """One instance per run; the simulation resets it once, then steps it."""', "",
             "    # The commands it takes from the scenario, each with how many numbers it needs, such as",
             '    # {"set_mode": 1}. sms_sil.event("info", "name", "text") reports an event back.',
             "    COMMANDS = {}", "",
             "    def reset(self, inputs, time_s):",
             '        """``inputs`` holds what the simulation had written at the reset."""', "",
             "    def step(self, inputs, outputs, time_s):",
             '        """Reads this step\'s inputs, runs one step and sets every command."""',
             '        # sms_sil.debug("name", value) plots a value of your own with the run.', "",
             "    def command(self, name, arguments, time_s):",
             '        """Runs one of COMMANDS right before the step at time_s. Return None when taken, else a text why not."""',
             '        return "not implemented"', "", "",
             'if __name__ == "__main__":',
             '    sms_sil.main(FlightSoftware, fsw_ports, name="Python starter")', ""]
    return "\n".join(lines)


def cpp_files(cap: FswCapture, licence: str) -> dict[str, str]:
    """``cpp/fsw_starter.hpp`` and ``cpp/fsw_starter.cpp``."""
    header = (_TEMPLATES / "fsw_starter.hpp").read_text()

    def listing(ports: list[Port]) -> list[str]:
        return [f"//     {p.name:<44} {p.message_type}MsgPayload" for p in ports] or ["//     (none)"]

    source = [licence, "",
              "// Your own flight software in C++, behind the same ports as the export. Build it with",
              "//     cmake -S . -B build -DFSW_BUILD_CPP=ON && cmake --build build",
              "// and run build/fsw_cpp_host in the loop. As generated it builds and runs, but sets no command: the",
              "// simulation then holds the actuators at zero and reports the outputs missing (ADAPTER_GUIDE.md, \"C++\").",
              "//", "// Inputs (inputs.<name>; inputsWritten.<name> is 1 once written):", *listing(cap.inputs),
              "// Outputs (set outputs.<name>, and outputsWritten.<name> = 1):", *listing(cap.outputs),
              "// Telemetry (optional, the same with telemetry and telemetryWritten):", *listing(cap.telemetry), "",
              '#include "fsw_starter.hpp"', "", "// Your flight software's name, as the simulation shows it.",
              'const char fsw_spacecraft_name[] = "C++ starter";',
              "// The step your flight software runs at; the simulation refuses a different one.",
              f'const uint64_t fsw_rate_ns = {cap.rate_ns}ULL; // [ns]', "",
              "namespace {", "", "class FlightSoftware : public fsw::FlightSoftware {", "public:",
              "    // Members start fresh at each run: the harness makes a new object at fsw_init(). For commands from",
              "    // the scenario, call fsw::setCommands({{\"set_mode\", 1, \"what it does\"}}) in the constructor and",
              "    // override command(). fsw_event(FSW_EVENT_INFO, \"name\", \"text\") then reports an event back.",
              "    void reset(double /*time_s*/) override",
              "    {",
              "        // The inputs written at the reset are in fsw::inputs.",
              "    }", "",
              "    void step(double /*time_s*/) override",
              "    {",
              "        // 1. Read this step's inputs from fsw::inputs.",
              "        // 2. Run one step of your flight software. fsw_debug(\"name\", value) plots a value of your own.",
              "        // 3. Set each command in fsw::outputs, and its flag in fsw::outputsWritten to 1.",
              "    }", "};", "", "} // namespace", "",
              "FSW_FLIGHT_SOFTWARE(FlightSoftware)", ""]
    return {"cpp/fsw_starter.hpp": header, "cpp/fsw_starter.cpp": "\n".join(source)}


def starter_files(cap: FswCapture, licence: str) -> dict[str, str]:
    """Every starter file as text, by export-relative path."""
    return {"python/sms_sil.py": (_TEMPLATES / "sms_sil.py").read_text(),
            "python/fsw_ports.py": python_ports(cap, licence),
            "python/fsw_starter.py": python_starter(cap, licence),
            **cpp_files(cap, licence)}


#: CMakeLists.txt's part for the C++ starter: C++ is asked of the compiler only when the user wants it.
CMAKE_CPP = [
    "# The C++ starter for flight software of your own (ADAPTER_GUIDE.md); needs a C++ compiler.",
    'option(FSW_BUILD_CPP "Build the C++ starter in cpp/" OFF)',
    "if(FSW_BUILD_CPP)",
    "    enable_language(CXX)",
    "    set(CMAKE_CXX_STANDARD 14)",
    "    set(CMAKE_CXX_STANDARD_REQUIRED ON)",
    "    add_executable(fsw_cpp_host cpp/fsw_starter.cpp adapter/fsw_adapter_ports.c host/fsw_host.c generated/fsw_sil.c)",
    "    target_include_directories(fsw_cpp_host PRIVATE adapter cpp)",
    "    target_link_libraries(fsw_cpp_host PRIVATE fsw_support)",
    "endif()", ""]
