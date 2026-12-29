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
"""Home reads only what a template card shows (decision PERF-1): since a
detailed 3D model went into every template (17 MB in all), reading and
checking them all in full doubled the window's build. Opening a template
still reads and checks the whole file."""

import pytest

pytestmark = pytest.mark.requires_gui


def test_each_template_reads_the_same_for_its_card_without_its_model():
    """For every template, the summary read gives the name, description,
    mode and orbit that the full read gives, and leaves out each
    spacecraft's 3D model."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR, mission_type, orbit_summary
    from spacemissionstudio.scenarios import catalog
    from spacemissionstudio.schema import load_scenario, load_scenario_summary

    files = catalog.template_files(TEMPLATES_DIR)
    assert len(files) > 50
    with_models = 0
    for path in files:
        full, summary = load_scenario(path), load_scenario_summary(path)
        assert (summary.name, summary.description, mission_type(summary), orbit_summary(summary)) == (
            full.name, full.description, mission_type(full), orbit_summary(full)), path.name
        with_models += any(spacecraft.model is not None and spacecraft.model.parts for spacecraft in full.spacecraft)
        assert all(spacecraft.model is None or not spacecraft.model.parts for spacecraft in summary.spacecraft)
    assert with_models > 40  # the case this is for: detailed models in (nearly) every template


def test_home_builds_its_cards_without_reading_any_template_in_full(qtbot, monkeypatch):
    """Home's template list never calls the full read, which checks the
    whole model: that read is for opening a template."""
    from spacemissionstudio.gui import load_scenario_widget as module

    full_reads = []
    real = module.load_scenario
    monkeypatch.setattr(module, "load_scenario", lambda path: full_reads.append(path) or real(path))
    widget = module.LoadScenarioWidget()
    qtbot.addWidget(widget)
    assert len(widget.cards) == len(widget._template_files) > 50
    assert full_reads == []
