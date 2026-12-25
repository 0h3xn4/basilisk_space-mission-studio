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
"""The files of a device interface, generated from its definition
(slice FIL-12, decision FIL-4; design section 7.1):

* :func:`header` -- ``fil_<kind>_v<N>.h``: the structs, the constants and
  the entry points that the user's code implements;
* :func:`stub` -- a C file that implements the entry points and does
  nothing (every output 0: for the wheel, the drive is off);
* :func:`glue` -- ``fil_<kind>_ports.c``: the port tables of
  ``fsw_ports.h`` and the scheduler of ``fsw_scheduler.h``, which call the
  user's entry points (their own names, if the user gives them);
* :func:`host` -- ``fil_host.c``: ``info`` and ``sil <address>``; the guard's
  limits (``fsw_guard.h``) before any user code, then the SIL contract over
  the pipe link only, so a device program holds no network code;
* :func:`icd` -- ``FIL_<KIND>_V<N>.md``: each signal with its type, unit,
  range and rate;
* with a bus (slice FIL-43), ``fil_frames.h`` and ``fil_frames.c``: the
  decoder of :mod:`.frames`. The glue then gets the inputs as a bus frame
  and decodes them, or calls the user's own parser.

:func:`device_files` gives all of them, with the harness files of the
flight-software export, for :class:`.build.BuildSpec.extra_files`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .interfaces import CTYPES, GROUPS, Interface

GENERATED_FOLDER = "fil_gen"  # where a device build writes the app's files, inside the snapshot
HOST_PROGRAM = "fil_host"
_HARNESS = ("fsw_sil.c", "fsw_sil.h", "fsw_transport.h", "fsw_transport_pipe.c", "fsw_ports.h", "fsw_scheduler.h",
            "fsw_guard.h")
_TEMPLATES = Path(__file__).resolve().parent.parent / "fsw_export" / "templates"
_CANARY = 0xA5  # the byte the glue fills the outputs with before each step


@dataclass(frozen=True)
class EntryPoints:
    """The user's entry functions (design section 5.2, wizard step 3)."""

    init: str
    reset: str
    step: str
    parse: str = ""  # the user's bus frame parser; "": the generated decoder (slice FIL-43)

    @classmethod
    def default(cls, interface: Interface) -> EntryPoints:
        return cls(interface.entry("init"), interface.entry("reset"), interface.entry("step"))


def _guard_name(interface: Interface) -> str:
    return f"FIL_{interface.kind.upper()}_V{interface.version}_H"


def _comment(text: str) -> str:
    return text.replace("*/", "* /")


def _parameters(interface: Interface, which: str) -> str:
    """The parameter list of ``reset`` or ``step``."""
    names = {g: interface.struct_name(g) for g in GROUPS}
    have = {g: bool(interface.signals(g)) for g in GROUPS}
    if which == "reset":
        parts = [f"const {names[g]} *{g}" for g in ("config", "inputs") if have[g]]
    else:
        parts = [f"const {names['inputs']} *inputs"] if have["inputs"] else []
        parts += [f"{names[g]} *{g}" for g in ("outputs", "telemetry") if have[g]]
    return ", ".join(parts) or "void"


def _arguments(interface: Interface, which: str) -> str:
    groups = ("config", "inputs") if which == "reset" else ("inputs", "outputs", "telemetry")
    return ", ".join(f"&fil_{g}" for g in groups if interface.signals(g))


def prototypes(interface: Interface, entry: EntryPoints) -> list[str]:
    """The three entry points as C declarations, with ``entry``'s names,
    and the user's bus frame parser when there is one."""
    out = [f"void {entry.init}(void);",
           f"void {entry.reset}({_parameters(interface, 'reset')});",
           f"void {entry.step}({_parameters(interface, 'step')});"]
    if _bus(interface) is not None and entry.parse:
        out.append(f"int {entry.parse}(const uint8_t *frame, uint32_t length, {interface.struct_name('inputs')} "
                   "*inputs);")
    return out


def _bus(interface: Interface):
    """The interface's bus (a :class:`.frames.BusInterface`), or None."""
    return getattr(interface, "bus", None)


