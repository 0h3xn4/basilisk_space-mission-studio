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
"""Shared pytest fixtures/markers for the SpaceMissionStudio test suite.

Two independent "is this optional dependency installed" markers, both
auto-skipping (not failing collection, not silently passing) rather than
erroring the whole run when the corresponding install extra is missing:

* ``requires_basilisk``: needs a built Basilisk Python package. This
  development sandbox doesn't have one (see ``SpaceMissionStudio/README.md`` --
  a from-source build was attempted and failed because this sandbox's
  network policy blocks Conan Center).
* ``requires_gui``: needs PySide6 (the ``gui`` extra, ``pip install
  -e ".[gui]"``). Also forces ``QT_QPA_PLATFORM=offscreen`` before any Qt
  import happens (unless the environment already set ``QT_QPA_PLATFORM``
  explicitly) so the GUI test suite runs on a machine with no display --
  this is how it is genuinely exercised in this development sandbox too,
  not just designed to work that way in theory.
"""

import gc
import importlib.util
import logging
import os
import shutil
import sys

import crash_evidence
import shards
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

BASILISK_AVAILABLE = importlib.util.find_spec("Basilisk") is not None
# Where 'spacemissionstudio small-bodies --fetch' installs the Eros kernel for
# this user (CI runs it); the autouse fixture below hides it from other tests.
REAL_SMALL_BODIES_DIR = os.path.join(os.path.expanduser("~"), ".cache", "SpaceMissionStudio", "small_bodies")
# Where 'spacemissionstudio gaseous-attenuation --fetch' installs ITU-R P.676-13 Part 1 (CI runs it).
REAL_ITU_P676_DIR = os.path.join(os.path.expanduser("~"), ".cache", "SpaceMissionStudio", "itu_p676")
# Where 'spacemissionstudio radiation-maps --fetch' installs AE8 (CI does not run it: only a user may).
REAL_AE8_DIR = os.path.join(os.path.expanduser("~"), ".cache", "SpaceMissionStudio", "ae8")
GUI_AVAILABLE = importlib.util.find_spec("PySide6") is not None
# The exported flight-software package (spacemissionstudio.fsw_export) is
# built with CMake and the platform's C compiler; GitHub's Linux, macOS and
# Windows runners have both.
C_TOOLCHAIN_AVAILABLE = shutil.which("cmake") is not None and any(
    shutil.which(compiler) for compiler in ("cc", "gcc", "clang", "cl"))


#: Set to 1 to run the suite although the check below finds the environment incomplete.
# pytest drops the name "conftest" from sys.modules before it imports
# tests/gui/conftest.py, so a test that needs this module imports it by
# this name instead (tests/test_environment_check.py).
sys.modules["sms_tests_conftest"] = sys.modules[__name__]

SKIP_ENVIRONMENT_CHECK = "SMS_TESTS_WITHOUT_SUPPORT_DATA"


def environment_problems() -> list[str]:
    """What a fresh environment lacks that would make many tests fail for
    no fault of the code (audit 2026-12 X-04): Basilisk's support data
    (about 300 failures without it) and, on Linux, the Qt system libraries
    (without libEGL even the non-GUI tests stop with an INTERNALERROR)."""
    import subprocess

    problems = []
    if GUI_AVAILABLE and sys.platform.startswith("linux"):
        probe = subprocess.run([sys.executable, "-c", "import PySide6.QtGui"], capture_output=True, text=True,
                               check=False, timeout=120)
        if probe.returncode != 0:
            last = (probe.stderr.strip().splitlines() or ["?"])[-1]
            problems.append(f"Qt's system libraries are missing ({last}). Install them as CI does:\n"
                            "  sudo apt-get install libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libdbus-1-3 "
                            "libfontconfig1 libnss3 libxcomposite1 libxdamage1 libxrandr2 libxtst6 libasound2t64")
    if BASILISK_AVAILABLE:
        from spacemissionstudio.engine import kernels

        missing = [s.filename for s in kernels.cached_statuses() if not s.available]
        if missing:
            problems.append(f"Basilisk's support data is not installed ({', '.join(missing)}). Fetch it once, "
                            "with the other reference data CI fetches:\n"
                            "  spacemissionstudio kernels-status\n"
                            "  spacemissionstudio earth-orientation --fetch\n"
                            "  spacemissionstudio small-bodies --fetch\n"
                            "  spacemissionstudio gaseous-attenuation --fetch")
    return problems


