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
"""The spacecraft editor's Thermal model group (3D model tab): the
spacecraft's ``thermal`` section (``schema.thermal.ThermalConfig``) as one
table per kind of record, built on the 3D model (decision T-32).

Each table edits a list of records of one dataclass; a cell holds text and
is read by its column's kind (a number, an optional number, a list of names
"a, b", a range "low, high", JSON). The environment and the solver are
one-row tables. **Generate from the 3D model** fills the tables with a
node per part, its faces and the conductors between parts in contact
(``thermal.generate``); **Conductance** computes the selected conductor's
value from its inputs (``thermal.conductors``). The JSON view edits the
same section. Checked: the spacecraft keeps a thermal model; unchecked:
none.

The tables are the editable model/view grid of the GUI (a
``QAbstractTableModel`` with ``ItemIsEditable``, as Budgets' tables): no grid
lines, numbers right-aligned in tabular figures, each table as tall as its
rows and its columns fitted to the page, so the page never scrolls sideways
(UI audit UI-13). The kinds of record are six tabs that fit the page at
1280 x 720: Nodes, Faces, Couplings (conductors, heat pipes, radiative
links), Heat loads (dissipation, heaters), Cases (the cases and the thermal
Monte Carlo) and Solver (the environment and the solver).

A heading is never cut (UI audit B9): a column is at least as wide as its
heading, which is short, with its unit ("C [J/K]"), and names the field in
full on hover (``_HEADING_TIPS``). A table whose headings do not fit the
page (the conductors and the nodes, with the Inspector open at 1280 px)
scrolls sideways itself; the page never does."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..schema import thermal as thermal_schema
from .data_table import fit_widths
from .field_paths import tag
from .thermal_case_editor import CaseOverridesEditor
from .thermal_mesh_workbench import HEADING_TIPS as MESH_HEADING_TIPS
from .thermal_table_editor import TemperatureTableEditor
from .theme import FIELD_WIDTH, ROW_HEIGHT, SPACE, TOKENS, numeric_font, set_role
from .widgets import ComboBox, EmptyStack, EmptyState, TabWidget, precise_spin

_ABSOLUTE_ZERO_C = -273.15  # [degC]
_MAX_RANGE_C = 2000.0  # [degC] the highest a range picker offers (the schema's plausibility ceiling)

# Column kinds: "s" text, "f" number, "f?" number or blank, "i" whole number, "b" yes/no, "L" names "a, b",
# "R?" a range "low, high" or blank, "R" a range, "J" JSON or blank, "c" a value the solver computes (read-only,
# named "=..."; not a field of the record, TH-06), "H" JSON of a field edited elsewhere (read-only here: a node's
# face sizes, edited on the Mesh tab, MW-04), "D" factors "key=value, ..." or blank, "P" time pairs "s:value, ..."
# or blank, "M" set points by mode "mode=on/off, ..." or blank (R7), "N" element numbers "1-3, 7" (S5). A range is picked with two numbers, a JSON table or a case's
# overrides in their own editor (TH-07).
# A heading is short, with its unit; _HEADING_TIPS names it in full on hover (UI audit B9).
_NODE = (("name", "Name", "s"), ("parts", "Parts", "L"), ("capacitance_j_k", "C [J/K]", "f?"),
         ("mass_kg", "Mass [kg]", "f?"), ("specific_heat_j_kg_k", "cp [J/(kg·K)]", "f?"),
         ("material", "Material", "s"), ("specific_heat_table", "cp(T)", "J"),
         ("=capacitance", "C used [J/K]", "c"), ("operating_c", "Operating [°C]", "R?"),
         ("survival_c", "Survival [°C]", "R?"), ("initial_c", "Initial [°C]", "f?"),
         # The node's mesh (decision TM-01): blank Element [m] keeps the node lumped. Its element type and
         # face sizes (version 6, MW-02/03); the face sizes are edited on the Mesh tab (their column is hidden).
         ("mesh.element_size_m", "Element [m]", "f?"), ("mesh.element_type", "Element type", "s"),
         ("mesh.thickness_m", "Shell t [m]", "f?"), ("mesh.conductivity_w_m_k", "Shell k [W/(m·K)]", "f?"),
         ("mesh.face_sizes_m", "Face sizes", "H"))
_FACE = (("part", "Part", "s"), ("face", "Face", "s"), ("node", "Node", "s"), ("coating", "Coating", "s"),
         ("absorptance", "Absorptance", "f?"), ("emissivity", "Emissivity", "f?"),
         ("mli_effective_emittance", "MLI e*", "f?"), ("=absorptance", "α used", "c"),
         ("=emissivity", "ε used", "c"), ("radiator", "Radiator", "b"), ("area_scale", "Area ×", "f?"))
_CONDUCTOR = (("name", "Name", "s"), ("a", "Node a", "s"), ("b", "Node b", "s"), ("kind", "Kind", "s"),
              ("=conductance", "G used [W/K]", "c"), ("conductance_w_k", "G [W/K]", "f?"), ("material", "Material", "s"),
              ("conductivity_w_m_k", "k [W/(m·K)]", "f?"), ("length_m", "L [m]", "f?"),
              ("section_m2", "A [m²]", "f?"), ("contact_area_m2", "Ac [m²]", "f?"),
              ("contact_coefficient_w_m2_k", "hc [W/(m²·K)]", "f?"),
              ("conductivity_table", "k(T)", "J"))
_HEAT_PIPE = (("name", "Name", "s"), ("a", "Node a", "s"), ("b", "Node b", "s"),
              ("conductance_w_k", "G [W/K]", "f"), ("operating_c", "Operating [°C]", "R"),
              ("off_conductance_w_k", "G off [W/K]", "f"))
# Elements of a meshed node moved to another (version 11, S5); the cut's fingerprint is kept hidden (EE-02).
_ELEMENT_MOVE = (("name", "Name", "s"), ("from_node", "From node", "s"), ("elements", "Elements", "N"),
                 ("node", "To node", "s"), ("cut", "Cut", "s"))
# A named value that sets fields by path (version 9, R12); a study varies it as parameters[<name>].value.
_PARAMETER = (("name", "Name", "s"), ("value", "Value", "f"), ("unit", "Unit", "s"), ("targets", "Sets", "L"))
_LINK = (("name", "Name", "s"), ("a", "Node a", "s"), ("b", "Node b", "s"),
         ("effective_area_m2", "ε·A·F [m²]", "f"))
_DISSIPATION = (("name", "Name", "s"), ("node", "Node", "s"), ("power_w", "Power [W]", "f?"),
                ("source", "Power-budget load", "s"),
                # The power over time (version 8, R7): blank Profile keeps it constant.
                ("profile.kind", "Profile", "s"), ("profile.factors", "Factors", "D"),
                ("profile.table", "Table [s: -]", "P"), ("profile.repeat_s", "Repeat [s]", "f?"))
_SENSOR = (("name", "Sensor", "s"), ("node", "Node", "s"))  # a thermal sensor that reads a node (R14)
_HEATER = (("name", "Name", "s"), ("node", "Node", "s"), ("power_w", "Power [W]", "f"), ("on_c", "On below [°C]", "f"),
           ("off_c", "Off above [°C]", "f"), ("enabled", "Enabled", "b"),
           # Control (version 8, R7): all blank keeps one thermostat on the heater's node.
           ("control.sensor_node", "Thermostat node", "s"), ("control.backup_c", "Backup [°C]", "R?"),
           ("control.failure", "Failure", "s"), ("control.duty", "Duty [-]", "f?"),
           ("control.mode_c", "By mode [°C]", "M"))
_CASE = (("name", "Name", "s"), ("preset", "Preset", "s"), ("epoch_utc", "Epoch (UTC)", "s"),
         ("beta_extreme", "Beta", "s"), ("beta_target_deg", "Beta target [°]", "f?"), ("attitude", "Attitude", "s"),
         ("overrides", "Overrides", "J"))
_ENVIRONMENT = (("solar_flux_w_m2", "Solar flux at 1 AU [W/m²]", "f?"), ("albedo", "Albedo", "f?"),
                ("planet_ir_w_m2", "Planet IR [W/m²]", "f?"), ("albedo_model", "Albedo model", "s"),
                ("age_years", "Mission age [years]", "f?"))
_MONTE_CARLO = (("runs", "Runs", "i"), ("seed", "Seed", "i"), ("case", "Case", "s"),
                ("confidence", "Confidence [-]", "f?"))
_DISPERSION = (("path", "Parameter path", "s"), ("sigma", "σ or half-width", "f"),
               ("distribution", "Distribution", "s"), ("relative", "Relative", "b"))
_MARGINS = (("uncertainty_k", "Uncertainty [K]", "f"), ("acceptance_k", "Acceptance [K]", "f?"),
            ("qualification_k", "Qualification [K]", "f?"))
_RADIATION = (("shading", "Shading", "b"), ("exchange", "Exchange", "b"), ("shading_samples", "Shading rays", "i"),
              ("view_factor_rays", "View-factor rays", "i"), ("planet_shading", "Planet shading", "b"),
              ("arrays", "Arrays", "b"), ("inner_emissivity", "Inner ε", "f?"))
_SOLVER = (("time_step_s", "Time step [s]", "f"), ("start", "Start", "s"), ("tolerance_k", "Tolerance [K]", "f"),
           ("max_orbits", "Max orbits", "i"), ("initial_c", "Initial [°C]", "f?"))
# A heading's full name, on hover (UI audit B9); a heading not listed is its own.
_HEADING_TIPS = {
    "Epoch (UTC)": ("Epoch (UTC): fly this case on its own orbit and attitude pass at this epoch, ISO 8601 "
                    "(blank: the run's orbit and epoch)"),
    "Beta": ("Beta: fly this case at the epoch of the year's highest or lowest |beta| after the run's epoch "
             "(blank: the run's beta)"),
    "Beta target [°]": "Beta target [°]: fly this case at the epoch of the year whose beta angle is nearest this",
    "Attitude": "Attitude: fly this case in this attitude mode (blank: the run's)",
    "Shading": "Shading: lower each face's direct sunlight by the part other parts block, by ray tracing",
    "Exchange": ("Exchange: radiation between the outer faces from ray-traced view factors; a face radiates to "
                 "space only through what it sees of space"),
    "Shading rays": "Shading rays: points per face cast toward the Sun (more: smoother, slower)",
    "View-factor rays": "View-factor rays: rays per face for its view factors (more: less noise, slower)",
    "Planet shading": ("Planet shading: lower each face's albedo and planetary infrared by the part of the planet "
                       "other parts hide, by ray tracing"),
    "Inner ε": ("Inner ε: emissivity of the inner walls of parts that hold others; each part inside exchanges "
                "heat with the wall (empty: none)"),
    "Arrays": ("Arrays: trace the flexible solar arrays without a drive too, at their initial deflection: they "
               "shade, are shaded and exchange heat"),
    "Uncertainty [K]": ("Uncertainty [K]: the uncertainty margin, added to the hottest and taken from the coldest "
                        "computed temperature before they are held against the limits (0: the computed range)"),
    "Acceptance [K]": ("Acceptance [K]: the acceptance margin, which widens the operating range to the acceptance "
                       "range on each side (blank: not shown)"),
    "Qualification [K]": ("Qualification [K]: the qualification margin, which widens the acceptance range to the "
                          "qualification range on each side (blank: not shown)"),
    "Confidence [-]": ("Confidence [-]: the confidence of the upper bound on the probability that a run leaves a "
                       "node's operating or survival range, between 0 and 1 (blank: counts and the estimate only)"),
    "C [J/K]": "C [J/K]: the capacitance (blank: mass × specific heat)",
    "cp [J/(kg·K)]": "cp [J/(kg·K)]: the specific heat",
    "cp(T)": "cp(T): the specific heat by temperature, as JSON [[°C, J/(kg·K)], ...]",
    "Operating [°C]": "Operating [°C]: the operating range, 'lowest, highest'",
    "Survival [°C]": "Survival [°C]: the survival range, 'lowest, highest'",
    "MLI e*": "MLI e*: the effective emittance of a multi-layer insulation blanket on the face",
    "G [W/K]": "G [W/K]: the conductance",
    "k [W/(m·K)]": "k [W/(m·K)]: the material's thermal conductivity",
    "L [m]": "L [m]: the length",
    "A [m²]": "A [m²]: the cross-section",
    "Ac [m²]": "Ac [m²]: the contact area",
    "hc [W/(m²·K)]": "hc [W/(m²·K)]: the contact coefficient",
    "k(T)": "k(T): the conductivity by temperature, as JSON [[°C, W/(m·K)], ...]",
    "G off [W/K]": "G off [W/K]: the conductance outside the operating range",
    "ε·A·F [m²]": "ε·A·F [m²]: the effective area (emittance, area and view factor)",
    "σ or half-width": "σ or half-width: the sigma of a normal distribution, or the half-width of a uniform one",
    "Tolerance [K]": "Tolerance [K]: the periodic tolerance (the change over an orbit that ends the solve)",
    "Element [m]": ("Element [m]: cut the node's parts into elements about this size, each its own temperature "
                    "(blank: one temperature for the whole node, lumped)"),
    "Shell t [m]": ("Shell t [m]: the conducting thickness of the meshed parts' walls (blank: the part's mass over "
                    "its material's density and its area)"),
    "Shell k [W/(m·K)]": ("Shell k [W/(m·K)]: the conductivity of the meshed parts' walls (blank: the material's, "
                          "else aluminium 6061-T6)"),
    "C used [J/K]": ("C used [J/K]: the capacitance the solver uses, computed from the inputs (read-only; its source "
                     "on hover)"),
    "G used [W/K]": ("G used [W/K]: the conductance the solver uses, computed from the inputs of the conductor's kind "
                     "(read-only; its source on hover)"),
    "α used": ("α used: the solar absorptance the solver uses on this entry's faces, MLI included (read-only; its "
               "source on hover)"),
    "ε used": ("ε used: the infrared emissivity the solver uses on this entry's faces, MLI included (read-only; its "
               "source on hover)"),
}

_HEADING_TIPS.update({  # R7
    "Area ×": ("Area ×: the faces' radiating and absorbing area times this, for a radiator sized beyond the 3D "
               "model (blank: 1; the mass does not change)"),
    "Sets": "Sets: the paths the parameter sets, 'faces[radiator].emissivity, ...'",
    "Profile": ("Profile: how the power changes over time: table, eclipse, modes (the flown plan's pointing mode) "
                "or contacts (any ground station's access); blank: constant"),
    "Factors": ("Factors: the power's factor per key, 'key=value, ...': eclipse 'sunlight', 'eclipse'; modes "
                "'sun', 'nadir', 'target', 'station', 'inertial', 'other'; contacts 'contact', 'other' (a key "
                "left out: 1)"),
    "Table [s: -]": "Table [s: -]: the power's factor by time from the run's start, 's:factor, ...', linear between",
    "Repeat [s]": "Repeat [s]: repeat the table every this many seconds (blank: the last factor holds)",
    "Thermostat node": "Thermostat node: the node the thermostat reads (blank: the heater's own)",
    "Backup [°C]": ("Backup [°C]: a second thermostat in series, 'on, off': it opens above off, so a thermostat "
                    "stuck closed cannot overheat the node"),
    "Failure": "Failure: the main thermostat stuck closed (always on) or stuck open (never on), for a failure case",
    "Duty [-]": "Duty [-]: the share of the power delivered while on, as a switched supply averages it (blank: 1)",
    "By mode [°C]": ("By mode [°C]: set points per pointing mode of the flown plan, 'mode=on/off, ...' (other "
                     "modes: On below and Off above)"),
})
_HEADING_TIPS.update(MESH_HEADING_TIPS)  # the Mesh tab's (MW-04)
_HEADING_TIPS["Face sizes"] = "Face sizes: faces with their own element size, as JSON (edited on the Mesh tab)"

# What Add puts in a new row (decision FA-28): a row that validates, with a free name, the first nodes, and a
# value for each number its kind needs. The values are small and plain; the user types the real ones.
_NEW_NAMES = {"nodes": "node", "conductors": "conductor", "heat_pipes": "heat pipe", "radiative_links": "link",
              "dissipations": "dissipation", "heaters": "heater", "cases": "case", "parameters": "parameter",
              "element_moves": "move"}
_NEW_CAPACITANCE_J_K = 1000.0  # [J/K] about 1 kg of aluminium
_NEW_CONDUCTANCE_W_K = 0.1  # [W/K] a bolted joint of a small unit
_NEW_HEAT_PIPE_W_K = 1.0  # [W/K] while operating (the schema's off value and operating range)
_NEW_LINK_M2 = 0.01  # [m^2] effective area
_NEW_PARAMETER = ("environment.albedo", 0.3)  # [-] a path every model has, at a plain albedo
_NEW_HEATER_C = (0.0, 5.0)  # [degC] on below, off above; 0 W until the power is typed
_NEW_DISPERSION_SIGMA = 0.1  # [-] relative, normal
_NEW_DISPERSION_PATHS = ("environment.solar_flux_w_m2", "environment.planet_ir_w_m2")
# A row's noun on its Add and Remove buttons ("Add heat pipe"): a tab holds several tables.
_ROW_NOUNS = {"nodes": "node", "faces": "face", "conductors": "conductor", "heat_pipes": "heat pipe",
              "radiative_links": "radiative link", "dissipations": "dissipation", "heaters": "heater",
              "sensors": "sensor", "cases": "case", "monte_carlo": "dispersion", "parameters": "parameter",
              "element_moves": "element move"}
_ADD_TIPS = {
    "nodes": "Add a node with a free name, no part and a capacitance of 1000 J/K.",
    "faces": "Add a face entry: the first part and face of the 3D model that has none, on the part's node.",
    "conductors": "Add a conductor of kind 'value', 0.1 W/K, between the first two nodes.",
    "heat_pipes": "Add a heat pipe of 1 W/K between the first two nodes.",
    "radiative_links": "Add a radiative link of 0.01 m² between the first two nodes.",
    "dissipations": "Add a dissipation of 0 W on the first node.",
    "heaters": "Add a heater of 0 W on the first node, on below 0 °C and off above 5 °C.",
    "sensors": "Add the first thermal sensor of the spacecraft not yet on a node, on the first node.",
    "cases": "Add a case: a preset not yet used (nominal, hot, cold), else a nominal case with a free name.",
    "monte_carlo": "Add a dispersion of 10 % (normal) of a parameter not yet drawn.",
    "parameters": "Add a parameter with a free name that sets the environment's albedo to 0.3; give it its own "
                  "targets.",
    "element_moves": "Split the node selected above: a new node with its mesh gets element #1; type the numbers "
                     "to move, as the 3D view names them.",
}

#: How Generate from the 3D model makes the nodes: meshed (the default, TM-06) or one per part.

TABLES = (("nodes", "Nodes", thermal_schema.ThermalNodeConfig, _NODE),
          ("faces", "Faces", thermal_schema.ThermalFaceConfig, _FACE),
          ("conductors", "Conductors", thermal_schema.ThermalConductorConfig, _CONDUCTOR),
          ("heat_pipes", "Heat pipes", thermal_schema.ThermalHeatPipeConfig, _HEAT_PIPE),
          ("radiative_links", "Radiative links", thermal_schema.ThermalRadiativeLinkConfig, _LINK),
          ("dissipations", "Dissipation", thermal_schema.ThermalDissipationConfig, _DISSIPATION),
          ("heaters", "Heaters", thermal_schema.ThermalHeaterConfig, _HEATER),
          ("sensors", "Thermal sensors", thermal_schema.ThermalSensorConfig, _SENSOR),
          ("cases", "Cases", thermal_schema.ThermalCaseConfig, _CASE),
          ("parameters", "Parameters", thermal_schema.ThermalParameterConfig, _PARAMETER),
          ("element_moves", "Element moves", thermal_schema.ThermalElementMoveConfig, _ELEMENT_MOVE))
# The tabs (UI audit UI-13): six that fit the page at 1280 x 720, not one per kind of record (ten, cut).
TAB_OF = {"nodes": "Nodes", "faces": "Faces", "conductors": "Couplings", "heat_pipes": "Couplings",
          "radiative_links": "Couplings", "dissipations": "Heat loads", "heaters": "Heat loads", "sensors": "Heat loads", "cases": "Cases",
          "parameters": "Cases", "element_moves": "Mesh",
          "monte_carlo": "Cases", "environment": "Solver", "solver": "Solver", "margins": "Solver",
          "radiation": "Solver"}
TAB_TITLES = ("Nodes", "Mesh", "Faces", "Couplings", "Heat loads", "Cases", "Solver")
_NUMERIC_KINDS = ("f", "f?", "i")
_TIPS = {
    "nodes": "One isothermal node per row: its parts and capacitance (or mass and specific heat). C used is what "
             "the solver takes; double-click cp(T) for a table.",
    "faces": "Optics per face (face blank: every face of the part): a coating, or absorptance and emissivity; MLI e* "
             "adds a blanket; a radiator is reported.",
    "conductors": "Kind 'value' (a conductance), 'material' (k·A/L) or 'contact' (area × coefficient). Select a row "
                  "to give its inputs below; G used is what the solver takes.",
    "heat_pipes": "High conductance within its operating range, the small one outside it.",
    "radiative_links": "An optional radiative exchange between two nodes (effective area, view factor included).",
    "dissipations": "Heat a node dissipates: a power, a power-budget load by name, or a wheel motor's heat "
                    "(wheel:<name>). A Profile changes the power over time.",
    "sensors": "A thermal sensor of the spacecraft that reads a node: Solve reports the node beside the sensor's own "
               "reading in the run.",
    "heaters": "Thermostatic heaters: on below 'on', off above 'off'; Solve sizes them for the cold case. "
               "Control columns: a backup, a failure, a duty, set points by mode.",
    "parameters": "Named values: each sets the fields in Sets to its value. A case, a study or a goal seek "
                  "varies it as parameters[<name>].value.",
    "element_moves": "Elements of a meshed node moved to another, by their numbers in the 3D view (bus #12). "
                     "After a new cut, check the numbers.",
    "cases": "Cases with a preset (nominal, hot, cold) and overrides: select a case to edit its overrides below. "
             "None: nominal, hot and cold.",
}


def _field(record, name: str):
    """``record``'s field ``name``; a dotted name reads a nested record
    ("mesh.element_size_m": None without a mesh)."""
    for part in name.split("."):
        record = getattr(record, part, None) if record is not None else None
    return record


# The nested records a dotted column fills, and the field without which there is none.
_NESTED = {"mesh": (thermal_schema.ThermalMeshConfig, "element_size_m"),
           "profile": (thermal_schema.ThermalProfileConfig, "kind"),
           "control": (thermal_schema.ThermalHeaterControlConfig, None)}  # None: any field given makes one
_NESTED_KEY_NEEDED = {"mesh": "give the element size too, or leave the cell blank (the node is lumped)",
                      "profile": "choose a Profile too, or leave the cell blank (the power is constant)"}


def _nested(values: dict, where: str) -> dict:
    """``values`` with its dotted names ("mesh.thickness_m") made into
    their nested record: none when its key field (Element [m]) is blank,
    refused when another of its fields is given without it."""
    out = {name: value for name, value in values.items() if "." not in name}
    for prefix, (cls, key) in _NESTED.items():
        fields = {name.split(".", 1)[1]: value for name, value in values.items() if name.startswith(prefix + ".")}
        if not fields:
            continue
        fields = {name: value for name, value in fields.items() if value not in (None, "")}  # blank: the default
        if key is None:
            out[prefix] = cls(**fields) if fields else None
            continue
        if fields.get(key) is None:
            defaults = {f.name: f.default for f in dataclasses.fields(cls)}
            given = [name for name, value in fields.items() if value != defaults.get(name)]  # "quad" is no choice
            if given:
                raise ValueError(f"thermal.{where}.{prefix}.{given[0]}: " + _NESTED_KEY_NEEDED[prefix])
            out[prefix] = None
        else:
            out[prefix] = cls(**fields)
    return out


def _text(value, kind: str) -> str:
    if value is None or kind == "c":
        return ""
    if kind == "b":
        return "yes" if value else "no"
    if kind in ("L", "R", "R?"):
        return ", ".join(_number(v) for v in value)
    if kind == "N":
        return _ranges(value)
    if kind in ("J", "H"):
        return "" if value in ({}, []) else json.dumps(value)
    if kind == "D":
        return ", ".join(f"{k}={_number(v)}" for k, v in value.items())
    if kind == "P":
        return ", ".join(f"{_number(t)}:{_number(v)}" for t, v in value)
    if kind == "M":
        return ", ".join(f"{k}={_number(pair[0])}/{_number(pair[1])}" for k, pair in value.items())
    return _number(value)


def _number(value) -> str:
    """Floats as the shortest text that reads back the same (an edit
    round-trips every value exactly)."""
    if isinstance(value, float):
        return repr(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    return str(value)


def _read(text: str, kind: str, where: str):
    text = text.strip()
    try:
        if kind == "s":
            return text
        if kind == "b":
            if text.lower() in ("yes", "true", "1", "on"):
                return True
            if text.lower() in ("", "no", "false", "0", "off"):
                return False
            raise ValueError(f"'{text}' is not yes or no")
        if kind == "L":
            return [name.strip() for name in text.split(",") if name.strip()]
        if kind == "N":
            return _numbers(text)
        if kind in ("J", "H"):
            return json.loads(text) if text else None
        if kind in ("D", "P", "M"):
            return _pairs(text, kind) if text else None
        if not text:
            if kind.endswith("?"):
                return None
            raise ValueError("a value is needed")
        if kind == "i":
            return int(text)
        if kind in ("R", "R?"):
            values = [float(v) for v in text.split(",")]
            if len(values) != 2:
                raise ValueError("give 'lowest, highest'")
            return values
        return float(text)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"thermal.{where}: {exc}") from exc


def _ranges(numbers) -> str:
    """Element numbers as runs: [1, 2, 3, 7] -> "1-3, 7" (S5)."""
    out, numbers = [], sorted(int(k) for k in numbers)
    k = 0
    while k < len(numbers):
        end = k
        while end + 1 < len(numbers) and numbers[end + 1] == numbers[end] + 1:
            end += 1
        out.append(str(numbers[k]) if end == k else f"{numbers[k]}-{numbers[end]}")
        k = end + 1
    return ", ".join(out)


def _numbers(text: str) -> list[int]:
    """"1-3, 7" (or "#1-#3") -> [1, 2, 3, 7]: an "N" cell read (S5)."""
    found = []
    for item in text.replace("#", "").split(","):
        item = item.strip()
        if not item:
            continue
        low, dash, high = item.partition("-")
        if dash:
            first, last = int(low), int(high)
            if last < first or last - first > 100000:
                raise ValueError(f"'{item}' is not a run 'first-last'")
            found += list(range(first, last + 1))
        else:
            found.append(int(item))
    return found


def _pairs(text: str, kind: str):
    """A "D" ("key=value, ..."), "P" ("s:value, ...") or "M"
    ("mode=on/off, ...") cell read (R7)."""
    items = [item.strip() for item in text.split(",") if item.strip()]
    if kind == "P":
        rows = []
        for item in items:
            time, sep, value = item.partition(":")
            if not sep:
                raise ValueError(f"'{item}' is not 'time:factor'")
            rows.append([float(time), float(value)])
        return rows
    out = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            raise ValueError(f"'{item}' is not 'key=value'")
        if kind == "M":
            on, slash, off = value.partition("/")
            if not slash:
                raise ValueError(f"'{item}' is not 'mode=on/off'")
            out[key.strip()] = [float(on), float(off)]
        else:
            out[key.strip()] = float(value)
    return out


def _note(text: str) -> QLabel:
    label = set_role(QLabel(text), tone="secondary")
    label.setWordWrap(True)
    return label


class RecordModel(QAbstractTableModel):
    """The cells of a :class:`RecordTable`: one row of text per record,
    edited in place (``ItemIsEditable``) and read by the column's kind. A
    computed column (kind "c") holds the value the solver uses, set by
    :meth:`set_computed`, read-only, its source on hover (TH-06).
    ``edited`` tells of a change the user made (a cell, a row added or
    removed, new records), never of a computed value."""

    edited = Signal()

    def __init__(self, columns, parent=None) -> None:
        super().__init__(parent)
        self.columns = columns
        self.rows: list[list[str]] = []
        self.computed: dict[tuple[int, int], tuple[str, str]] = {}  # (row, column) -> (text, its source)
        self._numeric_font = numeric_font()

    def rowCount(self, parent=None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def columnCount(self, parent=None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        kind = self.columns[index.column()][2]
        if kind == "c":
            return self._computed_data(index, role)
        text = self.rows[index.row()][index.column()]
        numeric = kind in _NUMERIC_KINDS
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return text
        if role == Qt.ItemDataRole.ToolTipRole:
            return text or None  # the whole value when the column is narrow
        if numeric and role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if numeric and role == Qt.ItemDataRole.FontRole:
            return self._numeric_font
        return None

    def _computed_data(self, index, role):
        """A computed cell: its value, right-aligned in tabular figures, in the secondary tone (it is read,
        not typed), and its source on hover."""
        text, source = self.computed.get((index.row(), index.column()), ("", ""))
        if role == Qt.ItemDataRole.DisplayRole:
            return text
        if role == Qt.ItemDataRole.ToolTipRole:
            return source or None
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.FontRole:
            return self._numeric_font
        if role == Qt.ItemDataRole.ForegroundRole:
            return QColor(TOKENS["text.secondary"])  # looked up when drawn: it follows a theme change
        return None

    def set_computed(self, name: str, values: list[tuple[str, str]]) -> None:
        """Computed column ``name``: ``(text, source)`` per row."""
        column = next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)
        for row in range(len(self.rows)):
            self.computed[(row, column)] = values[row] if row < len(values) else ("", "")
        if self.rows:
            self.dataChanged.emit(self.index(0, column), self.index(len(self.rows) - 1, column))

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802 -- Qt API name
        if orientation != Qt.Orientation.Horizontal or not 0 <= section < len(self.columns):
            return None
        _name, label, kind = self.columns[section]
        if role == Qt.ItemDataRole.DisplayRole:
            return label
        if role == Qt.ItemDataRole.ToolTipRole:
            return _HEADING_TIPS.get(label, label)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int((Qt.AlignmentFlag.AlignRight if kind in (*_NUMERIC_KINDS, "c") else Qt.AlignmentFlag.AlignLeft)
                       | Qt.AlignmentFlag.AlignVCenter)
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        if self.columns[index.column()][2] in ("c", "H"):  # the solver's value, or JSON edited elsewhere
            return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:  # noqa: N802 -- Qt API name
        if not index.isValid() or role != Qt.ItemDataRole.EditRole or self.columns[index.column()][2] == "c":
            return False
        text = "" if value is None else str(value)
        if self.rows[index.row()][index.column()] == text:
            return False
        self.rows[index.row()][index.column()] = text
        self.dataChanged.emit(index, index)
        self.edited.emit()
        return True

    def set_rows(self, rows: list[list[str]]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.computed = {}
        self.endResetModel()
        self.edited.emit()

    def append(self, row: list[str]) -> None:
        self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows))
        self.rows.append(row)
        self.endInsertRows()
        self.edited.emit()

    def remove(self, row: int) -> None:
        self.beginRemoveRows(QModelIndex(), row, row)
        del self.rows[row]
        self.computed = {(r - (r > row), c): v for (r, c), v in self.computed.items() if r != row}
        self.endRemoveRows()
        self.edited.emit()


class _ChoiceDelegate(QStyledItemDelegate):
    """A cell with known values (a kind, a node, a material, yes or no): its editor offers them, and
    still takes a name typed (FA-25: a choice field offers its values; the cells were free text)."""

    def __init__(self, choices: Callable[[int], list], parent=None) -> None:
        super().__init__(parent)
        self._choices = choices  # row -> the values offered

    def createEditor(self, parent, option, index):  # noqa: N802 -- Qt API name
        combo = ComboBox(parent)
        combo.setEditable(True)
        combo.addItems([str(value) for value in self._choices(index.row())])
        return combo

    def setEditorData(self, editor, index) -> None:  # noqa: N802 -- Qt API name
        text = str(index.data(Qt.ItemDataRole.EditRole) or "")
        found = editor.findText(text)
        if found >= 0:
            editor.setCurrentIndex(found)
        else:
            editor.setEditText(text)

    def setModelData(self, editor, model, index) -> None:  # noqa: N802 -- Qt API name
        model.setData(index, editor.currentText())


class _RangeEditor(QWidget):
    """A range as two numbers, lowest and highest [°C] (TH-07: it was
    typed "low, high"). A highest below the lowest is marked as out of
    range (the field's minimum follows the lowest; a value is never changed
    silently, HF-04); an optional range has a box that sets it, unchecked
    for none."""

    def __init__(self, optional: bool, parent=None) -> None:
        super().__init__(parent)
        self.setAutoFillBackground(True)  # drawn over the cell's text
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE["xs"])
        self.set_box = QCheckBox() if optional else None
        if self.set_box is not None:
            self.set_box.setToolTip("Checked: the node has this range; unchecked: none.")
            row.addWidget(self.set_box)
        self.low = precise_spin(_ABSOLUTE_ZERO_C, _MAX_RANGE_C, 0.0, decimals=0, suffix="degC")
        self.high = precise_spin(_ABSOLUTE_ZERO_C, _MAX_RANGE_C, 0.0, decimals=0, suffix="degC")
        self.low.setToolTip("The lowest temperature of the range")
        self.high.setToolTip("The highest temperature of the range (above the lowest)")
        self.low.valueChanged.connect(lambda value: self.high.setMinimum(value))
        row.addWidget(self.low)
        row.addWidget(QLabel("to"))
        row.addWidget(self.high)
        if self.set_box is not None:
            self.set_box.toggled.connect(self.low.setEnabled)
            self.set_box.toggled.connect(self.high.setEnabled)

    def set_text(self, text: str) -> None:
        """Show the range of a cell's text ("-30, 50"; blank: none, or 0 to 0 °C)."""
        try:
            low, high = (float(v) for v in text.split(","))
        except ValueError:
            low = high = None
        if self.set_box is not None:
            self.set_box.setChecked(low is not None)
            self.low.setEnabled(low is not None)
            self.high.setEnabled(low is not None)
        self.high.setMinimum(_ABSOLUTE_ZERO_C)
        self.low.setValue(low if low is not None else 0.0)
        self.high.setValue(high if high is not None else 0.0)
        self.high.setMinimum(self.low.value())

    def text(self) -> str:
        """The cell's text: "lowest, highest", or blank for none."""
        if self.set_box is not None and not self.set_box.isChecked():
            return ""
        return f"{_number(self.low.value())}, {_number(self.high.value())}"