def _bus_glue(interface, entry: EntryPoints) -> list[str]:
    """The writer of the ``bus_in`` port: it decodes the frame into the
    inputs; a frame that does not decode keeps the last inputs."""
    struct = interface.struct_name("inputs")
    lines = [f"static uint8_t fil_bus_payload[{max(interface.inputs_size, 1)}];"] if not entry.parse else \
        [f"static {struct} fil_parsed;"]
    lines += ["", "/* The bus_in port: a uint32_t length, then the frame's bytes. A frame that does not decode",
              " * keeps the last inputs. */", "static void fil_write_bus_in(const void *payload, uint64_t timeNs)",
              "{", "    const uint8_t *port = (const uint8_t *)payload;",
              "    uint32_t length = (uint32_t)port[0] | ((uint32_t)port[1] << 8) | ((uint32_t)port[2] << 16)",
              "                      | ((uint32_t)port[3] << 24);"]
    if entry.parse:
        lines += ["    (void)timeNs;", f"    if ({entry.parse}(port + 4, length, &fil_parsed) == 0) {{",
                  "        memcpy(&fil_inputs, &fil_parsed, sizeof fil_inputs);", "    }", "}", ""]
        return lines
    lines += ["    uint32_t got = 0u;", "    (void)timeNs;",
              "    if (fil_frame_decode(port + 4, length, fil_bus_payload, sizeof fil_bus_payload, &got) == FIL_FRAME_OK",
              "        && got == sizeof fil_inputs) {", "        memcpy(&fil_inputs, fil_bus_payload, sizeof fil_inputs);",
              "    }", "}", ""]
    return lines


def constants(interface: Interface) -> list[tuple[str, str, str]]:
    """``(macro, value, comment)`` of the interface's own constants."""
    return list(interface.constants)


def header(interface: Interface) -> str:
    """``fil_<kind>_v<N>.h``."""
    p = interface.macro_prefix
    lines = [f"/* {interface.header_name}: {_comment(interface.title)}.",
             " * Generated by SpaceMissionStudio from the interface definition; do not edit.",
             " * Units are SI unless a name says otherwise; the unit is the suffix of each name. */",
             f"#ifndef {_guard_name(interface)}", f"#define {_guard_name(interface)}", "",
             "#include <stdint.h>", "",
             f"#define {p}_INTERFACE_VERSION {interface.version}u",
             f"#define {p}_RATE_DEFAULT_HZ {interface.default_rate_hz!r}",
             f"#define {p}_RATE_MIN_HZ {interface.min_rate_hz!r}",
             f"#define {p}_RATE_MAX_HZ {interface.max_rate_hz!r}"]
    for macro, value, note in constants(interface):
        lines.append(f"#define {macro} {value} /* {_comment(note)} */")
    roles = {"config": "written once, at reset", "inputs": "each step, simulation to firmware",
             "outputs": "each step, firmware to simulation; write every field in every step",
             "telemetry": "each step, optional: compared or plotted, not judged"}
    for group in GROUPS:
        signals = interface.signals(group)
        if not signals:
            continue
        lines += ["", f"/* {interface.message_type(group)}: {roles[group]}. */", "typedef struct {"]
        width = max(len(s.declaration) for s in signals) + 1
        for signal in signals:
            lines.append(f"    {(signal.declaration + ';').ljust(width)} /* {signal.unit} {_comment(signal.description)} */")
        name = interface.struct_name(group)
        lines += [f"}} {name};",
                  f"/* {interface.size(group)} bytes, no padding, on 32-bit and 64-bit targets. */",
                  f"typedef char {name}_size_check[(sizeof({name}) == {interface.size(group)}) ? 1 : -1];"]
    lines += ["", "#ifdef __cplusplus", 'extern "C" {', "#endif", "",
              "/* Called once when the program starts, before the first reset. */",
              prototypes(interface, EntryPoints.default(interface))[0],
              "/* Called at each reset with the configuration and the first inputs. */",
              prototypes(interface, EntryPoints.default(interface))[1],
              "/* Called once each device period. */",
              prototypes(interface, EntryPoints.default(interface))[2], "",
              "#ifdef __cplusplus", "}", "#endif", "", "#endif", ""]
    return "\n".join(lines)


