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
"""A TLE from a run (engine.tle_fit), GMAT review GM-06. The strongest
check: a "run" flown with SGP4 from a known TLE gives that orbit back."""

from datetime import datetime, timedelta

import numpy as np
import pytest

from spacemissionstudio.cli import main
from spacemissionstudio.engine import run_store, tle, tle_fit
from spacemissionstudio.engine.ccsds_odm import oem_from_result
from spacemissionstudio.engine.results import ResultSet, TimeSeries

ISS = ("1 25544U 98067A   20194.88612269 -.00002218  00000-0 -31515-4 0  9992",
       "2 25544  51.6461 221.2784 0001413  89.1723 280.4612 15.49507896236008")
ISS_NO_DRAG = (ISS[0][:53] + " 00000+0 0  9992", ISS[1])
# A near-circular, near-equatorial orbit: its node and perigee mean little. A Molniya orbit: SGP4's deep space part.
GEO = ("1 40882U 15045A   20194.50000000  .00000000  00000+0  00000+0 0  9990",
       "2 40882   0.0300  90.0000 0002000 120.0000  40.0000  1.00272000    00")
MOLNIYA = ("1 40296U 14069A   20194.50000000  .00000000  00000+0  00000+0 0  9990",
           "2 40296  63.4000 150.0000 7000000 270.0000  10.0000  2.00600000    00")


def _with_checksum(lines):
    return tuple(line[:68] + tle_fit._checksum(line[:68]) for line in lines)


class _Scenario:
    def __init__(self, epoch: datetime, body="earth"):
        self.epoch_utc = epoch.isoformat()
        self.gravity = type("Gravity", (), {"central_body": body})()


def _run_of(lines, days: float, step_s: float, start_days: float = 0.0):
    """SGP4's orbit of ``lines`` as a run in EME2000, from ``start_days`` after its epoch."""
    record = tle.parse(*lines)
    epoch = tle.tle_epoch_utc(record) + timedelta(days=start_days)
    epoch = epoch.replace(microsecond=0)
    times = np.arange(0.0, days * 86400.0 + 1.0, step_s)
    since = times + (epoch - tle.tle_epoch_utc(record)).total_seconds()
    r = np.empty((len(times), 3))
    v = np.empty((len(times), 3))
    for k, t in enumerate(since):
        _error, place, speed = record.sgp4_tsince(t / 60.0)
        turn = tle.teme_to_eme2000_matrix(tle.tle_epoch_utc(record) + timedelta(seconds=float(t)))
        r[k], v[k] = turn @ np.array(place) * 1e3, turn @ np.array(speed) * 1e3
    result = ResultSet("t")
    result.add(TimeSeries("sat.position_N", times, ("x", "y", "z"), r, "m"))
    result.add(TimeSeries("sat.velocity_N", times, ("x", "y", "z"), v, "m/s"))
    return result, _Scenario(epoch)


@pytest.mark.parametrize("lines, days, step_s, limit_km", [
    (ISS, 2.0, 120.0, 0.02), (GEO, 3.0, 900.0, 0.12), (MOLNIYA, 3.0, 300.0, 0.12)], ids=["iss", "geo", "molniya"])
def test_an_orbit_flown_with_sgp4_comes_back(lines, days, step_s, limit_km):
    """Within what the rounded digits of a TLE hold: 0.0001 deg is 12 m at
    400 km and 74 m at the geostationary height."""
    lines = _with_checksum(lines)
    result, scenario = _run_of(lines, days, step_s, start_days=0.3)
    found = tle_fit.fit(result, scenario, "sat")
    assert found.rms_km < limit_km and max(span.largest_km for span in found.spans) < 2.0 * limit_km
    was, now = tle.parse(*lines), tle.parse(found.line1, found.line2)
    assert now.no_kozai == pytest.approx(was.no_kozai, rel=1e-5)
    assert now.inclo == pytest.approx(was.inclo, abs=2e-5) and now.ecco == pytest.approx(was.ecco, abs=2e-5)


def test_the_drag_term_comes_back_when_it_shows():
    """The ISS's B* of -3.15e-5 over two days, with a drag that shows; the
    others have none, and the note says so."""
    draggy = _with_checksum((ISS[0].replace("-31515-4", " 31515-3"), ISS[1]))
    result, scenario = _run_of(draggy, 2.0, 120.0)
    found = tle_fit.fit(result, scenario, "sat")
    assert found.bstar_fitted and tle.parse(found.line1, found.line2).bstar == pytest.approx(3.1515e-4, rel=0.01)
    result, scenario = _run_of(_with_checksum(GEO), 1.0, 900.0)
    found = tle_fit.fit(result, scenario, "sat", number=40882, designator="15045A")
    assert not found.bstar_fitted and "B* is 0" in found.notes[-1] + found.notes[0]
    assert found.line1.startswith("1 40882U 15045A  ") and "00000+0 0  999" in found.line1


