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
"""Spacecraft › Thermal model › Solver › Ray-traced radiation (thermal
review R8, decision TW-10): off by default, so the section keeps its
version, and the options typed there come back in the section."""

import copy

import pytest

pytestmark = pytest.mark.requires_gui


def test_the_editor_turns_on_ray_traced_radiation(qtbot):
    """The editor turns on ray traced radiation."""
    from spacemissionstudio import api
    from spacemissionstudio.gui.thermal_editor import TAB_OF, ThermalGroup
    from spacemissionstudio.schema.thermal import ThermalRadiationConfig

    path = api.template("33_microsat_thermal")
    sc = next(s for s in api.load(path).spacecraft if s.thermal is not None)
    group = ThermalGroup(copy.deepcopy(sc.thermal), lambda: sc, lambda: path.parent)
    qtbot.addWidget(group)
    assert TAB_OF["radiation"] == "Solver"
    assert group.to_config().radiation is None
    table = group.radiation_table
    assert table.cell(0, table.column("shading")) == "no" and table.cell(0, table.column("exchange")) == "no"
    table.set_cell(0, table.column("shading"), "yes")
    table.set_cell(0, table.column("view_factor_rays"), "8000")
    assert group.to_config().radiation == ThermalRadiationConfig(shading=True, view_factor_rays=8000)
    group.set_config(group.to_config())
    assert table.cell(0, table.column("shading")) == "yes"
    assert group.field_widget("radiation.shading") is table
