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
"""An atmosphere table of your own and the constant atmosphere
(transparency R4-12/13, decisions AT-1 and AT-2): the scenario fields,
written only when used, the file's reader, a run and a lifetime that use
them."""

import json
import re
from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.engine import atmosphere_tables
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import (GravityConfig, OrbitIC, Scenario, ScenarioValidationError,
                                                SimSettings, SpacecraftConfig, SpaceWeatherConfig)

_EQUATORIAL_RADIUS_KM = 6378.1366  # [km] the one set (spacemissionstudio.constants)


def _scenario(space_weather, altitude_km=300.0):
    """An equatorial circular orbit at ``altitude_km`` with drag, a minute long."""
    return Scenario(
        name="atmosphere", epoch_utc="2030-01-01T00:00:00",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        sim_settings=SimSettings(duration_days=60.0 / 86400.0, dynamics_task_rate_s=10.0),  # [day], [s]
        space_weather=space_weather,
        spacecraft=[SpacecraftConfig(name="sat-1", dry_mass_kg=100.0, enable_drag=True,
                                     orbit=OrbitIC(type="classical_elements",
                                                   semi_major_axis_km=_EQUATORIAL_RADIUS_KM + altitude_km,
                                                   eccentricity=0.0, inclination_deg=0.0, raan_deg=0.0,
                                                   arg_periapsis_deg=0.0, true_anomaly_deg=0.0))])


def _user(path):
    return SpaceWeatherConfig(atmosphere_model="tabular", atmosphere_table="user", atmosphere_table_file=str(path))


def _constant(density=2.0e-11):
    return SpaceWeatherConfig(atmosphere_model="constant", constant_density_kg_m3=density)


_TABLE = "# my profile\naltitude_km,density_kg_m3,temperature_K\n200, 2.5e-10, 900\n300, 1.9e-11, 950\n400 3.0e-12\n"


def test_a_table_of_your_own_reads_with_or_without_its_temperature(tmp_path):
    """Comments and a header are skipped; commas, semicolons or spaces part
    the cells; the altitude is in km and comes back in m; a row without
    its temperature gets 0 (drag does not use it)."""
    path = tmp_path / "profile.csv"
    path.write_text(_TABLE.replace("300, 1.9e-11, 950", "300; 1.9e-11; 950"))
    altitudes, densities, temperatures = atmosphere_tables.load_user(path)
    assert altitudes == [200.0e3, 300.0e3, 400.0e3]
    assert densities == [2.5e-10, 1.9e-11, 3.0e-12]
    assert temperatures == [900.0, 950.0, 0.0]


@pytest.mark.parametrize("text, words", [
    ("200 1e-10\n", "at least two rows"),
    ("200 1e-10\n150 1e-9\n", "line 2: the altitudes must rise"),
    ("200 1e-10\n300 -1e-12\n", "line 2: the density -1e-12 kg/m^3 is below 0"),
    ("200 1e-10\n300 x\n", "line 2: '300 x' is not numbers"),
    ("200 1e-10 900 7\n300 1e-11\n", "line 1: give the altitude"),
    ("200 1e-10\n300 nan\n", "line 2: give the altitude"),
])
def test_a_table_that_cannot_be_used_is_refused_naming_its_line(tmp_path, text, words):
    """A table that cannot be used, or a file that cannot be read, is
    refused with the line and the reason (AT-1)."""
    path = tmp_path / "bad.txt"
    path.write_text(text)
    with pytest.raises(atmosphere_tables.UserTableError, match=re.escape(words)):
        atmosphere_tables.load_user(path)
    with pytest.raises(atmosphere_tables.UserTableError, match="cannot be read"):
        atmosphere_tables.load_user(tmp_path / "missing.csv")


