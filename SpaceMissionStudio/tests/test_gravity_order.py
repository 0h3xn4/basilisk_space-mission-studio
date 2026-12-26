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
"""The order of the central body's gravity field below its degree
(``gravity.central_body_order``, schema 27, slices TR-R4-10 and TR-R4-11,
decision GO-1): the rule, that it is written only when set, the field's
coefficients above the order at 0, a run at the full order bit for bit
as before, and Explain's words."""

import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.scenario import GravityConfig, scenario_text

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


@pytest.mark.parametrize("order", [None, 0, 4, 10])
def test_an_order_from_0_to_the_degree_is_accepted(order):
    """An order from 0 to the degree validates (GO-1)."""
    GravityConfig(central_body="earth", central_body_degree=10, central_body_order=order).validate()


@pytest.mark.parametrize("degree, order", [(10, 11), (10, -1), (0, 0), (10, 2.5), (10, True)])
def test_an_order_outside_0_to_the_degree_is_refused(degree, order):
    """An order above the degree, below 0, not whole or on degree 0 is
    refused, naming the field (GO-1)."""
    with pytest.raises(ScenarioValidationError, match="central_body_order"):
        GravityConfig(central_body="earth", central_body_degree=degree, central_body_order=order).validate()


def test_the_order_is_written_only_when_set(tmp_path):
    """A scenario without an order saves as before; an order of 0 is kept
    through a save and a load."""
    scenario = _template("02")
    assert "central_body_order" not in json.loads(scenario_text(scenario))["gravity"]
    scenario.gravity.central_body_order = 0
    path = tmp_path / "zonal.json"
    path.write_text(scenario_text(scenario), encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8"))["gravity"]["central_body_order"] == 0
    assert load_scenario(path).gravity.central_body_order == 0


@pytest.mark.requires_basilisk
def test_the_terms_above_the_order_are_0_and_the_rest_unchanged():
    """The field model keeps the terms up to the order and sets those above
    it to 0; the order of the degree changes nothing (GO-1)."""
    from spacemissionstudio.engine import gravity_field, kernels

    path = kernels.cached_path(gravity_field.FIELD_FILES["earth"])
    full, _ = gravity_field.field_model(path, 8, 6378136.6, 3.986004415e14)
    same, _ = gravity_field.field_model(path, 8, 6378136.6, 3.986004415e14, order=8)
    zonal, _ = gravity_field.field_model(path, 8, 6378136.6, 3.986004415e14, order=0)
    tesseral, _ = gravity_field.field_model(path, 8, 6378136.6, 3.986004415e14, order=3)
    assert same.cBar == full.cBar and same.sBar == full.sBar
    for n, (row, kept) in enumerate(zip(full.cBar, zonal.cBar)):
        assert kept[0] == row[0] and all(value == 0.0 for value in kept[1:]), n
    for n, (row, kept) in enumerate(zip(full.sBar, tesseral.sBar)):
        assert kept[:4] == row[:4] and all(value == 0.0 for value in kept[4:]), n


def _run(scenario):
    from spacemissionstudio.engine.service import SimulationService

    scenario.mission_sequence = []
    scenario.sim_settings.duration_days = 0.02  # [day]
    scenario.validate()
    return SimulationService(scenario).run()


@pytest.mark.requires_basilisk
def test_the_full_order_runs_bit_for_bit_and_zonal_only_moves_the_orbit():
    """Template 02 (degree 10): order 10 is the run without an order;
    order 0 leaves out the tesseral terms, a few metres in half an hour."""
    before = _run(_template("02"))
    full = _template("02")
    full.gravity.central_body_order = 10
    same = _run(full)
    name = next(n for n in before.series if n.endswith(".position_N"))
    np.testing.assert_array_equal(before.series[name].data, same.series[name].data)
    zonal = _template("02")
    zonal.gravity.central_body_order = 0
    moved = np.linalg.norm(_run(zonal).series[name].data - before.series[name].data, axis=1).max()
    assert 0.01 < moved < 1000.0  # [m]


def test_explain_names_the_order():
    """Explain names the order only when it differs from the degree."""
    from spacemissionstudio.engine.scenario_explainer import _gravity_model

    gravity = GravityConfig(central_body="earth", central_body_degree=10)
    assert _gravity_model(gravity) == "GGM03S, degree and order 10"
    gravity.central_body_order = 0
    assert _gravity_model(gravity) == "GGM03S, degree 10, order 0"


@pytest.mark.parametrize("body, degree, words", [
    ("moon", 60, "GRGM900C, degree and order 60"),
    ("mercury", 2, "HgMUCLA40x40, degree and order 2"),
    ("mercury", 6, "HgMUCLA40x40, degree 6, zonal terms only above degree 2"),
    ("jupiter barycenter", 10, "JUP365, degree 10, zonal terms only"),
])
def test_explain_says_where_a_field_has_the_zonal_terms_only(body, degree, words):
    """The published terms of Mercury's field are zonal above degree 2, and
    Jupiter's all are: Explain says so (GF-1)."""
    from spacemissionstudio.engine.scenario_explainer import _gravity_model

    assert _gravity_model(GravityConfig(central_body=body, central_body_degree=degree)) == words
