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
"""The Orbit area (workspaces review 2026-12, slices O-1 to O-4; WK-07):
the orbit work in one place, built from the workspace kit
(:mod:`gui.workspace_kit`).

* **Overview**: a row per spacecraft with its orbit (the form it is given
  in, or the libration-point orbit), semi-major axis, eccentricity,
  inclination and period, and the lifetime and delta-V of the latest
  estimates (Lifetime and disposal, Delta-V and propellant) while they are
  current. Nothing here computes a lifetime or a budget: those take up to
  minutes, and their pages have the choices they are made with. **Edit
  orbit** opens the spacecraft's orbit under Orbit; the other buttons open
  the page that estimates the lifetime, the delta-V budget, and the Monte
  Carlo settings (which stay in the Scenario area: they disperse more than
  the orbit).
* **Orbit** and **Orbit control and propulsion** (O-3): the spacecraft
  form's two sections, borrowed (:class:`.workspace_kit.SectionBorrower`):
  one editor, so edits go through the scenario as before.
* **Constellations and formations**: the three generators of Tools ›
  Scenario as buttons, each with a line on what it makes. They open the
  same dialogs; the spacecraft made join the scenario as before.
* **Coverage** (GMAT idea GM-02): how often the last run's spacecraft see
  each place on the Earth, on a map (:mod:`gui.coverage_page`).
* **Lifetime and disposal** and **Delta-V and propellant** (O-2): the
  pages that were Run › End of Life and Budgets › Propellant, moved here
  as they are.
* **Radiation belts** (idea I42-15): the trapped protons and electrons
  along the last run's orbits, and their dose behind a shield
  (:mod:`gui.radiation_belts_page`).
* **TLE from a run** (GMAT idea GM-06): the two-line element set closest
  to the last run, and how far it is from it (:mod:`gui.tle_page`).
* **Orbit knowledge** (GMAT idea GM-05): how well the last run's orbit
  can be known with ground stations or a GNSS receiver
  (:mod:`gui.orbit_knowledge_page`).
* **Results** (O-4): the run's Orbit and Propellant plots (the Results
  Plots view, moved in) and its eclipses, burns and thruster firings, with
  links to Relative Motion and the 3D View.

Nothing here changes a file or a result.

:func:`install_orbit_area` builds the area into the main window: the
window's one hook is a call to it once its screens are built.
"""

from __future__ import annotations

import math
import weakref
from collections.abc import Callable

import numpy as np

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .coverage_page import CoveragePage
from .data_table import Row
from .feedback import show_toast
from .orbit_design_page import OrbitDesignPage
from .orbit_knowledge_page import OrbitKnowledgePage
from .radiation_belts_page import RadiationBeltsPage
from .theme import SPACE, set_role
from .tle_page import TLEPage
from .widgets import set_off_reason
from .workspace_area import Workspace
from .workspace_kit import BorrowedSectionPage, OverviewPage, SectionBorrower, SubjectResultsPage, add_plots_page

AREA_ID = "orbit"
OVERVIEW_PAGE = "Overview"
ORBIT_PAGE = "Orbit"  # the spacecraft form's section of the same title (W0-1), borrowed
DESIGN_PAGE = "Orbit design"
GENERATORS_PAGE = "Constellations and formations"
CONTROL_PAGE = "Orbit control and propulsion"  # the form's section of the same title, borrowed
COVERAGE_PAGE = "Coverage"
LIFETIME_PAGE = "Lifetime and disposal"  # was Run › End of Life
PROPELLANT_PAGE = "Delta-V and propellant"  # was Budgets › Propellant
BELTS_PAGE = "Radiation belts"
TLE_PAGE = "TLE from a run"
KNOWLEDGE_PAGE = "Orbit knowledge"
RESULTS_PAGE = "Results"
#: The page titles in the list's order.
PAGES = (OVERVIEW_PAGE, ORBIT_PAGE, DESIGN_PAGE, GENERATORS_PAGE, COVERAGE_PAGE, CONTROL_PAGE, LIFETIME_PAGE,
         PROPELLANT_PAGE, BELTS_PAGE, TLE_PAGE, KNOWLEDGE_PAGE, RESULTS_PAGE)
