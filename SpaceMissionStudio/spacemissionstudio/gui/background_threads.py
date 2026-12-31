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

"""Four things the window's background threads must not do on their own
(SRelD K-44, K-40): collect garbage, make the heavy first imports
together, take the processors from the GUI thread, and keep the
interpreter from it. And one thing a
widget must not do with its worker: own it (:func:`start_detached`).

**Garbage collection on the GUI thread only.** Python's cyclic garbage
collector runs in the thread that allocates when a generation passes its
threshold, and it frees every unreachable cycle, whichever thread made it.
A widget made on the GUI thread that ends in a reference cycle (a window a
test dropped, a dialog with a lambda that refers to it) was so destroyed in
a worker thread that only parsed a file or wrote a CSV file, while the GUI
thread used it. Qt objects are not thread safe: the process crashed. CI
showed it on Windows (an access violation in ``_SpaceWeatherWarmUp``,
"Garbage-collecting", in a dataclass ``__init__``) and a short script with
a worker that makes dataclass rows crashes the same way on Linux.

:func:`install` turns the automatic collection off and collects on the GUI
thread instead: every :data:`COLLECT_INTERVAL_MS` it checks the collector's
counts against its thresholds and collects the generation that is due
(:func:`collect_due`), as the automatic collection would. An explicit
``gc.collect()`` still runs where it is called.

**One heavy first import at a time.** The start-up warm-ups (the
space-weather file, plotly's figure classes) and a run's first import of
the engine each import large packages. They take :data:`FIRST_IMPORTS`, so
that they do not import at the same time and the warm-ups do not compete
with each other for the interpreter. The GUI thread and other workers
import without it, so every place that can import Basilisk first imports
the package before its parts: the other order ends one of two threads with
a deadlock error (K44-18, ``tests/test_basilisk_first_import.py``).

**pandas, imported in a worker.** A Monte Carlo batch's worker and the
worker of a case run again need pandas (Basilisk's Monte Carlo controller
imports it). The first import takes about 0.25 s, so the worker makes it
(:func:`import_pandas`, with :data:`FIRST_IMPORTS` held), not the GUI
thread. But plotly and narwhals find pandas with ``sys.modules.get`` and do
not wait for an import in progress: a plot built meanwhile read the half
made module ("partially initialized module 'pandas'", Windows CI,
2026-10-28). The lock keeps the figure warm-up away from that import; the
GUI thread cannot hold the lock (it would wait for the warm-ups too), so
the window's plots call :func:`wait_for_pandas` before plotly runs.

**The GUI thread first.** Without a graphics card, Chromium draws the 3D
View's WebGL in software (on Windows WARP, "Microsoft Basic Render
Driver"), with one thread per processor. On the Windows runner those
threads and Chromium's GPU, compositor and IO threads ran above normal
priority, and the GUI thread at normal. While the page drew a frame
(about 30 ms at reduced quality, after each move of the view or change of
its size), Windows gave the GUI thread no processor, and a move of the 3D
View into its own window took up to 64 ms (SRelD K-40). :func:`install`
gives the GUI thread the priority of those threads
(:data:`GUI_THREAD_PRIORITY`). Linux has nice values instead: a process
that may lower them (as root) gives the GUI thread Chromium's
(:data:`GUI_THREAD_NICE`); for others, Chromium cannot lower its own either,
and nothing changes. A worker that the GUI thread starts takes its priority
(``QThread.start`` with ``InheritPriority``; a nice value on Linux), as
before: the GUI thread and the window's workers keep their order. Workers
kept at normal priority were tried and dropped: Windows runs the higher
priority first, so a busy GUI thread could starve them, and both Windows
CI runs with them lost a test process (none in the 19 runs before).

**The interpreter lock handed over quickly** (decision RESP-1). Python runs
one thread at a time. A thread that wants the interpreter while a worker
calculates in Python waits for Python's switch interval, 5 ms, before the
worker gives it up; on Windows that wait is rounded up to the system
timer's tick, up to 15.6 ms. Qt calls Python back many times while it
draws (a style, an icon, a table's cells, an event filter), and gives the
interpreter up between two calls, so each call waited again: while a
thermal case was solved, one repaint of the window took 0.6 s instead of
9 ms. :func:`install` shortens the interval to :data:`SWITCH_INTERVAL_S`.
A worker alone loses nothing (measured); two that calculate in Python at
once lose about 8 %.

**Qt's classes made on the GUI thread.** PySide6 makes most of its
classes at their first use (lazy loading, PYSIDE-2404). The first
``drawPolygon`` call, for example, makes ``QPolygon``. Making a class runs
Python code, so another thread can take the interpreter meanwhile. Two
threads that make the same class then both take it off PySide6's list of
classes to make (6.11, ``incarnateType`` in shiboken's ``sbkmodule.cpp``).

A GUI test process ended with a segmentation fault there (CI on PR 669,
2026-12-30). The window's thread and the ground map's worker were both
in their first ``drawPolygon`` call. That is the likely cause, not a
proven one: a script with eight threads in that call did not crash in
400 runs.

The ground map and the thermal plots paint in workers. The help pages
read images there. So :func:`install` makes every class of
:data:`WORKER_QT_MODULES` at once (:func:`make_qt_classes`, about 30 ms
once per process). The other Qt modules (widgets, web engine, Quick) are
used on the GUI thread only.
"""

