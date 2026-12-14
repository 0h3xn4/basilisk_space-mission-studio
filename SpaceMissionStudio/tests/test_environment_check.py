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

"""A fresh environment without Basilisk's support data or Qt's system
libraries stops the suite once, with what to install, instead of hundreds
of failures that look like bugs (audit 2026-12 X-04;
``tests/conftest.py``, ``environment_problems``)."""

import sys

import pytest
import sms_tests_conftest as conftest

from spacemissionstudio.engine import kernels


def test_this_environment_is_complete():
    """The environment running the tests has the support data and Qt libraries (X-04)."""
    assert conftest.environment_problems() == []


@pytest.mark.skipif(not conftest.BASILISK_AVAILABLE, reason="needs Basilisk")
def test_missing_support_data_names_the_fetch_commands(monkeypatch):
    """Missing support data is reported with the commands that fetch it (X-04)."""
    missing = kernels.KernelStatus("GGM03S", "GGM03S.txt", None, False, "not installed", None)
    monkeypatch.setattr(kernels, "cached_statuses", lambda *a: [missing])
    problems = conftest.environment_problems()
    assert len(problems) == 1 and "GGM03S.txt" in problems[0]
    assert "spacemissionstudio kernels-status" in problems[0] and "earth-orientation --fetch" in problems[0]


@pytest.mark.skipif(not sys.platform.startswith("linux") or not conftest.GUI_AVAILABLE, reason="Linux with PySide6")
def test_missing_qt_libraries_name_the_apt_packages(monkeypatch):
    """Missing Qt system libraries are reported with the apt packages to install (X-04)."""
    import subprocess

    real_run = subprocess.run

    def run(args, **kwargs):
        if args[-1] == "import PySide6.QtGui":
            return subprocess.CompletedProcess(args, 1, "", "ImportError: libEGL.so.1: cannot open shared object file")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    problems = conftest.environment_problems()
    assert any("libEGL.so.1" in p and "sudo apt-get install libegl1" in p for p in problems)


def test_the_check_can_be_turned_off(monkeypatch):
    """SMS_TESTS_WITHOUT_SUPPORT_DATA=1 runs the suite anyway (for one file
    that needs no data, in an environment without it)."""
    assert conftest.SKIP_ENVIRONMENT_CHECK == "SMS_TESTS_WITHOUT_SUPPORT_DATA"
    session = type("S", (), {"config": type("C", (), {})()})()
    monkeypatch.setenv(conftest.SKIP_ENVIRONMENT_CHECK, "1")
    monkeypatch.setattr(conftest, "environment_problems", lambda: ["broken"])
    conftest.pytest_sessionstart(session)  # does not exit
    monkeypatch.delenv(conftest.SKIP_ENVIRONMENT_CHECK)
    with pytest.raises(pytest.exit.Exception):
        conftest.pytest_sessionstart(session)
