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
"""The scenario page Environment in C++ (``cpp/pages/environment_page.cpp``,
decision CPP-12) for :class:`propagation_setup_dialog.PropagationSetupDialog`.

:func:`build` gives the form its fields under the names that the form's own
fields have, so the rest of the form works with both."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import QListWidget, QPushButton

from ..engine import atmosphere_tables, spaceweather
from ..schema.scenario import (
    ALBEDO_MAPS, ATMOSPHERE_TABLES, GRAVITY_FIELDS, MAX_CONSTANT_DENSITY_KG_M3, MAX_GRAVITY_DEGREE, SMALL_BODY_CENTRAL_BODIES,
    SUPPORTED_CENTRAL_BODIES, SUPPORTED_INTEGRATORS, GravityConfig, SimSettings, SpaceWeatherConfig,
)
from . import model_choice, native_pages
from .field_text import body_label
from .space_weather_file import NativeSpaceWeatherFile

_SHADOWING = "dynamics.shadowing_bodies"  # the parameter of the project configuration
# the form's attribute: the field of the page (beside the form's _FIELD_WIDGETS)
_NAMED = {
    "enable_harmonics_check": "gravity.central_body_degree?", "polyhedral_gravity_check": "gravity.polyhedral_gravity",
    "albedo_check": "gravity.albedo", "ephemeris_note": "ephemeris note", "_ephemeris_note_row": "ephemeris row",
    "ephemeris_download_button": "ephemeris download", "duration_note": "duration note", "record_note": "record note",
    "task_rate_note": "rates note", "integrator_note": "integrator note", "tolerance_note": "tolerances note",
    "relative_tolerance_edit": "relative tolerance", "absolute_tolerance_edit": "absolute tolerance",
    "atmosphere_table_file_browse_button": "space_weather.atmosphere_table_file browse",
    "local_file_browse_button": "space_weather.local_file_path browse",
    "msfc_browse_button": "space_weather.msfc_file_path browse",
    "force_table": "force model", "force_model_empty": "no force model", "not_modelled_label": "not modelled title"}


def _tables() -> list[dict]:
    """The atmosphere tables, a table of the user's own among them (decision AT-1)."""
    found = []
    for name in ATMOSPHERE_TABLES:
        if name == atmosphere_tables.USER:
            found.append({"name": name, "text": "Your own table (a file)",
                          "tip": "A CSV or text file: altitude [km], density [kg/m^3] and optionally temperature [K] "
                                 "per row."})
            continue
        table = atmosphere_tables.table(name)
        found.append({"name": name, "text": f"{table.title} ({table.bottom_km:g} to {table.top_km:g} km)",
                      "tip": f"{table.source} Made for: {table.conditions}"})
    return found


def _offers() -> dict:
    fields = {body: GRAVITY_FIELDS.get(body, (None, 0)) for body in SUPPORTED_CENTRAL_BODIES + SMALL_BODY_CENTRAL_BODIES}
    return {
        "bodies": [{"name": body, "label": body_label(body), "field": field, "degree": degree,
                    "small": body in SMALL_BODY_CENTRAL_BODIES, "albedo": body in ALBEDO_MAPS,
                    "pulls": body in SUPPORTED_CENTRAL_BODIES} for body, (field, degree) in fields.items()],
        "fields": ", ".join(body_label(body) for body in GRAVITY_FIELDS),
        "fieldDegrees": ", ".join(f"{body_label(body)} {degree} ({name})"
                                  for body, (name, degree) in GRAVITY_FIELDS.items()),
        "highestDegree": MAX_GRAVITY_DEGREE, "longestDays": SimSettings._MAX_DURATION_DAYS,
        "highestDensity": MAX_CONSTANT_DENSITY_KG_M3, "integrators": list(SUPPORTED_INTEGRATORS),
        "atmosphereTables": _tables(), "ownTable": atmosphere_tables.USER, "shadowing": model_choice.offer(_SHADOWING)}


@dataclass
class _Record:
    """The parts of the scenario that the page shows."""

    gravity: GravityConfig
    sim_settings: SimSettings
    space_weather: SpaceWeatherConfig


def build(form, gravity, sim_settings, space_weather) -> native_pages.NativePage | None:
    """The page with the three parts of the scenario, or None: this
    installation has no C++ pages, or a number that no page can take."""
    form.page = page = native_pages.fill(
        form, "scenario.environment", _Record(gravity, sim_settings, space_weather),
        {name: path for path, name in form._FIELD_WIDGETS.items()} | _NAMED, _offers())
    if page is None:
        return None
    form.third_body_list = form.third_body_list.findChild(QListWidget)
    form.not_modelled_list = page.field("not modelled")
    form.shadowing_field = model_choice.NativeModelChoice(page, _SHADOWING)
    form.shadowing_field.edited.connect(lambda _choice: form.configuration_edited.emit())
    form.space_weather_file = NativeSpaceWeatherFile(page)
    show_force_model(form, None, [])
    form.refresh_ephemeris_note()
    form._show_tolerances()
    form._update_step_notes()
    _tell_newest_file(page)
    page.edited.connect(lambda path, _value: _follow(form, path))
    page.asked.connect(lambda what, of: _answer(form, what, of))
    return page


def _tell_newest_file(page) -> None:
    """The file that an empty Local file takes: the one the app fetched last."""
    path = spaceweather.cached_fetch_path() if page.record()["space_weather"]["source"] == "local_file" else None
    page.tell({"newest space-weather file": str(path) if path is not None else None})


def _follow(form, path: str) -> None:
    """The user changed the value at ``path``."""
    if path == "sim_settings.ephemeris":
        form.refresh_ephemeris_note()
    elif path == "space_weather.source":
        _tell_newest_file(form.page)
    elif path.startswith("sim_settings."):
        form._update_step_notes()
        if path == "sim_settings.integrator":
            form._show_tolerances()
    if path.startswith("space_weather.") or path == "sim_settings.duration_days":
        form.space_weather_file.refresh()


def _answer(form, what: str, of) -> None:
    if what == "download":
        form.download_requested.emit(of)
    elif what == "show field":
        form.field_requested.emit(of)
    elif what == "set tolerance":
        form._on_tolerance_edited(of[0])


def show_force_model(form, terms, not_modelled: list[str]) -> None:
    """:meth:`PropagationSetupDialog.set_force_model` on the page."""
    form.page.tell({"force model": None if terms is None else [[*term.row(), term.path] for term in terms],
                    "not modelled": [] if terms is None else list(not_modelled)})
    form.force_table.rows = [] if terms is None else [term.row() for term in terms]
    form.not_modelled_list.notes = form.page.told["not modelled"]
    form.force_go_buttons = [button for button in form.force_table.findChildren(QPushButton) if not button.isHidden()]
