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
"""Software › Firmware (slice FIL-09, decisions FT-1 to FT-9): the
scenario's firmware projects in a list with their status, the Source tab
with each file's SHA-256, Build and Run Tests in workers, the report with
its verdicts and plots, Export Evidence... and Open Report...; the
attitude flight software builds but has no bench cases; a relative
folder waits for a saved scenario."""

import json
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_DATA = Path(__file__).resolve().parents[1] / "data" / "fil"
_TEMPLATE = next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                 .glob("07_*.json"))


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The app's firmware folder in the test's folder (short on Windows: FB-11)."""
    root = Path(tempfile.mkdtemp(prefix="smsp")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    monkeypatch.setattr("spacemissionstudio.fil.compilers.data_dir", lambda: root)
    return root


def _scenario(tmp_path: Path, project: dict, firmware: str = "rw_reference"):
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [project]}
    (tmp_path / "fw").mkdir(exist_ok=True)
    (tmp_path / "fw" / "rw_firmware.c").write_text((_DATA / firmware / "rw_firmware.c").read_text(encoding="utf-8"),
                                                    encoding="utf-8")
    path = tmp_path / "wheel.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path, load_scenario(path)


_WHEEL = {"id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
          "spacecraft": "sat-1", "devices": ["rw-1"], "source": {"folder": "fw"}}


def _page(qtbot, scenario, path):
    from spacemissionstudio.gui.firmware_page import FirmwarePage

    page = FirmwarePage()
    qtbot.addWidget(page)
    page.set_scenario(scenario, path)
    page.refresh()
    page.wait()
    qtbot.waitUntil(lambda: page.project() is None or not page._scans or page.project().id in page._files, timeout=5000)
    return page


def test_without_projects_the_list_shows_its_empty_state(qtbot, home):
    """No firmware section: the list's empty state says where projects
    come from, and the project's tabs are off."""
    from spacemissionstudio.gui.firmware_page import FirmwarePage

    page = FirmwarePage()
    qtbot.addWidget(page)
    page.set_scenario(load_scenario(_TEMPLATE), None)
    page.refresh()
    assert page.projects.row_count() == 0 and "firmware" in page.projects.empty_label.text()
    assert not page.tabs.isEnabled() and page.project() is None


def test_the_source_tab_lists_the_files_with_their_hash_and_the_project_is_not_built(qtbot, home, tmp_path):
    """The project's row says Not built; the Source tab names the folder,
    the interface and the rate, and lists rw_firmware.c with its SHA-256."""
    from spacemissionstudio.hashing import file_sha256

    path, scenario = _scenario(tmp_path, _WHEEL)
    page = _page(qtbot, scenario, path)
    assert page.projects.cell(0, 0) == "Wheel firmware" and page.projects.cell(0, 4) == "Not built"
    assert page.badge.text() == "Not built"
    assert page.source_sheet.value("Folder") == str((tmp_path / "fw").resolve())
    assert page.source_sheet.value("Interface") == "reaction_wheel, version 1"
    assert page.files.cell(0, 0) == "rw_firmware.c"
    assert page.files.cell(0, 2) == file_sha256(tmp_path / "fw" / "rw_firmware.c")


def test_a_relative_folder_waits_for_a_saved_scenario(qtbot, home, tmp_path):
    """Before the scenario has a file, its relative source folder has
    nothing to hang on: Build and Run Tests stay off."""
    _, scenario = _scenario(tmp_path, _WHEEL)
    page = _page(qtbot, scenario, None)
    assert "save the scenario first" in page.source_sheet.value("Folder")
    assert not page.build_button.isEnabled() and not page.run_button.isEnabled()


@pytest.fixture
def compiler_found():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")


