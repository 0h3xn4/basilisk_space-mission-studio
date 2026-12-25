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
"""CI installs the Qt runtime libraries with a time limit and retries
(scripts/install_qt_runtime.sh, decision CI-8): on 2026-12-25 one apt-get
hang held a test shard from 14:16 to 15:19 UTC."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _ROOT / "scripts" / "install_qt_runtime.sh"
_WORKFLOWS = _ROOT.parent / ".github" / "workflows"

_needs_bash = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash") or not shutil.which("timeout"),
                                 reason="needs bash and coreutils' timeout (the Linux runners)")

# A stand-in apt-get: it logs each call; the first "update" hangs when
# HANG_FIRST_UPDATE is set; every call fails when FAIL is set.
_APT_GET = """#!/bin/sh
echo "apt-get $*" >> "$LOG"
if [ -n "$FAIL" ]; then exit 100; fi
case " $* " in
  *" update "*)
    if [ -n "$HANG_FIRST_UPDATE" ] && [ ! -e "$LOG.hung" ]; then
      : > "$LOG.hung"
      exec sleep 30
    fi ;;
esac
exit 0
"""


def _run(tmp_path, **env):
    """Run the script with stand-ins for sudo, apt-get and dpkg on PATH;
    return the finished process and the stand-ins' log lines."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stand_ins = {"sudo": '#!/bin/sh\nexec env "$@"\n',  # runs the command as this user
                 "apt-get": _APT_GET,
                 "dpkg": '#!/bin/sh\necho "dpkg $*" >> "$LOG"\n'}
    for name, text in stand_ins.items():
        path = bin_dir / name
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)
    sources = tmp_path / "sources.list.d"
    sources.mkdir()
    (sources / "microsoft-prod.list").write_text("deb https://packages.microsoft.com/ubuntu/24.04/prod noble main\n",
                                                 encoding="utf-8")
    (sources / "ubuntu.sources").write_text("URIs: http://archive.ubuntu.com/ubuntu/\n", encoding="utf-8")
    log = tmp_path / "calls.log"
    full_env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "LOG": str(log),
                "QT_APT_SOURCES_DIR": str(sources), "QT_APT_LIMIT_S": "1", "QT_APT_PAUSE_S": "0", **env}
    done = subprocess.run(["bash", str(SCRIPT), "gdb"], capture_output=True, text=True,  # noqa: S603, S607
                          env=full_env, timeout=120)
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return done, calls, sources


@_needs_bash
def test_a_hung_apt_get_is_stopped_and_the_next_attempt_installs(tmp_path):
    """The first apt-get update hangs: the time limit stops it, dpkg
    finishes any half-done work, and the second attempt installs the
    libraries and the extra package. The step passes with one warning."""
    done, calls, _ = _run(tmp_path, HANG_FIRST_UPDATE="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert [call.split(" -o ")[0] for call in calls] == ["apt-get", "dpkg --configure -a", "apt-get", "apt-get"]
    assert calls[0].endswith(" update") and calls[2].endswith(" update")
    install = calls[3]
    assert "install -y --no-install-recommends libegl1" in install and install.endswith("libasound2t64 gdb")
    assert done.stdout.count("::warning::") == 1 and "no end within 1 s" in done.stdout


@_needs_bash
def test_apt_get_that_always_fails_fails_the_step_after_the_last_attempt(tmp_path):
    """apt-get fails every time: three attempts, a warning after the first
    two, then an error and exit status 1. A missing library is never
    skipped."""
    done, calls, _ = _run(tmp_path, FAIL="1")
    assert done.returncode == 1
    assert sum(call.endswith(" update") for call in calls) == 3
    assert not any(" install " in call for call in calls)
    assert done.stdout.count("::warning::") == 2 and "exit status 100" in done.stdout
    assert "::error::all 3 attempts to install the Qt runtime libraries failed" in done.stdout


@_needs_bash
def test_only_the_microsoft_package_source_is_dropped(tmp_path):
    """The runner image's Microsoft source can fail apt-get update (403):
    the script removes it and keeps Ubuntu's own sources."""
    done, _, sources = _run(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert sorted(path.name for path in sources.iterdir()) == ["ubuntu.sources"]


def test_the_script_and_the_developer_guide_list_the_same_libraries():
    """The developer guide shows the list CI installs; the script holds it."""
    script = SCRIPT.read_text(encoding="utf-8")
    listed = re.search(r"packages=\(([^)]*)\)", script).group(1).replace('"$@"', "").split()
    guide = (_ROOT / "docs" / "developer" / "README.md").read_text(encoding="utf-8")
    command = re.search(r"sudo apt-get install (libegl1[^`]*?)\n```", guide).group(1)
    assert command.replace("\\", " ").split() == listed


@pytest.mark.skipif(not _WORKFLOWS.is_dir(), reason="the repository's workflows are not here")
def test_every_qt_runtime_install_in_the_workflows_runs_through_the_script():
    """Each workflow step that installs the Qt runtime libraries calls the
    script and has a step time limit. No workflow installs them with a
    bare apt-get."""
    steps, bare = 0, []
    for path in sorted(_WORKFLOWS.glob("spacemissionstudio*.yml")):
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), start=1):
            if "apt-get" in line and "libegl1" in line:
                bare.append(f"{path.name}:{number}")
        for match in re.finditer(r"\n( +)- name: [^\n]*Qt runtime libraries[^\n]*\n((?:\1  [^\n]*\n)+)", text):
            steps += 1
            step = match.group(2)
            assert re.search(r"timeout-minutes: \d+", step), f"{path.name}: {match.group(0).strip()}"
            assert "scripts/install_qt_runtime.sh" in step, path.name
    assert steps >= 7
    assert bare == []