class _RangeDelegate(QStyledItemDelegate):
    """A range cell is edited with :class:`_RangeEditor`, as wide as it needs."""

    def __init__(self, optional: bool, parent=None) -> None:
        super().__init__(parent)
        self._optional = optional

    def createEditor(self, parent, option, index):  # noqa: N802 -- Qt API name
        return _RangeEditor(self._optional, parent)

    def setEditorData(self, editor, index) -> None:  # noqa: N802 -- Qt API name
        editor.set_text(str(index.data(Qt.ItemDataRole.EditRole) or ""))

    def setModelData(self, editor, model, index) -> None:  # noqa: N802 -- Qt API name
        model.setData(index, editor.text())

    def updateEditorGeometry(self, editor, option, index) -> None:  # noqa: N802 -- Qt API name
        rect = option.rect
        rect.setWidth(max(rect.width(), editor.sizeHint().width()))
        editor.setGeometry(rect)


class RecordTable(QTableView):
    """A list of records of one dataclass, a row each, edited in place.
    Its columns share the page's width (a long value elided, whole on
    hover; UI audit UI-13); a column is never narrower than its heading
    (UI audit B9), so a table whose headings do not fit the page scrolls
    sideways itself."""

    _COLUMN_MAX_PX = 15 * SPACE["lg"]  # [px] the widest a column starts, before it is fitted to the page
    _COLUMN_MIN_PX = SPACE["xxl"] + SPACE["sm"]  # [px] the narrowest a column is fitted to

    #: A cell edited in its own editor (a JSON table, a case's overrides; TH-07): (row, column).
    dialog_requested = Signal(int, int)
    _DIALOG_TRIGGERS = (QAbstractItemView.EditTrigger.DoubleClicked, QAbstractItemView.EditTrigger.EditKeyPressed,
                        QAbstractItemView.EditTrigger.SelectedClicked)

    def __init__(self, cls, columns, records=(), fixed_rows: bool = False, parent=None):
        super().__init__(parent)
        self.cls, self.columns, self.fixed_rows = cls, columns, fixed_rows
        self.model_ = RecordModel(columns, self)
        self.setModel(self.model_)
        self.setShowGrid(False)  # surfaces, not lines
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
                             | QAbstractItemView.EditTrigger.AnyKeyPressed
                             | QAbstractItemView.EditTrigger.SelectedClicked)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)  # only when its headings do not fit
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # as tall as its rows
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setTextElideMode(Qt.TextElideMode.ElideRight)
        for signal in (self.model_.modelReset, self.model_.rowsInserted, self.model_.rowsRemoved,
                       self.model_.dataChanged):
            signal.connect(self._fit)
        self._delegates: list = []  # kept: a view does not own its delegates
        for column, (name, _label, kind) in enumerate(columns):
            if kind == "b":
                self.set_choices(name, lambda _row: ["yes", "no"])
            elif kind in ("R", "R?"):  # two numbers, not "low, high" typed (TH-07)
                delegate = _RangeDelegate(kind == "R?", self)
                self._delegates.append(delegate)
                self.setItemDelegateForColumn(column, delegate)
        self.set_records(records)

    def edit(self, index, trigger=None, event=None):  # noqa: D102 -- Qt API (both overloads)
        """A JSON cell opens its own editor (``dialog_requested``), never a line of JSON (TH-07)."""
        if trigger is None:
            return super().edit(index)
        if index.isValid() and self.columns[index.column()][2] == "J":
            if trigger in self._DIALOG_TRIGGERS:
                self.dialog_requested.emit(index.row(), index.column())
            return False
        return super().edit(index, trigger, event)

    def set_choices(self, name: str, choices: Callable[[int], list]) -> None:
        """The cells of column ``name`` offer ``choices(row)``."""
        column = next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)
        delegate = _ChoiceDelegate(choices, self)
        self._delegates.append(delegate)
        self.setItemDelegateForColumn(column, delegate)

    def column_texts(self, name: str) -> list[str]:
        """The texts of column ``name``, row by row."""
        column = next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)
        return [row[column] for row in self.model_.rows]

    # -- the records ------------------------------------------------------------------------------
    def set_records(self, records) -> None:
        self.model_.set_rows([self._texts(record) for record in records])

    def add_record(self, record=None) -> None:
        self.model_.append(self._texts(record))

    def _texts(self, record) -> list[str]:
        return [_text(_field(record, name) if record is not None and kind != "c" else None, kind)
                for name, _label, kind in self.columns]

    def records(self, where: str) -> list:
        return [self.record(row, where) for row in range(self.row_count())]

    def record(self, row: int, where: str):
        """The record of row ``row``. A cell that does not read is refused
        with its place (``thermal.nodes[1].mass_kg``)."""
        values = {}
        for (name, _label, kind), text in zip(self.columns, self.model_.rows[row]):
            if kind == "c":  # the solver's value, not a field
                continue
            value = _read(text, kind, f"{where}[{row}].{name}")
            if value is not None or kind.endswith("?"):  # blank JSON: the field's default
                values[name] = value
        try:
            return self.cls(**_nested(values, f"{where}[{row}]"))
        except TypeError as exc:
            raise ValueError(f"thermal.{where}[{row}]: {exc}") from exc

    def column(self, name: str) -> int:
        """The index of column ``name``."""
        return next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)

    # -- cells and rows, for the group and for tests -----------------------------------------
    def row_count(self) -> int:
        return self.model_.rowCount()

    def cell(self, row: int, column: int) -> str:
        return self.model_.rows[row][column]

    def set_cell(self, row: int, column: int, text: str) -> None:
        """Set a cell as an edit in it does."""
        self.model_.setData(self.model_.index(row, column), text)

    def current_row(self) -> int:
        """The selected row, else the row of the current cell, or -1. A header that moves the current
        cell clears the selection: Remove then takes the current row (FA-28)."""
        rows = self.selectionModel().selectedRows()
        if rows:
            return rows[0].row()
        current = self.currentIndex()
        return current.row() if current.isValid() else -1

    def set_current_row(self, row: int) -> None:
        self.selectRow(row)

    def remove_current(self) -> None:
        """Remove the selected row, if there is one."""
        row = self.current_row()
        if row >= 0:
            self.model_.remove(row)

    # -- its size ---------------------------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._fit()

    def _widths(self, column: int) -> tuple[int, int]:
        """[px] what column ``column`` needs for its heading (the floor it
        is never narrower than), and for its widest cell too."""
        padding = 2 * SPACE["md"]
        # The heading's own size, as the style draws it (the style sheet's font and padding, the header's margins).
        heading = max(self.horizontalHeader().sectionSizeHint(column), self._COLUMN_MIN_PX)
        texts = [str(self.model_.data(self.model_.index(row, column)) or "") for row in range(self.row_count())]
        cells = max([self.fontMetrics().horizontalAdvance(text) for text in texts] + [0]) + padding
        return heading, max(heading, min(cells, self._COLUMN_MAX_PX))

    def _fit(self, *_args) -> None:
        """The columns fitted to the page's width (``data_table.fit_widths``):
        each as wide as its heading and cells need when they all fit (the
        last takes what is left); else the longest values are elided
        (whole on hover); a heading is never cut, so a table whose headings
        do not fit scrolls sideways, every value whole. The height follows
        the rows, and the scroll bar when it shows."""
        room = self.viewport().width()
        shown = [c for c in range(len(self.columns)) if not self.isColumnHidden(c)]
        if room > 0 and shown:
            pairs = [self._widths(c) for c in shown]
            widths = fit_widths([w for _h, w in pairs], [h for h, _w in pairs], room)
            for column, width in zip(shown, widths, strict=True):
                self.setColumnWidth(column, max(1, width))
        header = self.horizontalHeader()
        height = header.sizeHint().height() + self.model_.rowCount() * ROW_HEIGHT + 2 * self.frameWidth()
        if room > 0 and header.length() > room:
            height += self.horizontalScrollBar().sizeHint().height()
        self.setFixedHeight(height)


