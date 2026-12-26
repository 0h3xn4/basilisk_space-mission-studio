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
"""Tests for gui.orbit_ic_widget.OrbitIcWidget."""

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def widget(qtbot):
    from spacemissionstudio.gui.orbit_ic_widget import OrbitIcWidget

    w = OrbitIcWidget()
    qtbot.addWidget(w)
    return w


def test_default_is_classical_elements(widget):
    """The orbit form defaults to classical elements with a = 7000 km."""
    oe = widget.to_dataclass()
    assert oe.type == "classical_elements"
    assert oe.semi_major_axis_km == 7000.0


def test_editing_a_field_emits_changed_and_updates_value(widget, qtbot):
    """Editing the semi-major axis signals a change and gives the new value."""
    with qtbot.waitSignal(widget.changed, timeout=1000):
        widget.sma_km.setValue(8000.0)
    assert widget.to_dataclass().semi_major_axis_km == 8000.0


def test_compute_sso_inclination_button_writes_inc_deg(widget, qtbot):
    """Compute Sun-sync inclination fills in the inclination for the orbit's
    semi-major axis."""
    from spacemissionstudio.engine.orbit_design import sun_synchronous_inclination_deg

    widget.sma_km.setValue(6878.1366)
    widget.ecc.setValue(0.0)
    widget.inc_deg.setValue(0.0)
    widget.sso_inclination_button.click()
    assert widget.inc_deg.value() == pytest.approx(sun_synchronous_inclination_deg(6878.1366), abs=1.0e-6)


def test_compute_sso_raan_button_writes_raan_deg_using_epoch_provider(widget, qtbot):
    """Compute RAAN for LTAN fills in the RAAN for the scenario's epoch and the
    local time chosen."""
    from spacemissionstudio.engine.orbit_design import raan_for_ltan_deg

    widget.set_epoch_provider(lambda: "2030-01-01T00:00:00")
    widget.sso_ltan_hour.setValue(10.5)
    widget.raan_deg.setValue(0.0)
    widget.sso_raan_button.click()
    assert widget.raan_deg.value() == pytest.approx(raan_for_ltan_deg("2030-01-01T00:00:00", 10.5), abs=1.0e-6)


def test_compute_sso_raan_button_warns_with_no_epoch_provider(widget, qtbot, monkeypatch, reported):
    """Without an epoch, Compute RAAN warns and leaves the RAAN as it was."""
    widget.raan_deg.setValue(42.0)
    widget.sso_raan_button.click()
    assert len(reported) == 1 and reported[0][1] == "warning" and "No epoch set" in reported[0][0]  # no box
    assert widget.raan_deg.value() == 42.0  # left untouched


def test_switching_type_emits_changed_and_updates_dataclass(widget, qtbot):
    """Switching to Cartesian signals a change and gives a Cartesian orbit."""
    with qtbot.waitSignal(widget.changed, timeout=1000):
        widget.type_combo.setCurrentIndex(widget.type_combo.findData("cartesian"))
    cart = widget.to_dataclass()
    assert cart.type == "cartesian"
    assert cart.position_km == [7000.0, 0.0, 0.0]


@pytest.mark.parametrize("orbit_kwargs", [
    dict(type="classical_elements", semi_major_axis_km=6800.0, eccentricity=0.01,
         inclination_deg=45.0, raan_deg=10.0, arg_periapsis_deg=20.0, true_anomaly_deg=30.0),
    dict(type="classical_elements", semi_major_axis_km=6800.0, eccentricity=0.01,
         inclination_deg=45.0, raan_deg=10.0, arg_periapsis_deg=20.0,
         anomaly_type="mean", mean_anomaly_deg=15.0),
    dict(type="cartesian", position_km=[1.0, 2.0, 3.0], velocity_km_s=[4.0, 5.0, 6.0]),
    dict(type="tle", tle_line1="1 25544U", tle_line2="2 25544"),
])
def test_from_dataclass_round_trips(widget, orbit_kwargs):
    """Classical elements with true or mean anomaly, Cartesian and TLE orbits
    come back unchanged."""
    from spacemissionstudio.schema.scenario import OrbitIC

    orbit = OrbitIC(**orbit_kwargs)
    widget.from_dataclass(orbit)
    got = widget.to_dataclass()
    assert got == orbit


def test_default_classical_elements_uses_true_anomaly(widget):
    """The default classical elements give a true anomaly of 0 and no mean
    anomaly."""
    oe = widget.to_dataclass()
    assert oe.anomaly_type == "true"
    assert oe.true_anomaly_deg == 0.0
    assert oe.mean_anomaly_deg is None