def pytest_sessionstart(session):
    """Stop once, with what to do, instead of hundreds of failures that look
    like bugs (X-04). Checked in the main process only; set
    SMS_TESTS_WITHOUT_SUPPORT_DATA=1 to run anyway."""
    if hasattr(session.config, "workerinput") or os.environ.get(SKIP_ENVIRONMENT_CHECK) == "1":
        return
    problems = environment_problems()
    if problems:
        pytest.exit("The test environment is incomplete (CLAUDE.md, \"Install\"):\n\n" + "\n\n".join(problems)
                    + f"\n\nSet {SKIP_ENVIRONMENT_CHECK}=1 to run the tests anyway.", returncode=4)


def pytest_addoption(parser):
    parser.addoption(
        "--shard", default="", metavar="K/N",
        help="run only shard K of N (1-based): the tests shared out by their measured time "
             "(tests/shard_durations.json); the N shards together run each test once, and the tests "
             "known to be long start first (CI splits the suite over runners, decisions CI-3, CI-5)")
    parser.addoption(
        "--record-durations", default="", metavar="PATH",
        help="write each test's seconds (setup, call and teardown) as JSON to PATH, for "
             "scripts/test_durations.py, which keeps tests/shard_durations.json (decision CI-5)")
    parser.addoption(
        "--repeat", type=int, default=1, metavar="N",
        help="run each selected test N times in a row in the same process (the nightly crash loop, "
             "SRelD K-44, audit CQ-01); the default 1 changes nothing")


def pytest_generate_tests(metafunc):
    """``--repeat N``: each test N times, as ``[repeat-1-of-N]`` and so on."""
    count = metafunc.config.getoption("repeat", 1)
    if count > 1:
        metafunc.fixturenames.append("_repeat")
        metafunc.parametrize("_repeat", range(count), ids=[f"repeat-{k + 1}-of-{count}" for k in range(count)])


class _LoggerDictWithSnapshotValues(dict):
    """The ``logging`` manager's dict of loggers, whose ``values()`` is a
    copy (decision CI-13).

    pytest 9.2 (``_pytest.logging.catching_logs.__enter__``) walks
    ``loggerDict.values()`` at the start of each test phase without the
    logging lock. A thread of the app that is still at work from an earlier
    test (a start-up warm-up that imports plotly or pandas) can add a logger
    meanwhile, and the next test failed with "dictionary changed size during
    iteration" (Windows CI, PR 637). The copy is made in C under the GIL,
    so no other thread runs during it.
    """

    def values(self):
        return list(super().values())


def _walk_loggers_on_a_copy() -> None:
    """Install :class:`_LoggerDictWithSnapshotValues` (decision CI-13)."""
    manager = logging.Logger.manager
    if not isinstance(manager.loggerDict, _LoggerDictWithSnapshotValues):
        with logging._lock:  # getLogger adds loggers under this lock
            manager.loggerDict = _LoggerDictWithSnapshotValues(manager.loggerDict)


def pytest_configure(config):
    _walk_loggers_on_a_copy()
    # Evidence of a crashed test process, when SMS_CRASH_EVIDENCE_DIR names
    # a folder (the Windows CI job; SRelD K-44).
    crash_evidence.register(config)
    config.addinivalue_line(
        "markers", "requires_basilisk: test needs a built Basilisk Python package (auto-skipped without one)"
    )
    config.addinivalue_line(
        "markers", "requires_gui: test needs PySide6 (the 'gui' extra; auto-skipped without it)"
    )
    config.addinivalue_line(
        "markers", "requires_c_toolchain: test builds C code with CMake (auto-skipped without CMake and a compiler)"
    )
    config.addinivalue_line(
        "markers", "requirement(*ids): ECSS/CCSDS requirement IDs the test verifies (compliance/ traceability)"
    )
    config.addinivalue_line(
        "markers", "timing: compares the time an action takes with a limit (design rule 6); CI runs these "
                   "alone (-n 0) after the parallel suite, so another worker cannot take the processor "
                   "(audit CQ-07)"
    )
    config.addinivalue_line(
        "markers", "slow: takes about a minute or more (a full Basilisk run); CI runs it, "
                   "`pytest -m 'not slow'` leaves it out of a quick local run"
    )
    config.addinivalue_line(
        "markers", "web_plots: looks into the web page that draws the plots (auto-skipped where SMS_PLOTS_LIBRARY "
                   "names the C++ ones, decision CPP-8)"
    )
    config.addinivalue_line(
        "markers", "web_3d: looks into the web page of Results › 3D View (auto-skipped where SMS_VIEW3D_LIBRARY "
                   "names the C++ view, decision CPP-9)"
    )