def test_a_relative_table_file_is_read_from_the_scenario_folder(tmp_path):
    """A relative table file is read from the scenario's folder; an
    absolute one as given."""
    assert atmosphere_tables.user_table_path(_user("p.csv"), tmp_path) == tmp_path / "p.csv"
    assert atmosphere_tables.user_table_path(_user(tmp_path / "q.csv"), "/elsewhere") == tmp_path / "q.csv"


def test_the_fields_are_written_only_with_the_model_or_table_that_uses_them(tmp_path):
    """The table file only with the table 'user', the density only with
    the constant model: any other scenario saves, and hashes, as before."""
    user = _scenario(_user("profile.csv"))
    assert user.to_dict()["space_weather"]["atmosphere_table_file"] == "profile.csv"
    assert "constant_density_kg_m3" not in user.to_dict()["space_weather"]
    constant = _scenario(_constant(3.0e-12))
    constant.save(tmp_path / "c.json")
    saved = json.loads((tmp_path / "c.json").read_text())["space_weather"]
    assert saved["constant_density_kg_m3"] == 3.0e-12
    assert "atmosphere_table" not in saved and "atmosphere_table_file" not in saved
    assert load_scenario(tmp_path / "c.json").space_weather.constant_density_kg_m3 == 3.0e-12
    # set but unused: not written
    msis = SpaceWeatherConfig(atmosphere_table_file="x.csv", constant_density_kg_m3=1e-12)
    assert {"atmosphere_table_file", "constant_density_kg_m3"}.isdisjoint(_scenario(msis).to_dict()["space_weather"])
    published = SpaceWeatherConfig(atmosphere_model="tabular", atmosphere_table="us_standard_1976",
                                   atmosphere_table_file="x.csv")
    assert "atmosphere_table_file" not in _scenario(published).to_dict()["space_weather"]


def test_a_missing_file_or_density_is_refused_naming_its_rule():
    """The table 'user' without a file and a constant density that is not
    a number above 0 and at most 10 are refused with their rules (AT-1, AT-2)."""
    with pytest.raises(ScenarioValidationError, match="atmosphere_table is 'user' but atmosphere_table_file") as info:
        SpaceWeatherConfig(atmosphere_model="tabular", atmosphere_table="user").validate()
    assert info.value.finding.rule_id == "schema.atmosphere_table_file"
    for density in (None, 0.0, -1e-12, 11.0, float("nan"), "1e-12"):
        with pytest.raises(ScenarioValidationError, match="constant_density_kg_m3 must be above 0") as info:
            _constant(density).validate()
        assert info.value.finding.rule_id == "schema.constant_density"
    _constant(10.0).validate()


def _run(scenario, base_dir=None):
    from spacemissionstudio.engine.service import SimulationService

    scenario.validate()
    service = SimulationService(scenario, model_base_dir=None if base_dir is None else str(base_dir))
    service.build()
    result = service.run()
    return service, result


@pytest.mark.requires_basilisk
def test_a_run_with_a_published_table_copied_as_your_own_is_the_same_run(tmp_path):
    """The NRLMSISE-00 profile written out as your own table gives the run
    the published one gives, to the bit; the provenance records your file
    and its hash."""
    from spacemissionstudio.engine import kernels

    altitudes, densities, temperatures = atmosphere_tables.load(
        "nrlmsise00_nominal", kernels.cached_path(atmosphere_tables.data_file("nrlmsise00_nominal")))
    rows = "\n".join(f"{a / 1000.0!r},{d!r},{t!r}" for a, d, t in zip(altitudes, densities, temperatures))
    (tmp_path / "copy.csv").write_text("altitude,density,temperature\n" + rows + "\n")
    published_service, published = _run(_scenario(SpaceWeatherConfig(atmosphere_model="tabular",
                                                                     atmosphere_table="nrlmsise00_nominal")))
    own_service, own = _run(_scenario(_user("copy.csv")), base_dir=tmp_path)
    np.testing.assert_array_equal(own.series["sat-1.position_N"].data,
                                  published.series["sat-1.position_N"].data)
    record = own.provenance.to_dict()["data_files"]["atmosphere_table"]
    assert record["path"].endswith("copy.csv") and len(record["sha256"]) == 64