# -- the values the solver uses (TH-06) ---------------------------------------------------------

_COMPUTE_DELAY_MS = 150  # [ms] after the last edit, the computed columns are filled again
_GEOMETRY_CACHE: dict = {}  # (model, base folder, arrays) as text -> thermal.geometry.Geometry
_GEOMETRY_CACHE_SIZE = 4
_NONE = "—"  # a computed cell without a value (its reason on hover)


def _shown(value: float) -> str:
    """A computed value as the table shows it: 4 significant figures, whole numbers from 1000 on."""
    return f"{value:.0f}" if abs(value) >= 1000.0 else f"{value:.4g}"


def _geometry(spacecraft, base_dir):
    """The thermal geometry of ``spacecraft``'s 3D model, built once per model (``thermal.geometry.build``)."""
    from ..thermal import geometry

    arrays = list(getattr(spacecraft, "solar_arrays", None) or [])
    key = (repr(spacecraft.model), str(base_dir), repr(arrays))
    if key not in _GEOMETRY_CACHE:
        while len(_GEOMETRY_CACHE) >= _GEOMETRY_CACHE_SIZE:
            del _GEOMETRY_CACHE[next(iter(_GEOMETRY_CACHE))]
        _GEOMETRY_CACHE[key] = geometry.build(spacecraft.model, base_dir, arrays=arrays)
    return _GEOMETRY_CACHE[key]


