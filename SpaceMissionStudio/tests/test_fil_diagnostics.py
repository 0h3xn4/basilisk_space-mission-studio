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

"""Compiler diagnostics as findings (slice FIL-05; design section 11.3):
recorded output of GCC, Clang, MSVC and the linkers, read into findings
with file, line, column, severity and flag; a finding in a file that the
app wrote says it is the app's bug."""

from spacemissionstudio.fil.diagnostics import Finding, counts, note_text, parse

GCC = """\
main.c: In function 'main':
main.c:3:30: warning: unused variable 'unused' [-Wunused-variable]
    3 | int main(void) { int unused; return undefined_name; }
      |                      ^~~~~~
main.c:3:44: error: 'undefined_name' undeclared (first use in this function)
main.c:3:44: note: each undeclared identifier is reported only once for each function it appears in
generated/fsw_config.c:12:5: warning: conversion from 'double' to 'float' may change value [-Wfloat-conversion]
"""

CLANG = """\
src/ctrl.c:41:12: warning: implicit conversion loses floating-point precision: 'double' to 'float' [-Wimplicit-float-conversion]
src/ctrl.c:50:1: error: expected ';' after return statement
1 warning and 1 error generated.
"""

MSVC = """\
ctrl.c
C:\\work\\fw\\src\\ctrl.c(41): warning C4244: '=': conversion from 'double' to 'float', possible loss of data
C:\\work\\fw\\src\\ctrl.c(50,1): error C2143: syntax error: missing ';' before '}'
"""

LINK = """\
/usr/bin/ld: obj/main.o: in function `main':
main.c:(.text+0x9): undefined reference to `add'
collect2: error: ld returned 1 exit status
"""


def test_gcc_diagnostics_become_findings_with_their_flags():
    """GCC's warnings, errors and notes, each once, with the flag; the
    source excerpt lines are not findings; generated files are marked."""
    found = parse(GCC, generated=("generated/",))
    assert found[0] == Finding("warning", "unused variable 'unused'", "main.c", 3, 30, "-Wunused-variable")
    assert found[1].severity == "error" and found[1].text.startswith("'undefined_name' undeclared")
    assert found[2].severity == "note" and found[3].generated and found[3].flag == "-Wfloat-conversion"
    assert counts(found) == {"error": 1, "warning": 2, "note": 1}
    assert note_text(found[0]) == "main.c:3:30: unused variable 'unused' [-Wunused-variable]"
    assert "a bug of SpaceMissionStudio" in note_text(found[3])


def test_clang_and_msvc_diagnostics_become_findings():
    """Clang has GCC's form; MSVC's ``file(line[,column])`` form with its
    warning code is read too, Windows paths with forward slashes."""
    clang = parse(CLANG)
    assert [f.severity for f in clang] == ["warning", "error"] and clang[0].flag == "-Wimplicit-float-conversion"
    msvc = parse(MSVC)
    assert msvc == [Finding("warning", "'=': conversion from 'double' to 'float', possible loss of data",
                            "C:/work/fw/src/ctrl.c", 41, 0, "C4244"),
                    Finding("error", "syntax error: missing ';' before '}'", "C:/work/fw/src/ctrl.c", 50, 1, "C2143")]


def test_linker_errors_are_findings_without_a_line():
    """An undefined symbol and the linker's exit line are errors."""
    found = parse(LINK)
    assert any("undefined reference to `add'" in f.text and f.severity == "error" for f in found)
    assert any("ld returned 1 exit status" in f.text for f in found)
