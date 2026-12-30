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

import dataclasses
import sys
from functools import cache
from pathlib import Path

import pytest

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
# The owner's rule of 2026-12-30 ("any and every feature or setting that is available in any form in an example or
# template, must be recreateable by the user from scratch in a new custom scenario"; decision TRC-1) brings the
# examples in, and the tests that start from a blank scenario as File › New gives it: a new spacecraft's form offers
# each section that a template's spacecraft has, and the Add menus offer each kind of device, 3D part, payload and
# step that a template or an example uses. A new template or feature that only a script can make fails here.
_EXAMPLES = Path(__file__).resolve().parents[2] / "examples"

# The sections of a spacecraft that its own form does not hold, and where a user gives them instead. Each place
# has its own test (tests/gui/test_field_editability.py names it).
_ELSEWHERE = {
    "flight_software": "Software › Modules and modes",
    "ground_link": "Scenario › Ground link",
    "cfs": "Scenario › NASA cFS",
    "budgets": "Spacecraft model › Equipment list, Attitude › Pointing budget, Power › Power modes and "
               "Comms › Eb/N0 and attenuation",
}


def _templates() -> list:
    return sorted(path.name for path in _TEMPLATES.glob("*.json"))


@cache
def _scenarios() -> tuple:
    """(name, scenario) of every template and of each scenario that an example script builds."""
    from spacemissionstudio.schema.scenario import load_scenario

    sys.path.insert(0, str(_EXAMPLES))
    try:
        import build_a_scenario
        import hohmann_transfer
    finally:
        sys.path.remove(str(_EXAMPLES))
    return tuple([(name, load_scenario(_TEMPLATES / name)) for name in _templates()] + [
        ("examples/build_a_scenario.py", build_a_scenario.build_scenario()),
        ("examples/build_a_scenario.py --hardware", build_a_scenario.build_scenario(hardware=True)),
        ("examples/hohmann_transfer.py --j2", hohmann_transfer.build_scenario(550.0, 700.0, j2=True))])


def _given(record) -> list:
    """The names of the fields of ``record`` that differ from their defaults (all, for one without a default)."""
    given = []
    for field in dataclasses.fields(record):
        if field.default is not dataclasses.MISSING:
            default = field.default
        elif field.default_factory is not dataclasses.MISSING:
            default = field.default_factory()
        else:
            given.append(field.name)
            continue
        if getattr(record, field.name) != default:
            given.append(field.name)
    return given


def _steps(commands) -> list:
    """``commands`` and the steps inside them, in order."""
    return [step for command in commands for step in [command, *_steps(command.children or [])]]


