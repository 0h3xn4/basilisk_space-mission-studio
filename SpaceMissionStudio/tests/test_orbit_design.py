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
"""Tests for spacemissionstudio.engine.orbit_design -- no Basilisk import,
runs anywhere. Turns the reference-value checks documented in these
functions' own docstrings (previously only "verified directly" in prose)
into real pytest asserts.
"""

import pytest

from spacemissionstudio.engine.orbit_design import (
    DEFAULT_LTAN_HOUR,
    raan_for_ltan_deg,
    sun_synchronous_inclination_deg,
)


def test_sun_synchronous_inclination_matches_known_reference_value():
    """The Sun-synchronous inclination at a = 6878.1366 km is 97.40 deg."""
    # engine.spacecraft_templates._placeholder_orbit()'s own
    # "inclination_deg=97.4  # sun-synchronous at ~500 km" comment.
    assert sun_synchronous_inclination_deg(6878.1366) == pytest.approx(97.40, abs=0.01)


def test_sun_synchronous_inclination_increases_with_altitude():
    """A higher orbit needs a higher Sun-synchronous inclination."""
    # A higher orbit needs a steeper (more retrograde) inclination to
    # keep the same nodal regression rate -- real, well-known behavior,
    # not just "doesn't crash".
    low = sun_synchronous_inclination_deg(6778.0)
    high = sun_synchronous_inclination_deg(7178.0)
    assert high > low


def test_sun_synchronous_inclination_accepts_nonzero_eccentricity():
    """An eccentricity of 0.001 changes the inclination by under 0.1 deg."""
    # Template 05's own orbit (a=6928 km, e=0.001) -- must not raise, and
    # should stay close to the circular-orbit value at the same altitude.
    circular = sun_synchronous_inclination_deg(6928.0, 0.0)
    eccentric = sun_synchronous_inclination_deg(6928.0, 0.001)
    assert eccentric == pytest.approx(circular, abs=0.1)


# The right ascension in J2000 of the Greenwich meridian at 12:00 UTC, from
# SPICE: pxform("ITRF93", "J2000") with earth_latest_high_prec.bpc and
# naif0012.tls, applied to ITRF93's x axis. At 12:00 UT the mean Sun is on
# the Greenwich meridian (UT is mean solar time at Greenwich; UT1 - UTC is
# under 0.9 s, 0.004 deg), so this is the mean Sun's right ascension in
# J2000: the RAAN of a 12:00 LTAN (audit 2026-12 SIM-03).
@pytest.mark.parametrize("epoch_utc,expected_ra_deg", [
    ("2026-02-11T12:00:00", 321.2308),  # the true Sun is 3.9 deg (15 min) ahead here
    ("2026-06-21T12:00:00", 89.3603),
    ("2026-11-03T12:00:00", 222.4177),  # and 3.8 deg (15 min) behind here
])
def test_raan_for_ltan_at_noon_is_the_mean_suns_right_ascension_in_j2000(epoch_utc, expected_ra_deg):
    """At a 12:00 LTAN the RAAN is the mean Sun's right ascension in J2000
    (LTAN in mean solar time; the RAAN is a J2000 element), within 0.01 deg.
    The helper used the true Sun of date: up to 4.5 deg off."""
    got = raan_for_ltan_deg(epoch_utc, ltan_hour=12.0)
    assert got == pytest.approx(expected_ra_deg, abs=0.01)


def test_raan_for_ltan_follows_the_mean_sun_through_the_day():
    """The mean Sun moves 360 deg per tropical year, about 0.041 deg per
    hour, so the RAAN for one LTAN moves by that over a day, not by the
    Earth's rotation."""
    morning = raan_for_ltan_deg("2026-02-11T00:00:00", ltan_hour=10.5)
    evening = raan_for_ltan_deg("2026-02-12T00:00:00", ltan_hour=10.5)
    assert (evening - morning) % 360.0 == pytest.approx(0.9856, abs=0.011)


def test_raan_for_ltan_reads_an_offset_epoch_as_utc():
    """An epoch with a UTC offset is the same instant as its UTC time."""
    assert raan_for_ltan_deg("2026-02-11T14:00:00+02:00", 12.0) == raan_for_ltan_deg("2026-02-11T12:00:00Z", 12.0)


def test_raan_for_ltan_default_matches_1030_am():
    """The default LTAN is 10:30, 22.5 deg of RAAN before noon."""
    assert DEFAULT_LTAN_HOUR == 10.5
    noon = raan_for_ltan_deg("2030-01-01T00:00:00", ltan_hour=12.0)
    default = raan_for_ltan_deg("2030-01-01T00:00:00")
    # 10:30 is 1.5 hours before noon -> 1.5 * 15 deg/hr = 22.5 deg less RAAN.
    assert (noon - default) % 360.0 == pytest.approx(22.5, abs=1.0e-6)


def test_raan_for_ltan_wraps_into_0_360():
    """The RAAN is always in [0, 360) deg."""
    for ltan_hour in (0.0, 6.0, 12.0, 18.0, 23.99):
        got = raan_for_ltan_deg("2030-01-01T00:00:00", ltan_hour=ltan_hour)
        assert 0.0 <= got < 360.0
