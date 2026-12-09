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
"""Evidence of a test process that crashes (SRelD K-44).

On the Windows CI job, pytest-xdist workers crash in native code in
different GUI tests, and the job keeps no faulthandler output: a worker's
standard error does not reach the log. When the environment variable
``SMS_CRASH_EVIDENCE_DIR`` names a folder, each pytest process (the xdist
controller and each worker) writes two files there, named by its xdist
worker id and process id (``gw0-1234``), so they match a Windows Error
Reporting dump (``python.exe.1234.dmp``):

* ``<worker>-<pid>.faulthandler.log``: faulthandler's output, the Python
  stack of every thread, when the process crashes;
* ``<worker>-<pid>.order.log``: one line when each test starts and one
  when it ends. The last ``start`` line without its ``end`` names the
  test that was running when the process crashed; the lines before it
  give the order of the tests in that process.

Without the variable nothing happens. The files change no test and no
result. ``tests/conftest.py`` registers the plugin (:func:`register`)."""

import datetime
import faulthandler
import os
from pathlib import Path

import pytest

VARIABLE = "SMS_CRASH_EVIDENCE_DIR"
PLUGIN_NAME = "sms-crash-evidence"


def register(config) -> None:
    """Register the plugin with ``config`` when :data:`VARIABLE` names a
    folder (called from ``pytest_configure``)."""
    folder = os.environ.get(VARIABLE, "").strip()
    if folder and not config.pluginmanager.has_plugin(PLUGIN_NAME):
        worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
        config.pluginmanager.register(CrashEvidence(Path(folder), worker), PLUGIN_NAME)


def _now() -> str:
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class CrashEvidence:
    """The two files of one pytest process."""

    def __init__(self, folder: Path, worker: str) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"{worker}-{os.getpid()}"
        # Line-buffered: each line goes to the operating system at once and
        # stays in the file when the process dies a moment later.
        self.order = open(folder / f"{stem}.order.log", "a", buffering=1, encoding="utf-8")  # noqa: SIM115
        self.faults = open(folder / f"{stem}.faulthandler.log", "a", buffering=1, encoding="utf-8")  # noqa: SIM115
        self.order.write(f"{_now()} process {os.getpid()} worker {worker}\n")

    def _enable(self) -> None:
        faulthandler.enable(file=self.faults, all_threads=True)

    # pytest's faulthandler plugin enables faulthandler on standard error in
    # its pytest_configure; the session starts after every plugin is
    # configured, so this file replaces it.
    def pytest_sessionstart(self, session) -> None:
        self._enable()

    def pytest_runtest_logstart(self, nodeid, location) -> None:
        self.order.write(f"{_now()} start {nodeid}\n")

    def pytest_runtest_logfinish(self, nodeid, location) -> None:
        self.order.write(f"{_now()} end {nodeid}\n")

    def pytest_sessionfinish(self, session, exitstatus) -> None:
        self.order.write(f"{_now()} session finished, exit status {int(exitstatus)}\n")

    # After pytest's own faulthandler plugin disabled faulthandler: a crash
    # while the interpreter exits is written here too. The files stay open
    # until the process ends.
    @pytest.hookimpl(trylast=True)
    def pytest_unconfigure(self, config) -> None:
        self._enable()