@pytest.fixture(autouse=True)
def _isolate_logging_setup(tmp_path, monkeypatch):
    """``cli.main()``/``gui.app.main()`` both call ``logging_setup.
    configure_logging()`` for real -- and several tests (``test_cli.py``
    in particular) call ``cli.main()`` directly, not through a subprocess,
    so without this, the FIRST such test in the whole session would
    permanently mutate this test process's real root logger (adding a
    ``StreamHandler`` bound to whatever ``sys.stderr`` happened to be at
    that moment -- pytest's own per-test capture replaces ``sys.stderr``
    with a fresh object every test and closes the old one, so that
    handler would start raising "I/O operation on closed file" on every
    later test that logs anything) and would write real log files into
    this machine's actual ``~/.spacemissionstudio/logs``, neither of which any
    test should do as a side effect of something unrelated.

    Autouse (applies to literally every test, not just ``test_logging_
    setup.py``'s own) since the leak this prevents is caused by ANY test
    that happens to invoke a real entry point, not just tests that are
    themselves about logging.
    """
    from pathlib import Path

    from spacemissionstudio import logging_setup

    monkeypatch.setattr(logging_setup, "_log_file_path", None)
    monkeypatch.setattr(logging_setup, "_configured", False)
    # Patch Path.home() rather than default_log_dir() itself, so
    # default_log_dir()'s own logic (exercised directly by
    # test_default_log_dir_is_under_home_dot_spacemissionstudio) still runs for
    # real -- it just resolves under this test's tmp_path instead of the
    # real ~ -- rather than being replaced wholesale, which would make that
    # test observe this fixture's stand-in instead of the function it's
    # meant to test.
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    # Same isolation for the space-weather cache, whose default directory
    # is computed from Path.home() once, at import time -- often during
    # test COLLECTION, before the patch above. Real bug: a real user's
    # full run then saw their actual ~/.cache startup-fetch CSV, and 20
    # template round-trip tests failed (they caught a real dialog bug, but
    # no test should depend on what is in the user's real cache).
    from spacemissionstudio.engine import spaceweather

    monkeypatch.setattr(spaceweather, "DEFAULT_CACHE_DIR", tmp_path / ".cache" / "SpaceMissionStudio" / "spaceweather")
    # The same for the Earth orientation files (engine.earth_orientation):
    # a test run never picks up the user's installed EOP kernels.
    from spacemissionstudio.engine import earth_orientation

    monkeypatch.setattr(earth_orientation, "DEFAULT_DIR", tmp_path / ".cache" / "SpaceMissionStudio" / "earth_orientation")
    monkeypatch.setattr(earth_orientation, "SYSTEM_DIR", tmp_path / "share" / "earth_orientation")
    # And for the small-body kernels (engine.small_bodies).
    from spacemissionstudio.engine import small_bodies

    monkeypatch.setattr(small_bodies, "DEFAULT_DIR", tmp_path / ".cache" / "SpaceMissionStudio" / "small_bodies")
    monkeypatch.setattr(small_bodies, "SYSTEM_DIR", tmp_path / "share" / "small_bodies")
    # And for ITU-R P.676-13's data file Part 1 (engine.gaseous_attenuation).
    from spacemissionstudio.engine import gaseous_attenuation

    monkeypatch.setattr(gaseous_attenuation, "DEFAULT_DIR", tmp_path / ".cache" / "SpaceMissionStudio" / "itu_p676")
    monkeypatch.setattr(gaseous_attenuation, "SYSTEM_DIR", tmp_path / "share" / "itu_p676")

    # And for the trapped-electron maps AE8 (engine.radiation_belts).
    from spacemissionstudio.engine import radiation_belts

    monkeypatch.setattr(radiation_belts, "DEFAULT_DIR", tmp_path / ".cache" / "SpaceMissionStudio" / "ae8")

    root_logger = logging.getLogger()
    original_handlers = list(root_logger.handlers)
    original_level = root_logger.level
    original_excepthook = sys.excepthook

    yield

    for handler in list(root_logger.handlers):
        if handler not in original_handlers:
            root_logger.removeHandler(handler)
            handler.close()
    root_logger.setLevel(original_level)
    sys.excepthook = original_excepthook