#: The Results page's plot groups (plot_categories.PLOT_GROUPS) and event kinds (engine.events).
RESULT_GROUPS = ("Orbit", "Propellant")
RESULT_KINDS = ("eclipse", "burn", "thruster firing")
HEADERS = ("Spacecraft", "Orbit", "a [km]", "e", "i [°]", "Period", "Lifetime", "Delta-V [m/s]")
NUMERIC = (2, 3, 4, 5, 6, 7)
NOT_ESTIMATED = "Not estimated"
NOT_COMPUTED = "Not computed"
_LIFETIME_TIP = ("Open lifetime estimates the lifetime (Orbit › Lifetime and disposal). It shows here while it is "
                 "current.")
_DELTA_V_TIP = ("Open propellant budget computes the delta-V budget (Orbit › Delta-V and propellant). It shows here "
                "while it is current.")
# The three generators: the scenario's button (on ScenarioEditorWidget.spacecraft_list), the line on what it makes,
# and whether it needs a spacecraft to follow (the formations do).
GENERATORS = (
    ("generate_constellation_button",
     "Copies of a spacecraft, or of a fresh one, spread over orbital planes in a Walker delta or star pattern. Each "
     "plane's spacing can be held by burns.", False),
    ("generate_phasing_formation_button",
     "A follower on the same orbit as a spacecraft, a set distance behind it along the track, with station keeping "
     "for both if asked.", True),
    ("generate_roe_formation_button",
     "A follower set by relative orbital elements, such as a passively safe helix around a spacecraft, held by "
     "impulsive burns or mean-element feedback.", True),
)

_MU_CACHE: dict[str, float | None] = {}


def _central_body_mu(body: str) -> float | None:
    """The central body's gravitational parameter [m^3/s^2], from Basilisk
    (as the run takes it), or None without one."""
    if body not in _MU_CACHE:
        from ..engine import small_bodies
        from ..engine.orbit_conversion import OrbitConversionError, central_body_mu

        small = small_bodies.body(body)
        if small is not None:  # a small body (Eros): not one of Basilisk's planets
            _MU_CACHE[body] = small.gm_m3_s2
        else:
            try:
                _MU_CACHE[body] = central_body_mu(body)
            except (OrbitConversionError, ValueError):
                _MU_CACHE[body] = None
    return _MU_CACHE[body]


def period_text(seconds: float) -> str:
    """A period in the unit that reads best: minutes below 5 h, hours below
    2 days, days above."""
    if seconds < 5 * 3600.0:
        return f"{seconds / 60.0:.1f} min"
    if seconds < 2 * 86400.0:
        return f"{seconds / 3600.0:.2f} h"
    return f"{seconds / 86400.0:.1f} days"


def elements_from_state(position_km, velocity_km_s, mu: float) -> tuple[float, float, float]:
    """``(a [km], e, i [deg])`` of the osculating orbit of an inertial
    state about a body of gravitational parameter ``mu`` [m^3/s^2]. Raises
    ``OrbitConversionError`` when it is not an ellipse."""
    from ..engine.orbit_conversion import OrbitConversionError

    r = np.array(position_km, dtype=float) * 1e3  # [m]
    v = np.array(velocity_km_s, dtype=float) * 1e3  # [m/s]
    radius, speed = float(np.linalg.norm(r)), float(np.linalg.norm(v))
    h = np.cross(r, v)  # [m^2/s]
    if radius == 0.0 or not np.linalg.norm(h) > 0.0:
        raise OrbitConversionError("the state has no orbit plane")
    energy = speed ** 2 / 2.0 - mu / radius  # [m^2/s^2]
    e_vec = ((speed ** 2 - mu / radius) * r - float(np.dot(r, v)) * v) / mu
    e = float(np.linalg.norm(e_vec))
    if energy >= 0.0 or e >= 1.0:
        raise OrbitConversionError(f"this state is not an elliptical orbit (e = {e:.4g})")
    a_km = -mu / (2.0 * energy) / 1e3
    i_deg = math.degrees(math.acos(max(-1.0, min(1.0, float(h[2] / np.linalg.norm(h))))))
    return a_km, e, i_deg


