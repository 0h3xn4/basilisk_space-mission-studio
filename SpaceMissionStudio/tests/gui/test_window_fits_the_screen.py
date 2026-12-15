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

"""The main window fits the screen at the larger UI scales (audit 2026-12
VC-01).

At UI scale 150 % a 1280 x 720 screen is 853 x 480 logical pixels, and at
200 % a 1920 x 1080 screen is 960 x 540. The area stack took the largest
minimum of all its pages (the 3D View's controls 1054 px, the Timeline's
923 px), and the window grew past the screen: the status bar and the
right edge went off it. The area pages and the navigation rail now
scroll when the window is too small, so the window's minimum is at most
``theme.WINDOW_MIN_SIZE`` with every area, tab and panel shown.
"""

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATE = "23_starter_complete_small_satellite.json"
# The screens at UI scale 150 % and 200 %, in logical pixels.
_SCREENS = {"1280x720 at 150 %": (853, 480), "1920x1080 at 200 %": (960, 540)}


@pytest.fixture
def window(qtbot, monkeypatch, restored_theme):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.theme import apply_theme

    apply_theme(restored_theme, "light")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(800, 450)  # [px]
    w.show()
    qtbot.waitExposed(w)
    yield w
    # The window goes before Qt's style comes back: a restyle that reached
    # the live window (its web views, its Home page) left Python overrides
    # called on half-deleted widgets in a later test (test_theme.py's
    # style-sheet test, Linux CI).
    from PySide6.QtCore import QCoreApplication, QEvent

    w.close()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    restored_theme.setStyle("Fusion")


def _minimum(window):
    from PySide6.QtWidgets import QApplication

    for _ in range(3):
        QApplication.processEvents()
    return window.minimumSizeHint().expandedTo(window.minimumSize())


def _visit_everything(window):
    """Every area, every tab of an area and every panel, the largest minimum seen."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    largest = _minimum(window)
    assert window.open_path(TEMPLATES_DIR / _TEMPLATE)
    tabs_of = {"run": window.run_views, "results": window.results_views, "reports": window.reports_views}
    for area in window.shell.page_areas():
        tabs = tabs_of.get(area.id)
        for index in range(tabs.count()) if tabs is not None else [None]:
            if tabs is None:
                window.shell.show_area(area.id)
            else:
                window.show_view(tabs.widget(index))
            largest = largest.expandedTo(_minimum(window))
    for dock in window._docks():
        window.show_view(dock.widget())
        largest = largest.expandedTo(_minimum(window))
    return largest


def test_the_window_minimum_is_at_most_the_window_min_size(window):
    """With every area, tab and panel shown, the window never asks for
    more than ``WINDOW_MIN_SIZE``."""
    from spacemissionstudio.gui.theme import WINDOW_MIN_SIZE

    largest = _visit_everything(window)
    assert largest.width() <= WINDOW_MIN_SIZE[0] and largest.height() <= WINDOW_MIN_SIZE[1], largest.toTuple()


@pytest.mark.parametrize("screen", sorted(_SCREENS))
def test_the_window_fits_the_screen_at_150_and_200_percent(window, screen):
    """VC-01: on 1280 x 720 at 150 % and 1920 x 1080 at 200 % the window's
    minimum, a title bar included, fits the screen, so the status bar and
    the right edge stay on it."""
    from spacemissionstudio.gui.theme.dialogs import TITLE_BAR_ROOM

    width, height = _SCREENS[screen]
    largest = _visit_everything(window)
    assert largest.width() <= width and largest.height() <= height - TITLE_BAR_ROOM, (largest.toTuple(), screen)


def test_a_page_larger_than_the_window_scrolls(window):
    """The Timeline's row of filters is wider than a 853 px window: the
    page scrolls sideways instead of making the window wider."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR

    assert window.open_path(TEMPLATES_DIR / _TEMPLATE)
    window.shell.show_area("timeline")
    page = window.areas.currentWidget()
    window.resize(853, 416)  # [px]
    _minimum(window)
    assert window.width() <= 853
    assert page.scroll.widget().minimumSizeHint().width() > page.scroll.viewport().width()
    assert page.scroll.horizontalScrollBar().maximum() > 0


@pytest.mark.parametrize("size", [(853, 416), (1280, 656)])
def test_home_shows_the_template_filters_whole(window, size):
    """Audit 2026-12 VC-12: at UI scale 150 % Home's category filter showed
    only "..." and the text filter was cut by the next column. In a narrow
    column the filters go under the title, and nothing is cut."""
    from PySide6.QtWidgets import QApplication

    from layout_checks import cut_off_text

    window.shell.show_area("home")
    window.resize(*size)
    for _ in range(5):
        QApplication.processEvents()
    home = window.load_scenario_widget
    assert cut_off_text(home) == []
    combo = home.category_combo
    assert combo.width() >= combo.fontMetrics().horizontalAdvance(combo.currentText()) + 32


@pytest.mark.parametrize(("screen", "largest"), [((1280, 720), 150), ((1366, 768), 150), ((1920, 1080), 200),
                                                 ((1024, 600), 125)])
def test_the_largest_ui_scale_that_fits_a_screen(screen, largest):
    """Settings > Appearance names the largest UI scale at which the
    window fits the screen."""
    from spacemissionstudio.gui.theme import largest_fitting_ui_scale

    assert largest_fitting_ui_scale(screen) == largest


def test_settings_names_the_largest_ui_scale_for_this_screen(window, monkeypatch):
    """The note under UI scale says it, for the screen the page is on."""
    from PySide6.QtCore import QRect

    from spacemissionstudio.gui import settings_page

    page = window.settings_page
    monkeypatch.delenv("QT_SCALE_FACTOR", raising=False)
    screen = page.screen()
    monkeypatch.setattr(type(screen), "availableGeometry", lambda _self: QRect(0, 0, 1280, 720))
    assert settings_page.ui_scale_fit_text(page) == "On this screen the window fits up to 150 %."
    assert page.ui_scale_fit.text().startswith("On this screen the window fits up to ")