def stub(interface: Interface) -> str:
    """A C file whose entry points compile and do nothing: every output 0."""
    entry = EntryPoints.default(interface)
    lines = [f"/* fil_{interface.kind}_stub.c: entry points that compile and do nothing (every output 0).",
             " * Replace the bodies with your firmware, or call your own functions from here. */",
             "#include <string.h>", "", f'#include "{interface.header_name}"', "",
             f"void {entry.init}(void)", "{", "}", "",
             f"void {entry.reset}({_parameters(interface, 'reset')})", "{"]
    lines += [f"    (void){g};" for g in ("config", "inputs") if interface.signals(g)]
    lines += ["}", "", f"void {entry.step}({_parameters(interface, 'step')})", "{"]
    if interface.signals("inputs"):
        lines.append("    (void)inputs;")
    lines += [f"    memset({g}, 0, sizeof *{g});" for g in ("outputs", "telemetry") if interface.signals(g)]
    lines += ["}", ""]
    return "\n".join(lines)


def _leaves(interface: Interface, group: str) -> list[str]:
    rows = []
    for field in interface.layout(group)["fields"]:
        count = field["shape"][0] if field["shape"] else 1
        kind = next(v[3] for v in CTYPES.values() if v[0] == field["kind"])
        rows.append(f'    {{{field["offset"]}u, {count}u, {kind}, "{field["name"]}"}},')
    return rows


def glue(interface: Interface, entry: EntryPoints | None = None, rate_ns: int | None = None,
         device: str = "device") -> str:
    """``fil_<kind>_ports.c``: the port tables and the scheduler."""
    entry = entry or EntryPoints.default(interface)
    rate = int(rate_ns if rate_ns is not None else round(1e9 / interface.default_rate_hz))  # [ns]
    groups = [g for g in GROUPS if interface.signals(g)]
    ports = interface.port_groups()
    device_text = device.replace("\\", "\\\\").replace('"', '\\"')
    lines = [f"/* fil_{interface.kind}_ports.c: the SIL ports of {_comment(interface.title)} and the calls",
             " * of the firmware's entry points. Generated by SpaceMissionStudio; do not edit. */",
             "#include <stdint.h>", "#include <string.h>", "", '#include "fsw_ports.h"', '#include "fsw_scheduler.h"',
             f'#include "{interface.header_name}"']
    bus = _bus(interface)
    if bus is not None:
        lines.append('#include "fil_frames.h"')
    lines += ["", "/* The firmware's entry points (their own names). */"]
    lines += prototypes(interface, entry)
    lines.append("")
    for group in groups:
        lines.append(f"static {interface.struct_name(group)} fil_{group};")
    lines += ["static int fil_outputs_written;", "static int fil_stepped;", "",
              "/* Whether `size` bytes still hold the canary the outputs were filled with before the step. */",
              "static int fil_is_canary(const void *field, size_t size)", "{",
              "    const unsigned char *bytes = (const unsigned char *)field;", "    size_t i;",
              "    for (i = 0; i < size; ++i) {", f"        if (bytes[i] != 0x{_CANARY:02X}u) {{", "            return 0;",
              "        }", "    }", "    return 1;", "}", ""]
    for group in ports["inputs"]:
        if group == "bus_in":
            lines += _bus_glue(interface, entry)
            continue
        lines += [f"static void fil_write_{group}(const void *payload, uint64_t timeNs)", "{", "    (void)timeNs;",
                  f"    memcpy(&fil_{group}, payload, sizeof fil_{group});", "}", ""]
    if "outputs" in groups:
        lines += ["static int fil_read_outputs(void *payload)", "{",
                  "    memcpy(payload, &fil_outputs, sizeof fil_outputs);", "    return fil_outputs_written;", "}", ""]
    if "telemetry" in groups:
        lines += ["static int fil_read_telemetry(void *payload)", "{",
                  "    memcpy(payload, &fil_telemetry, sizeof fil_telemetry);", "    return fil_stepped;", "}", ""]
    for group in groups:
        if group == "inputs" and bus is not None:
            lines += ["static const FswLeaf fil_bus_in_leaves[] = {", '    {0u, 1u, FSW_LEAF_U32, "length"},',
                      f'    {{4u, {interface.frame_size}u, FSW_LEAF_U8, "bytes"}},', "};"]
            continue
        lines += [f"static const FswLeaf fil_{group}_leaves[] = {{", *_leaves(interface, group), "};"]
    lines.append("")

    def row(kind: str, group: str) -> str:
        write = f"fil_write_{group}" if kind == "inputs" else "NULL"
        read = f"fil_read_{group}" if kind != "inputs" else "NULL"
        if group == "bus_in":  # variable length, contract version 2
            return (f'    {{"bus_in", "{interface.port_message_type()}", {interface.frame_size}u, '
                    f'"{interface.port_hash()}", fil_bus_in_leaves, 2u, {write}, {read}, 1u}},')
        return (f'    {{"{group}", "{interface.message_type(group)}", {interface.size(group)}u, '
                f'"{interface.layout_hash(group)}", fil_{group}_leaves, {len(interface.signals(group))}u, {write}, '
                f'{read}, 0u}},')

    def table(kind: str) -> list[str]:
        rows = [row(kind, group) for group in ports[kind]]
        if not rows:  # C has no empty arrays: one unused entry, and a count of 0
            rows.append('    {"none", "none", 0u, "0000000000000000", NULL, 0u, NULL, NULL, 0u},')
        return rows

    for kind, c_name in (("inputs", "input"), ("outputs", "output"), ("telemetry", "telemetry")):
        lines += [f"const FswPort fsw_{c_name}_ports[] = {{", *table(kind), "};",
                  f"const size_t fsw_{c_name}_port_count = {len(ports[kind])};"]
    lines += ['const char fsw_config_digest[] = "' + "0" * 64 + '";',
              f'const char fsw_spacecraft_name[] = "{device_text}";',
              f"const uint64_t fsw_rate_ns = {rate}u;", "",
              "void fsw_init(void)", "{"]
    lines += [f"    memset(&fil_{g}, 0, sizeof fil_{g});" for g in groups]
    lines += ["    fil_outputs_written = 0;", "    fil_stepped = 0;", f"    {entry.init}();", "}", "",
              "void fsw_reset(uint64_t timeNs)", "{", "    (void)timeNs;",
              f"    {entry.reset}({_arguments(interface, 'reset')});", "}", "",
              "void fsw_step(uint64_t timeNs)", "{", "    (void)timeNs;",
              f"    memset(&fil_outputs, 0x{_CANARY:02X}, sizeof fil_outputs);"]
    if "telemetry" in groups:
        lines.append("    memset(&fil_telemetry, 0, sizeof fil_telemetry);")
    lines.append(f"    {entry.step}({_arguments(interface, 'step')});")
    checks = [f"!fil_is_canary(&fil_outputs.{s.name}, sizeof fil_outputs.{s.name})" for s in interface.outputs]
    lines += ["    /* An output field that still holds the canary was not written: the step counts as not written. */",
              "    fil_outputs_written = " + "\n        && ".join(checks) + ";", "    fil_stepped = 1;", "}", ""]
    return "\n".join(lines)