def _elements(orbit, body: str, epoch_utc: str) -> tuple[float, float, float]:
    """``(a [km], e, i [deg])`` of an orbit given as elements, a Cartesian
    state or a TLE (osculating at the epoch, as the run starts it).
    Raises ``OrbitConversionError`` with the reason when it has none."""
    if orbit.type == "classical_elements":
        return float(orbit.semi_major_axis_km), float(orbit.eccentricity or 0.0), float(orbit.inclination_deg)
    from ..engine.orbit_conversion import OrbitConversionError, to_classical

    if orbit.type == "cartesian":  # about any body the scenario has a GM for, small bodies too
        mu = _central_body_mu(body)
        if mu is None:
            raise OrbitConversionError(f"no gravitational parameter for {body}")
        return elements_from_state(orbit.position_km, orbit.velocity_km_s, mu)

    elements = to_classical(orbit, body, epoch_utc)
    return elements.semi_major_axis_km, elements.eccentricity, elements.inclination_deg


def _libration_period_s(orbit) -> float:
    """[s] the period of a libration-point orbit in the three-body problem
    (cached by ``engine.libration``)."""
    from ..engine import libration

    periodic = libration.orbit_of(orbit)
    return periodic.period * periodic.time_unit_s()


def orbit_period_s(spacecraft, body: str, epoch_utc: str) -> float | None:
    """[s] the period of ``spacecraft``'s orbit about ``body`` (osculating
    at the epoch; a libration-point orbit's three-body period), or None
    when it has none (Power › Energy balance counts orbits with it)."""
    from ..engine.orbit_conversion import OrbitConversionError

    orbit = spacecraft.orbit
    try:
        if orbit.type == "libration_point":
            return _libration_period_s(orbit)
        a_km, _e, _i = _elements(orbit, body, epoch_utc)
    except (OrbitConversionError, ValueError, ArithmeticError):
        return None
    except Exception:  # noqa: BLE001 -- a three-body correction that fails: no period, no crash
        return None
    mu = _central_body_mu(body)
    return 2.0 * math.pi * math.sqrt((a_km * 1e3) ** 3 / mu) if mu and a_km > 0.0 else None


def orbit_cells(spacecraft, body: str, epoch_utc: str) -> tuple[list[str], dict[int, str]]:
    """The Orbit, a, e, i and Period cells of a spacecraft's row and their
    tooltips (by column of :data:`HEADERS`)."""
    from ..engine.orbit_conversion import OrbitConversionError
    from .orbit_ic_widget import ORBIT_TYPE_LABELS, describe_orbit

    orbit = spacecraft.orbit
    label = ORBIT_TYPE_LABELS.get(orbit.type, orbit.type)
    tips = {1: describe_orbit(orbit)}
    if orbit.type == "libration_point":
        from ..engine.libration_series import describe

        try:
            period = period_text(_libration_period_s(orbit))
            tips[5] = "In the circular restricted three-body problem; the run uses the real Sun, Earth and Moon."
        except Exception as exc:  # noqa: BLE001 -- the cell says it has none; the reason in its tooltip
            period, tips[5] = "", f"No period: {exc}"
        tips[2] = tips[3] = tips[4] = "A libration-point orbit has no Keplerian elements about one body."
        return [describe(orbit), "", "", "", period], tips
    try:
        a_km, e, i_deg = _elements(orbit, body, epoch_utc)
    except (OrbitConversionError, ValueError) as exc:
        tips[1] = f"{tips[1]}\nNo elements: {exc}".strip()
        return [label, "", "", "", ""], tips
    mu = _central_body_mu(body)
    period = period_text(2.0 * math.pi * math.sqrt((a_km * 1e3) ** 3 / mu)) if mu else ""
    if orbit.type != "classical_elements":
        tips[2] = tips[3] = tips[4] = "Osculating, at the scenario epoch."
    if not mu:
        tips[5] = f"No gravitational parameter for {body}."
    return [label, f"{a_km:,.1f}", f"{e:.4f}", f"{i_deg:.2f}", period], tips


def overview_rows(scenario, lifetime: Callable[[str], str | None] | None = None,
                  delta_v: Callable[[str], float | None] | None = None) -> list[Row]:
    """A row per spacecraft of ``scenario`` (:data:`HEADERS`). ``lifetime``
    and ``delta_v`` give a spacecraft's current estimates (None: none)."""
    rows = []
    if scenario is None:
        return rows
    body = getattr(scenario.gravity, "central_body", "earth")
    for spacecraft in scenario.spacecraft:
        cells, tips = orbit_cells(spacecraft, body, scenario.epoch_utc)
        muted, plain = set(), set()
        life = lifetime(spacecraft.name) if lifetime is not None else None
        if life is None:
            life, tips[6] = NOT_ESTIMATED, _LIFETIME_TIP
            muted.add(6)
            plain.add(6)
        dv = delta_v(spacecraft.name) if delta_v is not None else None
        if dv is None:
            dv_text, tips[7] = NOT_COMPUTED, _DELTA_V_TIP
            muted.add(7)
            plain.add(7)
        else:
            dv_text = f"{dv:,.1f}"
        rows.append(Row([spacecraft.name, *cells, life, dv_text], tooltips=tips, muted=frozenset(muted),
                        plain=frozenset(plain)))
    return rows


