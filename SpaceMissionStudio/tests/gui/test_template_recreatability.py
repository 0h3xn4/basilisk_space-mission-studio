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

"""Every value a template sets can be typed in the app's own form fields
(the owner, 2026-12-17: "each and every example and/or template is also
recreatable by the user"; audit TR, decision TR-1).

``tests/gui/test_field_editability.py`` proves each field of the scenario
file once, on the page of one template. A free-key field (a device's
``params``, ``fsw_params``, ``control_params``) passes there when any of
its keys is edited, so a key that a template sets and the form has no
row for went unnoticed. Here each template's own keys are opened in their
form, and none may be left without a row.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _templates() -> list:
    return sorted(path.name for path in _TEMPLATES.glob("*.json"))


@pytest.mark.requires_gui
@pytest.mark.parametrize("template", _templates())
def test_no_template_key_is_left_to_the_json_box(template, qtbot):
    """Each sensor's and actuator's parameters, and the attitude guidance
    and control parameters of each spacecraft of ``template``, open in
    rows of their forms: none is left to the scenario's JSON, which a
    user making the template from a blank scenario would have to know to
    type into."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema.scenario import load_scenario

    scenario = load_scenario(_TEMPLATES / template)
    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)
    left = []
    for number, spacecraft in enumerate(scenario.spacecraft):
        editor.show_spacecraft(number)
        form = editor._spacecraft_nodes[number].form
        form.build_sections()
        for name, params_form in (("fsw_params", form.fsw_param_form), ("control_params", form.control_param_form)):
            if params_form.extra_params():
                left.append((spacecraft.name, name, sorted(params_form.extra_params())))
        for devices, items in ((form.sensor_list, spacecraft.sensors), (form.actuator_list, spacecraft.actuators)):
            for row, item in enumerate(items):
                devices.list_widget.setCurrentRow(row)
                extras = devices.inline.form.param_form.extra_params()
                if extras:
                    left.append((spacecraft.name, f"{item.kind} {item.name!r}", sorted(extras)))
    assert left == []


@pytest.mark.requires_gui
def test_help_template_files_opens_the_folder_of_the_templates_and_meshes(qtbot, monkeypatch):
    """Help › Template files opens the folder that holds the templates and
    the sample files they name, so a user building template 43 from a blank
    scenario finds its camera mesh for Import .obj... (TR-03). Every file a
    template names is in that folder."""
    import json

    from PySide6.QtGui import QDesktopServices

    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.menu_bar import MENUS

    assert "help.template_files" in dict(MENUS)["&Help"]
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.commands.action("help.template_files").trigger()
    folder = Path(opened[-1].toLocalFile())
    assert folder.resolve() == _TEMPLATES.parent.resolve()
    named = [(_TEMPLATES / mesh["path"]).resolve() for name in _templates()
             for spacecraft in json.loads((_TEMPLATES / name).read_text(encoding="utf-8"))["spacecraft"]
             for mesh in (spacecraft.get("model") or {}).get("meshes", [])]
    assert named and all(path.is_file() and folder.resolve() in path.parents for path in named)


@pytest.mark.requires_gui
@pytest.mark.parametrize("template", _templates())
def test_each_templates_controller_can_be_set_with_the_fields_of_the_attitude_page(template, qtbot):
    """A controller that a template has (``flight_software``) is set again on
    a spacecraft without one: picked in the list, its values typed in their
    fields. The section is then the template's."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
    from spacemissionstudio.schema import attitude_controllers as controllers
    from spacemissionstudio.schema.scenario import load_scenario

    for spacecraft in load_scenario(_TEMPLATES / template).spacecraft:
        wanted = controllers.chosen(spacecraft.flight_software)
        if wanted.code == controllers.STANDARD and wanted.filter is None:
            continue
        spacecraft.flight_software = None
        form = SpacecraftEditorDialog(config=spacecraft)
        qtbot.addWidget(form)
        group = form.controller_group
        group.combo.setCurrentIndex(group.combo.findData(wanted.code))
        for module in wanted.modules:
            for key, value in module.params.items():
                group.param_forms[module.module].set_value(key, value)
        if wanted.filter is not None:
            group.filter_check.setChecked(True)
            group.filter_spin.setValue(wanted.filter.params["wc"] / (2.0 * 3.141592653589793))
        assert group.controller() == wanted
