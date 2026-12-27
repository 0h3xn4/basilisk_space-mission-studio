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
"""Open an external ephemeris as a run (``engine.external_run``, 42 review
I42-22): an OEM and an AEM written by this tool come back as the series
they hold, with a scenario that says where they came from."""

import math
from datetime import datetime, timedelta

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.engine import ccsds_adm, external_run
from spacemissionstudio.engine.attitude import mrp_to_dcm
from spacemissionstudio.engine.results import ResultSet, TimeSeries

_RADIUS_M = 7000e3  # [m]


def _files(tmp_path, attitude: bool = True):
    """An OEM (and an AEM) of a circular equatorial orbit of 5800 s
    written from a hand-made run of template 01."""
    from spacemissionstudio.ccsds_files import oem_messages

    scenario = api.load(api.template("01_two_body_circular_orbit"))
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 5800.0, 59)
    angle = 2.0 * math.pi * t / 5800.0
    speed = 2.0 * math.pi * _RADIUS_M / 5800.0  # [m/s]
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M * np.cos(angle), _RADIUS_M * np.sin(angle), 0 * t]), units="m"))
    result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"),
                          np.column_stack([-speed * np.sin(angle), speed * np.cos(angle), 0 * t]), units="m/s"))
    oem = tmp_path / "track.oem"
    oem.write_text(oem_messages(result, scenario)[name], encoding="utf-8")
    if not attitude:
        return scenario, oem, None
    sigma = np.column_stack([0 * t, 0 * t, np.tan(angle / 4.0)])  # turning about z with the orbit
    epoch = datetime.fromisoformat(scenario.epoch_utc.rstrip("Z"))
    aem = tmp_path / "track.aem"
    aem.write_text(ccsds_adm.write_aem([{"object_name": name, "object_id": "2030-001A",
                                         "epochs": [epoch + timedelta(seconds=float(s)) for s in t],
                                         "dcm_bn": mrp_to_dcm(sigma)}]), encoding="utf-8")
    return scenario, oem, aem


def test_an_oem_and_aem_open_as_a_run_with_their_states(tmp_path):
    """The run holds the file's positions, velocities and attitudes in SI
    units from the first epoch, its scenario starts there with the first
    state, and an Earth-centred run has an eclipse from the cylindrical
    shadow; notes say nothing was simulated."""
    source, oem, aem = _files(tmp_path)
    name = source.spacecraft[0].name
    scenario, result = external_run.open_as_run(oem, aem)
    assert [sc.name for sc in scenario.spacecraft] == [name]
    assert scenario.epoch_utc.startswith(source.epoch_utc[:19])
    assert scenario.sim_settings.duration_days == pytest.approx(5800.0 / 86400.0)
    np.testing.assert_allclose(scenario.spacecraft[0].orbit.position_km, [_RADIUS_M / 1000.0, 0.0, 0.0], atol=1e-6)
    position = result.series[f"{name}.position_N"]
    assert position.time_s[0] == 0.0 and position.time_s[-1] == pytest.approx(5800.0)
    np.testing.assert_allclose(np.linalg.norm(position.data, axis=1), _RADIUS_M, rtol=1e-9)
    sigma = result.series[f"{name}.attitude_sigma_BN"].data
    k = 14  # 1400 s on: the body turned with the orbit about z
    angle = 2.0 * math.pi * 1400.0 / 5800.0
    np.testing.assert_allclose(mrp_to_dcm(sigma[k:k + 1])[0][0, :2], [math.cos(angle), math.sin(angle)], atol=1e-6)
    light = result.series[f"{name}.eclipse.illumination_factor"].data[:, 0]
    assert set(np.unique(light)) <= {0.0, 1.0}
    assert result.warnings[0].startswith("note: imported from track.oem")
    scenario.validate()


def test_without_an_aem_there_is_no_attitude(tmp_path):
    """An OEM alone gives the states and no attitude series."""
    _source, oem, _aem = _files(tmp_path, attitude=False)
    _scenario, result = external_run.open_as_run(oem)
    assert not any(name.endswith(".attitude_sigma_BN") for name in result.series)


def test_what_cannot_be_opened_is_refused_with_the_reason(tmp_path):
    """Not an OEM, an OEM in another frame, and an AEM of another object
    are each refused, naming what is wrong."""
    _source, oem, aem = _files(tmp_path)
    text = oem.read_text(encoding="utf-8")
    bad = tmp_path / "bad.oem"
    bad.write_text("CCSDS_OPM_VERS = 3.0\n", encoding="utf-8")
    with pytest.raises(external_run.ExternalRunError):
        external_run.open_as_run(bad)
    other_frame = tmp_path / "itrf.oem"
    other_frame.write_text(text.replace("EME2000", "ITRF2000"), encoding="utf-8")
    with pytest.raises(external_run.ExternalRunError, match="ITRF2000"):
        external_run.open_as_run(other_frame)
    other_object = tmp_path / "other.aem"
    other_object.write_text(aem.read_text(encoding="utf-8").replace("OBJECT_NAME          = sat-1",
                                                                     "OBJECT_NAME          = sat-9"),
                            encoding="utf-8")
    with pytest.raises(external_run.ExternalRunError, match="sat-9"):
        external_run.open_as_run(oem, other_object)


def test_a_start_between_two_milliseconds_is_kept(tmp_path):
    """The scenario's epoch holds milliseconds. The rest of the first time
    tag is in the sample times: 0.6 ms are 4.5 m along the orbit."""
    _scenario, oem, _aem = _files(tmp_path, attitude=False)
    text = oem.read_text(encoding="utf-8")
    first = next(line.split()[0] for line in text.splitlines() if line[:2] == "20" and len(line.split()) >= 7)
    text = text.replace(first, first.rstrip("Z").partition(".")[0] + ".000600")
    oem.write_text(text, encoding="utf-8")
    scenario, result = external_run.open_as_run(oem)
    name = scenario.spacecraft[0].name
    assert result.series[f"{name}.position_N"].time_s[0] == pytest.approx(6e-4, abs=1e-9)
