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
"""A selectable model offered where it is used (slice TR-R4-20, decisions
MIP-1 to MIP-4): the shadowing bodies on Scenario › Environment, the
atmospheric gases on the link budget and the margin policy on the
propellant budget, each read from and written into the project
configuration file."""

from types import SimpleNamespace

import pytest

from spacemissionstudio.config import files

pytestmark = pytest.mark.requires_gui


class _Configuration:
    """The Assumptions page as the fields read it: the file and its values."""

    def __init__(self, path):
        self.path = path

    def file_path(self):
        return self.path

    def overrides(self):
        return files.read(self.path).overrides if self.path is not None else {}


def _project(tmp_path, text="format: 1\nparameters:\n"):
    path = tmp_path / "project.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_choice_is_written_into_the_configuration_and_back_to_the_default(qtbot, tmp_path):
    """A choice goes into the project's configuration file, and choosing
    the default takes it out again (MIP-1, MIP-2)."""
    from spacemissionstudio.gui.model_choice import ModelChoiceField

    path = _project(tmp_path)
    field = ModelChoiceField("dynamics.shadowing_bodies")
    qtbot.addWidget(field)
    field.set_source(_Configuration(path))
    assert field.current() == "central_body" and field.combo.isEnabled()
    assert "The default; a choice here goes into project.yaml." == field.note.text()
    with qtbot.waitSignal(field.edited) as sent:
        field.combo.setCurrentIndex(field.combo.findData("tracked_bodies"))
        field.combo.activated.emit(field.combo.currentIndex())
    assert sent.args == ["dynamics.shadowing_bodies"]
    assert files.read(path).overrides["dynamics.shadowing_bodies"] == "tracked_bodies"
    assert field.note.text() == "Set in project.yaml (dynamics.shadowing_bodies)."
    field.combo.setCurrentIndex(field.combo.findData("central_body"))
    field.combo.activated.emit(field.combo.currentIndex())
    assert "dynamics.shadowing_bodies" not in files.read(path).overrides
    field.refresh()
    assert field.current() == "central_body"


def test_without_a_configuration_file_the_field_shows_the_default_and_where_to_name_one(qtbot):
    """Without a configuration file the field shows the default, is off,
    and says where to name a file (MIP-3)."""
    from spacemissionstudio.gui.model_choice import NO_CONFIGURATION, ModelChoiceField

    field = ModelChoiceField("link.atmospheric_loss")
    qtbot.addWidget(field)
    field.set_source(_Configuration(None))
    assert field.current() == "none" and not field.combo.isEnabled()
    assert NO_CONFIGURATION in field.combo.toolTip()
    assert "Name a configuration file on Scenario › Assumptions" in field.note.text()


def test_each_page_offers_its_choice_and_reads_the_configuration_again(qtbot, tmp_path):
    """The Environment page, the link budget and the propellant budget each
    show their model from the configuration, and a choice sends
    configuration_edited so the scenario reads the file again."""
    from spacemissionstudio.gui.budget_widget import BudgetWidget
    from spacemissionstudio.gui.link_budget_window import LinkBudgetPage
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    path = _project(tmp_path, "format: 1\nparameters:\n  link.atmospheric_loss: itu_r_p676\n")
    configuration = _Configuration(path)
    environment = PropagationSetupDialog(GravityConfig(), SimSettings(), SpaceWeatherConfig())
    link = LinkBudgetPage()
    budget = BudgetWidget()
    for page in (environment, link, budget):
        qtbot.addWidget(page)
        page.set_configuration(configuration)
    assert environment.shadowing_field.current() == "central_body"
    assert link.atmospheric_loss_field.current() == "itu_r_p676"
    assert budget.margin_policy_field.current() == "ad10_equations"
    for page, field, name in ((environment, environment.shadowing_field, "tracked_bodies"),
                              (link, link.atmospheric_loss_field, "none"),
                              (budget, budget.margin_policy_field, "ad10_summary_table")):
        with qtbot.waitSignal(page.configuration_edited):
            field.combo.setCurrentIndex(field.combo.findData(name))
            field.combo.activated.emit(field.combo.currentIndex())
    overrides = files.read(path).overrides
    assert overrides.get("dynamics.shadowing_bodies") == "tracked_bodies"
    assert "link.atmospheric_loss" not in overrides  # back to its default: the line commented out
    assert overrides.get("propellant_budget.margin_policy") == "ad10_summary_table"
    link.set_scenario(SimpleNamespace(spacecraft=[], ground_stations=[]))
    assert link.atmospheric_loss_field.current() == "none"