def host(interface: Interface) -> str:
    """``fil_host.c``: ``info`` and ``sil pipe:<read>,<write>``."""
    return f"""/* fil_host.c: the firmware program of {_comment(interface.title)}.
 * Generated by SpaceMissionStudio; do not edit.
 *
 *   fil_host info              the interface and its ports: name, message type, size, layout hash
 *   fil_host sil <address>     the SIL contract over the pipe link (pipe:<read>,<write>)
 *
 * The limits of the process guard (SMS_FIL_LIMITS, fsw_guard.h) are set before any firmware code
 * runs. The program links no socket code: the pipe link needs no network. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "fsw_guard.h"
#include "fsw_ports.h"
#include "fsw_scheduler.h"
#include "fsw_sil.h"
#include "fsw_transport.h"

static void listPorts(const char *kind, const FswPort *ports, size_t count)
{{
    size_t i;
    for (i = 0; i < count; ++i) {{
        printf("%s %s %s %u %s\\n", kind, ports[i].name, ports[i].messageType, (unsigned)ports[i].size,
               ports[i].layoutHash);
    }}
}}

static int info(void)
{{
    printf("interface {interface.kind} {interface.version}\\n");
    printf("device %s\\n", fsw_spacecraft_name);
    printf("rate_ns %llu\\n", (unsigned long long)fsw_rate_ns);
    listPorts("input", fsw_input_ports, fsw_input_port_count);
    listPorts("output", fsw_output_ports, fsw_output_port_count);
    listPorts("telemetry", fsw_telemetry_ports, fsw_telemetry_port_count);
    return 0;
}}

static int sil(const char *address)
{{
    FswTransport transport;
    char error[512];
    int status;
    if (fsw_guard_apply(error, sizeof error) != 0) {{
        fprintf(stderr, "fil_host: %s\\n", error);
        return FSW_SIL_LINK_FAILED;
    }}
    if (strncmp(address, "pipe:", 5) != 0) {{
        fprintf(stderr, "fil_host: the address \\"%s\\" is not pipe:<read>,<write>; a firmware program uses the pipe link only\\n",
                address);
        return FSW_SIL_LINK_FAILED;
    }}
    if (fsw_transport_pipe_connect(&transport, address + 5, error, sizeof error) != 0) {{
        fprintf(stderr, "fil_host: %s\\n", error);
        return FSW_SIL_LINK_FAILED;
    }}
    status = fsw_sil_serve(&transport, getenv(FSW_SIL_TOKEN_ENV), error, sizeof error);
    transport.close(&transport);
    if (status != FSW_SIL_DONE) {{
        fprintf(stderr, "fil_host: %s\\n", error);
    }}
    return status;
}}

int main(int argc, char **argv)
{{
    if (argc == 2 && strcmp(argv[1], "info") == 0) {{
        return info();
    }}
    if (argc == 3 && strcmp(argv[1], "sil") == 0) {{
        return sil(argv[2]);
    }}
    fprintf(stderr, "usage: fil_host info | fil_host sil pipe:<read>,<write>\\n");
    return 2;
}}
"""


