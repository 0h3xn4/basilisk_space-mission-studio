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
"""Tests for gui.startup_fetch_dialog -- the once-per-MainWindow-session
consent prompt for the one piece of this app's offline policy that runs
automatically: real user decision ("a one time fetch during each
startup... the user always should be asked if they want to fetch/
update"). Every test here mocks StartupFetchWorker.run() (same
convention as test_kernel_status_widget.py's own _KernelFetchWorker
mocking) rather than exercising a real network call/Basilisk build --
this module's OWN job (ask first, run selected fetches, summarize) is
what's under test, not engine.kernels/engine.spaceweather themselves
(covered by their own test files).
"""

import pytest

pytestmark = pytest.mark.requires_gui


def test_dialog_defaults_to_both_items_checked(qtbot):
    """The start-up fetch dialog offers both downloads checked."""
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog

    dialog = StartupFetchDialog()
    qtbot.addWidget(dialog)

    assert dialog.selected() == (True, True)


def test_dialog_selected_reflects_unchecked_items(qtbot):
    """An unchecked item is not selected."""
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog

    dialog = StartupFetchDialog()
    qtbot.addWidget(dialog)
    dialog.kernels_checkbox.setChecked(False)

    assert dialog.selected() == (False, True)


def test_skip_button_rejects_the_dialog(qtbot):
    """Skip rejects the dialog."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog

    dialog = StartupFetchDialog()
    qtbot.addWidget(dialog)
    dialog.skip_button.click()

    assert dialog.result() == QDialog.DialogCode.Rejected


def test_fetch_now_button_accepts_the_dialog(qtbot):
    """Fetch now accepts the dialog."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog

    dialog = StartupFetchDialog()
    qtbot.addWidget(dialog)
    dialog.fetch_button.click()

    assert dialog.result() == QDialog.DialogCode.Accepted


def _mock_dialog_exec(monkeypatch, *, accept: bool, fetch_kernels: bool = True, fetch_space_weather: bool = True,
                      fetch_earth_orientation: bool = False):
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui import startup_fetch_dialog as module

    def _exec(self):
        self.kernels_checkbox.setChecked(fetch_kernels)
        self.space_weather_checkbox.setChecked(fetch_space_weather)
        self.earth_orientation_checkbox.setChecked(fetch_earth_orientation)
        return QDialog.DialogCode.Accepted if accept else QDialog.DialogCode.Rejected

    monkeypatch.setattr(module.StartupFetchDialog, "exec", _exec)


def test_maybe_run_skips_entirely_without_touching_the_worker(qtbot, monkeypatch):
    """When the user skips, no fetch is started."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    _mock_dialog_exec(monkeypatch, accept=False)
    started = []
    monkeypatch.setattr(module.StartupFetchWorker, "start", lambda self: started.append(1))

    module.maybe_run_startup_fetch(None)

    assert started == []


def test_maybe_run_skips_when_both_items_unchecked(qtbot, monkeypatch):
    """When both items are unchecked, no fetch is started."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    _mock_dialog_exec(monkeypatch, accept=True, fetch_kernels=False, fetch_space_weather=False)
    started = []
    monkeypatch.setattr(module.StartupFetchWorker, "start", lambda self: started.append(1))

    module.maybe_run_startup_fetch(None)

    assert started == []


