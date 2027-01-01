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
"""A desktop with a decimal comma (German, French): Qt gives the process
the desktop's language on Linux, and compiled code then reads "0.5" as 0
(end-to-end test 2027-01, E2E-28: no scenario could run)."""

import os
import shutil
import subprocess
import sys

import pytest

from spacemissionstudio import number_locale


def test_a_decimal_comma_is_set_back_to_a_point(monkeypatch):
    """Only the category of the numbers is set, and only when it is needed."""
    calls = []

    def setlocale(category, value=None):
        calls.append((category, value))
        return "de_DE.UTF-8"

    monkeypatch.setattr(number_locale.locale, "setlocale", setlocale)
    monkeypatch.setattr(number_locale.locale, "localeconv", lambda: {"decimal_point": ","})
    assert number_locale.use_decimal_point()
    assert calls[-1] == (number_locale.locale.LC_NUMERIC, "C")
    calls.clear()
    monkeypatch.setattr(number_locale.locale, "localeconv", lambda: {"decimal_point": "."})
    assert not number_locale.use_decimal_point() and not calls


_RUN = """
import locale
locale.setlocale(locale.LC_ALL, "de_DE.UTF-8")
assert locale.localeconv()["decimal_point"] == ","
from spacemissionstudio.engine.service import SimulationService
from spacemissionstudio.schema import load_scenario
scenario = load_scenario({path!r})
scenario.sim_settings.duration_days = 0.01
print(len(SimulationService(scenario).run().series))
"""


@pytest.mark.skipif(sys.platform == "win32" or shutil.which("localedef") is None, reason="needs glibc's localedef")
def test_a_scenario_runs_in_a_german_process(tmp_path):
    """A real German locale, made for the test, in a process of its own."""
    from pathlib import Path

    made = subprocess.run(["localedef", "-i", "de_DE", "-f", "UTF-8", str(tmp_path / "de_DE.UTF-8")],
                          capture_output=True, text=True, timeout=60)
    if not (tmp_path / "de_DE.UTF-8").is_dir():
        pytest.skip(f"this system has no source of a German locale: {made.stderr.strip()[:200]}")
    template = next((Path(number_locale.__file__).parent / "scenarios" / "templates").glob("01_*.json"))
    env = {**os.environ, "LOCPATH": str(tmp_path)}
    env.pop("LC_ALL", None)
    done = subprocess.run([sys.executable, "-c", _RUN.format(path=str(template))], env=env, capture_output=True,
                          text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    assert int(done.stdout.split()[-1]) > 3


@pytest.mark.requires_gui
def test_the_app_sets_the_decimal_point_when_it_starts():
    """Right after the QApplication, whose start sets the desktop's language."""
    import inspect

    from spacemissionstudio.gui import app

    source = inspect.getsource(app)
    assert source.index("app = QApplication(") < source.index("\n    use_decimal_point()") < source.index("MainWindow(")