def small_body_files_installed() -> bool:
    """The real Eros ephemeris kernel and shape model are installed."""
    from pathlib import Path

    from spacemissionstudio.engine import small_bodies

    try:
        return (small_bodies.installed("eros", Path(REAL_SMALL_BODIES_DIR)) is not None
                and small_bodies.shape_path(small_bodies.EROS) is not None)
    except ImportError:
        return False


@pytest.fixture
def real_small_body_files(monkeypatch):
    """Runs around Eros use the real installed files; skipped without them."""
    from pathlib import Path

    from spacemissionstudio.engine import small_bodies

    if not small_body_files_installed():
        pytest.skip("Eros ephemeris and shape not installed (spacemissionstudio small-bodies --fetch)")
    monkeypatch.setattr(small_bodies, "DEFAULT_DIR", Path(REAL_SMALL_BODIES_DIR))


@pytest.fixture
def eros_files_if_installed(monkeypatch) -> bool:
    """Whether the real Eros files are installed; when they are, runs use
    them (as real_small_body_files does), and nothing is skipped."""
    from pathlib import Path

    from spacemissionstudio.engine import small_bodies

    installed = small_body_files_installed()
    if installed:
        monkeypatch.setattr(small_bodies, "DEFAULT_DIR", Path(REAL_SMALL_BODIES_DIR))
    return installed


@pytest.fixture
def real_ae8(monkeypatch):
    """The real AE8 maps, where the user of this computer downloaded them;
    skipped without them (spacemissionstudio radiation-maps --fetch)."""
    from pathlib import Path

    from spacemissionstudio.engine import radiation_belts

    if radiation_belts.installed(Path(REAL_AE8_DIR)) is None:
        pytest.skip("AE8 not installed (spacemissionstudio radiation-maps --fetch)")
    monkeypatch.setattr(radiation_belts, "DEFAULT_DIR", Path(REAL_AE8_DIR))


@pytest.fixture
def real_itu_part1(monkeypatch):
    """The real ITU-R P.676-13 Part 1, as the installers and CI fetch it;
    skipped without it (spacemissionstudio gaseous-attenuation --fetch)."""
    from pathlib import Path

    from spacemissionstudio.engine import gaseous_attenuation

    if gaseous_attenuation.installed(Path(REAL_ITU_P676_DIR)) is None:
        pytest.skip("ITU-R P.676-13 Part 1 not installed (spacemissionstudio gaseous-attenuation --fetch)")
    monkeypatch.setattr(gaseous_attenuation, "DEFAULT_DIR", Path(REAL_ITU_P676_DIR))


@pytest.fixture
def basilisk_unavailable(monkeypatch):
    """Basilisk cannot be imported for this test, as on a machine without
    it, though it is installed here.

    Every ``Basilisk`` module is replaced by None in ``sys.modules`` (an
    import of it raises ImportError, and ``importlib.util.find_spec``
    returns None), and the engine modules already imported are taken out,
    so the app's own ``from .engine... import`` runs again and meets the
    missing Basilisk. All of it is put back after the test.
    """
    monkeypatch.setitem(sys.modules, "Basilisk", None)
    for name in list(sys.modules):
        if name.startswith("Basilisk."):
            monkeypatch.setitem(sys.modules, name, None)
    for name in sorted((n for n in sys.modules if n.startswith("spacemissionstudio.engine.")),
                       key=lambda n: n.count("."), reverse=True):
        parent, _, child = name.rpartition(".")
        if parent in sys.modules:
            monkeypatch.delattr(sys.modules[parent], child, raising=False)
        monkeypatch.delitem(sys.modules, name)