def test_maybe_run_fetches_selected_items_and_shows_summary(qtbot, monkeypatch):
    """Both fetches run and their results are reported together."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    _mock_dialog_exec(monkeypatch, accept=True, fetch_kernels=True, fetch_space_weather=True)

    def _fake_run(self):
        result = {}
        if self.fetch_kernels:
            result["kernels"] = (True, "4/4 support-data file(s) available.")
        if self.fetch_space_weather:
            result["space_weather"] = (True, "/fake/cache/SW-All.csv")
        self.finished_all.emit(result)

    monkeypatch.setattr(module.StartupFetchWorker, "run", _fake_run)
    monkeypatch.setattr(module.StartupFetchWorker, "start", lambda self: self.run())

    shown = []  # what was reported instead of a message box (U-39)
    monkeypatch.setattr(module, "report", lambda parent, text, kind="error": shown.append((kind, text)))

    module.maybe_run_startup_fetch(None)

    assert shown
    message = shown[0][1]
    assert "4/4 support-data file(s) available." in message
    assert "/fake/cache/SW-All.csv" in message


def test_maybe_run_reports_a_failed_space_weather_fetch(qtbot, monkeypatch):
    """A failed space-weather fetch is reported as a warning with its
    reason."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    _mock_dialog_exec(monkeypatch, accept=True, fetch_kernels=False, fetch_space_weather=True)

    def _fake_run(self):
        self.finished_all.emit({"space_weather": (False, "could not fetch https://celestrak.org/...: boom")})

    monkeypatch.setattr(module.StartupFetchWorker, "run", _fake_run)
    monkeypatch.setattr(module.StartupFetchWorker, "start", lambda self: self.run())

    shown = []  # what was reported instead of a message box (U-39)
    monkeypatch.setattr(module, "report", lambda parent, text, kind="error": shown.append((kind, text)))

    module.maybe_run_startup_fetch(None)

    message = shown[0][1]
    assert "could not fetch" in message
    assert "boom" in message
    assert shown[0][0] == "warning"  # a failed fetch is a warning toast, and in the Log


def test_maybe_run_reports_an_unexpected_worker_error(qtbot, monkeypatch):
    """An unexpected worker error is reported as a warning with its message."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    _mock_dialog_exec(monkeypatch, accept=True, fetch_kernels=True, fetch_space_weather=False)

    def _fake_run(self):
        self.finished_all.emit({"error": (False, "something nobody expected")})

    monkeypatch.setattr(module.StartupFetchWorker, "run", _fake_run)
    monkeypatch.setattr(module.StartupFetchWorker, "start", lambda self: self.run())

    shown = []  # what was reported instead of a message box (U-39)
    monkeypatch.setattr(module, "report", lambda parent, text, kind="error": shown.append((kind, text)))

    module.maybe_run_startup_fetch(None)

    assert shown
    message = shown[0][1]
    assert "unexpectedly" in message
    assert "something nobody expected" in message
    assert shown[0][0] == "warning"


@pytest.mark.usefixtures("basilisk_unavailable")
def test_worker_fetch_kernels_reports_missing_basilisk():
    """Without Basilisk, ``engine.kernels`` raises ``ImportError`` on import
    and the kernel fetch reports that Basilisk is not installed. Basilisk is
    hidden for the test (``basilisk_unavailable``)."""
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchWorker

    ok, message = StartupFetchWorker._fetch_kernels()

    assert ok is False
    assert "Basilisk is not installed" in message


def test_worker_fetch_space_weather_reports_failure(monkeypatch):
    """The worker's space-weather fetch reports a failure with its reason."""
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchWorker
    from spacemissionstudio.engine import spaceweather as sw

    def _raise(*args, **kwargs):
        raise sw.SpaceWeatherError("could not fetch: boom")

    monkeypatch.setattr(sw, "fetch", _raise)

    ok, message = StartupFetchWorker._fetch_space_weather()

    assert ok is False
    assert "boom" in message


def test_worker_fetch_space_weather_reports_success(monkeypatch, tmp_path):
    """The worker's space-weather fetch reports success with the file's
    path."""
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchWorker
    from spacemissionstudio.engine import spaceweather as sw

    fake_path = tmp_path / "SW-All.csv"
    monkeypatch.setattr(sw, "fetch", lambda **kwargs: fake_path)

    ok, message = StartupFetchWorker._fetch_space_weather()

    assert ok is True
    assert message == str(fake_path)


def test_worker_run_always_emits_even_if_a_helper_raises_unexpectedly(qtbot, monkeypatch):
    """Regression guard: maybe_run_startup_fetch() waits for finished_all
    inside a blocking QEventLoop behind a progress dialog with NO cancel
    button. If a helper raised something neither _fetch_kernels nor
    _fetch_space_weather already catches, run() used to let it propagate
    uncaught -- finished_all would never fire, and that loop would hang
    forever with no way for the user to dismiss it. run() itself must
    catch anything that slips past those helpers.
    """
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchWorker

    def _raise(*args, **kwargs):
        raise RuntimeError("something nobody expected")

    monkeypatch.setattr(StartupFetchWorker, "_fetch_kernels", staticmethod(_raise))

    worker = StartupFetchWorker(fetch_kernels=True, fetch_space_weather=False)
    with qtbot.waitSignal(worker.finished_all, timeout=5000) as blocker:
        worker.start()
    assert worker.wait(5000)  # join it: GC of a still-running QThread aborts the process

    result = blocker.args[0]
    assert "error" in result
    ok, message = result["error"]
    assert ok is False
    assert "something nobody expected" in message