def _blank_editor(qtbot, mode: str):
    """A Scenario editor as File › New leaves it, in ``mode``, with one spacecraft added by Add and its form built."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.resize(1400, 900)  # [px]
    editor.show()
    editor.reset_to_default()
    editor.simulation_mode_combo.setCurrentIndex(editor.simulation_mode_combo.findData(mode))
    for item, _page in list(editor.page_tree.items()):  # a page is built when first shown
        editor.page_tree.tree.setCurrentItem(item)
    editor.spacecraft_list.add_button.click()
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.build_sections()
    return editor, form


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


def test_every_parameter_a_template_gives_has_a_row():
    """Each key of a device's ``params``, of ``fsw_params`` and of
    ``control_params`` that a template or an example gives is a row of its
    form (the rows that ``_KIND_PARAM_SPECS``, ``MODE_PARAMS`` and
    ``GAIN_PARAMS`` make), whether or not the form still has an Advanced
    JSON box for the others."""
    from spacemissionstudio.gui import pointing_modes
    from spacemissionstudio.gui.sensor_actuator_editor import _KIND_PARAM_SPECS

    rows = {kind: {spec.key for spec in specs} for kind, specs in _KIND_PARAM_SPECS.items()}
    gains = {spec.key for spec in pointing_modes.GAIN_PARAMS}
    without = []
    for name, scenario in _scenarios():
        for spacecraft in scenario.spacecraft:
            modes = {spec.key for spec in pointing_modes.MODE_PARAMS.get(spacecraft.fsw_mode, [])}
            for item in [*spacecraft.sensors, *spacecraft.actuators]:
                without += [(name, spacecraft.name, item.name, key) for key in item.params
                            if key not in rows.get(item.kind, set())]
            without += [(name, spacecraft.name, "fsw_params", key) for key in spacecraft.fsw_params if key not in modes]
            without += [(name, spacecraft.name, "control_params", key) for key in spacecraft.control_params
                        if key not in gains]
    assert without == []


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


@pytest.mark.requires_gui
@pytest.mark.parametrize("mode", ["orbit_only", "full_attitude"])
def test_a_new_spacecraft_offers_every_section_a_template_gives(mode, qtbot):
    """A spacecraft added to a blank scenario in ``mode`` has a field, or a
    tick that adds the section, for each part of a spacecraft that a
    template or an example in that mode gives (its power, thermal model,
    arms, station keeping ...). The sections that have pages of their
    own are in ``_ELSEWHERE``."""
    from PySide6.QtWidgets import QWidget

    from spacemissionstudio.gui import field_paths

    _editor, form = _blank_editor(qtbot, mode)
    offered = set()
    for widget in form.findChildren(QWidget):
        path = field_paths.path_of(widget)
        if path.startswith("spacecraft[0]."):
            offered.add(path.removeprefix("spacecraft[0].").split(".")[0].split("[")[0])
    missing = {}
    for name, scenario in _scenarios():
        if scenario.simulation_mode != mode:
            continue
        for spacecraft in scenario.spacecraft:
            for section in _given(spacecraft):
                if section not in offered and section not in _ELSEWHERE:
                    missing.setdefault(section, []).append(name)
    assert missing == {}


@pytest.mark.requires_gui
def test_add_offers_every_kind_a_template_uses(qtbot, monkeypatch):
    """The Add menus of a blank scenario offer each kind of sensor,
    actuator, 3D part, payload and Mission Sequence step that a template or
    an example uses. A part from a mesh file comes from Import mesh... and
    Help › Template files (the test above)."""
    from PySide6.QtWidgets import QWidget

    from spacemissionstudio.gui import model_editor_dialog
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog
    from spacemissionstudio.gui.payload_editor import PayloadListWidget

    used = {"sensor": set(), "actuator": set(), "part": set(), "payload": set(), "step": set()}
    for _name, scenario in _scenarios():
        for spacecraft in scenario.spacecraft:
            used["sensor"] |= {item.kind for item in spacecraft.sensors}
            used["actuator"] |= {item.kind for item in spacecraft.actuators}
            used["part"] |= {part.shape for part in spacecraft.model.parts if part.shape != "mesh"}
        used["payload"] |= {item.kind for item in (scenario.payloads.items if scenario.payloads else [])}
        used["step"] |= {step.kind for step in _steps(scenario.mission_sequence or [])}

    editor, form = _blank_editor(qtbot, "full_attitude")
    offered = {}
    for key, devices in (("sensor", form.sensor_list), ("actuator", form.actuator_list)):
        devices.add_button.click()
        combo = devices.inline.form.kind_combo
        offered[key] = {combo.itemData(index) for index in range(combo.count())}
    offered["step"] = {action.data() for action in editor.mission_sequence_editor.add_button.menu().actions()}
    payloads = editor.payloads_page.findChild(PayloadListWidget)
    for action in payloads.add_menu.actions():
        payloads.add_menu.triggered.emit(action)
    offered["payload"] = {item.kind for item in editor.draft_scenario().payloads.items}

    class _NoView(QWidget):  # the 3D view draws, it edits nothing
        def show_model(self, *_args, **_kwargs) -> None:
            pass

    monkeypatch.setattr(model_editor_dialog, "ModelViewWidget", _NoView)
    spacecraft = editor.draft_scenario().spacecraft[0]
    dialog = ModelEditorDialog(spacecraft.model, spacecraft_name=spacecraft.name, base_dir=lambda: None,
                               simulation_mode="full_attitude", devices=spacecraft)
    qtbot.addWidget(dialog)
    before = len(dialog.model().parts)
    for action in dialog.add_button.menu().actions():
        action.trigger()
    offered["part"] = {part.shape for part in dialog.model().parts[before:]}
    dialog.discard()
    assert {key: sorted(kinds - offered[key]) for key, kinds in used.items() if kinds - offered[key]} == {}
