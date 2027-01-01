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

"""OrbitIcWidget: one orbit initial-condition editor covering all four
forms :class:`schema.scenario.OrbitIC` supports (classical elements,
Cartesian, TLE, libration point), switched via a combo box + stacked widget. Every field
maps 1:1 onto an ``OrbitIC`` field -- no separate GUI-only representation.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..engine import orbit_conversion, tle
from ..engine.orbit_design import DEFAULT_LTAN_HOUR, raan_for_ltan_deg, sun_synchronous_inclination_deg
from ..schema.scenario import (ANOMALY_TYPES, LIBRATION_BRANCHES, LIBRATION_FAMILIES, LIBRATION_FAMILY_POINTS,
                               LIBRATION_MAX_AMPLITUDE_KM,
                               LIBRATION_POINTS, LIBRATION_SYSTEMS, ORBIT_IC_TYPES, OrbitIC)
from .feedback import report
from .field_text import body_label
from .field_paths import tag, tag_fields
from .theme import SPACE, set_role
from .value_mark_note import ValueMarkNote
from .value_sheet import ValueSheet
from . import native_pages, units
from .widgets import ComboBox, precise_spin, finish_form

_ANOMALY_TYPE_LABELS = {
    "true": "True anomaly [deg]",
    "mean": "Mean anomaly [deg]",
}

_TYPE_LABELS = {
    "classical_elements": "Classical elements",
    "cartesian": "Cartesian state",
    "tle": "Two-Line Element (TLE)",
    "libration_point": "Libration point",
}
# The segmented control's own, shorter label for the TLE (its tooltip and messages keep the full name):
# with four types the control would otherwise be the widest thing on the spacecraft page (decision LP-12).
_TYPE_BUTTON_LABELS = {"tle": "TLE"}
_LIBRATION_SYSTEM_LABELS = {"sun_earth": "Sun-Earth", "earth_moon": "Earth-Moon"}
_LIBRATION_FAMILY_LABELS = {"halo": "Halo", "lyapunov": "Planar Lyapunov", "lissajous": "Lissajous",
                            "short_period": "Short-period planar"}
_LIBRATION_BRANCH_LABELS = {"north": "Northern", "south": "Southern"}
# A typical amplitude [km] for each system, set when the amplitude typed is too large for the system picked.
LIBRATION_DEFAULT_AMPLITUDE_KM = {"sun_earth": 300_000.0, "earth_moon": 15_000.0}
ORBIT_TYPE_LABELS = _TYPE_LABELS  # the names messages use for the types and anomalies (gui/field_text.py)
ANOMALY_LABELS = {f"{key}_anomaly_deg": label for key, label in _ANOMALY_TYPE_LABELS.items()}


def _spin(minimum: float, maximum: float, decimals: int = 6, step: float = 1.0, value: float = 0.0) -> QDoubleSpinBox:
    return precise_spin(minimum, maximum, value, decimals=decimals, step=step)


def _frame_label(kind: str) -> QLabel:
    """Frame and time scale of an orbit input (ECSS-E-ST-10-09C 5.4.1)."""
    label = QLabel("EME2000 (SPICE J2000), central body, at the scenario epoch (UTC)")
    if kind == "position and velocity":
        tip = ("This is so for every central body: around Mars, the Moon or Eros the axes are Earth's "
               "equator and equinox, not the body's own.")
    else:
        tip = ("Around another central body than the Earth, Element plane can refer the angles to the "
               "body's own equator instead.")
    label.setToolTip(f"The {kind} are given in the inertial frame N: Earth mean equator and equinox of "
                     "J2000 (SPICE J2000), centred on the scenario's central body, at the scenario epoch. "
                     + tip)
    return label


def element_frame_labels(central_body: str) -> dict[str, str]:
    """The Element plane choices for ``central_body`` (audit 2026-12 SIM-07)."""
    name = body_label((central_body or "earth").lower()).removesuffix(" barycentre")
    return {"eme2000": "Earth's equator (EME2000)", "body_equator": f"{name}'s equator at the epoch"}


def body_frame_note_text(central_body: str) -> str:
    """The Orbit page's note for a central body other than Earth: its
    classical elements are Earth-equator J2000 elements (audit 2026-12
    SIM-07); "" for Earth."""
    if (central_body or "earth").lower() == "earth":
        return ""
    name = body_label(central_body.lower()).removesuffix(" barycentre")
    return (f"Around {name}, Element plane says what the angles are measured from. On Earth's equator "
            f"(EME2000) an inclination of 90° is not polar to {name}; on {name}'s equator it is.")


# The field of the orbit (OrbitIC) each widget edits (gui.field_paths,
# slice TR-R1a-19). The anomaly's box is tagged by its type.
_FIELD_PATHS = {
    "type_combo": "type",
    "anomaly_type_combo": "anomaly_type",
    "element_frame_combo": "element_frame",
    "tle_line1": "tle_line1",
    "tle_line2": "tle_line2",
    "sma_km": "semi_major_axis_km",
    "ecc": "eccentricity",
    "inc_deg": "inclination_deg",
    "raan_deg": "raan_deg",
    "aop_deg": "arg_periapsis_deg",
    "pos_x_km": "position_km[0]",
    "pos_y_km": "position_km[1]",
    "pos_z_km": "position_km[2]",
    "vel_x_km_s": "velocity_km_s[0]",
    "vel_y_km_s": "velocity_km_s[1]",
    "vel_z_km_s": "velocity_km_s[2]",
    "libration_system": "libration_system",
    "libration_point": "libration_point",
    "libration_family": "libration_family",
    "libration_branch": "libration_branch",
    "libration_amplitude_km": "libration_amplitude_km",
    "libration_phase_deg": "libration_phase_deg",
    "libration_y_amplitude_km": "libration_y_amplitude_km",
    "libration_z_phase_deg": "libration_z_phase_deg",
}


# What the C++ page calls the widgets that edit no field, or not always the same one.
_NATIVE_FIELDS = {
    "stack": "kinds",
    "body_frame_note": "element_frame note",
    "element_frame_status": "element_frame status",
    "sso_inclination_button": "inclination_deg compute",
    "sso_raan_button": "raan_deg compute",
    "sso_ltan_hour": "raan_deg ltan",
    "anomaly_deg": "true_anomaly_deg",
    "tle_status": "tle status",
}


class OrbitIcWidget(QWidget):
    """Emits :attr:`changed` on any edit (type switch or field value), so
    a containing form can re-validate live.
    """

    changed = Signal()
    # A button computed a field's value (the transparency plan, Phase 5b):
    # (field, value as the field holds it, what computed it).
    value_computed = Signal(str, float, str)
    # An orbit read from a CCSDS OPM or OMM (import_ccsds): the file's path and format ("ccsds_opm" or
    # "ccsds_omm"), for the scenario's import record.
    orbit_imported = Signal(str, str)
    # Give a reason... under a field: (field).
    reason_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        # Set by the owning dialog (see set_epoch_provider) so the
        # "Compute RAAN for LTAN..." button below always uses this
        # scenario's CURRENT epoch -- same provider pattern as
        # gui.spacecraft_editor.SpacecraftListWidget's own
        # set_central_body_provider/set_ground_station_names_provider.
        # Falls back to a fixed placeholder epoch when unset (e.g. this
        # widget used standalone in a test).
        self._epoch_provider = None
        self._epoch_setter = None  # set_epoch_setter: an imported OPM can move the scenario epoch

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.type_combo = ComboBox()
        for orbit_type in ORBIT_IC_TYPES:
            self.type_combo.addItem(_TYPE_LABELS[orbit_type], userData=orbit_type)
        self.type_combo.setToolTip(
            "How to describe where the spacecraft starts.\n\n"
            "Classical elements: size/shape/orientation of the orbit (easiest to reason "
            "about – e.g. 'a circular orbit at 500 km, tilted 97°').\n"
            "Cartesian state: a raw position + velocity vector at the epoch – use this if "
            "you already have an exact state from another tool.\n"
            "Two-Line Element (TLE): paste a real satellite's TLE (e.g. from CelesTrak) to "
            "start from its actual, currently-published orbit.\n"
            "Libration point: a halo or planar Lyapunov orbit near L1 or L2 of the Sun-Earth or "
            "Earth-Moon system, computed from its size."
        )
        layout.addWidget(self.type_combo)
        # The user picks the type on a segmented control (docs/ux-audit.md
        # U-14); the combo stays as the model, hidden, so from_dataclass()
        # and code set the type without the switch's question.
        self.type_combo.setVisible(False)
        self._central_body_provider = None
        segments = QFrame()
        segments.setObjectName("segmentedControl")
        segment_row = QHBoxLayout(segments)
        segment_row.setContentsMargins(0, 0, 0, 0)
        segment_row.setSpacing(0)
        self.type_group = QButtonGroup(self)
        self.type_buttons = {}
        for orbit_type in ORBIT_IC_TYPES:
            button = QPushButton(_TYPE_BUTTON_LABELS.get(orbit_type, _TYPE_LABELS[orbit_type]))
            button.setObjectName("segmentButton")
            button.setCheckable(True)
            button.setProperty("orbitType", orbit_type)
            button.setToolTip(self.type_combo.toolTip())
            self.type_group.addButton(button)
            self.type_buttons[orbit_type] = button
            segment_row.addWidget(button)
        segment_row.addStretch(1)
        self.type_group.buttonClicked.connect(self._on_type_clicked)
        layout.addWidget(segments)
        # A real orbit from another tool (CCSDS 502.0-B-3; ccsds-import on the command line).
        self.import_ccsds_button = QPushButton("Import CCSDS OPM/OMM...")
        self.import_ccsds_button.setToolTip(
            "Set the orbit from a CCSDS orbit message: an OPM (a state vector at its epoch) becomes a "
            "Cartesian state, a TLE-based OMM a TLE. The scenario keeps the file's path and SHA-256.")
        self.import_ccsds_button.clicked.connect(self._on_import_ccsds)
        import_row = QHBoxLayout()
        import_row.setContentsMargins(0, 0, 0, 0)
        import_row.addWidget(self.import_ccsds_button)
        import_row.addStretch(1)
        layout.addLayout(import_row)

        if native_pages.library() is not None:
            layout.addWidget(self._take_native_fields())
        else:
            self.stack = QStackedWidget()
            layout.addWidget(self.stack)
            self._build_classical_elements_page()
            self._build_cartesian_page()
            self._build_tle_page()
            self._build_libration_page()
        self._connect_fields()

        self.type_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.type_combo.currentIndexChanged.connect(self._sync_type_buttons)
        self.type_combo.currentIndexChanged.connect(self.changed)
        self._sync_type_buttons()
        self.anomaly_type_combo.currentIndexChanged.connect(self._tag_fields)
        self._tag_fields()
        finish_form(self)  # units in the fields, optional groups collapse (M4a)

    def _take_native_fields(self) -> native_pages.NativePage:
        """The four types' fields as a C++ page (``cpp/pages/orbit_page.cpp``,
        decision CPP-12), under the names of the fields made here."""
        page = native_pages.NativePage("orbit")
        for name, path in {**_FIELD_PATHS, **_NATIVE_FIELDS}.items():
            if name != "type_combo":
                setattr(self, name, page.field(path))
        self.mark_notes = {field: page.put(f"{field} mark", ValueMarkNote("deg"))
                           for field in ("inclination_deg", "raan_deg")}
        self.element_frame_row_label = page.row_of(self.element_frame_combo).labelForField(self.element_frame_combo)
        self._libration_form = page.row_of(self.libration_branch)
        return page

    def _connect_fields(self) -> None:
        """What the fields do, whoever made them."""
        self.element_frame_combo.currentIndexChanged.connect(self._on_element_frame_changed)
        for field, note in self.mark_notes.items():
            note.reason_requested.connect(lambda field=field: self.reason_requested.emit(field))
        self.sso_inclination_button.clicked.connect(self._on_compute_sso_inclination)
        self.sso_raan_button.clicked.connect(self._on_compute_sso_raan)
        self.anomaly_type_combo.currentIndexChanged.connect(self.changed)
        for line in (self.tle_line1, self.tle_line2):
            line.textChanged.connect(self.changed)
            line.textChanged.connect(self._refresh_tle_status)
        for combo in (self.libration_system, self.libration_point, self.libration_family, self.libration_branch):
            combo.currentIndexChanged.connect(self.changed)
        self.libration_system.currentIndexChanged.connect(self._on_libration_system_changed)
        self.libration_point.currentIndexChanged.connect(self._on_libration_system_changed)
        self.libration_point.currentIndexChanged.connect(self._sync_libration_families)
        self.libration_family.currentIndexChanged.connect(self._sync_libration_branch)
        for box in (self.sma_km, self.ecc, self.inc_deg, self.raan_deg, self.aop_deg, self.anomaly_deg,
                    self.pos_x_km, self.pos_y_km, self.pos_z_km, self.vel_x_km_s, self.vel_y_km_s, self.vel_z_km_s,
                    self.libration_amplitude_km, self.libration_phase_deg, self.libration_y_amplitude_km,
                    self.libration_z_phase_deg):
            box.valueChanged.connect(self.changed)
        self._sync_libration_families()
        self._sync_libration_branch()

    def _tag_fields(self, *_args) -> None:
        """Tag each widget with its field of the orbit (gui.field_paths);
        the anomaly's box edits the anomaly its type names."""
        tag_fields(self, _FIELD_PATHS)
        for button in self.type_buttons.values():
            tag(button, "type")
        anomaly = self.anomaly_type_combo.currentData() or "true"
        tag(self.anomaly_deg, f"{anomaly}_anomaly_deg")

    def set_central_body_provider(self, provider) -> None:
        """``provider`` returns the scenario's central body, for converting
        between orbit types and for the frame note; Earth when unset."""
        self._central_body_provider = provider
        self.refresh_frame_note()

    def refresh_frame_note(self) -> None:
        """Show, for a central body other than Earth, that the classical
        elements are Earth-equator J2000 elements (audit 2026-12 SIM-07).
        Called when the page is shown: the central body is set on another
        page."""
        try:
            body = self._central_body_provider() if self._central_body_provider else "earth"
        except Exception:  # noqa: BLE001 -- a provider of a half-built editor; the note is a hint only
            body = "earth"
        text = body_frame_note_text(body or "earth")
        self.body_frame_note.setText(text)
        self.body_frame_note.setVisible(bool(text))
        other_body = bool(text)
        labels = element_frame_labels(body or "earth")
        for index in range(self.element_frame_combo.count()):
            self.element_frame_combo.setItemText(index, labels[self.element_frame_combo.itemData(index)])
        framed = self.element_frame_combo.currentData() == "body_equator"
        # A body-equator orbit stays visible around the Earth too, so the problem it gives can be fixed here.
        self.element_frame_combo.setVisible(other_body or framed)
        self.element_frame_row_label.setVisible(other_body or framed)

    def _on_element_frame_changed(self, *_args) -> None:
        """The user picked the other element plane: the same orbit, its
        elements measured from that plane (audit 2026-12 SIM-07). Without an
        epoch or a pole the numbers stay and the line under the box says so."""
        new_frame = self.element_frame_combo.currentData()
        old_frame = "body_equator" if new_frame == "eme2000" else "eme2000"
        current = self.to_dataclass("classical_elements")
        current.element_frame = old_frame
        try:
            central_body = self._central_body_provider() if self._central_body_provider else "earth"
            epoch = self._epoch_provider() if self._epoch_provider else None
            converted = orbit_conversion.reframe(current, new_frame, central_body, epoch)
        except (orbit_conversion.OrbitConversionError, ValueError, TypeError) as exc:
            self.element_frame_status.setText(f"The numbers were kept, so the orbit moved: {exc}")
        else:
            self.from_dataclass(converted)
            label = self.element_frame_combo.currentText()
            self.element_frame_status.setText(f"The elements were converted to {label}; the orbit did not move.")
        self.element_frame_status.setVisible(True)
        self.refresh_frame_note()
        self.changed.emit()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        self.refresh_frame_note()
        super().showEvent(event)

    def _sync_type_buttons(self) -> None:
        button = self.type_buttons.get(self.type_combo.currentData())
        if button is not None:
            button.setChecked(True)

    def _on_type_clicked(self, button) -> None:
        """The user picked another orbit type: convert the orbit to it, or
        use that page's own values, as they choose -- never silently (U-14)."""
        new_type = button.property("orbitType")
        old_type = self.type_combo.currentData()
        if new_type == old_type:
            return
        current = self.to_dataclass()
        own = self.to_dataclass(new_type)
        converted, reason = None, ""
        try:
            central_body = self._central_body_provider() if self._central_body_provider else "earth"
            epoch = self._epoch_provider() if self._epoch_provider else None
            converted = orbit_conversion.convert(current, new_type, central_body, epoch,
                                                 anomaly_type=self.anomaly_type_combo.currentData(),
                                                 element_frame=self.element_frame_combo.currentData() or "eme2000")
        except (orbit_conversion.OrbitConversionError, ValueError, TypeError) as exc:
            reason = str(exc)
        choice = ask_orbit_switch(self, _TYPE_LABELS[old_type], _TYPE_LABELS[new_type], current, converted,
                                  own if orbit_rows(own) else None, reason)
        if choice == "convert" and converted is not None:
            if new_type == "classical_elements":
                self.anomaly_type_combo.setCurrentIndex(self.anomaly_type_combo.findData(converted.anomaly_type))
            self.from_dataclass(converted)
        elif choice == "keep":
            self.type_combo.setCurrentIndex(self.type_combo.findData(new_type))
        else:
            self._sync_type_buttons()

    def set_epoch_setter(self, setter) -> None:
        """``setter(epoch_utc)`` moves the scenario epoch, when an imported
        OPM's state is at another time and the user agrees."""
        self._epoch_setter = setter

    def _on_import_ccsds(self) -> None:
        from .ccsds_dialogs import ORBIT_FILTER

        path, _ = QFileDialog.getOpenFileName(self, "Import an orbit (CCSDS OPM or OMM)", "", ORBIT_FILTER)
        if path:
            self.import_ccsds(path)

    def import_ccsds(self, path) -> bool:
        """Set the orbit from the OPM or TLE-based OMM at ``path``, as
        ``ccsds-import`` does: an OPM's state is at its own epoch, so when
        that is not the scenario's the user is asked to move the scenario
        epoch to it (or nothing changes). Emits :attr:`orbit_imported`;
        returns whether the orbit was set."""
        from pathlib import Path

        from .. import ccsds_files
        from ..engine import ccsds_odm
        from ..schema.epochs import parse_epoch_utc

        name = Path(path).name
        central_body = self._central_body_provider() if self._central_body_provider else "earth"
        try:
            orbit, epoch, notes, file_format = ccsds_files.orbit_from_file(path, central_body)
        except OSError as exc:
            report(self, f"Could not read {name}: {exc.strerror or exc}")
            return False
        except ccsds_odm.OdmError as exc:
            issues = "\n".join(str(issue) for issue in getattr(exc, "issues", []))
            report(self, f"Could not import the orbit from {name}: {exc}" + (f"\n{issues}" if issues else ""))
            return False
        if epoch is not None:
            scenario_epoch = self._epoch_provider() if self._epoch_provider else ""
            try:
                same = abs((epoch - parse_epoch_utc(scenario_epoch)).total_seconds()) <= 1e-3  # [s]
            except ValueError:
                same = False
            if not same:
                if self._epoch_setter is None:
                    report(self, f"The OPM's state is at {epoch.isoformat()} UTC, not at the scenario epoch "
                                 f"{scenario_epoch}: set the scenario epoch to it first")
                    return False
                answer = QMessageBox.question(
                    self, "Move the scenario epoch?",
                    f"The state in {name} is at {epoch.isoformat()} UTC; the scenario starts at "
                    f"{scenario_epoch or '(no epoch)'}.\n\nMove the scenario epoch to the OPM's? Every spacecraft "
                    "then starts at that time.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel)
                if answer != QMessageBox.StandardButton.Yes:
                    return False
                self._epoch_setter(epoch.isoformat())
        self.from_dataclass(orbit)
        self.changed.emit()
        self.orbit_imported.emit(str(path), file_format)
        kind = "OPM" if file_format == "ccsds_opm" else "OMM"
        if notes:
            report(self, f"Orbit imported from {name} ({kind}), with {len(notes)} note(s):\n" + "\n".join(notes),
                   kind="warning")
        else:
            report(self, f"Orbit imported from {name} ({kind})", kind="success")
        return True

    def set_epoch_provider(self, provider) -> None:
        """``provider`` is a zero-argument callable returning this
        scenario's current ``epoch_utc`` string, e.g.
        ``lambda: self.epoch_edit.text().strip()`` from
        ``ScenarioEditorWidget`` (plumbed down through
        ``SpacecraftEditorDialog``/``SpacecraftListWidget``).
        """
        self._epoch_provider = provider

    def _build_classical_elements_page(self) -> None:
        page = QWidget()
        form = QFormLayout(page)
        self.sma_km = _spin(1.0, 1.0e7, decimals=3, step=10.0, value=7000.0)
        self.ecc = _spin(0.0, 0.999999, decimals=6, step=0.001)
        self.inc_deg = _spin(0.0, 180.0, decimals=4, step=1.0)
        self.raan_deg = _spin(0.0, 360.0, decimals=4, step=1.0)
        self.aop_deg = _spin(0.0, 360.0, decimals=4, step=1.0)
        self.sma_km.setToolTip(
            "Half the distance across the orbit's long axis, measured from Earth's center – "
            "sets the orbit's SIZE and, by Kepler's third law, its PERIOD. Bigger = slower, "
            "longer orbit (e.g. ~6778 km is a ~400 km-altitude LEO with a ~92.6 min period; "
            "~42164 km is geostationary, one orbit per sidereal day)."
        )
        self.ecc.setToolTip(
            "How far from circular the orbit is. 0 = perfectly circular (constant altitude). "
            "Closer to 1 = a more stretched ellipse (low, fast periapsis; high, slow apoapsis). "
            "Values at or above 1 describe an escape/hyperbolic trajectory, not a closed orbit, "
            "so this field is capped below 1."
        )
        self.inc_deg.setToolTip(
            "Tilt of the orbit plane relative to Earth's mean equator of J2000 (EME2000), or, around "
            "another body with Element plane set to its equator, to that body's equator. "
            "0° = equatorial (orbits "
            "directly above the equator); 90° = polar (passes over both poles); around "
            "97-98° at low altitude gives a Sun-synchronous orbit (see the RAAN field below) "
            "that revisits the same local solar time on every pass."
        )
        self.raan_deg.setToolTip(
            "Right ascension of the ascending node – rotates the WHOLE orbit plane around "
            "Earth's spin axis, fixing where (in inertial space) the spacecraft crosses the "
            "equator heading north. Combined with inclination, this sets which longitudes the "
            "ground track passes over and, for a Sun-synchronous orbit, the local time of day "
            "those passes happen at."
        )
        self.aop_deg.setToolTip(
            "Argument of periapsis – rotates the ellipse's long axis WITHIN its own orbit "
            "plane, fixing where in the orbit the closest approach to Earth (periapsis) falls "
            "relative to the ascending node. Has no effect for a circular orbit (eccentricity "
            "0), since a circle has no distinct closest point."
        )
        form.addRow("Frame", _frame_label("osculating Keplerian elements"))
        self.body_frame_note = QLabel()
        self.body_frame_note.setWordWrap(True)
        set_role(self.body_frame_note, tone="caution")
        self.body_frame_note.setVisible(False)
        form.addRow(self.body_frame_note)
        # The plane the elements are measured from (schema 28, audit 2026-12 SIM-07): shown only around
        # another body than the Earth. A switch converts the elements, so the orbit stays where it was.
        self.element_frame_combo = ComboBox()
        for frame, text in element_frame_labels("earth").items():
            self.element_frame_combo.addItem(text, userData=frame)
        self.element_frame_combo.setToolTip(
            "The plane the inclination, RAAN and argument of periapsis are measured from. Earth's equator "
            "(EME2000) is the default for every central body. The body's equator takes its IAU rotation pole "
            "at the scenario epoch, with the RAAN counted from where that equator crosses Earth's. Switching "
            "converts the elements, so the orbit itself does not move.")
        self.element_frame_status = QLabel()
        self.element_frame_status.setWordWrap(True)
        set_role(self.element_frame_status, tone="secondary")
        self.element_frame_status.setVisible(False)
        self.element_frame_row_label = QLabel("Element plane")
        form.addRow(self.element_frame_row_label, self.element_frame_combo)
        form.addRow(self.element_frame_status)
        form.addRow("Semi-major axis [km]", self.sma_km)
        form.addRow("Eccentricity [-]", self.ecc)
        form.addRow("Inclination [deg]", self.inc_deg)
        self.mark_notes = {"inclination_deg": ValueMarkNote("deg"), "raan_deg": ValueMarkNote("deg")}
        form.addRow(self.mark_notes["inclination_deg"])

        # Sun-synchronous helper (Phase 6 audit fix): previously, the only
        # way to reproduce 12 of the 20 bundled templates' own
        # Sun-synchronous orbit by hand was to read this project's own
        # generator-script source -- sun_synchronous_inclination_deg()/
        # raan_for_ltan_deg() (engine.orbit_design, Basilisk-free) were
        # never exposed anywhere in the GUI. These buttons compute a
        # value and WRITE it into the existing spin box above/below --
        # still editable afterward, same "compute a sane starting point,
        # let the user keep tweaking" spirit as this app's other
        # generator dialogs (e.g. "Generate Walker constellation...").
        sso_incl_button = QPushButton("Compute Sun-sync inclination for this altitude")
        self.sso_inclination_button = sso_incl_button
        sso_incl_button.setToolTip(
            "Overwrites Inclination above with the value whose J2 secular nodal regression "
            "rate matches the Sun's own apparent motion, computed from the Semi-major axis "
            "and Eccentricity above (engine.orbit_design.sun_synchronous_inclination_deg()). "
            "It leaves out that the Earth's axis has moved since 2000: in 2030 the local time "
            "can drift by up to half an hour a year. Orbit › Orbit design includes it."
        )
        form.addRow(sso_incl_button)

        raan_ltan_row = QHBoxLayout()
        sso_raan_button = QPushButton("Compute RAAN for LTAN...")
        self.sso_raan_button = sso_raan_button
        sso_raan_button.setToolTip(
            "Overwrites RAAN below with the value that puts this orbit's ascending node at "
            "the local time of ascending node (LTAN) entered here, at this scenario's own "
            "epoch: the mean Sun's right ascension in EME2000 (J2000) + 15°/h × (LTAN − 12 h) "
            "(engine.orbit_design.raan_for_ltan_deg())."
        )
        self.sso_ltan_hour = _spin(0.0, 24.0, decimals=2, step=0.5, value=DEFAULT_LTAN_HOUR)
        self.sso_ltan_hour.setSuffix(" h LTAN")
        self.sso_ltan_hour.setToolTip(
            "Local time of ascending node (24h clock), in local mean solar time (the mean Sun, "
            "as LTAN is usually given) – 10.5 (10:30 AM) is the most common "
            "real choice for an Earth-observation/commercial smallsat."
        )
        raan_ltan_row.addWidget(sso_raan_button)
        raan_ltan_row.addWidget(self.sso_ltan_hour)
        raan_ltan_row.addStretch(1)  # the button and the hour at their own widths (UI audit UI-26)
        form.addRow(raan_ltan_row)

        form.addRow("RAAN [deg]", self.raan_deg)
        form.addRow(self.mark_notes["raan_deg"])
        form.addRow("Argument of periapsis [deg]", self.aop_deg)

        # One shared angle field for whichever anomaly the user wants to
        # specify -- switching the combo box just relabels what the number
        # means (see schema.scenario.OrbitIC.anomaly_type); it does NOT
        # convert the displayed value, since true and mean anomaly aren't
        # numerically close in general and silently reinterpreting a typed
        # number would be more confusing than resetting it to 0.
        self.anomaly_type_combo = ComboBox()
        for anomaly_type in ANOMALY_TYPES:
            self.anomaly_type_combo.addItem(_ANOMALY_TYPE_LABELS[anomaly_type], userData=anomaly_type)
        self.anomaly_type_combo.setToolTip(
            "How the spacecraft's starting position ALONG the orbit (below) is specified. "
            "True anomaly is the real geometric angle from periapsis – easiest to visualize. "
            "Mean anomaly is a fictitious angle that increases at a constant rate over one "
            "orbit – easier for picking an exact starting TIME offset, but not the same "
            "number as true anomaly except in a circular orbit. Switching this does NOT "
            "convert the typed value below (the two scales aren't numerically close in "
            "general); it resets it to 0 to avoid a silently wrong carry-over."
        )
        self.anomaly_deg = _spin(0.0, 360.0, decimals=4, step=1.0)
        self.anomaly_deg.setToolTip(
            "Where the spacecraft starts along the orbit at the epoch, as the angle type "
            "selected on the left. 0° = starting exactly at periapsis (closest approach)."
        )
        self.anomaly_deg.setSuffix(units.suffix("deg"))  # its label is the anomaly type's choice, not "[deg]"
        form.addRow(self.anomaly_type_combo, self.anomaly_deg)
        self.stack.addWidget(page)

    def _build_cartesian_page(self) -> None:
        page = QWidget()
        form = QFormLayout(page)
        self.pos_x_km = _spin(-1.0e9, 1.0e9, decimals=3, step=100.0, value=7000.0)
        self.pos_y_km = _spin(-1.0e9, 1.0e9, decimals=3, step=100.0)
        self.pos_z_km = _spin(-1.0e9, 1.0e9, decimals=3, step=100.0)
        self.vel_x_km_s = _spin(-100.0, 100.0, decimals=6, step=0.1)
        self.vel_y_km_s = _spin(-100.0, 100.0, decimals=6, step=0.1, value=7.5)
        self.vel_z_km_s = _spin(-100.0, 100.0, decimals=6, step=0.1)
        for box in (self.pos_x_km, self.pos_y_km, self.pos_z_km):
            box.setToolTip(
                "Spacecraft position at the epoch, in the inertial frame EME2000 (SPICE J2000), centred on the central body "
                "frame – not a frame that rotates with Earth, so these numbers don't 'point' "
                "at a fixed place on the ground the way latitude/longitude would. Distance "
                "from Earth's center, not altitude above the surface."
            )
        for box in (self.vel_x_km_s, self.vel_y_km_s, self.vel_z_km_s):
            box.setToolTip(
                "Spacecraft velocity at the epoch, in the same Earth-centered inertial frame as "
                "the position above. Position and velocity together fully determine the orbit "
                "– get either one wrong and the resulting orbit can look nothing like what "
                "you intended (e.g. a mismatched speed turns a circular orbit into a highly "
                "elliptical, or escaping, one)."
            )
        form.addRow("Frame", _frame_label("position and velocity"))
        form.addRow("Position X [km]", self.pos_x_km)
        form.addRow("Position Y [km]", self.pos_y_km)
        form.addRow("Position Z [km]", self.pos_z_km)
        form.addRow("Velocity X [km/s]", self.vel_x_km_s)
        form.addRow("Velocity Y [km/s]", self.vel_y_km_s)
        form.addRow("Velocity Z [km/s]", self.vel_z_km_s)
        self.stack.addWidget(page)

    def _build_tle_page(self) -> None:
        page = QWidget()
        form = QFormLayout(page)
        self.tle_line1 = QLineEdit()
        self.tle_line1.setPlaceholderText("1 25544U 98067A   24001.00000000  .00000000  00000-0  00000-0 0  9990")
        self.tle_line1.setToolTip(
            "The FIRST of a real satellite's two-line element (TLE) lines – starts with '1', "
            "encodes its catalog number, epoch, and drag term. Copy both lines exactly as "
            "published (e.g. from CelesTrak) – a single changed character produces a garbage "
            "or rejected orbit."
        )
        self.tle_line2 = QLineEdit()
        self.tle_line2.setPlaceholderText("2 25544  51.6400   0.0000 0000000   0.0000   0.0000 15.50000000000000")
        self.tle_line2.setToolTip(
            "The SECOND of the same satellite's two TLE lines – starts with '2', encodes the "
            "classical orbital elements (inclination, RAAN, eccentricity, etc.) at that epoch. "
            "Must be the matching second line for the SAME satellite as line 1 above."
        )
        form.addRow("TLE line 1", self.tle_line1)
        form.addRow("TLE line 2", self.tle_line2)
        frame_note = QLabel("TEME (SGP4) -> EME2000, propagated to the scenario epoch")
        frame_note.setToolTip("SGP4 propagates the TLE from its own epoch to the scenario epoch; the state "
                              "is then rotated from TEME of date to EME2000 (IAU 1976/1980).")
        form.addRow("Frame", frame_note)
        self.tle_status = QLabel("")
        self.tle_status.setWordWrap(True)
        form.addRow("TLE epoch", self.tle_status)
        self.stack.addWidget(page)

    def _build_libration_page(self) -> None:
        page = QWidget()
        form = QFormLayout(page)
        self.libration_system = ComboBox()
        for system in LIBRATION_SYSTEMS:
            self.libration_system.addItem(_LIBRATION_SYSTEM_LABELS[system], userData=system)
        self.libration_system.setToolTip(
            "The three-body system: Sun-Earth (its L1 and L2 are about 1.5 million km from the Earth, toward "
            "and away from the Sun) or Earth-Moon (about 58,000 km and 64,000 km from the Moon). The Sun-Earth "
            "system takes the Earth-Moon barycentre as its smaller body.")
        self.libration_point = ComboBox()
        for point in LIBRATION_POINTS:
            self.libration_point.addItem(point, userData=point)
        self.libration_point.setToolTip(
            "L1 lies between the two bodies, L2 beyond the smaller one and L3 beyond the larger one, on the line "
            "through both. L4 leads the smaller body by 60° on its orbit, L5 trails it.")
        self.libration_family = ComboBox()
        for family in LIBRATION_FAMILIES:
            self.libration_family.addItem(_LIBRATION_FAMILY_LABELS[family], userData=family)
        self.libration_family.setToolTip(
            "Halo: a three-dimensional periodic orbit around L1 or L2 (as SOHO, JWST and Gaia fly).\n"
            "Planar Lyapunov: a periodic orbit in the plane of the two bodies' orbit, around L1, L2 or L3.\n"
            "Lissajous: a three-dimensional orbit around L1 or L2 that never quite repeats (as WMAP and Planck "
            "flew), with its own in-plane and out-of-plane sizes.\n"
            "Short-period planar: a periodic orbit around L4 or L5 in the plane of the two bodies' orbit.\n"
            "A point offers only the families it has.")
        self.libration_branch = ComboBox()
        for branch in LIBRATION_BRANCHES:
            self.libration_branch.addItem(_LIBRATION_BRANCH_LABELS[branch], userData=branch)
        self.libration_branch.setToolTip(
            "Halo only: northern puts the orbit's largest out-of-plane distance above the plane of the two "
            "bodies' orbit (toward their orbit's angular momentum), southern below it.")
        self.libration_amplitude_km = _spin(1.0, max(LIBRATION_MAX_AMPLITUDE_KM.values()), decimals=1,
                                            step=1000.0, value=LIBRATION_DEFAULT_AMPLITUDE_KM["sun_earth"])
        self.libration_amplitude_km.setToolTip(
            "The orbit's size: for a halo or a Lissajous orbit its largest distance from the point out of the "
            "plane of the two bodies' orbit, for a planar Lyapunov orbit its largest distance from the point along "
            "the line through both bodies, for a short-period orbit its largest distance from the point. At the "
            "bodies' mean distance; the run scales it with their real distance at the epoch.")
        self.libration_y_amplitude_km = _spin(1.0, max(LIBRATION_MAX_AMPLITUDE_KM.values()), decimals=1,
                                              step=1000.0, value=LIBRATION_DEFAULT_AMPLITUDE_KM["sun_earth"])
        self.libration_y_amplitude_km.setToolTip(
            "Lissajous only: the orbit's largest distance from the point in the plane of the two bodies' orbit, "
            "across the line through both.")
        self.libration_phase_deg = _spin(0.0, 360.0, decimals=2, step=10.0)
        self.libration_phase_deg.setToolTip(
            "Where on the orbit the spacecraft starts, as a fraction of one period in degrees: 0° is where the "
            "orbit crosses the plane through the two bodies, perpendicular to their orbit, on the side away from "
            "the smaller body; 180° is half a period later. Around L4 and L5, 0° is where the orbit is farthest "
            "from the point. Lissajous: the phase of the in-plane motion at the start.")
        self.libration_z_phase_deg = _spin(0.0, 360.0, decimals=2, step=10.0)
        self.libration_z_phase_deg.setToolTip(
            "Lissajous only: the phase of the out-of-plane motion at the start. 0° starts at the largest "
            "distance above the plane, 90° crossing it downward.")
        form.addRow("System", self.libration_system)
        form.addRow("Point", self.libration_point)
        form.addRow("Orbit family", self.libration_family)
        form.addRow("Halo branch", self.libration_branch)
        form.addRow("Amplitude [km]", self.libration_amplitude_km)
        form.addRow("In-plane amplitude [km]", self.libration_y_amplitude_km)
        form.addRow("Start phase [deg]", self.libration_phase_deg)
        form.addRow("Out-of-plane phase [deg]", self.libration_z_phase_deg)
        self._libration_form = form
        note = QLabel(
            "SpaceMissionStudio finds the orbit in the circular restricted three-body problem (Richardson's "
            "third-order guess and Howell's differential correction; a Lissajous orbit by multiple shooting over "
            "four revolutions) and starts it on the real "
            "Sun's and Moon's positions at the scenario epoch. The run needs the Earth as central body and the "
            "Sun (Sun-Earth) or the Moon (Earth-Moon) as third body. These orbits are unstable: without station "
            "keeping the spacecraft leaves the orbit, typically within one revolution. Orbits around L4 and L5 "
            "are stable.")
        note.setWordWrap(True)
        set_role(note, tone="secondary")
        form.addRow(note)
        frame_note = QLabel("Rotating frame of the two bodies -> EME2000 (Earth-centred) at the scenario epoch")
        frame_note.setWordWrap(True)  # the page is no wider than the other orbit pages
        frame_note.setToolTip("The orbit is computed in the frame that turns with the two bodies; the start state "
                              "is put into EME2000 (SPICE J2000) with the Sun's and Moon's states from DE430.")
        form.addRow("Frame", frame_note)
        self.stack.addWidget(page)

    def _sync_libration_branch(self, *_args) -> None:
        family = self.libration_family.currentData()
        self.libration_branch.setEnabled(family == "halo")
        for box in (self.libration_y_amplitude_km, self.libration_z_phase_deg):
            self._libration_form.setRowVisible(box, family == "lissajous")

    def _sync_libration_families(self, *_args) -> None:
        """Only the families the point has can be picked (LP-15 to LP-17); a family the point has not
        becomes its first."""
        point = self.libration_point.currentData()
        model = self.libration_family.model()
        for row in range(self.libration_family.count()):
            item = model.item(row)
            if item is not None:
                item.setEnabled(point in LIBRATION_FAMILY_POINTS[self.libration_family.itemData(row)])
        if point not in LIBRATION_FAMILY_POINTS.get(self.libration_family.currentData(), ()):
            first = next(row for row in range(self.libration_family.count())
                         if point in LIBRATION_FAMILY_POINTS[self.libration_family.itemData(row)])
            self.libration_family.setCurrentIndex(first)

    def _on_libration_system_changed(self, *_args) -> None:
        """An amplitude too large for the system and point picked becomes that system's typical one."""
        system = self.libration_system.currentData()
        point = self.libration_point.currentData()
        if system is None or point is None:
            return
        limit = LIBRATION_MAX_AMPLITUDE_KM[(system, point)]
        for box in (self.libration_amplitude_km, self.libration_y_amplitude_km):
            if box.value() > limit:
                box.setValue(min(LIBRATION_DEFAULT_AMPLITUDE_KM[system], limit / 2.0))

    def _refresh_tle_status(self) -> None:
        """TLE epoch and its distance from the scenario epoch, or the format
        problem (checksum, length, line numbers)."""
        line1, line2 = self.tle_line1.text().strip(), self.tle_line2.text().strip()
        if not line1 or not line2:
            self.tle_status.setText("")
            return
        try:
            epoch = tle.tle_epoch_utc(tle.parse(line1, line2))
        except tle.TLEError as exc:
            self.tle_status.setText(str(exc))
            return
        text = f"{epoch:%Y-%m-%d %H:%M:%S} UTC"
        epoch_utc = (self._epoch_provider() if self._epoch_provider else "").strip()
        if epoch_utc:
            try:
                age_days = tle.state_at(line1, line2, epoch_utc).age_days
                text += f" ({abs(age_days):.1f} d {'before' if age_days >= 0 else 'after'} the scenario epoch)"
            except (tle.TLEError, ValueError) as exc:
                text += f" – {exc}"
        self.tle_status.setText(text)

    def _on_compute_sso_inclination(self) -> None:
        sma_km, ecc = self.sma_km.value(), self.ecc.value()
        value = sun_synchronous_inclination_deg(sma_km, ecc)
        self.inc_deg.setValue(value)
        self.value_computed.emit("inclination_deg", self.inc_deg.value(),
                                 f"Sun-synchronous inclination at a = {sma_km:g} km, e = {ecc:g} "
                                 f"(engine.orbit_design), rounded to {self.inc_deg.decimals()} decimals")

    def _on_compute_sso_raan(self) -> None:
        epoch_utc = (self._epoch_provider() if self._epoch_provider else "").strip()
        if not epoch_utc:
            report(self, "No epoch set: give the scenario an Epoch (UTC) before computing the RAAN for an LTAN",
                   kind="warning")
            return
        try:
            value = raan_for_ltan_deg(epoch_utc, self.sso_ltan_hour.value())
        except ValueError as exc:
            report(self, f"The scenario's Epoch (UTC) {epoch_utc!r} is not an ISO 8601 date and time: {exc}",
                   kind="warning")
            return
        self.raan_deg.setValue(value)
        self.value_computed.emit("raan_deg", self.raan_deg.value(),
                                 f"RAAN for an LTAN of {self.sso_ltan_hour.value():g} h at {epoch_utc} "
                                 f"(engine.orbit_design), rounded to {self.raan_deg.decimals()} decimals")

    def show_value_marks(self, marks: dict) -> None:
        """``{field: (status, mark, value used, what it changes)}`` of this
        orbit's marked fields; a field not in it shows no note."""
        for field, note in self.mark_notes.items():
            note.show_mark(*marks.get(field, (None, None, None, ())))

    def to_dataclass(self, orbit_type: str | None = None) -> OrbitIC:
        """The orbit on the current type's page, or on ``orbit_type``'s."""
        orbit_type = orbit_type or self.type_combo.currentData()
        if orbit_type == "classical_elements":
            anomaly_type = self.anomaly_type_combo.currentData()
            return OrbitIC(
                type=orbit_type,
                semi_major_axis_km=self.sma_km.value(),
                eccentricity=self.ecc.value(),
                inclination_deg=self.inc_deg.value(),
                raan_deg=self.raan_deg.value(),
                arg_periapsis_deg=self.aop_deg.value(),
                anomaly_type=anomaly_type,
                true_anomaly_deg=self.anomaly_deg.value() if anomaly_type == "true" else None,
                mean_anomaly_deg=self.anomaly_deg.value() if anomaly_type == "mean" else None,
                element_frame=self.element_frame_combo.currentData() or "eme2000",
            )
        if orbit_type == "cartesian":
            return OrbitIC(
                type=orbit_type,
                position_km=[self.pos_x_km.value(), self.pos_y_km.value(), self.pos_z_km.value()],
                velocity_km_s=[self.vel_x_km_s.value(), self.vel_y_km_s.value(), self.vel_z_km_s.value()],
            )
        if orbit_type == "libration_point":
            return OrbitIC(
                type=orbit_type,
                libration_system=self.libration_system.currentData(),
                libration_point=self.libration_point.currentData(),
                libration_family=self.libration_family.currentData(),
                libration_branch=self.libration_branch.currentData(),
                libration_amplitude_km=self.libration_amplitude_km.value(),
                libration_phase_deg=self.libration_phase_deg.value(),
                **({"libration_y_amplitude_km": self.libration_y_amplitude_km.value(),
                    "libration_z_phase_deg": self.libration_z_phase_deg.value()}
                   if self.libration_family.currentData() == "lissajous" else {}),
            )
        return OrbitIC(type=orbit_type, tle_line1=self.tle_line1.text(), tle_line2=self.tle_line2.text())

    def from_dataclass(self, orbit: OrbitIC) -> None:
        index = self.type_combo.findData(orbit.type)
        if index < 0:
            raise ValueError(f"OrbitIcWidget doesn't know orbit type {orbit.type!r}")
        self.type_combo.setCurrentIndex(index)
        self.stack.setCurrentIndex(index)

        if orbit.type == "classical_elements":
            self.sma_km.setValue(orbit.semi_major_axis_km or 0.0)
            self.ecc.setValue(orbit.eccentricity or 0.0)
            self.inc_deg.setValue(orbit.inclination_deg or 0.0)
            self.raan_deg.setValue(orbit.raan_deg or 0.0)
            self.aop_deg.setValue(orbit.arg_periapsis_deg or 0.0)
            anomaly_type = orbit.anomaly_type or "true"
            anomaly_index = self.anomaly_type_combo.findData(anomaly_type)
            self.anomaly_type_combo.setCurrentIndex(anomaly_index if anomaly_index >= 0 else 0)
            anomaly_value = orbit.mean_anomaly_deg if anomaly_type == "mean" else orbit.true_anomaly_deg
            self.anomaly_deg.setValue(anomaly_value or 0.0)
            frame_index = self.element_frame_combo.findData(getattr(orbit, "element_frame", "eme2000"))
            blocked = self.element_frame_combo.blockSignals(True)  # loading values is no switch to convert
            self.element_frame_combo.setCurrentIndex(frame_index if frame_index >= 0 else 0)
            self.element_frame_combo.blockSignals(blocked)
            self.refresh_frame_note()
        elif orbit.type == "cartesian":
            pos = orbit.position_km or [0.0, 0.0, 0.0]
            vel = orbit.velocity_km_s or [0.0, 0.0, 0.0]
            self.pos_x_km.setValue(pos[0])
            self.pos_y_km.setValue(pos[1])
            self.pos_z_km.setValue(pos[2])
            self.vel_x_km_s.setValue(vel[0])
            self.vel_y_km_s.setValue(vel[1])
            self.vel_z_km_s.setValue(vel[2])
        elif orbit.type == "tle":
            self.tle_line1.setText(orbit.tle_line1 or "")
            self.tle_line2.setText(orbit.tle_line2 or "")
        elif orbit.type == "libration_point":
            for combo, value in ((self.libration_system, orbit.libration_system),
                                 (self.libration_point, orbit.libration_point),  # before the family it allows
                                 (self.libration_family, orbit.libration_family),
                                 (self.libration_branch, orbit.libration_branch or "north")):
                found = combo.findData(value)
                combo.setCurrentIndex(found if found >= 0 else 0)
            self.libration_amplitude_km.setValue(orbit.libration_amplitude_km or 0.0)
            self.libration_phase_deg.setValue(orbit.libration_phase_deg or 0.0)
            if orbit.libration_family == "lissajous":
                self.libration_y_amplitude_km.setValue(orbit.libration_y_amplitude_km or 0.0)
                self.libration_z_phase_deg.setValue(orbit.libration_z_phase_deg or 0.0)


def describe_orbit(orbit: OrbitIC | None) -> str:
    """One line with an orbit's values, for the orbit-type switch."""
    if orbit is None:
        return ""
    if orbit.type == "classical_elements":
        anomaly = (f"mean anomaly {orbit.mean_anomaly_deg:.4f}°" if orbit.anomaly_type == "mean"
                   else f"true anomaly {orbit.true_anomaly_deg:.4f}°")
        return (f"a {orbit.semi_major_axis_km:.3f} km, e {orbit.eccentricity:.6f}, i {orbit.inclination_deg:.4f}°, "
                f"RAAN {orbit.raan_deg:.4f}°, arg. of periapsis {orbit.arg_periapsis_deg:.4f}°, {anomaly}")
    if orbit.type == "libration_point":
        from ..engine.libration_series import describe

        if orbit.libration_family == "lissajous":
            return f"{describe(orbit)}, amplitudes {orbit.libration_y_amplitude_km or 0.0:,.1f} km in plane and " \
                   f"{orbit.libration_amplitude_km:,.1f} km out of it, phases {orbit.libration_phase_deg:.2f}° and " \
                   f"{orbit.libration_z_phase_deg:.2f}°"
        return f"{describe(orbit)}, amplitude {orbit.libration_amplitude_km:,.1f} km, start phase " \
               f"{orbit.libration_phase_deg:.2f}°"
    if orbit.type == "cartesian":
        r = ", ".join(f"{v:.3f}" for v in orbit.position_km)
        v = ", ".join(f"{v:.6f}" for v in orbit.velocity_km_s)
        return f"r [{r}] km, v [{v}] km/s (EME2000 at the epoch)"
    lines = [line for line in (orbit.tle_line1, orbit.tle_line2) if line]
    return "\n".join(lines) if lines else "no TLE lines yet"


def orbit_rows(orbit: OrbitIC | None) -> list[tuple[str, str, str]]:
    """An orbit's values as ``(name, value, unit)`` rows, for a
    :class:`ValueSheet`."""
    if orbit is None:
        return []
    if orbit.type == "classical_elements":
        mean = orbit.anomaly_type == "mean"
        return [("Semi-major axis a", f"{orbit.semi_major_axis_km:.3f}", "km"),
                ("Eccentricity e", f"{orbit.eccentricity:.6f}", ""),
                ("Inclination i", f"{orbit.inclination_deg:.4f}", "°"),
                ("RAAN Ω", f"{orbit.raan_deg:.4f}", "°"),
                ("Argument of periapsis ω", f"{orbit.arg_periapsis_deg:.4f}", "°"),
                ("Mean anomaly M" if mean else "True anomaly ν",
                 f"{(orbit.mean_anomaly_deg if mean else orbit.true_anomaly_deg):.4f}", "°")]
    if orbit.type == "libration_point":
        rows = [("System", _LIBRATION_SYSTEM_LABELS.get(orbit.libration_system, str(orbit.libration_system)), ""),
                ("Point", str(orbit.libration_point), ""),
                ("Orbit family", _LIBRATION_FAMILY_LABELS.get(orbit.libration_family, str(orbit.libration_family)), "")]
        if orbit.libration_family == "halo":
            rows.append(("Halo branch", _LIBRATION_BRANCH_LABELS.get(orbit.libration_branch, ""), ""))
        rows.append(("Amplitude", f"{orbit.libration_amplitude_km or 0.0:,.1f}", "km"))
        if orbit.libration_family == "lissajous":
            rows.append(("In-plane amplitude", f"{orbit.libration_y_amplitude_km or 0.0:,.1f}", "km"))
        rows.append(("Start phase", f"{orbit.libration_phase_deg or 0.0:.2f}", "°"))
        if orbit.libration_family == "lissajous":
            rows.append(("Out-of-plane phase", f"{orbit.libration_z_phase_deg or 0.0:.2f}", "°"))
        return rows
    if orbit.type == "cartesian":
        rows = [(f"Position {axis}", f"{value:.3f}", "km") for axis, value in zip("xyz", orbit.position_km)]
        rows += [(f"Velocity v{axis}", f"{value:.6f}", "km/s") for axis, value in zip("xyz", orbit.velocity_km_s)]
        return rows
    return [(f"Line {number}", line, "") for number, line in ((1, orbit.tle_line1), (2, orbit.tle_line2)) if line]


_SHEET_NOTE = {"cartesian": "EME2000, at the scenario's epoch", "classical_elements": "Osculating, at the epoch",
               "libration_point": "Three-body orbit, started at the epoch"}


def _sheet(title: str, orbit: OrbitIC | None, empty: str) -> ValueSheet:
    note = _SHEET_NOTE.get(orbit.type, "") if orbit is not None else ""
    return ValueSheet(title, orbit_rows(orbit), note=note, empty=empty)


class OrbitSwitchDialog(QDialog):
    """What switching the orbit type does: convert the orbit (both sets of
    values shown side by side), or use the new page's own values, or cancel
    (U-14)."""

    def __init__(self, parent, old_label: str, new_label: str, current: OrbitIC | None,
                 converted: OrbitIC | None, own: OrbitIC | None, reason: str) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Switch to {new_label}")
        self.choice = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE["xl"], SPACE["xl"], SPACE["xl"], SPACE["xl"])
        layout.setSpacing(SPACE["lg"])
        layout.addWidget(set_role(QLabel(f"Switch the orbit to {new_label}?"), role="section-title"))
        if converted is not None:
            intro = (f"Convert and switch keeps the same orbit, written as a {new_label.lower()}. "
                     f"Use the page's values switches to what the {new_label} page holds now.")
        else:
            why = reason.strip().rstrip(".") or "the orbit cannot be converted"
            intro = (f"{why[:1].upper()}{why[1:]}. Use the page's values switches to the {new_label} page as it "
                     "is.")
        self.intro_label = set_role(QLabel(intro), tone="secondary")
        self.intro_label.setWordWrap(True)
        layout.addWidget(self.intro_label)
        sheets = QHBoxLayout()
        sheets.setSpacing(SPACE["xl"])
        self.current_sheet = _sheet(f"Now: {old_label}", current, "")
        self.converted_sheet = _sheet("After converting" if converted is not None else "Not converted",
                                      converted, "Nothing to convert to: see above.")
        self.own_sheet = _sheet(f"The {new_label} page now", own, "Empty: no values yet.")
        for sheet in (self.current_sheet, self.converted_sheet, self.own_sheet):
            sheets.addWidget(sheet, 1, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(sheets)
        buttons = QDialogButtonBox()
        self.convert_button = buttons.addButton("Convert and switch", QDialogButtonBox.ButtonRole.AcceptRole)
        self.convert_button.setEnabled(converted is not None)
        self.keep_button = buttons.addButton("Use the page's values", QDialogButtonBox.ButtonRole.ActionRole)
        self.keep_button.setToolTip(f"Switch to the {new_label} page as it is, without converting.")
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        self.convert_button.clicked.connect(self._on_convert)
        self.keep_button.clicked.connect(self._on_keep)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        default = self.convert_button if converted is not None else self.keep_button
        default.setDefault(True)
        set_role(default, variant="primary")

    def text(self) -> str:
        """What the dialog says, as plain text."""
        return "\n\n".join(part for part in (self.intro_label.text(), self.current_sheet.text(),
                                                self.converted_sheet.text(), self.own_sheet.text()) if part)

    def _on_convert(self) -> None:
        self.choice = "convert"
        self.accept()

    def _on_keep(self) -> None:
        self.choice = "keep"
        self.accept()


def ask_orbit_switch(parent, old_label: str, new_label: str, current: OrbitIC | None, converted: OrbitIC | None,
                     own: OrbitIC | None, reason: str):
    """"convert", "keep" or None (cancelled), from :class:`OrbitSwitchDialog`."""
    dialog = OrbitSwitchDialog(parent, old_label, new_label, current, converted, own, reason)
    dialog.exec()
    return dialog.choice
