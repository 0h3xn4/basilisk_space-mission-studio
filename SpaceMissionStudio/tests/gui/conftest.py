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
"""GUI-test-only fixtures."""

import pytest

# Which phase of a test is running: "setup", "call", "teardown" or None.
_PHASE = {"name": None}


class UnexpectedDialog(AssertionError):
    """A modal dialog opened that the test did not replace: under the
    offscreen platform nobody could ever answer it."""


def _phase_wrapper(name):
    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def wrapper(item):
        _PHASE["name"] = name
        try:
            return (yield)
        finally:
            _PHASE["name"] = None

    return wrapper


pytest_runtest_setup = _phase_wrapper("setup")
pytest_runtest_call = _phase_wrapper("call")
pytest_runtest_teardown = _phase_wrapper("teardown")


def pytest_sessionfinish(session, exitstatus):
    """Deletes every widget left over, and with them their web pages, while
    the application and its web profile still exist.

    Widgets a test kept a reference to outlive it, and Python destroys
    what is left in no set order at exit: the default web profile could
    go before a ``QWebEngineView``'s page ("Release of profile requested
    but WebEnginePage still not deleted") and the process crashed with a
    segmentation fault after every test had passed. Under xdist that
    showed as a worker "crashed while running" the last test it was given.

    A popup stays for its owner to delete: a ``QCompleter`` deletes its list
    itself, and a second time if the list went before it.
    """
    import sys

    if "PySide6.QtWidgets" not in sys.modules:
        return
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from PySide6.QtWidgets import QApplication

    if QApplication.instance() is None:
        return
    for widget in QApplication.topLevelWidgets():
        if widget.windowType() != Qt.WindowType.Popup:
            widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def _dialog_text(args, kwargs):
    words = [a for a in args if isinstance(a, str)] + [v for v in kwargs.values() if isinstance(v, str)]
    return " / ".join(repr(w[:80]) for w in words[:2]) or "(no title)"


@pytest.fixture
def wide_screen(monkeypatch):
    """A main window made after this starts with the Inspector shown, as on
    a screen of 1600 px or more (the offscreen screen is 800 px wide; G8
    hides the Inspector of a new window on a narrower one)."""
    from spacemissionstudio.gui import main_window_layout  # the code moved there (audit 2026-12 CQ-08)
    monkeypatch.setattr(main_window_layout, "_INSPECTOR_MIN_SCREEN_PX", 0)


@pytest.fixture(autouse=True)
def _closed_widgets_deleted_after_the_test():
    """Deletes the widgets the test registered with ``qtbot.addWidget``
    before the next test starts.

    pytest-qt closes them and calls ``deleteLater()`` after the test, but
    then only processes events, which does not run deferred deletes: a
    closed main window, web views and all, lived on into the next test.
    There the next app-wide restyle (``apply_theme`` in
    ``test_label_text.py``'s fixture) reached its web views and the process
    crashed (a segmentation fault, every time after
    ``test_keyboard_walk.py``). This fixture's teardown runs after
    pytest-qt has closed them.
    """
    yield
    try:
        from PySide6.QtCore import QCoreApplication, QEvent
    except ImportError:  # no PySide6: these tests are skipped via requires_gui anyway
        return
    if QCoreApplication.instance() is not None:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def _system_animations_on(monkeypatch):
    """The system's reduce-motion setting as "animations on", whatever the
    machine running the tests says (a Windows runner may have animations
    off): Reduce motion follows it while unset (audit 2026-12 VC-14). A
    test of that path patches it itself."""
    from spacemissionstudio.gui.theme import apply

    monkeypatch.setattr(apply, "system_reduces_motion", lambda: False)


@pytest.fixture(autouse=True)
def _no_modifier_key_held_after_the_test():
    """Releases a modifier key that a test's key click leaves held.

    ``qtbot.keyClick(view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)``
    leaves ``QApplication.keyboardModifiers()`` at Ctrl after the click, on
    the offscreen platform too. Qt reads it in ``setCurrentIndex``, so in
    the next test of the same process a row picked in code was toggled
    instead of picked: ``test_field_editability.py`` then found Remove
    disabled for ``RoeFormationConfig.targets`` after
    ``test_event_timeline_widget.py``'s Ctrl+C test (decision CI-3, the
    test shards put the two in one process).
    """
    yield
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QWidget
    except ImportError:  # no PySide6: these tests are skipped via requires_gui anyway
        return
    if QApplication.instance() is None or QApplication.keyboardModifiers() == Qt.KeyboardModifier.NoModifier:
        return
    receiver = QWidget()
    try:
        # The same way as the click (QTest), so that Qt takes the new state.
        QTest.keyRelease(receiver, Qt.Key.Key_Control, Qt.KeyboardModifier.NoModifier)
    finally:
        receiver.deleteLater()
    assert QApplication.keyboardModifiers() == Qt.KeyboardModifier.NoModifier