def test_switching_anomaly_type_to_mean_updates_dataclass(widget, qtbot):
    """Switching to mean anomaly gives the typed mean anomaly and no true
    anomaly."""
    from spacemissionstudio.schema.scenario import ANOMALY_TYPES

    assert set(ANOMALY_TYPES) == {"true", "mean"}
    with qtbot.waitSignal(widget.changed, timeout=1000):
        widget.anomaly_type_combo.setCurrentIndex(widget.anomaly_type_combo.findData("mean"))
    widget.anomaly_deg.setValue(42.0)

    oe = widget.to_dataclass()
    assert oe.anomaly_type == "mean"
    assert oe.mean_anomaly_deg == 42.0
    assert oe.true_anomaly_deg is None


def test_from_dataclass_rejects_unknown_type(widget):
    """An orbit type the form does not know is refused."""
    from spacemissionstudio.schema.scenario import OrbitIC

    with pytest.raises(ValueError, match="doesn't know orbit type"):
        widget.from_dataclass(OrbitIC(type="wormhole"))


@pytest.mark.requirement("E-ST-10-09C 5.3.1b")
def test_tle_page_shows_the_tle_epoch_age_or_the_format_problem(widget):
    """Pasting a TLE shows its epoch and its distance from the scenario
    epoch; a wrong checksum shows the reason instead."""
    from spacemissionstudio.schema.scenario import OrbitIC

    line1 = "1 25544U 98067A   19343.69339541  .00001764  00000-0  38792-4 0  9991"
    line2 = "2 25544  51.6439 211.2001 0007417  17.6667  85.6398 15.50103472202482"
    widget.set_epoch_provider(lambda: "2019-12-20T00:00:00")
    widget.from_dataclass(OrbitIC(type="tle", tle_line1=line1, tle_line2=line2))
    assert widget.tle_status.text() == "2019-12-09 16:38:29 UTC (10.3 d before the scenario epoch)"
    widget.tle_line1.setText(line1[:-1] + "2")
    assert "checksum" in widget.tle_status.text()


def test_the_semi_major_axis_help_gives_the_right_altitude_and_period(widget):
    """Transparency audit 3.8: the help said ~6778 km was a ~500 km orbit of
    ~95 min. Its numbers must be the ones Kepler's third law gives (400 km,
    92.6 min), within the rounding the text shows."""
    import math
    import re

    from spacemissionstudio.engine.propellant_budget import MU_EARTH_M3_S2

    text = widget.sma_km.toolTip()
    match = re.search(r"~(\d+) km is a ~(\d+) km-altitude LEO with a ~([\d.]+) min period", text)
    assert match, text
    sma_km, altitude_km, period_min = (float(g) for g in match.groups())  # [km], [km], [min]
    assert abs(sma_km - 6378.137 - altitude_km) < 1.0  # [km] Earth's equatorial radius
    period = 2.0 * math.pi * math.sqrt((sma_km * 1e3) ** 3 / MU_EARTH_M3_S2) / 60.0  # [min]
    assert abs(period - period_min) < 0.05  # [min]


def test_the_frame_note_says_what_the_elements_are_measured_from_around_another_body(widget):
    """Around Mars, the Moon or Eros the Orbit page offers Element plane and
    says that a 90 deg inclination on Earth's equator is not polar to the
    body (audit 2026-12 SIM-07); around the Earth neither shows."""
    assert "Earth's mean equator" in widget.inc_deg.toolTip()
    assert "Element plane" in widget.inc_deg.toolTip() or "body's equator" in widget.inc_deg.toolTip()
    body = {"value": "earth"}
    widget.set_central_body_provider(lambda: body["value"])
    widget.refresh_frame_note()
    assert widget.body_frame_note.isHidden() and widget.element_frame_combo.isHidden()
    body["value"] = "mars barycenter"
    widget.refresh_frame_note()
    assert not widget.body_frame_note.isHidden() and not widget.element_frame_combo.isHidden()
    text = widget.body_frame_note.text()
    assert "Mars" in text and "Earth's equator" in text and "not polar" in text
    assert widget.element_frame_combo.itemText(1) == "Mars's equator at the epoch"
    body["value"] = "earth"
    widget.refresh_frame_note()
    assert widget.body_frame_note.isHidden() and widget.element_frame_combo.isHidden()