@pytest.mark.requires_basilisk
def test_build_then_run_tests_fill_the_tabs_and_the_evidence_reads_back(qtbot, home, tmp_path, compiler_found):
    """Build gives Built and the compiler sheet; Run Tests runs the case
    in a worker, the case table and the report fill, a verdict shows its
    plot, Export Evidence... writes the folder and Open Report... reads
    its report back."""
    from spacemissionstudio.fil.interfaces import get
    from spacemissionstudio.fil.library import standard_cases
    from spacemissionstudio.fil.cases import wheel_limits

    path, scenario = _scenario(tmp_path, _WHEEL)
    project = scenario.firmware.projects[0]
    wheel = next(a for a in scenario.spacecraft[0].actuators if a.name == "rw-1")
    project.cases = standard_cases(get("reaction_wheel", 1), wheel_limits(wheel))[:1]
    page = _page(qtbot, scenario, path)
    page.build_button.click()
    qtbot.waitUntil(lambda: page.build_button.text() == "Build" and page._job is None, timeout=120_000)
    assert page.status("wheel-fw") == "Built" and page.badge.text() == "Built"
    assert page.build_sheet.value("Build key") and page.build_sheet.value("C standard") == "c11"
    page.run_button.click()
    assert page.run_button.text() == "Stop"
    qtbot.waitUntil(lambda: page._job is None, timeout=300_000)
    case_id = project.cases[0].id
    assert page.cases.cell(0, 0) == case_id and page.cases.cell(0, 5) == "passed"
    assert page.status("wheel-fw") == "Passed" and page.shown_report is not None
    assert page.tabs.tabText(page.tabs.currentIndex()) == "Report"
    assert page.summary.value("Cases") == "1 passed, 0 failed, 0 with errors"
    assert page.verdicts.row_count() == len(project.cases[0].criteria)
    page.verdicts.view.selectRow(0)
    qtbot.waitUntil(lambda: page.plot.svg() != "", timeout=5000)
    written = page.export_evidence(tmp_path / "evidence")
    assert (tmp_path / "evidence" / "fil_report.json").is_file() and len(written) > 3
    page.tabs.setCurrentIndex(0)
    assert page.open_report(tmp_path / "evidence" / "fil_report.json") == ""
    assert page.tabs.tabText(page.tabs.currentIndex()) == "Report"
    assert page.verdicts.row_count() == len(project.cases[0].criteria) and not page.export_button.isEnabled()