@pytest.fixture(autouse=True, scope="module")
def _garbage_collected_on_the_gui_thread_in_the_file(request):
    """Collects garbage on the GUI thread only from before the first
    fixture of a test file to after its last, as the app does from its start
    (``gui.background_threads``, SRelD K-44).

    Python collects in the thread that passes the collector's threshold. A
    worker that wrote a file or parsed one so destroyed widgets that earlier
    tests had dropped, while the GUI thread used them: a segmentation fault
    or an access violation in a worker thread "Garbage-collecting" (CI,
    Linux and Windows). After the file the automatic collection is back, so
    the tests outside this folder run as before.

    Every test in this folder, marked ``requires_gui`` or not (decision
    K44-14): 24 files here had no mark, so their workers still collected.
    The Generate dialog's preview worker (``thermal_pages``) so freed a
    widget that an earlier test had dropped, while the GUI thread delivered
    an event: an access violation, "Garbage-collecting" (Windows nightly,
    job 155003185785).

    For the file, not for each test (decision K44-17): pytest makes a file's
    shared window (``scope="module"``) before the fixtures of its first
    test, so the workers that window starts still collected (Windows CI,
    ``_InventoryWorker`` in ``test_shell_reachability.py``).
    """
    try:
        from spacemissionstudio.gui import background_threads
    except ImportError:  # no PySide6: these tests are skipped via requires_gui anyway
        yield
        return
    background_threads.install(request.getfixturevalue("qapp"))
    yield
    background_threads.uninstall()


@pytest.fixture(autouse=True)
def _garbage_collected_on_the_gui_thread(request, _garbage_collected_on_the_gui_thread_in_the_file):
    """The same for each test, whatever the test before it left: a test of
    ``uninstall()`` ends with the automatic collection on."""
    try:
        from spacemissionstudio.gui import background_threads
    except ImportError:  # no PySide6, as above
        return
    background_threads.install(request.getfixturevalue("qapp"))