def _capacitances(nodes: list, parts: dict, materials, name: str, model) -> list[tuple[str, str]]:
    from ..thermal import network

    out = []
    for node in nodes:
        if isinstance(node, str):
            out.append((_NONE, node))
            continue
        missing = [part for part in node.parts if part not in parts]
        if node.specific_heat_table is not None and not _is_table(node.specific_heat_table):
            out.append((_NONE, "cp(T) is not a table [[°C, J/(kg·K)], ...]: edit it under the table."))
            continue
        try:
            value, how, _table = network.node_capacitance(node, parts, materials, name)
        except network.ThermalModelError as exc:
            why = str(exc).removeprefix(f"{name}: ")
            if model is None and node.parts:
                why += ". There is no 3D model to take the parts' masses from."
            out.append((_NONE, why + _missing_parts(missing)))
            continue
        out.append((_shown(value), f"{_shown(value)} J/K: {how}" + _missing_parts(missing)))
    return out


def _is_table(value) -> bool:
    """Whether ``value`` has the shape of a temperature table, [[°C, value], ...] of numbers (the schema checks
    the rest), so that the computation can read it."""
    return isinstance(value, list) and bool(value) and all(
        isinstance(row, list) and len(row) == 2
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in row) for row in value)


def _missing_parts(missing: list[str]) -> str:
    """The hover's note on a node's parts that the editor does not find."""
    from ..thermal.geometry import ARRAY_PREFIX

    if not missing:
        return ""
    arrays = [part for part in missing if part.startswith(ARRAY_PREFIX)]
    note = f". Not in the 3D model here, so not counted: {', '.join(missing)}"
    if arrays:
        note += " (a flexible solar array's panel is counted when the model is solved)"
    return note


def _conductances(items: list, materials) -> list[tuple[str, str]]:
    from ..thermal import conductors

    out = []
    for item in items:
        if isinstance(item, str):
            out.append((_NONE, item))
            continue
        if item.conductivity_table is not None and not _is_table(item.conductivity_table):
            out.append((_NONE, "k(T) is not a table [[°C, W/(m·K)], ...]: edit it in the form under the table."))
            continue
        try:
            value = conductors.conductance(item, materials)
        except (conductors.ConductorError, TypeError, ValueError) as exc:
            why = str(exc) if isinstance(exc, conductors.ConductorError) else (
                f"Kind '{item.kind}' needs its inputs: select the row and give them below the table.")
            out.append((_NONE, why))
            continue
        tip = f"{_shown(value.value_w_k)} W/K: {value.how}"
        if item.kind == "material" and item.conductivity_table:
            tip += ". The solve reads k(T) at the mean temperature of the two nodes."
        out.append((_shown(value.value_w_k), tip))
    return out