class _Estimates:
    """Where the Overview's lifetimes and delta-Vs come from, and its rows
    (an object of its own: a callable that held the page would keep it
    alive in a reference cycle)."""

    def __init__(self) -> None:
        self.lifetime: Callable[[str], str | None] | None = None
        self.delta_v: Callable[[str], float | None] | None = None

    def rows(self, scenario) -> list[Row]:
        return overview_rows(scenario, self.lifetime, self.delta_v)


class OrbitOverviewPage(OverviewPage):
    """Each spacecraft's orbit and its estimates (the kit's Overview page).
    The table is filled while the page shows: the period of a libration-point
    orbit and the elements of a TLE take a computation."""

    lifetime_requested = Signal(str)  # a spacecraft's name: open Lifetime and disposal for it
    delta_v_requested = Signal(str)  # a spacecraft's name: open the propellant budget for it
    monte_carlo_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        self._estimates = _Estimates()
        self._scenario = None
        super().__init__("The orbit of each spacecraft, and its lifetime and delta-V once estimated. Edit orbit "
                         "opens the orbit under Orbit, then go down the list.", "Edit orbit", HEADERS,
                         self._estimates.rows, NUMERIC,
                         open_tip=lambda name: f"Open the orbit of {name} under Orbit › Orbit.", parent=parent)
        self.lifetime_button = self._command("Open lifetime", self._on_lifetime)
        self.delta_v_button = self._command("Open propellant budget", self._on_delta_v)
        self.commands.addStretch(1)  # the Monte Carlo settings apart: they are not one spacecraft's
        self.monte_carlo_button = QPushButton("Open Monte Carlo")
        self.monte_carlo_button.setToolTip("Scenario › Monte Carlo: the dispersions of the orbit, the attitude and "
                                           "more, run with Run in Monte Carlo mode.")
        self.monte_carlo_button.clicked.connect(self.monte_carlo_requested)
        self.commands.addWidget(self.monte_carlo_button)
        self.table.row_chosen.connect(self._refresh_commands)
        self._refresh_commands()

    def _on_lifetime(self) -> None:
        if self.picked() is not None:
            self.lifetime_requested.emit(self.picked())

    def _on_delta_v(self) -> None:
        if self.picked() is not None:
            self.delta_v_requested.emit(self.picked())

    def _command(self, text: str, slot) -> QPushButton:
        button = QPushButton(text)
        button.clicked.connect(slot)
        self.commands.insertWidget(self.commands.count() - 1, button)  # before the open button's stretch
        return button

    def set_estimates(self, lifetime: Callable[[str], str | None] | None,
                      delta_v: Callable[[str], float | None] | None) -> None:
        """Where the current estimates come from: ``lifetime(name)`` the
        lifetime's text, ``delta_v(name)`` the delta-V budget's total [m/s],
        None when there is none, or none for the scenario as it is now."""
        self._estimates.lifetime, self._estimates.delta_v = lifetime, delta_v
        if self.isVisible():
            self.refresh()

    def set_scenario(self, scenario) -> None:
        """The scenario shown (None: none, or one that does not validate);
        the table follows when the page shows."""
        self._scenario = scenario
        if self.isVisible() or scenario is None:
            self.refresh()
        else:
            self._names = [sc.name for sc in scenario.spacecraft]  # names() is right before the table fills

    def refresh(self) -> None:
        """The table again, from the scenario and the estimates now."""
        if not hasattr(self, "lifetime_button"):  # OverviewPage.__init__ fills it before the buttons exist
            super().set_scenario(self._scenario)
            return
        super().set_scenario(self._scenario)
        self._refresh_commands()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh()  # the estimates may be new too: made on their pages while this one was hidden

    def _refresh_commands(self, *_args) -> None:
        if not hasattr(self, "lifetime_button"):
            return
        name = self.picked()
        reason = "Off: pick a spacecraft in the table." if self._names else "Off: the scenario has no spacecraft."
        for button, tip in ((self.lifetime_button,
                             "Orbit › Lifetime and disposal for {}: its lifetime, deorbit and re-entry."),
                            (self.delta_v_button,
                             "Orbit › Delta-V and propellant for {}: its delta-V and propellant budget.")):
            if name is not None:
                button.setProperty("sms_own_tip", tip.format(name))
            set_off_reason(button, name is not None, reason)