@pytest.mark.requirement("E-ST-10-09C 5.4.9f")
def test_earth_orientation_item_is_checked_only_when_needed(qtbot, tmp_path, monkeypatch):
    """Checked when no Earth orientation files are installed; unchecked
    while the installed files are still within their high-accuracy span.
    The tooltip names the source."""
    from datetime import datetime

    from spacemissionstudio.engine import earth_orientation as eo
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog

    dialog = StartupFetchDialog()
    qtbot.addWidget(dialog)
    assert dialog.selected_earth_orientation() is True
    assert eo.NAIF_PCK_URL in dialog.earth_orientation_checkbox.toolTip()

    fake = eo.EOPKernel(role="high_precision", path=str(tmp_path / "x.bpc"), source="test", size_bytes=1,
                        sha256="0", installed_utc="", last_datum_utc=datetime.utcnow().isoformat())
    monkeypatch.setattr(eo, "installed", lambda directory=None: [fake])
    fresh = StartupFetchDialog()
    qtbot.addWidget(fresh)
    assert fresh.selected_earth_orientation() is False


def test_maybe_run_reports_the_earth_orientation_fetch(qtbot, monkeypatch):
    """A selected Earth orientation fetch runs and its result is summarised."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    _mock_dialog_exec(monkeypatch, accept=True, fetch_kernels=False, fetch_space_weather=False,
                      fetch_earth_orientation=True)
    monkeypatch.setattr(module.StartupFetchWorker, "_fetch_earth_orientation",
                        staticmethod(lambda: (True, "2 file(s), ITRF93, high accuracy until 2026-12-16")))
    monkeypatch.setattr(module.StartupFetchWorker, "start", lambda self: self.run())
    shown = []
    monkeypatch.setattr(module, "report", lambda parent, text, kind="error": shown.append((kind, text)))

    module.maybe_run_startup_fetch(None)

    assert shown == [("success", "Reference data: Earth orientation: 2 file(s), ITRF93, high accuracy until 2026-12-16")]


def test_the_summary_says_a_failure_first():
    """A failed item is the summary's first line (the one a toast and the
    status bar show), whatever the order of the items: before, a space
    weather failure hid behind "12/12 support-data files available"
    (audit 2026-12 UX-07)."""
    from spacemissionstudio.gui.startup_fetch_dialog import summary

    text, kind = summary({"kernels": (True, "12/12 support-data file(s) available."),
                          "space_weather": (False, "HTTP 503"),
                          "earth_orientation": (False, "timed out")})
    lines = text.splitlines()
    assert kind == "warning"
    assert lines[0] == "Reference data: Space weather: could not fetch (HTTP 503) (and 1 more)"
    assert lines[1:] == ["Space weather: could not fetch (HTTP 503)", "Earth orientation: could not fetch (timed out)",
                         "Support data: 12/12 support-data file(s) available."]


def test_a_support_data_failure_is_said_as_one():
    """A missing support-data file is a failure line, like the others."""
    from spacemissionstudio.gui.startup_fetch_dialog import summary

    text, kind = summary({"kernels": (False, "1 of 12 file(s) missing: de430.bsp (timed out)")})
    assert kind == "warning"
    assert text.splitlines()[0] == "Reference data: Support data: could not fetch (1 of 12 file(s) missing: " \
                                   "de430.bsp (timed out))"


def test_a_cancelled_worker_starts_no_further_item(monkeypatch):
    """Cancelled before it runs: no item starts, and the outcome names them."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    monkeypatch.setattr(module.StartupFetchWorker, "_fetch_kernels", staticmethod(lambda: pytest.fail("cancelled")))
    worker = module.StartupFetchWorker(True, True, fetch_earth_orientation=False)
    outcomes = []
    worker.finished_all.connect(outcomes.append)
    worker.cancel()
    worker.run()
    assert outcomes == [{"cancelled": ["kernels", "space_weather"]}]
    assert module.summary(outcomes[0]) == (
        "Reference data: Cancelled: Support data, Space weather not fetched\n"
        "Cancelled: Support data, Space weather not fetched", "warning")