@pytest.fixture(autouse=True)
def _no_blocking_dialogs(monkeypatch):
    """Under the offscreen platform a modal dialog nobody answers blocks for
    ever: a GUI test that opened one hung the whole suite instead of
    failing (a failing test that left the main window with unsaved
    changes hung at its "Unsaved changes" prompt when the window closed).

    Every modal entry point the GUI uses (QMessageBox's static functions,
    QFileDialog's and QInputDialog's getters, ``QDialog.exec`` and
    ``QMenu.exec``) is replaced
    for the test. During setup and the test itself, one the test did not
    replace raises :class:`UnexpectedDialog` naming the dialog, so the test
    fails (pytest-qt reports an exception raised inside a Qt slot too).
    While the test's widgets are closed afterwards it answers at once
    instead: the message box's default button, a rejected dialog, no file.
    A test that drives a dialog replaces it with its own monkeypatch, which
    takes precedence for that test.
    """
    try:
        from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QMenu, QMessageBox
    except ImportError:  # no PySide6: these tests are skipped via requires_gui anyway
        yield
        return

    def guard(kind, quiet_answer):
        def blocked(*args, **kwargs):
            if _PHASE["name"] != "teardown":
                raise UnexpectedDialog(f"unexpected modal dialog {kind}: {_dialog_text(args, kwargs)}; replace it in "
                                       "the test (monkeypatch) -- offscreen, nobody can answer it")
            return quiet_answer(args, kwargs)

        return blocked

    def default_button(args, kwargs):
        if "defaultButton" in kwargs:
            return kwargs["defaultButton"]
        return args[4] if len(args) > 4 else QMessageBox.StandardButton.NoButton

    for name in ("question", "information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(guard(f"QMessageBox.{name}", default_button)))
    monkeypatch.setattr(QMessageBox, "about", staticmethod(guard("QMessageBox.about", lambda a, k: None)))
    for name, answer in (("getOpenFileName", ("", "")), ("getSaveFileName", ("", "")),
                         ("getOpenFileNames", ([], "")), ("getExistingDirectory", "")):
        monkeypatch.setattr(QFileDialog, name, staticmethod(guard(f"QFileDialog.{name}", lambda a, k, r=answer: r)))
    monkeypatch.setattr(QDialog, "exec", guard("exec() of a dialog", lambda a, k: QDialog.DialogCode.Rejected))
    monkeypatch.setattr(QMenu, "exec", guard("QMenu.exec()", lambda a, k: None))
    # QInputDialog's getters run their own event loop too (3D Model... with several spacecraft hung a test).
    for name, answer in (("getItem", ("", False)), ("getText", ("", False)), ("getMultiLineText", ("", False)),
                         ("getInt", (0, False)), ("getDouble", (0.0, False))):
        monkeypatch.setattr(QInputDialog, name, staticmethod(guard(f"QInputDialog.{name}", lambda a, k, r=answer: r)))
    yield


@pytest.fixture(autouse=True)
def _join_qthreads_started_by_the_test(monkeypatch):
    """Joins every ``QThread`` a test started before that test's objects are
    torn down.

    Background workers emit their terminal signal from inside ``run()``, so
    a test that waits only for that signal can end while the thread is
    still returning -- and garbage-collecting a still-running ``QThread``
    makes Qt abort the WHOLE test process ("QThread: Destroyed while thread
    is still running"). Looping the GUI suite hit exactly that in about one
    run in three before this fixture existed.
    """
    try:
        from PySide6.QtCore import QThread
    except ImportError:  # no PySide6: these tests are skipped via requires_gui anyway
        yield
        return

    started = []
    original_start = QThread.start

    def recording_start(self, *args, **kwargs):
        started.append(self)
        return original_start(self, *args, **kwargs)

    monkeypatch.setattr(QThread, "start", recording_start)
    yield
    for thread in started:
        try:
            thread.wait(10_000)
        except RuntimeError:  # the C++ object was already deleted, so the thread is long gone
            pass


@pytest.fixture(autouse=True)
def _isolated_export_log(tmp_path_factory, monkeypatch):
    """The export log (Exports › All exports, M8) in a file of the test's own,
    outside its home (``tmp_path``): tests that export there and list the
    folder see only what the export wrote."""
    try:
        from PySide6.QtCore import QSettings

        from spacemissionstudio.gui import export_log
    except ImportError:  # no GUI: nothing records an export
        return
    path = str(tmp_path_factory.mktemp("export_log") / "settings.ini")
    monkeypatch.setattr(export_log, "_settings", lambda: QSettings(path, QSettings.Format.IniFormat))


@pytest.fixture
def reported(monkeypatch):
    """What :func:`gui.feedback.report` said, as ``(message, kind)``: the
    toasts that replaced routine message boxes (docs/ux-audit.md U-39)."""
    from spacemissionstudio.gui import feedback

    shown = []
    real = feedback.show_toast

    def record(window, message, kind="success", **kwargs):
        shown.append((message, kind))
        return real(window, message, kind, **kwargs)

    monkeypatch.setattr(feedback, "show_toast", record)
    return shown


@pytest.fixture
def restored_theme(qapp):
    """The application's font, palette and style sheet as before the test,
    and the light tokens selected again, for a test that applies a theme."""
    from spacemissionstudio.gui.theme import set_app_style_sheet, state

    from PySide6.QtCore import QCoreApplication, QEvent

    saved = (qapp.font(), qapp.palette(), qapp.styleSheet())
    yield qapp
    # The app-wide restyle below reaches every widget that is still alive.
    # Delete the closed ones first, as _closed_widgets_deleted_after_the_test
    # does after the test: that fixture's teardown runs after this one, and a
    # restyle that reached a closed web view crashed the process (K-44:
    # test_theme.py's style-sheet test, Windows on 2026-12-08, Linux in
    # test shard 2 on 2026-12-09).
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    state.select("light")
    # Not qapp.setStyleSheet(saved[2]): when an earlier test left a sheet
    # set, Qt re-polished every object in its style-rule cache, which still
    # held the widgets just deleted above, and the process crashed in
    # QWidget::style() (K-44, audit CQ-01: test_theme.py's style-sheet test
    # on Linux, test_json_view.py on Windows; decision K44-12).
    set_app_style_sheet(qapp, saved[2])
    qapp.setPalette(saved[1])
    qapp.setFont(saved[0])


@pytest.fixture
def app_look(qapp):
    """The app's own look, as ``gui/app.py`` sets it (the theme's style,
    font, palette and style sheet), and everything restored afterwards,
    the style too. A test that measures a layout without it measures the
    look that earlier tests in its worker process left: Qt's own, or the
    app's when one of them applied the theme. Under xdist that depends on
    which tests the worker ran before (Run › Thermal's sweep table and
    heat-flow plot on Windows CI, PR #384)."""
    from spacemissionstudio.gui.theme import apply_theme, state

    saved = (qapp.style().name(), qapp.font(), qapp.palette(), qapp.styleSheet())
    apply_theme(qapp, "light")
    yield qapp
    style, font, palette, sheet = saved
    state.select("light")
    from spacemissionstudio.gui.theme import set_app_style_sheet  # never one sheet straight over another (K-44)
    set_app_style_sheet(qapp, sheet)
    qapp.setStyle(style)
    qapp.setFont(font)
    qapp.setPalette(palette)


@pytest.fixture
def start_run():
    """``start_run(window)``: :func:`run_driver.start_run` (press Run, no thread; audit CQ-10)."""
    from run_driver import start_run as start

    return start


@pytest.fixture
def start_batch(tmp_path):
    """``start_batch(window)``: :func:`run_driver.start_batch` with the batch folder in ``tmp_path``."""
    from run_driver import start_batch as start

    return lambda window: start(window, tmp_path / "batch")