def _range(values: list[float]) -> str:
    low, high = min(values), max(values)
    return _shown(low) if _shown(low) == _shown(high) else f"{_shown(low)}–{_shown(high)}"


def _optics(spacecraft, faces: list, nodes: list, parts: dict, materials, base_dir) -> list[tuple]:
    """``(α text, ε text, source)`` per face entry: over the 3D model's faces
    that take their optics from it, as ``thermal.network.build`` does."""
    from ..thermal import network

    if spacecraft is None or getattr(spacecraft, "model", None) is None:
        return [(_NONE, _NONE, item if isinstance(item, str) else "No 3D model: an entry's faces are the 3D "
                 "model's.") for item in faces]
    try:
        geometry = _geometry(spacecraft, base_dir)
    except (ValueError, OSError, LookupError) as exc:
        return [(_NONE, _NONE, f"The 3D model's faces cannot be built: {exc}")] * len(faces)
    entries = {item.name: item for item in faces if not isinstance(item, str)}
    owner = {part: node.name for node in nodes if not isinstance(node, str) for part in node.parts}
    found: dict[str, list] = {}
    for facet in geometry.facets:
        entry = network._face_entry(entries, facet.part, facet.face, facet.group)
        if entry is not None and (entry.node or owner.get(facet.part)):  # a face in no node is left out
            found.setdefault(entry.name, []).append(network.facet_optics(entry, facet, parts, spacecraft.model,
                                                                         materials))
    out = []
    for item in faces:
        if isinstance(item, str):
            out.append((_NONE, _NONE, item))
        elif entries[item.name] is not item:
            out.append((_NONE, _NONE, f"Another entry for {item.name} is used instead (the last one)."))
        elif not found.get(item.name):
            out.append((_NONE, _NONE, "No outer face of the 3D model takes its optics from this entry: an inner "
                        "or covered part, no such face, a more specific entry for each face, or no node."))
        else:
            used = found[item.name]
            if any(a is None or e is None for a, e, _source in used):
                out.append(("missing", "missing", "No absorptance or emissivity on some faces: give a coating or "
                            "values here, or a material in the 3D model."))
                continue
            sources = sorted({source for _a, _e, source in used})
            tip = f"From {'; '.join(sources)}, on {len(used)} face{'s' if len(used) != 1 else ''}."
            out.append((_range([a for a, _e, _s in used]), _range([e for _a, e, _s in used]), tip))
    return out


def solver_values(spacecraft, nodes: list, faces: list, conductors_: list, base_dir=None,
                  age_years: float | None = None) -> dict:
    """The values the solver uses for each row of the node, face and
    conductor tables (TH-06): ``{"=capacitance": [(text, source), ...],
    "=absorptance": ..., "=emissivity": ..., "=conductance": ...}``. A row
    is its record, or the text of why it does not read (shown on hover).
    The values come from ``thermal.network`` and ``thermal.conductors``,
    so they are the solver's own; a cp(T) node shows C at 20 °C and a k(T)
    conductor G at the table's first temperature, as the network does. The
    optics are those at mission age ``age_years`` (the environment's, R10).
    """
    from ..thermal import geometry, library

    model = getattr(spacecraft, "model", None)
    materials = library.aged(list(model.materials) if model is not None else [], age_years)
    parts = {p.name: p for p in model.parts} if model is not None else {}
    if spacecraft is not None:
        parts.update({p.name: p for p in geometry.array_parts(spacecraft)})
    name = getattr(spacecraft, "name", "") or ""
    optics = _optics(spacecraft, faces, nodes, parts, materials, base_dir)
    return {"=capacitance": _capacitances(nodes, parts, materials, name, model),
            "=absorptance": [(a, source) for a, _e, source in optics],
            "=emissivity": [(e, source) for _a, e, source in optics],
            "=conductance": _conductances(conductors_, materials)}


# -- a conductor's inputs, by its kind (TH-07) ---------------------------------------------------

#: The inputs of each kind of conductor: (field, label, tip). The table shows the kind and the conductance used;
#: the form below it shows only the selected conductor's inputs (the table had 12 columns, most of them empty).
CONDUCTOR_INPUTS = {
    "value": (("conductance_w_k", "G [W/K]", "The conductance"),),
    "material": (("material", "Material", "A material of the library or the 3D model (its conductivity)"),
                 ("conductivity_w_m_k", "k [W/(m·K)]", "The conductivity; blank: the material's"),
                 ("length_m", "L [m]", "The length of the path"),
                 ("section_m2", "A [m²]", "The cross-section of the path"),
                 ("conductivity_table", "k(T)", "The conductivity by temperature; it replaces k")),
    "contact": (("contact_area_m2", "Ac [m²]", "The contact area"),
                ("contact_coefficient_w_m2_k", "hc [W/(m²·K)]",
                 "The contact coefficient (a bare bolted joint: about 136 W/(m²·K))")),
}
_KIND_NOTES = {"value": "G is given.", "material": "G = k·A/L.", "contact": "G = Ac·hc."}


class ConductorForm(QWidget):
    """The inputs of the conductor selected in ``table``, only those of its
    kind (TH-07). Each field writes its cell as an edit in the table does;
    the table hides these columns."""

    def __init__(self, table: RecordTable, materials: Callable[[], list], open_editor: Callable, parent=None):
        super().__init__(parent)
        self.table = table
        self._materials = materials
        self._open_editor = open_editor
        self._row = -1
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.title = set_role(QLabel(""), role="heading")
        layout.addWidget(self.title)
        self.note = _note("")
        layout.addWidget(self.note)
        self.pages = QStackedWidget()
        self.fields: dict[str, QWidget] = {}
        self.kind_pages: dict[str, QWidget] = {}
        for kind, inputs in CONDUCTOR_INPUTS.items():
            page = QWidget()
            form = QFormLayout(page)
            form.setContentsMargins(0, 0, 0, 0)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)  # fields beside labels
            for name, label, tip in inputs:
                form.addRow(label, self._field(name, tip))
            self.pages.addWidget(page)
            self.kind_pages[kind] = page
        self.unknown = _note("")
        self.pages.addWidget(self.unknown)
        layout.addWidget(self.pages)
        for name, _label, _kind in table.columns:
            if any(name == field for inputs in CONDUCTOR_INPUTS.values() for field, _l, _t in inputs):
                table.setColumnHidden(table.column(name), True)
        table.selectionModel().currentRowChanged.connect(lambda _current, _previous: self.load())
        table.selectionModel().selectionChanged.connect(lambda *_args: self.load())
        table.model_.edited.connect(self.load)
        self.load()

    def _field(self, name: str, tip: str) -> QWidget:
        if name == "conductivity_table":
            button = QPushButton("")
            button.setToolTip(tip)
            button.setFixedWidth(FIELD_WIDTH["number"])
            button.clicked.connect(lambda: self._open_editor("conductors", self._row, self.table.column(name)))
            self.fields[name] = button
            return button
        if name == "material":
            combo = ComboBox()
            combo.setEditable(True)
            combo.setToolTip(tip)
            combo.setFixedWidth(FIELD_WIDTH["choice"])
            combo.lineEdit().editingFinished.connect(lambda: self._write(name, combo.currentText()))
            combo.activated.connect(lambda _index: self._write(name, combo.currentText()))
            self.fields[name] = combo
            return combo
        edit = QLineEdit()
        edit.setToolTip(tip)
        edit.setFixedWidth(FIELD_WIDTH["number"])
        edit.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        edit.setFont(numeric_font())
        edit.editingFinished.connect(lambda: self._write(name, edit.text()))
        self.fields[name] = edit
        return edit

    def _write(self, name: str, text: str) -> None:
        if 0 <= self._row < self.table.row_count():
            self.table.set_cell(self._row, self.table.column(name), text.strip())

    def load(self) -> None:
        """Show the selected conductor's inputs (none selected: the form hides)."""
        row = self.table.current_row()
        self._row = row
        if not 0 <= row < self.table.row_count():
            self.hide()
            return
        self.show()
        name = self.table.cell(row, self.table.column("name"))
        kind = self.table.cell(row, self.table.column("kind"))
        self.title.setText(f"Conductor {name}" if name else f"Conductor {row + 1}")
        if kind not in CONDUCTOR_INPUTS:
            self.note.setText("")
            self.unknown.setText(f"Kind '{kind}' is not one of {', '.join(CONDUCTOR_INPUTS)}: choose one in the "
                                 "table's Kind column.")
            self.pages.setCurrentWidget(self.unknown)
            return
        self.note.setText(f"Kind '{kind}': {_KIND_NOTES[kind]}")
        self.pages.setCurrentWidget(self.kind_pages[kind])
        for field, widget in self.fields.items():
            text = self.table.cell(row, self.table.column(field))
            if isinstance(widget, QPushButton):
                widget.setText(_table_summary(text))
            elif isinstance(widget, ComboBox):
                widget.blockSignals(True)
                widget.clear()
                widget.addItems(self._materials())
                widget.setEditText(text)
                widget.blockSignals(False)
            elif widget.text() != text:
                widget.setText(text)


def _table_summary(text: str) -> str:
    """A JSON table cell's button text: "Edit k(T): 3 rows" or "Add k(T)"."""
    try:
        rows = json.loads(text) if text else None
    except json.JSONDecodeError:
        rows = None
    if not rows:
        return "Add a k(T) table..."
    return f"Edit k(T): {len(rows)} rows..." if isinstance(rows, list) else "Edit k(T)..."


def _section(title: str) -> QLabel:
    return set_role(QLabel(title), role="heading")