#: Whether the last test of this process was one of the window.
_WINDOW_TEST = {"last": False}


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """Before the first test without a window that comes after window tests:
    collect the widgets they dropped, on the main thread (decision K44-20).

    ``tests/gui/conftest.py`` gives the automatic collection back after each
    of its files. Basilisk then steps in a thread of its own, and a
    collection there deleted the widgets: a segmentation fault."""
    window = "requires_gui" in item.keywords or "gui" in item.path.parts
    if _WINDOW_TEST["last"] and not window:
        gc.collect()
    _WINDOW_TEST["last"] = window


_MEASURED: dict[str, float] = {}


def pytest_runtest_logreport(report):
    """With ``--record-durations``: each test's seconds, summed over its
    setup, call and teardown (in the controlling process under xdist)."""
    _MEASURED[report.nodeid] = _MEASURED.get(report.nodeid, 0.0) + report.duration


def pytest_sessionfinish(session):
    path = session.config.getoption("--record-durations", "")
    if path and not hasattr(session.config, "workerinput"):
        shards.write_measured(path, _MEASURED)


def pytest_collection_modifyitems(config, items):
    skip_basilisk = pytest.mark.skip(reason="Basilisk is not installed/built in this environment")
    skip_gui = pytest.mark.skip(reason="PySide6 is not installed (pip install -e '.[gui]')")
    skip_c = pytest.mark.skip(reason="CMake and a C compiler are needed to build the exported flight software")
    skip_web = pytest.mark.skip(reason="SMS_PLOTS_LIBRARY names the C++ plots: no web page to look into")
    skip_web_3d = pytest.mark.skip(reason="SMS_VIEW3D_LIBRARY names the C++ 3D view: no web page to look into")
    for item in items:
        if not BASILISK_AVAILABLE and "requires_basilisk" in item.keywords:
            item.add_marker(skip_basilisk)
        if not GUI_AVAILABLE and "requires_gui" in item.keywords:
            item.add_marker(skip_gui)
        if not C_TOOLCHAIN_AVAILABLE and "requires_c_toolchain" in item.keywords:
            item.add_marker(skip_c)
        if os.environ.get("SMS_PLOTS_LIBRARY") and "web_plots" in item.keywords:
            item.add_marker(skip_web)
        if os.environ.get("SMS_VIEW3D_LIBRARY") and "web_3d" in item.keywords:
            item.add_marker(skip_web_3d)
    # With --shard K/N, only the tests of shard K, shared out by their
    # measured time, the long ones first; the timing tests, which CI runs in
    # a step of its own, are shared out on their own, so each shard has some
    # (CI splits the suite over runners, decisions CI-3, CI-5).
    value = config.getoption("--shard")
    if value:
        number, _, count = value.partition("/")
        if not (number.isdigit() and count.isdigit() and 1 <= int(number) <= int(count)):
            raise pytest.UsageError(f"--shard {value}: give K/N with 1 <= K <= N")
        durations = shards.load_durations()
        timing = [item.nodeid for item in items if item.get_closest_marker("timing")]
        rest = [item.nodeid for item in items if not item.get_closest_marker("timing")]
        plan = shards.split_groups([timing, rest], int(count), durations)
        others = [item for item in items if plan[item.nodeid] != int(number)]
        if others:
            config.hook.pytest_deselected(items=others)
        mine = [item for item in items if plan[item.nodeid] == int(number)]
        items[:] = shards.long_first(mine, durations, key=lambda item: item.nodeid)


@pytest.fixture(autouse=True)
def _network_guard_per_test():
    """The network guard (``spacemissionstudio.network``) that a test turns
    on by calling the command line's or the GUI's ``main`` stays on for that
    test only, as it does for one process."""
    from spacemissionstudio import network

    before = os.environ.get(network.GUARD_VARIABLE)
    active = network._guard["active"]
    yield
    network._guard["active"] = active
    if before is None:
        os.environ.pop(network.GUARD_VARIABLE, None)
    else:
        os.environ[network.GUARD_VARIABLE] = before
