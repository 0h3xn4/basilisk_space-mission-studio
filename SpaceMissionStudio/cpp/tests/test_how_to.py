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
"""The how-to "See a run in a ground tool" (docs/user-manual/ground-link.md),
done as a user does it: the commands of its section for the command line are
read from the page and run in the page's order, with the real Yamcs. When the
page changes, this test changes with it (docs/ground-link/GROUND_LINK_PLAN.md,
section 9.6).

It downloads Yamcs, so it runs only with ``SMS_HOW_TO=1``: the workflow
"SpaceMissionStudio C++" sets it, on a clean Linux machine with Java."""

import json
import os
import re
import shutil
import signal
import subprocess
from pathlib import Path

import pytest
from ground_link_runs import scenario
from yamcs_server import YamcsApi

_PAGE = Path(__file__).resolve().parents[2] / "docs" / "user-manual" / "ground-link.md"
_BLOCK = re.compile(r"<!-- how-to: (\w+) -->\s*```bash\n(.*?)```", re.DOTALL)


def _commands() -> list[tuple[str, str]]:
    return [(name, re.sub(r"^ +", "", text, flags=re.MULTILINE)) for name, text in _BLOCK.findall(_PAGE.read_text("utf-8"))]


def test_the_page_has_its_steps_in_order():
    """A step that is renamed or moved is noticed here, also without a network."""
    assert [name for name, _ in _commands()] == ["package", "files", "server", "instance", "run"]


@pytest.mark.skipif(os.environ.get("SMS_HOW_TO") != "1", reason="SMS_HOW_TO is not 1: the test downloads Yamcs")
def test_the_steps_show_the_run_in_yamcs(tmp_path):
    """The user has mission.json and types each command. Then Yamcs has every packet of the run."""
    if not os.environ.get("SMS_GROUND_LINK_LIBRARY"):
        pytest.skip("SMS_GROUND_LINK_LIBRARY names no build of cpp/ground_link")
    assert shutil.which("spacemissionstudio"), "the app is not on PATH"
    flown = scenario("07", 600)
    flown.save(tmp_path / "mission.json")
    yamcs, server, said = YamcsApi(), None, ""
    try:
        for name, text in _commands():
            if name == "server":  # "It stays in the terminal"
                server = subprocess.Popen(["bash", "-c", f"exec {text.strip()}"], cwd=tmp_path, stdin=subprocess.DEVNULL,
                                          stdout=(tmp_path / "yamcs.log").open("w"), stderr=subprocess.STDOUT)
                yamcs.wait(lambda: yamcs.get("") is not None, 90.0, "Yamcs does not answer")
                continue
            done = subprocess.run(["bash", "-euc", text], cwd=tmp_path, capture_output=True, text=True, timeout=600)
            said = done.stdout
            assert done.returncode == 0, f"{name}: {done.stderr[-3000:]}"
        sent = int(re.search(r"(\d+) packets sent, 0 not sent", said).group(1))
        yamcs.wait(lambda: yamcs.packet_count("run1") >= sent, 30.0, f"{sent} packets were sent")
        rows = yamcs.history("run1", "/sat-1/ORBIT_AND_ATTITUDE__position_0")
        table = (tmp_path / "out" / "sat-1.position_N.csv").read_text().splitlines()
        assert len(rows) == 601 and float(table[-1].split(",")[1]) == pytest.approx(rows[-1][1], rel=1e-8)  # the table has 9 digits
        assert (tmp_path / "out" / "ground_commands_sat-1.txt").read_text() == ""
        assert json.loads((tmp_path / "out" / "provenance.json").read_text())
    finally:
        if server is not None:
            server.send_signal(signal.SIGINT)  # Ctrl+C
            server.wait(60)
