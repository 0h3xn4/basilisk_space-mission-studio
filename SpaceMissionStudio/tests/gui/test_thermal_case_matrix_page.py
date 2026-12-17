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
"""The case matrix in the GUI (thermal review R6, TH-04): the thermal
editor's Cases table sets a case's epoch, beta and attitude, with choices;
Run › Thermal › Notes shows where each case flew and the beta angle over
the year."""

import copy

import pytest

pytestmark = pytest.mark.requires_gui


def test_the_cases_table_sets_epoch_beta_and_attitude(qtbot):
    """The cases table sets epoch beta and attitude."""
    from spacemissionstudio import api
    from spacemissionstudio.gui.thermal_editor import ThermalGroup
    from spacemissionstudio.schema import thermal as thermal_schema

    path = api.template("33_microsat_thermal")
    sc = next(s for s in api.load(path).spacecraft if s.thermal is not None)
    group = ThermalGroup(copy.deepcopy(sc.thermal), lambda: sc, lambda: path.parent)
    qtbot.addWidget(group)
    table = group.tables["cases"]
    columns = [label for _field, label, _kind in table.columns]
    assert columns[:6] == ["Name", "Preset", "Epoch (UTC)", "Beta", "Beta target [°]", "Attitude"]
    assert all(not case.flown() for case in group.to_config().cases)
    table.set_cell(0, table.column("beta_extreme"), "highest")
    table.set_cell(1, table.column("attitude"), "hillPoint")
    table.set_cell(2, table.column("epoch_utc"), "2030-06-21T12:00:00")
    cases = group.to_config().cases
    assert (cases[0].beta_extreme, cases[1].attitude, cases[2].epoch_utc) == ("highest", "hillPoint",
                                                                              "2030-06-21T12:00:00")
    assert cases[0].beta_target_deg is None
    delegate = table.itemDelegateForColumn(table.column("attitude"))
    assert delegate is not None and list(thermal_schema.CASE_ATTITUDES)[1:] == ["inertial3D", "hillPoint",
                                                                                 "velocityPoint", "sunSafePoint"]


def test_notes_show_where_each_case_flew(qtbot):
    """Notes show where each case flew."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api
    from spacemissionstudio.gui.thermal_widget import ThermalWidget, flight_rows
    from spacemissionstudio.schema.thermal import ThermalCaseConfig

    path = api.template("33_microsat_thermal")
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.07
    result = api.run(scenario)
    scenario.spacecraft[0].thermal.cases = [ThermalCaseConfig("hot", "hot"),
                                            ThermalCaseConfig("hot, nadir", "hot", attitude="hillPoint")]
    analysis = api.thermal(scenario, result, base_dir=path.parent, size_heaters=False)
    widget = ThermalWidget()
    qtbot.addWidget(widget)
    widget.set_run(scenario, result, path.parent)
    widget.resize(1280, 720)
    widget.show()
    widget.show_analysis(analysis)
    rows = flight_rows(analysis)
    assert [row[:4] for row in rows] == [["hot", "2030-01-01T08:30:00Z", "The run", "sunSafePoint"],
                                        ["hot, nadir", "2030-01-01T08:30:00Z", "Own pass", "hillPoint"]]
    widget.tabs.setCurrentWidget(widget.notes_page)
    assert widget.flight_table.isVisibleTo(widget) and widget.flight_table.rows == rows
    assert "Beta over the year, highest" in widget.environment_sheet.text()