def test_own_build_commands_ask_before_they_run_and_ask_again_when_they_change(qtbot, home, tmp_path, monkeypatch):
    """Build shows the exact commands and the folder. Cancel, the default,
    runs nothing. With the tick, the same commands do not ask again; other
    commands do."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui import build_commands_dialog as own, firmware_page
    from spacemissionstudio.schema.firmware import BuildCommands

    path, scenario = _scenario(tmp_path, _WHEEL)
    scenario.firmware.projects[0].source.build = BuildCommands(["make all"], "out/firmware")
    page = _page(qtbot, scenario, path)
    asked, started = [], []

    class NoJob:
        """Stands in for the worker: only whether it starts matters here."""

        def __init__(self, *args) -> None:
            started.append(args)
            raise RuntimeError("started")

    monkeypatch.setattr(firmware_page, "_Job", NoJob)

    def answer(code):
        def shown(dialog):
            asked.append((dialog.commands.toPlainText(), dialog.place.text(), dialog.run_button.isDefault()))
            return code
        monkeypatch.setattr(own.BuildCommandsDialog, "exec", shown)

    answer(QDialog.DialogCode.Rejected)
    page.start(tests=False)
    assert not started and "not agreed" in page.job_line.text()
    folder = str((tmp_path / "fw").resolve())
    assert asked[0][0] == "make all" and folder in asked[0][1] and "out/firmware" in asked[0][1] and not asked[0][2]
    answer(QDialog.DialogCode.Accepted)
    for commands, questions in ((["make all"], 2), (["make all"], 2), (["make all install"], 3)):
        scenario.firmware.projects[0].source.build = BuildCommands(commands, "out/firmware")
        with pytest.raises(RuntimeError, match="started"):
            page.start(tests=False)
        assert len(asked) == questions
    assert len(started) == 3


def test_the_attitude_flight_software_has_no_bench_cases(qtbot, home, tmp_path):
    """The attitude project builds from the page, but its tests are a
    closed loop: Run Tests is off and the tab says how to fly it."""
    attitude = {"id": "att", "name": "Attitude FSW", "interface": {"kind": "attitude_fsw", "version": 1},
                "spacecraft": "sat-1", "source": {"folder": "fw"}}
    path, scenario = _scenario(tmp_path, attitude)
    page = _page(qtbot, scenario, path)
    assert page.build_button.isEnabled() and not page.run_button.isEnabled()
    assert not page.fly_button.isHidden() and not page.fly_button.isEnabled()  # not built yet
    assert "Controller test" in page.tests_note.text() and page.cases.row_count() == 0
    assert page.source_sheet.value("Rate") == "-"


def test_a_report_that_cannot_be_read_says_why(qtbot, home, tmp_path):
    """Open Report... on a file that is no report names the reason and
    keeps what is shown."""
    page = _page(qtbot, load_scenario(_TEMPLATE), None)
    bad = tmp_path / "fil_report.json"
    bad.write_text("{}", encoding="utf-8")
    assert page.open_report(bad) != "" and "Cannot show" in page.report_note.text()
    assert page.shown_report is None


def _starter_row(page, qtbot):
    row = page.starter
    row.wait()
    qtbot.waitUntil(lambda: row._job is None, timeout=30_000)
    return row


@pytest.mark.requires_basilisk
def test_a_project_without_its_files_gets_them_on_the_source_tab(qtbot, home, tmp_path):
    """Template 58 names a folder that is not there (decision CFT-3). Before
    the scenario is saved the button is off and says why. Then its menu
    writes the complete flight software, the list shows the files, and a
    second time every file is kept, one that the user changed too."""
    from spacemissionstudio.gui.firmware_starter import COMPLETE_TEXT, EMPTY_TEXT

    scenario = load_scenario(next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                                  .glob("58_*.json")))
    page = _page(qtbot, scenario, None)
    assert not page.starter.button.isEnabled() and "save the scenario first" in page.starter.button.toolTip()
    page = _page(qtbot, scenario, tmp_path / "s.json")
    row = page.starter
    assert row.button.isEnabled() and page.files.row_count() == 0
    assert [action.text() for action in row.menu.actions()] == [COMPLETE_TEXT, EMPTY_TEXT]
    row.menu.actions()[0].trigger()
    _starter_row(page, qtbot)
    folder = tmp_path / "flight-software-c"
    assert (folder / "flight_software.c").is_file() and "Wrote README.md" in row.note.text()
    sources = [path for path in folder.iterdir() if path.suffix in (".c", ".h")]
    qtbot.waitUntil(lambda: page.files.row_count() == len(sources), timeout=5000)

    (folder / "mission_config.h").write_text("mine", encoding="utf-8")
    row.menu.actions()[0].trigger()
    _starter_row(page, qtbot)
    assert row.note.text().startswith("Wrote nothing. Kept") and (folder / "mission_config.h").read_text() == "mine"


@pytest.mark.requires_basilisk
def test_a_failure_while_the_ports_are_read_is_said(qtbot, home, tmp_path, monkeypatch):
    """Reference data that is not installed stops the short run that reads
    the ports: the row says so, and the button works again."""
    from spacemissionstudio.engine.kernels import KernelError

    def missing_data(*_args):
        raise KernelError("support-data file GGM03S.txt is not installed")

    monkeypatch.setattr("spacemissionstudio.fil.attitude.ports", missing_data)
    scenario = load_scenario(next((Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates")
                                  .glob("58_*.json")))
    page = _page(qtbot, scenario, tmp_path / "s.json")
    page.starter.menu.actions()[0].trigger()
    row = _starter_row(page, qtbot)
    assert row.note.text().startswith("No starter files:") and "GGM03S.txt is not installed" in row.note.text()
    assert row.button.isEnabled() and not (tmp_path / "flight-software-c").exists()


def test_a_devices_starter_files_are_written_without_a_menu(qtbot, home, tmp_path):
    """A wheel has one starter: the button writes it at once, next to the
    C file that is there. A project whose wheel is gone gets a reason."""
    path, scenario = _scenario(tmp_path, _WHEEL)
    page = _page(qtbot, scenario, path)
    row = page.starter
    assert row.button.menu() is None
    row.button.click()
    assert (tmp_path / "fw" / "fil_reaction_wheel_stub.c").is_file() and row.note.text().startswith("Wrote ")
    scenario.spacecraft[0].actuators = []
    row.set_project(scenario, page.project(), tmp_path / "fw")
    row.button.click()
    assert "the scenario does not have what the project tests" in row.note.text()