class ThermalGroup(QGroupBox):
    """The thermal model of one spacecraft."""

    #: The spacecraft's 3D model changed here: the material library window linked or unlinked a file (R10).
    model_changed = Signal()

    def __init__(self, config: thermal_schema.ThermalConfig | None,
                 spacecraft_provider: Callable[[], object] | None = None,
                 base_dir_provider: Callable[[], object] | None = None, parent=None):
        super().__init__("Thermal model", parent)
        self.setCheckable(True)
        self.setChecked(config is not None)
        self.setToolTip("A thermal model on the 3D model's parts, lumped or meshed, solved after a run in "
                        "Thermal › Solve (user manual, chapter 15, \"Thermal analysis\").")
        self._spacecraft_provider = spacecraft_provider
        self._base_dir_provider = base_dir_provider
        self._version = config.version if config is not None else thermal_schema.THERMAL_VERSION
        c = config or thermal_schema.ThermalConfig()
        layout = QVBoxLayout(self)
        buttons = QHBoxLayout()
        self.generate_button = QPushButton("Generate from the 3D model")
        self.generate_button.setToolTip("Opens the Generate dialog: a node per part with its mass, always meshed "
                                        "into elements, every face "
                                        "with its material's optics, and a contact conductor between parts that "
                                        "touch (thermal.generate).")
        self.generate_button.clicked.connect(self._on_generate)
        self.generate_dialog = None  # the Generate dialog last opened (TG-01)
        buttons.addWidget(self.generate_button)
        self.import_button = QPushButton("Import nodes and couplings...")
        self.import_button.setToolTip("Read nodes and conductors from CSV files, as Thermal › Save... › Thermal "
                                      "network writes them or from another tool (thermal review R11): a node with "
                                      "the same name takes the file's values, a new one is added")
        self.import_button.clicked.connect(self._on_import)
        buttons.addWidget(self.import_button)
        self.library_button = QPushButton("Material library...")
        self.library_button.setToolTip("Your project's own optics and materials in a file several scenarios share, "
                                       "with end-of-life optics; link it to this spacecraft's 3D model "
                                       "(thermal review R10)")
        self.library_button.clicked.connect(self.open_library)
        self.library_dialog = None  # the material library window last opened (R10)
        buttons.addWidget(self.library_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self.tabs = TabWidget()
        self.tabs.setDocumentMode(True)
        self.pages: dict[str, QWidget] = {}  # tab title -> its page
        for title in TAB_TITLES:
            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.setContentsMargins(0, SPACE["md"], 0, 0)
            page_layout.setSpacing(SPACE["sm"])
            self.tabs.addTab(page, title)
            self.pages[title] = page
        self.tables: dict[str, RecordTable] = {}
        self.stacks: dict[str, EmptyStack] = {}  # each list's table, or its empty state
        self.table_editors: dict[str, TemperatureTableEditor] = {}  # "nodes": cp(T), "conductors": k(T)
        self._table_target: dict[str, tuple[int, int]] = {}  # key -> the (row, column) its table editor writes
        for key, title, cls, columns in TABLES:
            page_layout = self.pages[TAB_OF[key]].layout()
            if TAB_OF[key] != title:  # a tab of several kinds: each under its heading
                page_layout.addWidget(_section(title))
            page_layout.addWidget(_note(_TIPS[key]))
            table = RecordTable(cls, columns, getattr(c, key))
            self.tables[key] = table
            add = QPushButton(f"Add {_ROW_NOUNS[key]}")
            add.setToolTip(_ADD_TIPS[key])
            add.clicked.connect(lambda _checked=False, k=key: self.add_row(k))
            remove = QPushButton(f"Remove {_ROW_NOUNS[key]}")
            remove.setToolTip("Remove the selected row.")
            remove.clicked.connect(lambda _checked=False, t=table: t.remove_current())
            page_layout.addWidget(self._listed(key, table, title, add, remove))
            for widget in (table, add, remove):  # the list's field (gui.field_paths; the group is "thermal")
                tag(widget, key)
            row = QHBoxLayout()
            row.addWidget(add)
            row.addWidget(remove)
            row.addStretch(1)
            page_layout.addLayout(row)
            table.dialog_requested.connect(lambda r, c, k=key: self.open_cell_editor(k, r, c))
            if key == "conductors":  # the inputs of the selected conductor's kind (TH-07)
                self.conductor_form = ConductorForm(table, self._material_names, self.open_cell_editor)
                tag(self.conductor_form, key)
                page_layout.addWidget(self.conductor_form)
            if key in ("nodes", "conductors"):  # cp(T), k(T): edited under the table, not as JSON (TH-07)
                editor = TemperatureTableEditor()
                editor.hide()
                editor.changed.connect(lambda text, k=key: self._table_edited(k, text))
                editor.closed.connect(editor.hide)
                tag(editor, key)
                self.table_editors[key] = editor
                for signal in (table.model_.rowsRemoved, table.model_.modelReset):  # its row may be gone
                    signal.connect(editor.hide)
                page_layout.addWidget(editor)
        nodes = self.tables["nodes"]
        nodes.setColumnHidden(nodes.column("mesh.face_sizes_m"), True)  # edited on the Mesh tab (MW-03)
        from .thermal_mesh_workbench import MeshWorkbench

        self._generation = c.generation  # the Generate dialog's kept choices (version 6, MW-01)
        self.mesh_workbench = MeshWorkbench(nodes, self._mesh_config, spacecraft_provider, base_dir_provider,
                                            self._context_parts)
        tag(self.mesh_workbench.nodes_view, "nodes")
        tag(self.mesh_workbench.faces_view, "nodes")
        tag(self.mesh_workbench.add_face_button, "nodes")  # adds to the selected node's mesh.face_sizes_m
        tag(self.mesh_workbench.remove_face_button, "nodes")
        self.pages["Mesh"].layout().insertWidget(0, self.mesh_workbench)  # the element moves under it (S5)
        moves = self.tables["element_moves"]
        moves.setColumnHidden(moves.column("cut"), True)  # written by Add and Take the current cut (EE-02)
        self.take_cut_button = QPushButton("Take the current cut")
        self.take_cut_button.setToolTip("Keep the selected move's element numbers on the mesh as it is cut now. "
                                        "Check in the 3D view that they still name the elements you want.")
        self.take_cut_button.clicked.connect(self.take_current_cut)
        tag(self.take_cut_button, "element_moves")
        self.pages["Mesh"].layout().addWidget(self.take_cut_button)
        stack = self.stacks["element_moves"]
        stack.hide_while_empty(*stack._hidden_while_empty, self.take_cut_button)  # with Add and Remove
        self.case_editor = CaseOverridesEditor(self.tables["cases"], self._case_base)
        tag(self.case_editor, "cases")
        self.pages["Cases"].layout().addWidget(self.case_editor)
        cases = self.pages["Cases"].layout()
        cases.addWidget(_section("Monte Carlo"))
        cases.addWidget(_note("Thermal › Studies › Monte Carlo... runs it: the runs, the seed (same seed, same "
                              "draws), the case and the parameters it draws. No dispersion: no Monte Carlo."))
        mc = c.monte_carlo or thermal_schema.ThermalMonteCarloConfig()
        self.monte_carlo_table = RecordTable(thermal_schema.ThermalMonteCarloConfig, _MONTE_CARLO, [mc],
                                             fixed_rows=True)
        cases.addWidget(self.monte_carlo_table)
        self.dispersion_table = RecordTable(thermal_schema.ThermalDispersionConfig, _DISPERSION, mc.dispersions)
        add = QPushButton(f"Add {_ROW_NOUNS['monte_carlo']}")
        add.setToolTip(_ADD_TIPS["monte_carlo"])
        add.clicked.connect(lambda: self.add_row("monte_carlo"))
        remove = QPushButton(f"Remove {_ROW_NOUNS['monte_carlo']}")
        remove.setToolTip("Remove the selected row.")
        remove.clicked.connect(self.dispersion_table.remove_current)
        cases.addWidget(self._listed("monte_carlo", self.dispersion_table, "Dispersions", add, remove))
        row = QHBoxLayout()
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch(1)
        cases.addLayout(row)
        for widget in (self.monte_carlo_table, add, remove):  # a dispersion may add the Monte Carlo record
            tag(widget, "monte_carlo")
        tag(self.dispersion_table, "monte_carlo.dispersions")
        solver = self.pages["Solver"].layout()
        solver.addWidget(_section("Environment"))
        solver.addWidget(_note("Blank: the run's own, by the central body and the orbit's inclination band."))
        self.environment_table = RecordTable(thermal_schema.ThermalEnvironmentConfig, _ENVIRONMENT, [c.environment],
                                             fixed_rows=True)
        solver.addWidget(self.environment_table)
        solver.addWidget(_section("Solver"))
        solver.addWidget(_note("Start 'periodic' (repeats orbits until they repeat) or 'fixed' (from the initial "
                               "temperatures)."))
        self.solver_table = RecordTable(thermal_schema.ThermalSolverConfig, _SOLVER, [c.solver], fixed_rows=True)
        tag(self.environment_table, "environment")
        tag(self.solver_table, "solver")
        solver.addWidget(self.solver_table)
        solver.addWidget(_section("Margins"))
        # Notes of at most 160 characters each (tests/gui/test_label_text.py).
        solver.addWidget(_note("Thermal › Results › Summary holds each node's worst case against its limits, with "
                               "the uncertainty margin added (ECSS-E-ST-31C); 0 adds none."))
        solver.addWidget(_note("The acceptance and qualification margins give the test ranges."))
        self.margins_table = RecordTable(thermal_schema.ThermalMarginsConfig, _MARGINS,
                                         [c.margins or thermal_schema.ThermalMarginsConfig()], fixed_rows=True)
        tag(self.margins_table, "margins")
        solver.addWidget(self.margins_table)
        solver.addWidget(_section("Ray-traced radiation"))
        solver.addWidget(_note("Off by default. Shading lowers each face's sunlight by what other parts block."))
        solver.addWidget(_note("Exchange finds the view factors between the outer faces by ray tracing: faces that "
                               "see one another exchange heat and see less of space."))
        solver.addWidget(_note("Planet shading does the same for the albedo and the planet's infrared. Arrays "
                               "adds the flexible arrays without a drive."))
        solver.addWidget(_note("Inner ε links each part inside another to its inner wall by radiation."))
        solver.addWidget(_note("Each changes the results and takes longer to solve."))
        self.radiation_table = RecordTable(thermal_schema.ThermalRadiationConfig, _RADIATION,
                                           [c.ray_traced()], fixed_rows=True)
        tag(self.radiation_table, "radiation")
        solver.addWidget(self.radiation_table)
        for page in self.pages.values():
            page.layout().addStretch(1)
        layout.addWidget(self.tabs)
        self._offer_choices()
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        # The values the solver uses (TH-06), computed a moment after an edit, and when the group shows.
        self._computed_timer = QTimer(self)
        self._computed_timer.setSingleShot(True)
        self._computed_timer.setInterval(_COMPUTE_DELAY_MS)
        self._computed_timer.timeout.connect(self.refresh_computed)
        for key in ("nodes", "faces", "conductors"):
            self.tables[key].model_.edited.connect(self._computed_timer.start)

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self._computed_timer.start()  # the 3D model may have changed while the group was hidden

    def refresh_computed(self) -> None:
        """Fill the computed columns (C used, G used, α and ε used) with
        what the solver will use for the rows as they are (TH-06)."""
        self._computed_timer.stop()
        spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
        rows = {}
        for key in ("nodes", "faces", "conductors"):
            table = self.tables[key]
            read = []
            for row in range(table.row_count()):
                try:
                    read.append(table.record(row, key))
                except ValueError as exc:
                    read.append(f"This row does not read yet: {exc}")
            rows[key] = read
        try:
            age = self.environment_table.records("environment")[0].age_years
        except (ValueError, IndexError):  # the environment's own row says what does not read
            age = None
        found = solver_values(spacecraft, rows["nodes"], rows["faces"], rows["conductors"],
                              self._base_dir_provider() if self._base_dir_provider else None, age)
        for key, name in (("nodes", "=capacitance"), ("faces", "=absorptance"), ("faces", "=emissivity"),
                          ("conductors", "=conductance")):
            self.tables[key].model_.set_computed(name, found[name])
            self.tables[key]._fit()

    def _mesh_config(self) -> thermal_schema.ThermalConfig | None:
        """The section as the tables hold it, for the Mesh tab (raises
        ValueError while a cell does not read)."""
        return self.to_config() if self.isChecked() else None

    def _material_names(self) -> list[str]:
        """The materials of the library and the 3D model, "" first (none)."""
        found = self._context()
        return [""] + (sorted(found.materials) if found is not None else [])

    # -- a cell with its own editor (TH-07) ------------------------------------------------------
    def open_cell_editor(self, key: str, row: int, column: int) -> QWidget:
        """Show the editor of a JSON cell under its table: a temperature
        table (cp(T), k(T)) or a case's overrides. Each valid change in it
        is written to the cell. Returns the editor."""
        table = self.tables[key]
        table.set_current_row(row)
        name = table.columns[column][0]
        if name == "overrides":
            self.case_editor.load()
            self.case_editor.setFocus()
            return self.case_editor
        editor = self.table_editors[key]
        text = table.cell(row, column)
        try:
            rows = json.loads(text) if text else None
        except json.JSONDecodeError:
            rows = None
            self.status_label.setText(f"thermal.{key}[{row}].{name} did not read as a table: give it again.")
        owner = table.cell(row, table.column("name")) or f"row {row + 1}"
        editor.set_table(name, owner, rows)
        self._table_target[key] = (row, column)
        editor.show()
        return editor

    def _table_edited(self, key: str, text: str) -> None:
        row, column = self._table_target.get(key, (-1, -1))
        if 0 <= row < self.tables[key].row_count():
            self.tables[key].set_cell(row, column, text)

    def _case_base(self) -> thermal_schema.ThermalConfig | None:
        """The model a case changes (the tables as they are, no cases), or None while a cell does not read."""
        try:
            config = self.to_config() if self.isChecked() else None
        except ValueError:
            return None
        if config is None:
            return None
        return dataclasses.replace(config, cases=[], monte_carlo=None)

    def _offer_choices(self) -> None:
        """The cells that name a kind, a node, a part, a face, a material or a power load offer the names
        there are: the schema's kinds, this model's nodes, and the 3D model's parts and faces and the
        materials of the library and the model (``thermal.context_for``)."""
        def nodes(blank: bool = False):
            return lambda _row: ([""] if blank else []) + self.tables["nodes"].column_texts("name")

        context = self._context

        def parts(_row):
            found = context()
            return sorted(found.parts) if found is not None else []

        def faces(row):
            found = context()
            part = self.tables["faces"].column_texts("part")[row]
            return [""] + list((found.parts.get(part) or ()) if found is not None else ())

        def materials(_row):
            found = context()
            return [""] + (sorted(found.materials) if found is not None else [])

        def loads(_row):
            found = context()
            return [""] + list(found.power_loads if found is not None else ())

        tables = self.tables
        for key in ("conductors", "heat_pipes", "radiative_links"):
            tables[key].set_choices("a", nodes())
            tables[key].set_choices("b", nodes())
        for key in ("dissipations", "heaters"):
            tables[key].set_choices("node", nodes())
        tables["faces"].set_choices("node", nodes(blank=True))
        tables["faces"].set_choices("part", parts)
        tables["faces"].set_choices("face", faces)
        tables["faces"].set_choices("coating", materials)
        tables["nodes"].set_choices("material", materials)
        tables["nodes"].set_choices("mesh.element_type", lambda _row: ["", *thermal_schema.MESH_ELEMENT_TYPES])
        tables["conductors"].set_choices("material", materials)
        tables["conductors"].set_choices("kind", lambda _row: list(thermal_schema.CONDUCTOR_KINDS))
        tables["dissipations"].set_choices("source", loads)
        tables["dissipations"].set_choices("profile.kind", lambda _row: ["", *thermal_schema.PROFILE_KINDS])
        tables["heaters"].set_choices("control.sensor_node", nodes(blank=True))
        tables["heaters"].set_choices("control.failure", lambda _row: list(thermal_schema.THERMOSTAT_FAILURES))
        tables["sensors"].set_choices("node", nodes())

        def meshed_nodes(_row):  # elements move between meshed nodes (S5)
            return [name for name, size in zip(tables["nodes"].column_texts("name"),
                                               tables["nodes"].column_texts("mesh.element_size_m"), strict=True)
                    if name and size.strip()]

        tables["element_moves"].set_choices("from_node", meshed_nodes)
        tables["element_moves"].set_choices("node", meshed_nodes)
        tables["sensors"].set_choices("name", lambda _row: list(context().thermal_sensors if context() is not None
                                                                else ()))
        tables["cases"].set_choices("preset", lambda _row: list(thermal_schema.CASE_PRESETS))
        self.environment_table.set_choices("albedo_model", lambda _row: list(thermal_schema.ALBEDO_MODELS))
        self.solver_table.set_choices("start", lambda _row: list(thermal_schema.START_MODES))
        self.tables["cases"].set_choices("beta_extreme", lambda _row: list(thermal_schema.BETA_EXTREMES))
        self.tables["cases"].set_choices("attitude", lambda _row: list(thermal_schema.CASE_ATTITUDES))
        self.dispersion_table.set_choices("distribution", lambda _row: list(thermal_schema.DISTRIBUTIONS))
        self.monte_carlo_table.set_choices("case", lambda _row: (
            [name for name in tables["cases"].column_texts("name") if name]
            or [preset for preset in thermal_schema.CASE_PRESETS if preset]))

    # -- a new row ------------------------------------------------------------------------------
    def add_row(self, key: str) -> None:
        """Add a row to table ``key`` ("nodes" ... "cases", or "monte_carlo" for a dispersion) that
        validates (decision FA-28), or say in the status line why there is none."""
        try:
            record = self.new_record(key)
        except ValueError as exc:
            self.status_label.setText(str(exc))
            return
        if key == "monte_carlo":
            self._keep_monte_carlo_case()
            self.dispersion_table.add_record(record)
        elif key == "element_moves":  # a split: the new node first, then the move into it (S5)
            node, record = record
            self.tables["nodes"].add_record(node)
            self.tables[key].add_record(record)
        else:
            self.tables[key].add_record(record)
        self.status_label.setText("")

    def new_record(self, key: str):
        """The record Add puts in table ``key``. Raises ValueError when the model has nothing for it
        (a coupling needs two nodes, a face a part of the 3D model)."""
        nodes = [name for name in self.tables["nodes"].column_texts("name") if name]
        if key == "monte_carlo":
            return thermal_schema.ThermalDispersionConfig(self._free_dispersion_path(), _NEW_DISPERSION_SIGMA,
                                                          "normal", True)
        if key == "faces":
            return self._new_face(nodes)
        if key == "sensors":
            return self._new_sensor(nodes)
        if key == "element_moves":
            return self._new_split()
        if key == "cases":
            name = self._free_case_name()
            preset = name if name in thermal_schema.CASE_PRESETS else "nominal"
            return thermal_schema.ThermalCaseConfig(name, preset)
        name = self._free_name(key)
        if key == "parameters":
            return thermal_schema.ThermalParameterConfig(name, _NEW_PARAMETER[1], [_NEW_PARAMETER[0]])
        if key == "nodes":
            return thermal_schema.ThermalNodeConfig(name, capacitance_j_k=_NEW_CAPACITANCE_J_K)
        if key in ("dissipations", "heaters"):
            if not nodes:
                raise ValueError("Add a node first: a heat load is on a node.")
            if key == "dissipations":
                return thermal_schema.ThermalDissipationConfig(name, nodes[0], power_w=0.0)
            return thermal_schema.ThermalHeaterConfig(name, nodes[0], 0.0, *_NEW_HEATER_C)
        if len(nodes) < 2:
            raise ValueError("Add two nodes first: a coupling is between two nodes.")
        a, b = nodes[0], nodes[1]
        if key == "conductors":
            return thermal_schema.ThermalConductorConfig(name, a, b, "value", conductance_w_k=_NEW_CONDUCTANCE_W_K)
        if key == "heat_pipes":
            return thermal_schema.ThermalHeatPipeConfig(name, a, b, _NEW_HEAT_PIPE_W_K)
        return thermal_schema.ThermalRadiativeLinkConfig(name, a, b, _NEW_LINK_M2)

    def _new_sensor(self, nodes: list[str]):
        """A thermal sensor not yet on a node, on the first node (R14)."""
        if not nodes:
            raise ValueError("Add a node first: a thermal sensor reads a node.")
        found = self._context()
        sensors = list(found.thermal_sensors) if found is not None else []
        taken = set(self.tables["sensors"].column_texts("name"))
        free = [name for name in sensors if name not in taken]
        if not free:
            raise ValueError("No thermal sensor left: give the spacecraft a thermal sensor (Sensors) first."
                             if not sensors else "Every thermal sensor of the spacecraft already reads a node.")
        return thermal_schema.ThermalSensorConfig(free[0], nodes[0])

    def _new_split(self):
        """``(node, move)`` of a split of the node selected on the Mesh tab
        (S5, EE-06): a new node with its mesh, limits and material and no
        part or capacity of its own, which gets element #1. Raises
        ValueError when no meshed node is selected or the mesh is not cut."""
        source = self.mesh_workbench.selected
        records = self.tables["nodes"].records("nodes")
        node = next((n for n in records if n.name == source), None)
        if node is None or node.mesh is None:
            raise ValueError("Select a meshed node on the Mesh tab first: elements move between meshed nodes.")
        built = self.mesh_workbench.built
        found = built.fingerprints.get(source) if built is not None else None
        if found is None:
            raise ValueError("Wait for the mesh to be cut (the 3D view above), then add the element move again.")
        taken = {n.name for n in records}
        number = 2
        while f"{source} {number}" in taken:
            number += 1
        new = dataclasses.replace(node, name=f"{source} {number}", parts=[], capacitance_j_k=None, mass_kg=None,
                                  specific_heat_j_kg_k=None, specific_heat_table=None,
                                  mesh=dataclasses.replace(node.mesh, face_sizes_m={}))
        move = thermal_schema.ThermalElementMoveConfig(self._free_name("element_moves"), source, new.name, [1], found)
        return new, move

    def take_current_cut(self) -> None:
        """The selected element move keeps its numbers on the mesh as cut
        now (EE-02): its fingerprint is the cut's."""
        table = self.tables["element_moves"]
        row = table.current_row()
        built = self.mesh_workbench.built
        if row < 0:
            self.status_label.setText("Select an element move first.")
            return
        source = table.cell(row, table.column("from_node"))
        found = built.fingerprints.get(source) if built is not None else None
        if found is None:
            self.status_label.setText(f"{source!r} is not cut yet: wait for the 3D view, or give it an element size.")
            return
        table.set_cell(row, table.column("cut"), found)
        self.status_label.setText(f"The move keeps its numbers on {source!r} as it is cut now.")

    def _free_name(self, key: str) -> str:
        """"node 7": the kind's word and the first number from the row count on that no row has."""
        taken = set(self.tables[key].column_texts("name"))
        number = self.tables[key].row_count() + 1
        while f"{_NEW_NAMES[key]} {number}" in taken:
            number += 1
        return f"{_NEW_NAMES[key]} {number}"

    def _monte_carlo_case(self) -> str | None:
        """The Monte Carlo's case while it has a dispersion, else None."""
        if not self.dispersion_table.row_count():
            return None
        return self.monte_carlo_table.column_texts("case")[0]

    def _free_case_name(self) -> str:
        """The Monte Carlo's case when no case has its name (the first case replaces the presets), else
        the first preset no case has, else "case N"."""
        taken = set(self.tables["cases"].column_texts("name"))
        wanted = [self._monte_carlo_case()] + [preset for preset in thermal_schema.CASE_PRESETS if preset]
        for name in wanted:
            if name and name not in taken:
                return name
        return self._free_name("cases")

    def _keep_monte_carlo_case(self) -> None:
        """Before the first dispersion: the Monte Carlo's case set to one there is (its row was not read
        while it had no dispersion)."""
        if self.dispersion_table.row_count():
            return
        known = [name for name in self.tables["cases"].column_texts("name") if name] or \
            [preset for preset in thermal_schema.CASE_PRESETS if preset]
        column = next(i for i, (name, _label, _kind) in enumerate(_MONTE_CARLO) if name == "case")
        if self.monte_carlo_table.cell(0, column) not in known:
            self.monte_carlo_table.set_cell(0, column, known[0])

    def _free_dispersion_path(self) -> str:
        """The first parameter no dispersion draws: the solar flux, the planet's infrared, then what a
        sensitivity varies (``thermal.sweeps.default_parameters``)."""
        from ..thermal.sweeps import default_parameters

        taken = set(self.dispersion_table.column_texts("path"))
        paths = list(_NEW_DISPERSION_PATHS)
        try:
            paths += default_parameters(self.to_config() or thermal_schema.ThermalConfig())
        except ValueError:  # a cell that does not read yet: the environment's two only
            pass
        found = next((path for path in paths if path not in taken), None)
        if found is None:
            raise ValueError("Each parameter a dispersion can draw is drawn: type a path in a row.")
        return found

    def _new_face(self, nodes: list):
        """The first part and face of the 3D model that no entry has ("" first: every face of the part),
        on the node that holds the part, else on the first node."""
        parts = self._context_parts()
        if not parts:
            raise ValueError("A face entry is on a part of the 3D model: build the model first.")
        if not nodes:
            raise ValueError("Add a node first: a face is on a node.")
        table = self.tables["faces"]
        taken = set(zip(table.column_texts("part"), table.column_texts("face"), strict=True))
        owner = {}
        for name, text in zip(self.tables["nodes"].column_texts("name"), self.tables["nodes"].column_texts("parts"),
                              strict=True):
            for part in _read(text, "L", "nodes"):
                owner.setdefault(part, name)
        for part, faces in parts.items():
            for face in ("", *(faces or ())):
                if (part, face) not in taken:
                    return thermal_schema.ThermalFaceConfig(part, face, node=owner.get(part) or nodes[0])
        raise ValueError("Each face of the 3D model has an entry.")

    def _context(self):
        """The spacecraft's :class:`thermal.ThermalContext`, or None without a spacecraft."""
        spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
        if spacecraft is None:
            return None
        try:
            return thermal_schema.context_for(spacecraft)
        except AttributeError:  # the form's own view of the spacecraft: its model and arrays, no power
            from types import SimpleNamespace

            full = SimpleNamespace(**{"power": None, "comms_pointing": None, "data_handling": None,
                                      "solar_arrays": [], "actuators": [], "sensors": [], **vars(spacecraft)})
            return thermal_schema.context_for(full)

    def _context_parts(self) -> dict:
        """The 3D model's parts and their faces (``thermal.context_for``), or none."""
        found = self._context()
        return dict(found.parts) if found is not None else {}

    def _listed(self, key: str, table: RecordTable, title: str, add: QPushButton, remove: QPushButton) -> EmptyStack:
        """``table``, or its empty state with Add while it has no row."""
        empty = EmptyState(f"No {title.lower()}", "", action=f"Add {_ROW_NOUNS[key]}", compact=True)
        empty.button.clicked.connect(add.click)
        tag(empty.button, key)  # adds to the list "key" (the dispersions: to the Monte Carlo record)
        stack = EmptyStack(table, empty, fit_rows=True)
        stack.hide_while_empty(add, remove)
        self.stacks[key] = stack
        return stack

    def field_widget(self, name: str) -> QWidget | None:
        """The table holding the field ``name`` ("nodes"), shown, or None."""
        key = name.split("[")[0].split(".")[0]
        table = self.tables.get(key) or {"environment": self.environment_table, "solver": self.solver_table,
                                         "margins": self.margins_table, "radiation": self.radiation_table,
                                         "monte_carlo": self.dispersion_table}.get(key)
        if table is None:
            return None
        if key == "nodes" and ".mesh." in name:  # a node's mesh: on the Mesh tab (MW-04)
            self.tabs.setCurrentWidget(self.pages["Mesh"])
            index = name[len(key) + 1:name.find("]")] if name.startswith(f"{key}[") and "]" in name else ""
            names = table.column_texts("name")
            if index in names:
                self.mesh_workbench.select_node(index)
            elif index.isdigit() and int(index) < len(names):
                self.mesh_workbench.select_node(names[int(index)])
            return self.mesh_workbench.faces_view if name.endswith("face_sizes_m") else self.mesh_workbench.nodes_view
        self.tabs.setCurrentWidget(self.pages[TAB_OF[key]])
        index = name[len(key) + 1:name.find("]")] if name.startswith(f"{key}[") and "]" in name else ""
        if index.isdigit() and int(index) < table.row_count() and key in self.tables:
            table.set_current_row(int(index))  # the conductor form and the case editor follow the row
            field = name.rpartition(".")[2]
            if key == "conductors" and field in self.conductor_form.fields and self.conductor_form.isVisibleTo(self):
                return self.conductor_form.fields[field]  # an input the table hides (TH-07)
        return table

    def set_config(self, config: thermal_schema.ThermalConfig) -> None:
        self.setChecked(True)
        self._version = config.version
        self._generation = config.generation
        for key, table in self.tables.items():
            table.set_records(getattr(config, key))
        self.environment_table.set_records([config.environment])
        self.solver_table.set_records([config.solver])
        self.margins_table.set_records([config.margins or thermal_schema.ThermalMarginsConfig()])
        self.radiation_table.set_records([config.ray_traced()])
        mc = config.monte_carlo or thermal_schema.ThermalMonteCarloConfig()
        self.monte_carlo_table.set_records([mc])
        self.dispersion_table.set_records(mc.dispersions)

    def to_config(self) -> thermal_schema.ThermalConfig | None:
        """The thermal model, or None when the group is off. A cell that
        does not read is refused with its place (``thermal.nodes[1].mass_kg``)."""
        if not self.isChecked():
            return None
        values = {key: table.records(key) for key, table in self.tables.items()}
        environment = self.environment_table.records("environment")
        solver = self.solver_table.records("solver")
        margins = self.margins_table.records("margins")
        radiation = self.radiation_table.records("radiation")
        dispersions = self.dispersion_table.records("monte_carlo.dispersions")
        monte_carlo = None
        if dispersions:
            monte_carlo = self.monte_carlo_table.records("monte_carlo")[0]
            monte_carlo.dispersions = dispersions
        return thermal_schema.ThermalConfig(
            version=self._version, **values,
            environment=environment[0] if environment else thermal_schema.ThermalEnvironmentConfig(),
            solver=solver[0] if solver else thermal_schema.ThermalSolverConfig(), monte_carlo=monte_carlo,
            margins=margins[0] if margins and not margins[0].is_default() else None,
            radiation=radiation[0] if radiation and not radiation[0].is_default() else None,
            generation=self._generation)

    def _on_generate(self) -> None:
        """Open the Generate dialog (TG-01) on the 3D model; its model
        replaces the nodes, faces and conductors when it is accepted."""
        from .thermal_generate_dialog import GenerateThermalDialog

        spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
        if spacecraft is None or getattr(spacecraft, "model", None) is None or not spacecraft.model.parts:
            self.status_label.setText("Generate needs a 3D model: build or open one first.")
            return
        has_records = any(table.row_count() for table in self.tables.values())
        dialog = GenerateThermalDialog(spacecraft, self._base_dir_provider() if self._base_dir_provider else None,
                                       self._material_names(), replaces=has_records, parent=self,
                                       recipe=self._generation if self.isChecked() else None)
        dialog.accepted.connect(lambda: self._apply_generated(dialog.generated, has_records, dialog.recipe))
        dialog.finished.connect(dialog.deleteLater)
        self.generate_dialog = dialog
        dialog.open()

    def open_library(self):
        """Open (or raise) the material library window (R10)."""
        from .material_library_dialog import MaterialLibraryDialog

        if self.library_dialog is None:
            self.library_dialog = MaterialLibraryDialog(self._spacecraft_provider, self._base_dir_provider, self)
            self.library_dialog.model_changed.connect(self._on_library_linked)
        self.library_dialog.show()
        self.library_dialog.raise_()
        return self.library_dialog

    def _on_library_linked(self) -> None:
        """The model's materials changed: the Material and Coating cells
        offer them, the computed optics take them, and the form hears it."""
        self._computed_timer.start()
        self.model_changed.emit()

    def _on_import(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Import nodes and couplings from CSV", "",
                                                "CSV (*.csv);;All files (*)")
        if paths:
            self.import_csv([Path(p) for p in paths])

    def import_csv(self, paths: list[Path]) -> bool:
        """Merge the nodes and couplings of CSV ``paths`` into the model
        (``thermal.exchange.read_network_csv``): a file with a
        ``capacitance_j_k`` column gives nodes, one with ``node_a`` gives
        conductors. A node of the same name keeps its parts and takes the
        file's capacitance and ranges; a conductor or link of the same name
        is replaced. The status line says what was read, or why not."""
        from ..thermal import exchange

        nodes_csv = conductors_csv = None
        for path in paths:
            try:
                header = path.read_text(encoding="utf-8-sig").splitlines()[:1]
            except (OSError, UnicodeDecodeError) as exc:
                self.status_label.setText(f"Could not read {path.name}: {exc}")
                return False
            columns = {c.strip().lower() for c in (header[0].split(",") if header else [])}
            if "capacitance_j_k" in columns:
                nodes_csv = path
            elif "node_a" in columns:
                conductors_csv = path
            else:
                self.status_label.setText(f"{path.name}: no column capacitance_j_k (nodes) or node_a (conductors)")
                return False
        try:
            found = exchange.read_network_csv(nodes_csv, conductors_csv)
            model = self.to_config() if self.isChecked() else thermal_schema.ThermalConfig()
        except ValueError as exc:
            self.status_label.setText(str(exc))
            return False
        nodes = {node.name: node for node in model.nodes}
        for node in found.nodes:
            old = nodes.get(node.name)
            nodes[node.name] = node if old is None else dataclasses.replace(
                old, capacitance_j_k=node.capacitance_j_k, mass_kg=None, specific_heat_j_kg_k=None,
                specific_heat_table=None, operating_c=node.operating_c, survival_c=node.survival_c,
                initial_c=node.initial_c if node.initial_c is not None else old.initial_c)
        known = set(nodes)
        missing = sorted({end for item in found.conductors + found.radiative_links for end in (item.a, item.b)
                          if end not in known})
        if missing:
            self.status_label.setText(f"Not imported: the couplings name nodes the model does not have "
                                      f"({', '.join(missing[:6])}); import the nodes too")
            return False

        def merged(old: list, new: list) -> list:
            names = {item.name for item in new}
            return [item for item in old if item.name not in names] + new

        model = dataclasses.replace(model, nodes=list(nodes.values()),
                                    conductors=merged(model.conductors, found.conductors),
                                    radiative_links=merged(model.radiative_links, found.radiative_links))
        self.setChecked(True)
        self.set_config(model)
        text = (f"Imported {len(found.nodes)} nodes, {len(found.conductors)} conductors and "
                f"{len(found.radiative_links)} radiative links.")
        if found.skipped:
            text += f" Left out {len(found.skipped)}: {found.skipped[0]}" + (" ..." if len(found.skipped) > 1 else "")
        self.status_label.setText(text)
        return True

    def _apply_generated(self, generated, has_records: bool, recipe=None) -> None:
        """Set the dialog's model; heat pipes, heaters, dissipation, cases
        and the solver's settings already there are kept, and so are the
        face sizes of a node that keeps its name, on its parts (MW-03);
        ``recipe`` (the dialog's kept choices, or None) is kept with it (MW-01)."""
        if generated is None:
            return
        try:
            kept = self.to_config() if has_records else None
        except ValueError:
            kept = None
        model = dataclasses.replace(generated.thermal, generation=recipe)
        if kept is not None:
            model = dataclasses.replace(model, heat_pipes=kept.heat_pipes, radiative_links=kept.radiative_links,
                                        dissipations=kept.dissipations, heaters=kept.heaters, cases=kept.cases,
                                        environment=kept.environment, solver=kept.solver, margins=kept.margins,
                                        radiation=kept.radiation)
            old_faces = {node.name: node.mesh.face_sizes_m for node in kept.nodes
                         if node.mesh is not None and node.mesh.face_sizes_m}
            for node in model.nodes:
                faces = old_faces.get(node.name)
                if node.mesh is not None and faces:
                    mine = {k: v for k, v in faces.items()
                            if thermal_schema.split_face_key(k, set(node.parts))[0] in node.parts}
                    node.mesh = dataclasses.replace(node.mesh, face_sizes_m=mine)
        self.set_config(model)
        self.status_label.setText(f"Generated {len(model.nodes)} nodes, {len(model.faces)} face entries and "
                                  f"{len(model.conductors)} conductors. " + " ".join(generated.notes))