class GeneratorsPage(QWidget):
    """The generators of Tools › Scenario as buttons, each with a line on
    what it makes. :attr:`generate_requested` names the scenario button to
    press (:data:`GENERATORS`)."""

    generate_requested = Signal(str)

    def __init__(self, labels: dict[str, str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        intro = QLabel("Add spacecraft in a pattern. Each opens a dialog; the spacecraft it makes join Scenario › "
                       "Spacecraft and the Overview, and Undo takes them out again.")
        intro.setWordWrap(True)
        set_role(intro, tone="secondary")
        layout.addWidget(intro)
        grid = QGridLayout()
        grid.setHorizontalSpacing(SPACE["md"])
        grid.setVerticalSpacing(SPACE["sm"])
        self.buttons: dict[str, QPushButton] = {}
        self.descriptions: dict[str, QLabel] = {}
        default = {"generate_constellation_button": "Generate Walker constellation...",
                   "generate_phasing_formation_button": "Generate phasing formation...",
                   "generate_roe_formation_button": "Generate ROE formation..."}
        for row, (key, text, _needs) in enumerate(GENERATORS):
            button = QPushButton((labels or default).get(key, default[key]))
            button.setToolTip(text)
            button.setProperty("sms_generator", key)
            button.clicked.connect(self._on_generate)
            description = QLabel(text)
            description.setWordWrap(True)
            set_role(description, tone="secondary")
            grid.addWidget(button, row, 0)
            grid.addWidget(description, row, 1)
            self.buttons[key], self.descriptions[key] = button, description
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        layout.addStretch(1)
        self.set_spacecraft_count(0)

    def _on_generate(self) -> None:
        self.generate_requested.emit(self.sender().property("sms_generator"))

    def set_spacecraft_count(self, count: int) -> None:
        """A formation follows a spacecraft: its generator is off without one."""
        for key, _text, needs in GENERATORS:
            if needs:
                set_off_reason(self.buttons[key], count > 0,
                               "Off: a formation follows a spacecraft. Add one first, or generate a constellation.")


class OrbitWorkspace(Workspace):
    """The Orbit area's pages (:data:`PAGES`). ``lifetime_page`` and
    ``propellant_page``: the End of Life and propellant budget pages (in
    their scroll areas), which move in; None leaves their node out (a
    workspace on its own, in a test)."""

    add_spacecraft_requested = Signal()  # a borrowed section's empty state

    def __init__(self, lifetime_page: QWidget | None = None, propellant_page: QWidget | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__("Orbit", parent)
        # Every page before the first add_page: it shows its page, and the borrower hears of it.
        self.overview_page = OrbitOverviewPage()
        self.orbit_page = BorrowedSectionPage(ORBIT_PAGE, tip="The spacecraft whose orbit this page edits")
        self.design_page = OrbitDesignPage()
        self.generators_page = GeneratorsPage()
        self.coverage_page = CoveragePage()
        self.control_page = BorrowedSectionPage(CONTROL_PAGE, tip="The spacecraft whose orbit control and "
                                                "propulsion this page edits")
        self.results_page = SubjectResultsPage(RESULT_GROUPS, RESULT_KINDS, "The orbit and propellant plots and "
                                               "the eclipses, burns and thruster firings of the run shown.")
        self.lifetime_page, self.propellant_page = lifetime_page, propellant_page
        self.belts_page = RadiationBeltsPage()
        self.tle_page = TLEPage()
        self.knowledge_page = OrbitKnowledgePage()
        self.borrower = SectionBorrower(self, AREA_ID)
        self.overview_item = self.add_page(OVERVIEW_PAGE, self.overview_page)
        self.orbit_item = self.add_page(ORBIT_PAGE, self.borrower.add(self.orbit_page))
        self.design_item = self.add_page(DESIGN_PAGE, self.design_page)
        self.generators_item = self.add_page(GENERATORS_PAGE, self.generators_page)
        self.coverage_item = self.add_page(COVERAGE_PAGE, self.coverage_page)
        self.control_item = self.add_page(CONTROL_PAGE, self.borrower.add(self.control_page))
        self.lifetime_item = self.add_page(LIFETIME_PAGE, lifetime_page) if lifetime_page is not None else None
        self.propellant_item = (self.add_page(PROPELLANT_PAGE, propellant_page) if propellant_page is not None
                                else None)
        self.belts_item = self.add_tabs_page(BELTS_PAGE, self.belts_page, self.belts_page.tabs)
        self.tle_item = self.add_page(TLE_PAGE, self.tle_page)
        self.knowledge_item = self.add_page(KNOWLEDGE_PAGE, self.knowledge_page)
        self.results_item = self.add_tabs_page(RESULTS_PAGE, self.results_page, self.results_page.tabs,
                                               keys=self.results_page.keys())
        for page in (self.orbit_page, self.control_page):
            page.empty_state.button.clicked.connect(self.add_spacecraft_requested)

    def set_scenario(self, scenario, spacecraft_count: int | None = None, names: list[str] | None = None) -> None:
        """The scenario as the editor has it (None while it does not
        validate); ``spacecraft_count`` and ``names``: the editor's
        spacecraft, which the generators and the borrowed sections follow
        even then."""
        self.overview_page.set_scenario(scenario)
        if names is None:
            names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        if spacecraft_count is None:
            spacecraft_count = len(names)
        self.generators_page.set_spacecraft_count(spacecraft_count)
        self.design_page.set_scenario(scenario, names)
        self.borrower.set_names(names)

    def set_run(self, scenario, result, label: str = "") -> None:
        """The run shown (None, None: none), for the pages that read it."""
        self.coverage_page.set_run(scenario, result, label)
        self.belts_page.set_run(scenario, result, label)
        self.tle_page.set_run(scenario, result, label)
        self.knowledge_page.set_run(scenario, result, label)

    def show_orbit(self, name: str = "") -> None:
        """Orbit › Orbit for spacecraft ``name`` (the one picked when empty)."""
        self.borrower.show(self.orbit_page, name)


# -- the main window's hook -----------------------------------------------------------------------------------------


class _OrbitLinks(QObject):
    """The Orbit area's links into the rest of the window: to the Scenario
    area, Results and its own moved pages. It holds the window weakly, so
    the window is freed when dropped (``test_menu_bar``)."""

    def __init__(self, window, parent: QObject) -> None:
        super().__init__(parent)
        self._window = weakref.ref(window)

    def open_orbit(self, name: str) -> None:
        """Spacecraft ``name``'s orbit under Orbit › Orbit."""
        window = self._window()
        if window is not None:
            window.shell.show_area(AREA_ID)
            window.orbit_workspace.show_orbit(name)

    def _open_page(self, page_name: str, name: str) -> None:
        window = self._window()
        if window is None:
            return
        page = getattr(window, page_name)
        if page.spacecraft_combo.findText(name) >= 0:
            page.spacecraft_combo.setCurrentText(name)
        window.show_view(page)

    def open_lifetime(self, name: str) -> None:
        """Orbit › Lifetime and disposal, for spacecraft ``name``."""
        self._open_page("lifetime_widget", name)

    def open_delta_v(self, name: str) -> None:
        """Orbit › Delta-V and propellant, for spacecraft ``name``."""
        self._open_page("budget_widget", name)

    def add_spacecraft(self) -> None:
        """Scenario › Spacecraft, where a spacecraft is added."""
        window = self._window()
        if window is not None:
            window.shell.show_area("scenario")
            window.scenario_editor.page_tree.show_page(window.scenario_editor.spacecraft_page)

    def open_relative_motion(self) -> None:
        window = self._window()
        if window is not None and window.results_views.indexOf(window.relative_motion_widget) >= 0:
            window.show_view(window.relative_motion_widget)

    def open_3d_view(self) -> None:
        window = self._window()
        if window is not None:
            window.show_view(window.mission_view_widget)

    def get_electron_maps(self) -> None:
        """Reference Data's download of the AE8 maps: its prompt names the source and the licence."""
        window = self._window()
        if window is not None:
            window.show_view(window.data_panel_widget)
            window.data_panel_widget.download("ae8")

    def refresh_results_links(self, *_args) -> None:
        """Open Relative Motion is on while Results has it (a run of two or more spacecraft)."""
        window = self._window()
        button = getattr(getattr(window, "orbit_workspace", None), "relative_motion_button", None)
        if window is None or button is None:
            return
        set_off_reason(button, window.results_views.indexOf(window.relative_motion_widget) >= 0,
                       "Off: Results has Relative Motion after a run of two or more spacecraft.")

    def use_orbit(self, name: str, orbit) -> None:
        """Orbit design's Use for spacecraft: ``orbit`` becomes spacecraft ``name``'s initial orbit, as one edit."""
        window = self._window()
        if window is None:
            return
        if window.scenario_editor.set_orbit(name, orbit):
            show_toast(window, f"{name} has the new orbit. Undo: Ctrl+Z.")
        else:
            show_toast(window, f"Not used: the scenario has no spacecraft {name} now.", kind="warning")

    def open_monte_carlo(self) -> None:
        window = self._window()
        if window is not None:
            window.shell.show_area("scenario")
            window.scenario_editor.page_tree.tree.setCurrentItem(window.scenario_editor.monte_carlo_item)

    def generate(self, key: str) -> None:
        """Press the scenario's generator button ``key``: its dialog opens
        over this area, and the spacecraft made join the scenario as before."""
        window = self._window()
        button = getattr(window.scenario_editor.spacecraft_list, key) if window is not None else None
        if button is not None and button.isEnabled():
            button.click()


def install_orbit_area(window) -> OrbitWorkspace:
    """Build the Orbit area into ``window`` (a ``MainWindow`` whose screens
    are built): the workspace, its rail place and Go command
    (``add_workspace_area``), the pages that move in, the borrowed
    sections, the Results page, and its links to the Scenario area and
    Results. Sets ``window.orbit_workspace``."""
    workspace = OrbitWorkspace(window.lifetime_scroll, window.budget_scroll)
    window.orbit_workspace = workspace
    overview = workspace.overview_page
    overview.set_estimates(window.lifetime_widget.current_lifetime, window.budget_widget.current_delta_v)
    links = workspace.links = _OrbitLinks(window, workspace)
    overview.open_requested.connect(links.open_orbit)
    overview.lifetime_requested.connect(links.open_lifetime)
    overview.delta_v_requested.connect(links.open_delta_v)
    overview.monte_carlo_requested.connect(links.open_monte_carlo)
    workspace.generators_page.generate_requested.connect(links.generate)
    workspace.design_page.orbit_chosen.connect(links.use_orbit)
    workspace.add_spacecraft_requested.connect(links.add_spacecraft)
    editor = window.scenario_editor
    workspace.borrower.set_form_provider(editor.section_form)
    window.shell.area_changed.connect(workspace.borrower.on_area_changed)
    workspace.belts_page.set_time_cursor(window.time_cursor)
    workspace.belts_page.run_requested.connect(window.on_run)
    workspace.coverage_page.run_requested.connect(window.on_run)
    workspace.tle_page.run_requested.connect(window.on_run)
    workspace.knowledge_page.run_requested.connect(window.on_run)
    workspace.belts_page.electrons_requested.connect(links.get_electron_maps)
    results = workspace.results_page
    add_plots_page(window.plots_share, results.plots_page)
    results.events_page.follow(window.event_timeline_widget)
    results.events_page.set_time_cursor(window.time_cursor)
    results.events_page.calculation_requested.connect(window.show_calculation)
    results.events_page.run_requested.connect(window.on_run)
    workspace.relative_motion_button = results.add_link(
        "Open Relative Motion", "Results › Relative Motion: one spacecraft as seen from another", links.open_relative_motion)
    results.add_link("Open 3D View", "Results › 3D View: the orbits around the globe and the ground track on its map",
                     links.open_3d_view)
    workspace.page_shown.connect(links.refresh_results_links)
    links.refresh_results_links()
    workspace.tree.currentItemChanged.connect(window._refresh_breadcrumbs)
    window.add_workspace_area(AREA_ID, workspace)
    try:
        scenario = editor.to_scenario()
    except Exception:  # noqa: BLE001 -- a scenario that does not validate: the table is empty until it does
        scenario = None
    names = [config.name for config in editor.spacecraft_list.to_list()]
    workspace.set_scenario(scenario, len(names), names)
    return workspace