def test_a_part_of_a_day_gets_no_drag_term():
    """A daily along-track swing, as the Earth's gravity gives and SGP4
    does not, must not become a B*: half a day of it did, and the TLE was
    tens of kilometres away a day later."""
    result, scenario = _run_of(_with_checksum(ISS_NO_DRAG), 2.0, 120.0)
    series, speed = result.series["sat.position_N"], result.series["sat.velocity_N"].data
    along = speed / np.linalg.norm(speed, axis=1)[:, None]
    series.data[:] += 600.0 * np.sin(2.0 * np.pi * series.time_s / 86400.0)[:, None] * along
    found = tle_fit.fit(result, scenario, "sat", 0.0, 43200.0, tle_fit.END)
    assert not found.bstar_fitted and any("1.25 days" in note for note in found.notes)
    assert found.line1[53:61] == " 00000+0"


def test_the_epoch_is_at_the_start_or_the_end_of_the_part():
    """And a part of the run is cut into its own rows of the table."""
    result, scenario = _run_of(_with_checksum(ISS), 1.0, 120.0)
    start = datetime.fromisoformat(scenario.epoch_utc)
    found = tle_fit.fit(result, scenario, "sat", 7200.0, 50400.0)
    assert abs((found.epoch_utc - start).total_seconds() - 7200.0) < 1e-3
    assert abs((tle.tle_epoch_utc(tle.parse(found.line1, found.line2)) - found.epoch_utc).total_seconds()) < 1e-3
    assert [span.fitted for span in found.spans][0] is False and found.spans[1].start_s == 7200.0
    found = tle_fit.fit(result, scenario, "sat", 7200.0, 50400.0, epoch_at=tle_fit.END)
    assert abs((found.epoch_utc - start).total_seconds() - 50400.0) < 1e-3 and found.rms_km < 0.05
    assert found.text.splitlines()[0] == "sat" and len(found.text.splitlines()) == 3


@pytest.mark.parametrize("value, text", [(0.0, " 00000+0"), (-3.1515e-5, "-31515-4"), (0.0012345, " 12345-2"),
                                         (0.5, " 50000-0"), (9.999999e-5, " 10000-3"), (1.5, " 15000+1")])
def test_the_exponent_form(value, text):
    """As NORAD writes B*: a decimal point is assumed before the digits."""
    assert tle_fit._exponent(value) == text


def test_what_cannot_be_fitted_says_why():
    """Another central body, an unknown spacecraft, too few samples, an
    orbit that leaves the Earth, and a wrong designator."""
    result, scenario = _run_of(_with_checksum(ISS), 0.2, 120.0)
    with pytest.raises(tle_fit.TLEFitError, match="central body"):
        tle_fit.fit(result, _Scenario(datetime(2030, 1, 1), "mars barycenter"), "sat")
    with pytest.raises(tle_fit.TLEFitError, match="no position"):
        tle_fit.fit(result, scenario, "other")
    with pytest.raises(tle_fit.TLEFitError, match="samples"):
        tle_fit.fit(result, scenario, "sat", 0.0, 600.0)
    with pytest.raises(tle_fit.TLEFitError, match="designator"):
        tle_fit.fit(result, scenario, "sat", designator="2015-045A")
    result.series["sat.velocity_N"].data[:] *= 1.6
    with pytest.raises(tle_fit.TLEFitError, match="leaves the Earth"):
        tle_fit.fit(result, scenario, "sat")


def test_the_command_fits_a_saved_run_and_an_ephemeris_file(tmp_path, capsys):
    """``make-tle`` prints the lines and the table and writes the file; a
    run that is not saved and a part too short are errors with a reason."""
    result, scenario = _run_of(_with_checksum(ISS), 0.5, 120.0)
    data = {"name": "t", "epoch_utc": scenario.epoch_utc, "spacecraft": [{"name": "sat"}]}
    store = ["--store", str(tmp_path / "runs")]
    run_store.save(tmp_path / "runs", 1, data, result, scenario.epoch_utc, datetime(2026, 12, 27, 9, 0))
    out = tmp_path / "sat.tle"
    assert main(["make-tle", "1", *store, "--number", "25544", "--designator", "98067A", "--out", str(out)]) == 0
    name, line1, line2 = out.read_text(encoding="ascii").splitlines()
    assert name == "sat" and line1.startswith("1 25544U 98067A")
    assert tle.parse(line1, line2).no_kozai == pytest.approx(tle.parse(*ISS).no_kozai, rel=1e-4)
    printed = capsys.readouterr().out
    assert line2 in printed and tle_fit.HEADERS[0] in printed and tle_fit.LIMITS in printed
    path = tmp_path / "sat.oem"
    path.write_text(oem_from_result(result, scenario.epoch_utc, "earth", ["sat"])["sat"], encoding="utf-8")
    assert main(["make-tle", str(path), *store, "--epoch", "end"]) == 0
    assert "2 99999" in capsys.readouterr().out
    assert main(["make-tle", "7", *store]) == 1
    assert "no saved run 7" in capsys.readouterr().err
    assert main(["make-tle", "1", *store, "--to-day", "0.001"]) == 1
    assert "samples" in capsys.readouterr().err
