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
"""The how-to "Connect a run to NASA cFS" (docs/user-manual/cfs.md), done as a
user does it: its commands are read from the page and run in the page's order,
with the real cFS. When the page changes, this test changes with it
(docs/cfs/CFS_PLAN.md, section 14).

``SMS_HOW_TO=1`` runs all of it: it gets cFS and builds it, in about five
minutes. With ``SMS_CFS`` (the folder with ``core-cpu1``) alone, the build is
that one, and the steps after it are those of the page."""

import contextlib
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest
from ground_link_runs import scenario

from spacemissionstudio import api
from spacemissionstudio.cfs import files
from spacemissionstudio.cfs.session import CfsLink

_PAGE = Path(__file__).resolve().parents[2] / "docs" / "user-manual" / "cfs.md"
_BLOCK = re.compile(r"<!-- how-to: (\w+) -->\s*```bash\n(.*?)```", re.DOTALL)
_ALL = os.environ.get("SMS_HOW_TO") == "1"
_SECONDS = 25  # [s] the run of the test


def _steps() -> dict[str, str]:
    return {name: re.sub(r"^ +", "", text, flags=re.MULTILINE).strip()
            for name, text in _BLOCK.findall(_PAGE.read_text("utf-8"))}


def test_the_page_has_its_steps_in_order_and_those_of_the_files():
    """The commit and the change of the schedule are the ones that README.txt of the files for cFS gives."""
    steps = _steps()
    assert list(steps) == ["get", "schedule", "build", "start", "status", "describe", "run", "send"]
    assert steps["schedule"] == files.SCHEDULE_COMMAND
    flown = scenario("56", 1)
    readme = [line.strip() for line in files.steps(flown, api.cfs_description(flown)).splitlines()]
    for name in ("get", "build", "start", "status"):
        for line in steps[name].splitlines():
            assert line in readme, f"{line} is not in README.txt"


def _bash(text: str, folder: Path, seconds: float = 120.0) -> str:
    done = subprocess.run(["bash", "-euc", text], cwd=folder, capture_output=True, text=True, timeout=seconds)
    assert done.returncode == 0, f"{text}: {done.stdout[-1000:]}{done.stderr[-3000:]}"
    return done.stdout


@pytest.mark.skipif(not _ALL and not os.environ.get("SMS_CFS"), reason="neither SMS_HOW_TO is 1 nor SMS_CFS names a built cFS")
def test_the_steps_fly_a_scenario_and_command_it(tmp_path):
    """The user has mission.json and types each command. The command acts, and the run says so."""
    if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
        pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link")
    assert shutil.which("spacemissionstudio"), "the app is not on PATH"
    steps, tree = _steps(), tmp_path / "cFS"
    if _ALL:
        _bash(steps["get"], tmp_path, 600.0)
        _bash(steps["schedule"], tree)
        _bash(steps["build"], tree, 1500.0)
    else:
        built = tree / "build-native_std" / "exe"
        built.mkdir(parents=True)
        (built / "cpu1").symlink_to(Path(os.environ["SMS_CFS"]).resolve())
    flown = scenario("56", 1)
    flown.sim_settings.duration_days = _SECONDS / 86400.0  # [day]
    flown.save(tmp_path / "mission.json")
    enter, start = steps["start"].splitlines()
    log = (tmp_path / "cfs.log").open("w+")
    cfs = subprocess.Popen(["bash", "-c", f"{enter} && exec {start}"], cwd=tree, stdin=subprocess.DEVNULL, stdout=log,
                           stderr=subprocess.STDOUT)  # "It stays in the terminal"
    run = None
    try:
        end_s = time.monotonic() + 30.0
        while not (found := api.cfs_status(CfsLink(connect_s=1.0))).connected or found.apps < 10:
            assert cfs.poll() is None and time.monotonic() < end_s, (tmp_path / "cfs.log").read_text(errors="replace")[-3000:]
        assert "entering OPERATIONAL state" in (tmp_path / "cfs.log").read_text(errors="replace")
        assert "Connected" in (said := _bash(steps["status"], tmp_path)), said
        assert "1  charge" in _bash(steps["describe"], tmp_path)
        run = subprocess.Popen(["bash", "-c", f"exec {steps['run']}"], cwd=tmp_path, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        for line in run.stdout:  # "While it runs"
            said += line
            if "Connected: cFE" in line:
                break
        time.sleep(3.0)  # [s] a person changes to the other terminal; the first step starts a second after the line
        _bash(steps["send"], tmp_path)
        said += run.communicate(timeout=180.0)[0]
        assert run.returncode == 0 and "1 command(s) accepted, 0 refused" in said, said
        modes = (tmp_path / "out" / "sat-1.pointing_modes.mode.csv").read_text().splitlines()[3:]
        assert float(modes[0].split(",")[1]) == 0.0 and float(modes[-1].split(",")[1]) == 1.0, "the battery alone needs 78 s"
    finally:
        if run is not None and run.poll() is None:
            run.kill()
        cfs.send_signal(signal.SIGINT)  # Ctrl+C
        with contextlib.suppress(subprocess.TimeoutExpired):
            cfs.wait(5.0)
        cfs.kill()
        cfs.wait()
        log.close()