from __future__ import annotations

import gc
import os
import sys
import threading
import weakref

from PySide6.QtCore import QCoreApplication, QObject, QThread

# How often the GUI thread checks whether a collection is due. Between two
# checks the young generation grows past its threshold by what the threads
# allocate in that time, and one collection then takes all of it: with the
# warm-ups and a run, 100 ms gave collections of up to 91-189 ms, 20 ms
# gave at most 29-43 ms (as without this module). A check that finds
# nothing due costs microseconds.
COLLECT_INTERVAL_MS = 20  # [ms]

#: The GUI thread's priority from :func:`install` on: the one of Chromium's
#: GPU, compositor and IO threads and of the software rasteriser's threads.
GUI_THREAD_PRIORITY = QThread.Priority.HighPriority
#: Linux has no priorities for normal threads, only nice values: Chromium
#: gives its display threads this one when the process may (as root), and
#: the software rasteriser's threads take it from its GPU thread (measured).
GUI_THREAD_NICE = -8

#: How long a thread waits for the interpreter before the thread that has it must give it up
#: (``sys.setswitchinterval``; Python's own is 0.005 s). Below 1 ms Windows does not wait for its timer's tick.
SWITCH_INTERVAL_S = 0.0001  # [s]

#: The Qt modules whose classes the window's workers use: images, painting,
#: geometry, files, signals, and SVG plots drawn into images (the thermal
#: plots). :func:`make_qt_classes` makes all of their classes.
WORKER_QT_MODULES = ("PySide6.QtCore", "PySide6.QtGui", "PySide6.QtSvg")

# Held for a heavy first import made off the GUI thread (the warm-ups, a run's engine, pandas).
FIRST_IMPORTS = threading.Lock()

_COLLECTOR_NAME = "guiThreadGarbageCollector"


def make_qt_classes() -> None:
    """Make the classes of :data:`WORKER_QT_MODULES` that PySide6 has not
    made yet. Call it on the GUI thread, before the workers start (see the
    module's docstring). A star import makes all of a module's classes.
    Once they are made, a call costs under a millisecond."""
    for module in WORKER_QT_MODULES:
        exec(f"from {module} import *", {})  # noqa: S102 -- a constant module name


def import_pandas() -> None:
    """Import pandas, with :data:`FIRST_IMPORTS` held: a worker's first
    import of it, off the GUI thread (about 0.25 s once per process).
    Without pandas (no Basilisk) nothing happens; the worker's next import
    reports Basilisk missing."""
    with FIRST_IMPORTS:
        try:
            import pandas  # noqa: F401
        except ImportError:
            pass


def wait_for_pandas() -> None:
    """Before plotly builds or writes a figure: when another thread is
    importing pandas, wait until that import is done. plotly would read the
    half-made module from ``sys.modules`` and fail (see the module's
    docstring). Python's import waits on the module's own lock, so this
    waits for the rest of that import only, and only when a plot is drawn
    during it; otherwise it costs one dictionary look-up."""
    module = sys.modules.get("pandas")
    if module is not None and getattr(getattr(module, "__spec__", None), "_initializing", False):
        import pandas  # noqa: F401 -- waits for the other thread's import

# The collector object, kept so that its Python wrapper lives as long as the
# application (a child of it: Qt deletes it with the application).
_state: dict = {"collector": None, "was_enabled": None, "nice": None, "switch_interval": None}


def collect_due() -> int | None:
    """Collect the oldest generation whose count is over its threshold,
    when the young generation's is (the rule of the automatic collection);
    return the generation collected, or None when none was due."""
    counts = gc.get_count()
    thresholds = gc.get_threshold()
    if not thresholds[0] or counts[0] <= thresholds[0]:
        return None
    generation = 0
    for older in (1, 2):
        if thresholds[older] and counts[older] > thresholds[older]:
            generation = older
    gc.collect(generation)
    return generation