@pytest.mark.requires_basilisk
def test_switching_the_element_plane_converts_the_elements_and_keeps_the_orbit(widget):
    """Audit 2026-12 SIM-07: picking Mars's equator in Element plane turns
    the same orbit's elements into Mars-equator elements (an EME2000
    inclination of 90 deg is about 55 deg there), says so under the box,
    and the orbit saves with its plane; loading an orbit sets the plane
    without converting it again."""
    from spacemissionstudio.engine import orbit_conversion
    from spacemissionstudio.schema.scenario import OrbitIC

    widget.set_central_body_provider(lambda: "mars barycenter")
    widget.set_epoch_provider(lambda: "2030-01-01T00:00:00")
    typed = OrbitIC(type="classical_elements", semi_major_axis_km=3890.0, eccentricity=0.0, inclination_deg=90.0,
                    raan_deg=30.0, arg_periapsis_deg=0.0, true_anomaly_deg=10.0)
    widget.from_dataclass(typed)
    before = orbit_conversion.state_km(typed, "mars barycenter", "2030-01-01T00:00:00")
    widget.element_frame_combo.setCurrentIndex(widget.element_frame_combo.findData("body_equator"))
    orbit = widget.to_dataclass()
    assert orbit.element_frame == "body_equator"
    assert abs(orbit.inclination_deg - 90.0) > 10.0
    assert "converted" in widget.element_frame_status.text() and "did not move" in widget.element_frame_status.text()
    after = orbit_conversion.state_km(orbit, "mars barycenter", "2030-01-01T00:00:00")
    assert max(abs(a - b) for a, b in zip(before[0] + before[1], after[0] + after[1])) < 1e-6
    widget.from_dataclass(typed)  # an EME2000 orbit loaded: the plane follows it, the values are the typed ones
    assert widget.element_frame_combo.currentData() == "eme2000"
    assert widget.inc_deg.value() == pytest.approx(90.0)


def test_the_ltan_help_states_mean_solar_time_and_j2000(widget):
    """The LTAN the button uses is mean solar time and the RAAN it writes
    is a J2000 element (audit 2026-12 SIM-03)."""
    help_text = widget.sso_ltan_hour.toolTip() + widget.sso_raan_button.toolTip()
    assert "mean solar time" in help_text and "EME2000" in help_text


def test_libration_point_page_round_trips_its_orbit(widget):
    """The libration-point page shows an orbit's six fields and gives them back unchanged (I42-12)."""
    from spacemissionstudio.schema.scenario import OrbitIC

    orbit = OrbitIC(type="libration_point", libration_system="earth_moon", libration_point="L1",
                    libration_family="halo", libration_branch="south", libration_amplitude_km=12000.0,
                    libration_phase_deg=45.0)
    widget.from_dataclass(orbit)
    assert widget.stack.currentIndex() == 3 and widget.type_buttons["libration_point"].isChecked()
    assert widget.to_dataclass() == orbit
    orbit.validate()


def test_libration_branch_is_only_for_halos_and_amplitude_follows_the_system(widget):
    """The halo branch is off for a planar Lyapunov orbit; an amplitude too
    large for the Earth-Moon system becomes its typical one."""
    widget.from_dataclass(widget.to_dataclass("libration_point"))
    assert widget.libration_amplitude_km.value() == 300000.0
    widget.libration_family.setCurrentIndex(widget.libration_family.findData("lyapunov"))
    assert not widget.libration_branch.isEnabled()
    widget.libration_system.setCurrentIndex(widget.libration_system.findData("earth_moon"))
    assert widget.libration_amplitude_km.value() == 15000.0
    widget.to_dataclass().validate()


def test_a_point_offers_only_its_families_and_a_lissajous_orbit_shows_its_own_fields(widget):
    """FU-LP (LP-15 to LP-17): L4 offers the short-period family only, L3 the planar Lyapunov one; a
    Lissajous orbit round trips its in-plane amplitude and out-of-plane phase, whose rows show only for it."""
    from spacemissionstudio.schema.scenario import OrbitIC

    orbit = OrbitIC(type="libration_point", libration_system="sun_earth", libration_point="L1",
                    libration_family="lissajous", libration_amplitude_km=150000.0,
                    libration_y_amplitude_km=400000.0, libration_phase_deg=30.0, libration_z_phase_deg=120.0)
    widget.from_dataclass(orbit)
    assert widget.to_dataclass() == orbit
    form = widget._libration_form
    assert form.isRowVisible(widget.libration_y_amplitude_km) and form.isRowVisible(widget.libration_z_phase_deg)
    widget.libration_point.setCurrentIndex(widget.libration_point.findData("L4"))
    assert widget.libration_family.currentData() == "short_period"
    model = widget.libration_family.model()
    enabled = {widget.libration_family.itemData(row): model.item(row).isEnabled()
               for row in range(widget.libration_family.count())}
    assert enabled == {"halo": False, "lyapunov": False, "lissajous": False, "short_period": True}
    assert not form.isRowVisible(widget.libration_y_amplitude_km)
    short = widget.to_dataclass()
    assert short.libration_y_amplitude_km is None
    short.validate()
    widget.libration_point.setCurrentIndex(widget.libration_point.findData("L3"))
    assert widget.libration_family.currentData() == "lyapunov"
    widget.to_dataclass().validate()
