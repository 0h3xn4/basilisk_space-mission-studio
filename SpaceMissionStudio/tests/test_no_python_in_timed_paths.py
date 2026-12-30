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
"""No Python in time-critical features (decisions NP-1 and NP-2,
docs/cfs/CFS_PLAN.md section 13.4). A script cannot tell whether a result
depends on the moment at which code runs. It can tell which modules look at
a clock, sleep, or speak with another program through a socket: only those
listed here do, each with its reason. A listed module that does so no more
fails too, so the list only shrinks. A new entry needs a decision: in most
cases the work belongs in C++ (``cpp/``).

The window has the same rule in "Never freeze" and is not part of this. The
tests of the two links count the Python functions in a step
(``cpp/tests/test_cfs_run.py``, ``cpp/tests/test_ground_link_run.py``,
``cpp/tests/test_sil_exchange.py``)."""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "spacemissionstudio"

SHOWN = "a duration that a report, a log or a page shows"
BEFORE = "waits before a run, outside its steps"
FILES = "tries again when another program holds a file"
SOURCE_INSTALL = "NP-2: only in an installation without the C++ extension, whose module does this work (CFS-45)"
MOVES_D = "NP-2: moves to C++ with the 3D view (step D)"

#: Module: why it looks at a clock, sleeps or has a socket.
ALLOWED = {
    "_offline": "refuses sockets while the app is offline",
    "cfs.control": BEFORE,
    "engine.live_view": MOVES_D,
    "engine.run_control": SHOWN,
    "engine.run_store": FILES,
    "engine.solve": SHOWN,
    "engine.spaceweather": FILES,
    "engine.sweep": SHOWN,
    "engine.watch_probe": SHOWN + ", for the cost of a debug run",
    "fil.build": SHOWN,
    "fil.closed_loop": SHOWN,
    "fil.compilers": "the time limit of a compiler that is tried, outside a run",
    "fsw_export.templates.sms_sil": "the starter for flight software that the user writes in Python (NP-2)",
    "ground_link.session": BEFORE,
    "operations.analysis": SHOWN,
    "sil.native": "sets an option of the socket, before the first step",
    "sil.pacing": SOURCE_INSTALL,
    "sil.process": "the time limit for a program to end",
    "sil.session": SOURCE_INSTALL,
    "sil.telemetry_link": SOURCE_INSTALL,
    "sil.testing": SHOWN,
    "sil.transport": SOURCE_INSTALL + "; and the connection before the first step",
    "thermal.progress": SHOWN,
}
CLOCKS = {"sleep", "perf_counter", "perf_counter_ns", "monotonic", "monotonic_ns"}


def _looks_at_a_clock(source: str) -> bool:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import) and any(alias.name in ("socket", "select", "selectors", "asyncio") for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.level == 0 and (
                node.module in ("socket", "select", "selectors", "asyncio")
                or node.module == "time" and any(alias.name in CLOCKS for alias in node.names)):
            return True
        if isinstance(node, ast.Attribute) and node.attr in CLOCKS and isinstance(node.value, ast.Name) and node.value.id == "time":
            return True
    return False


def test_only_the_listed_modules_look_at_a_clock_or_have_a_socket():
    """A new module that does so, and a listed one that does so no more, both fail."""
    found = set()
    for path in PACKAGE.rglob("*.py"):
        name = ".".join(path.relative_to(PACKAGE).with_suffix("").parts)
        if not name.startswith("gui.") and _looks_at_a_clock(path.read_text(encoding="utf-8")):
            found.add(name)
    assert sorted(found - ALLOWED.keys()) == [], "time-critical work belongs in C++ (decision NP-1)"
    assert sorted(ALLOWED.keys() - found) == [], "remove these from the list: they do so no more"


def test_the_search_finds_each_form():
    """Each way to import and to call a clock or a socket, and nothing that only has a like name."""
    assert all(map(_looks_at_a_clock, ("import socket", "from time import sleep", "import time\ntime.monotonic()",
                                       "import time\nf(clock=time.perf_counter_ns)", "def f():\n    from select import select")))
    assert not any(map(_looks_at_a_clock, ("import time\ntime.time()", "from .socket import x", "sleep = 1", "a.sleep()")))