_LINUX = sys.platform.startswith("linux")


def _set_nice(nice: int) -> None:
    """The calling thread's nice value on Linux, where the system allows it
    (a lower value needs root)."""
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), nice)
    except OSError:  # not allowed: the thread keeps its value
        pass


class _Collector(QObject):
    """Calls :func:`collect_due` on the GUI thread every
    :data:`COLLECT_INTERVAL_MS`. It keeps no Python attribute (the toast
    follower's lesson, B11): its timer is its own."""

    def __init__(self, app: QCoreApplication) -> None:
        super().__init__(app)
        self.setObjectName(_COLLECTOR_NAME)
        self.startTimer(COLLECT_INTERVAL_MS)

    def timerEvent(self, _event) -> None:  # noqa: N802 -- Qt API name
        collect_due()


def _live_collector() -> _Collector | None:
    from shiboken6 import isValid

    collector = _state["collector"]
    return collector if collector is not None and isValid(collector) else None


def install(app: QCoreApplication | None = None) -> None:
    """Collect garbage on the GUI thread only, from now on: turn the
    automatic collection off and start the collector, a child of ``app``
    (the running application by default), give the GUI thread
    :data:`GUI_THREAD_PRIORITY`, and have the interpreter handed over
    within :data:`SWITCH_INTERVAL_S`. Call it on the GUI thread; a second call
    changes nothing but turns the automatic collection off again if
    something turned it on. It also makes the classes the workers use
    (:func:`make_qt_classes`)."""
    app = app or QCoreApplication.instance()
    if app is None:
        raise RuntimeError("install() needs the application")
    if QThread.currentThread() is not app.thread():
        raise RuntimeError("install() must run on the GUI thread")
    make_qt_classes()
    if _live_collector() is None:
        if _state["was_enabled"] is None:
            _state["was_enabled"] = gc.isenabled()
        _state["collector"] = _Collector(app)
    gc.disable()
    if _state["switch_interval"] is None:
        _state["switch_interval"] = sys.getswitchinterval()  # [s]
    sys.setswitchinterval(SWITCH_INTERVAL_S)
    QThread.currentThread().setPriority(GUI_THREAD_PRIORITY)
    if _LINUX:
        if _state["nice"] is None:
            _state["nice"] = os.getpriority(os.PRIO_PROCESS, 0)  # this thread's own on Linux
        _set_nice(min(GUI_THREAD_NICE, _state["nice"]))


def uninstall() -> None:
    """Stop the collector and give the automatic collection back as it was
    before :func:`install`, the GUI thread its normal priority, and
    Python its switch interval (the tests' fixture: the tests without a
    window run as before)."""
    from shiboken6 import delete

    if _state["switch_interval"] is not None:
        sys.setswitchinterval(_state["switch_interval"])
        _state["switch_interval"] = None

    QThread.currentThread().setPriority(QThread.Priority.NormalPriority)
    if _state["nice"] is not None:
        _set_nice(_state["nice"])
        _state["nice"] = None

    collector = _live_collector()
    _state["collector"] = None
    if collector is not None:
        delete(collector)  # on the GUI thread, as install() made it
    if _state["was_enabled"]:
        gc.enable()
    _state["was_enabled"] = None


def is_installed() -> bool:
    """Whether the collector runs (and the automatic collection is off)."""
    return _live_collector() is not None and not gc.isenabled()


# The worker threads started with start_detached that still run.
_DETACHED: set = set()


def start_detached(worker: QThread) -> None:
    """Start ``worker``, a QThread with no parent, and keep it until it ends
    (SRelD K-44, audit 2026-12 CQ-01).

    A worker that is a widget's Qt child is destroyed with the widget. When
    the widget goes while the worker runs (a window that closes, a page
    replaced, a test that returns), Qt ends the process: "QThread:
    Destroyed while thread '' is still running" (Run › Thermal on Windows
    CI, 2026-12-11; the Exports page on Linux CI, 2026-12-08). So the
    worker has no parent; this module holds it until its ``finished``,
    waits for the thread to return (it emitted from its last lines), then
    lets it go. Connect its signals to the widget with
    ``widgets.connect_while_alive``, so a result that comes after the
    widget is gone goes nowhere."""
    _DETACHED.add(worker)
    ref = weakref.ref(worker)

    def ended() -> None:
        done = ref()
        if done is not None:
            done.wait()
            _DETACHED.discard(done)

    worker.finished.connect(ended)
    worker.start()


def detached_running() -> int:
    """How many workers started with :func:`start_detached` still run."""
    return len(_DETACHED)