def icd(interface: Interface) -> str:
    """``FIL_<KIND>_V<N>.md``: the interface for the reader."""
    rate = (f"{interface.default_rate_hz:g} Hz by default; {interface.min_rate_hz:g} Hz to "
            f"{interface.max_rate_hz:g} Hz")
    lines = [f"# {interface.title}", "", interface.description, "",
             f"Generated by SpaceMissionStudio from the interface definition `{interface.key}`. The C header is "
             f"`{interface.header_name}`.", "",
             "| Item | Value |", "|---|---|", f"| Interface | `{interface.kind}`, version {interface.version} |",
             f"| Rate | {rate} |",
             f"| Entry points | `{interface.entry('init')}`, `{interface.entry('reset')}`, `{interface.entry('step')}` |",
             "| Contract | SIL contract version 1, the pipe link (`SIL_CONTRACT.md`) |", ""]
    rates = {"config": "once, at reset", "inputs": "each step", "outputs": "each step", "telemetry": "each step"}
    for group in GROUPS:
        signals = interface.signals(group)
        if not signals:
            continue
        lines += [f"## `{interface.struct_name(group)}`", "",
                  f"Message type `{interface.message_type(group)}`, {interface.size(group)} bytes, layout hash "
                  f"`{interface.layout_hash(group)}`, {rates[group]}.", "",
                  "| Signal | C type | Unit | Range | Description |", "|---|---|---|---|---|"]
        for signal in signals:
            ctype = signal.ctype + (f"[{signal.count}]" if signal.count > 1 else "")
            lines.append(f"| `{signal.name}` | `{ctype}` | {signal.unit} | {signal.range_text or '-'} | "
                         f"{signal.description} |")
        lines.append("")
    if interface.notes:
        lines += ["## Notes", ""] + [f"- {note}" for note in interface.notes] + [""]
    return "\n".join(lines)


def harness_files() -> list[tuple[str, str]]:
    """The export's harness files a device program builds with."""
    return [(name, (_TEMPLATES / name).read_text(encoding="utf-8")) for name in _HARNESS]


def device_files(interface: Interface, entry: EntryPoints | None = None, rate_ns: int | None = None,
                 device: str = "device", folder: str = GENERATED_FOLDER) -> list[tuple[str, str]]:
    """Every file the app adds to a device build, under ``folder``:
    the header, the glue, the host, the ICD and the harness."""
    files = [(interface.header_name, header(interface)),
             (f"fil_{interface.kind}_ports.c", glue(interface, entry, rate_ns, device)),
             ("fil_host.c", host(interface)), (interface.icd_name, icd(interface))] + harness_files()
    bus = _bus(interface)
    if bus is not None:
        from .frames import c_header, c_source

        files += [("fil_frames.h", c_header(bus)), ("fil_frames.c", c_source(bus))]
    return [(f"{folder}/{name}", text) for name, text in files]


def device_sources(interface: Interface, folder: str = GENERATED_FOLDER) -> tuple[str, ...]:
    """The generated C files a device program compiles, besides the user's."""
    frames = (f"{folder}/fil_frames.c",) if _bus(interface) is not None else ()
    return (f"{folder}/fil_{interface.kind}_ports.c", f"{folder}/fil_host.c", f"{folder}/fsw_sil.c",
            f"{folder}/fsw_transport_pipe.c") + frames