@pytest.mark.requires_basilisk
def test_above_your_table_there_is_no_drag_and_the_run_says_so(tmp_path):
    """Above the top of the user's table the density is 0, and the run
    warns with the altitude and the top (AT-1)."""
    (tmp_path / "low.csv").write_text("0 1.2\n100 5e-7\n")
    service, result = _run(_scenario(_user(tmp_path / "low.csv"), 400.0))
    assert service.atmosphere_module.envOutMsgs[0].read().neutralDensity == 0.0
    warning = next(w for w in result.warnings if getattr(w, "rule_id", "") == "run.above_atmosphere_table")
    assert (warning.actual, warning.limit) == ("400 km", "100 km")
    assert "above the top of your atmosphere table (100 km)" in str(warning)


@pytest.mark.requires_basilisk
def test_an_unreadable_table_stops_the_build_naming_the_line(tmp_path):
    """A table whose altitudes do not rise stops the build, naming its line."""
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    (tmp_path / "bad.csv").write_text("200 1e-10\n100 1e-9\n")
    service = SimulationService(_scenario(_user(tmp_path / "bad.csv")))
    with pytest.raises(SimulationServiceError, match="line 2: the altitudes must rise"):
        service.build()


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("altitude_km", [300.0, 800.0])
def test_the_constant_atmosphere_gives_its_density_at_every_altitude(altitude_km):
    """The constant model gives its density at each altitude, records no
    table file and gives no warning (AT-2)."""
    service, result = _run(_scenario(_constant(2.0e-11), altitude_km))
    assert service.atmosphere_module.envOutMsgs[0].read().neutralDensity == pytest.approx(2.0e-11, rel=1e-12)
    assert "atmosphere_table" not in result.provenance.to_dict()["data_files"]
    assert not any(getattr(w, "rule_id", "") == "run.above_atmosphere_table" for w in result.warnings)


def test_a_lifetime_uses_your_table_or_the_constant_density(tmp_path):
    """The lifetime reads your table (0 above it, as the run) and the
    constant density everywhere, each with a warning naming its rule."""
    from spacemissionstudio.engine import lifetime

    (tmp_path / "profile.csv").write_text(_TABLE)
    density, _years, warnings = lifetime.density_for_scenario(
        _scenario(_user(tmp_path / "profile.csv")), datetime(2030, 1, 1), 1.0)
    assert [w.rule_id for w in warnings] == ["lifetime.tabular_atmosphere"]
    assert "your table profile.csv" in str(warnings[0]) and warnings[0].limit == "400 km"
    assert density(0.0, np.array([[(_EQUATORIAL_RADIUS_KM + 500.0) * 1e3, 0.0, 0.0]]))[0] == 0.0
    assert density.data_files["atmosphere_table"]["path"].endswith("profile.csv")
    constant, _years, warnings = lifetime.density_for_scenario(_scenario(_constant(4.0e-12)), datetime(2030, 1, 1),
                                                               1.0)
    assert [w.rule_id for w in warnings] == ["lifetime.constant_atmosphere"]
    r_m = np.array([[7.0e6, 0.0, 0.0], [8.0e6, 0.0, 0.0]])  # [m]
    assert list(constant(0.0, r_m)) == [4.0e-12, 4.0e-12]


def test_the_environment_page_names_your_table_or_the_density():
    """Explain names the user's table by its file name and the constant
    model by its density."""
    from spacemissionstudio.engine import scenario_explainer

    assert scenario_explainer._atmosphere_name(_constant(2.0e-11)) == "constant atmosphere 2e-11 kg/m³"
    assert scenario_explainer._atmosphere_name(_user("/data/my profile.csv")) == \
        "tabular atmosphere, your table my profile.csv"
