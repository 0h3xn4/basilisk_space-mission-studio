# Feature access: where each feature is in the app

This page lists each feature of SpaceMissionStudio. For each feature it
gives the place in the app, the User Manual section, the test of that
path, and the status.

The page is the result of an audit that the owner asked for on
2026-11-24:

> Make sure that no feature is hidden and that the users can actually use them.

The tests keep the page true (decision FA-1).

**Contents**

- [How to read this page](#how-to-read-this-page)
- [Summary](#summary)
- [Scenario](#scenario)
- [Spacecraft](#spacecraft)
- [3D model](#3d-model)
- [Budgets](#budgets)
- [Thermal](#thermal)
- [Operations](#operations)
- [Run](#run)
- [Results](#results)
- [Monte Carlo](#monte-carlo)
- [Import and export](#import-and-export)
- [Settings](#settings)
- [Help](#help)
- [Window and keyboard](#window-and-keyboard)
- [CLI](#cli)
- [Scenario fields without a form](#scenario-fields-without-a-form)
- [What the tests check](#what-the-tests-check)

## How to read this page

- **GUI path**: the menu, then the item (`View › Problems`), the
  command's id in the action registry (`view.problems`) and its keys
  (`Ctrl+J`). The command palette (`Ctrl+K`) also has each command,
  under its menu category and name. A path without a menu is an area of
  the navigation rail and its page (**Run › Thermal**).
- **Manual**: the section of the [User Manual](../../USER_MANUAL.md) (in
  the app: **Help**, `F1`) or the how-to page.
- **Test**: the test that follows the path in the app (offscreen, with
  pytest-qt). For the command line, the test runs the command.
- **Status**:
  - **OK**: you can find and use the feature; the audit changed nothing.
  - **Fixed**: the feature was hidden or incomplete, and the audit made
    it available. The brackets give the decision
    ([`docs/DECISIONS.md`](../DECISIONS.md)).
  - **Backlog**: the feature is still hidden. [`BACKLOG.md`](../../BACKLOG.md)
    has it under "Next release", with its hours and the reason.
  - **CLI only**: a command-line feature without a counterpart in the
    app, on purpose. The row gives the reason.

## Summary

The counts of the rows of the tables below
(`tests/test_feature_access.py` checks them):

| Status | Rows |
|---|---|
| OK | 317 |
| Fixed | 19 |
| Backlog | 0 |
| CLI only | 0 |
| All | 336 |

The audit fixed these items:

- the six commands of the pointing budget (menu, palette, two shortcuts);
- the six commands of the Spacecraft and Ground stations pages;
- two run exports in the **File** menu;
- each export in the command palette;
- the empty states of eight run views;
- the menu and area lists of the User Manual.

On 2026-11-29 the owner asked that you can use every feature from the
GUI. Thus "CLI only" has no rows. These four command-line features have
their path in the app (decisions FA-11 to FA-14):

- `compare --out`: **Results › Compare › Export JSON...**;
- `spaceweather-resolve`: **Scenario › Environment**, the file that the
  run reads;
- `link-budget`: **Comms › Link budget** (**Tools › Link budget at a geometry...**);
- `reproduce`: **Exports › Reproduce a bundle...**.

`pipeline` (TR-R2-12) has its page in the app,
**Run › Pipeline** (TR-R2-13 to TR-R2-17). `fil build`, `fil test` and
`fil report` (FIL-21) have **Software › Firmware** (FIL-09).

`project export` and
`project import` (PROJ-03) got **File › Export project...** and **Import project...** with the
backlog item PROJ-04 (decisions PROJ-14 to PROJ-17). The operations section has its form,
**Scenario › Operations** (decisions FA-17 to FA-24). The form imports
targets from a CSV or GeoJSON file.

## Scenario

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| New scenario | File › New scenario (`file.new`, `Ctrl+N`) | [§2](../../USER_MANUAL.md#start-the-app) | `tests/gui/test_menu_bar.py::test_menu_items_follow_their_commands_state` | OK |
| Open a scenario file | File › Open... (`file.open`, `Ctrl+O`) | [§2](../../USER_MANUAL.md#start-the-app) | `tests/gui/test_main_window.py` | OK |
| Open a recent file | File › Open Recent; Home's recent list | [§3](../../USER_MANUAL.md#home-recent-scenarios-and-templates) | `tests/gui/test_menu_bar.py::test_open_recent_lists_the_recent_files_and_opens_one` | OK |
| Continue the last scenario, pin recent scenarios | File › Continue last scenario (`file.continue`, `Ctrl+Shift+O`); Home's Continue card and pins | [§3](../../USER_MANUAL.md#home-recent-scenarios-and-templates) | `tests/gui/test_home_start.py` | OK |
| Save | File › Save (`file.save`, `Ctrl+S`) | [§9](../../USER_MANUAL.md#save-and-open-a-scenario) | `tests/gui/test_main_window.py` | OK |
| Save as, with the files the scenario names (a mesh, the project configuration) | File › Save as... (`file.save_as`, `Ctrl+Shift+S`) | [§9](../../USER_MANUAL.md#save-into-another-folder) | `tests/gui/test_main_window.py`, `tests/gui/test_save_as_own_files.py` | OK |
| Change history | File › Change History... (`file.change_history`) | [Change history](../user-manual/change-history.md) | `tests/gui/test_feature_access_gui.py::test_every_command_is_in_the_palette_and_runs_from_it` | OK |
| Undo | Edit › Undo (`edit.undo`, `Ctrl+Z`) | [§5](../../USER_MANUAL.md#undo-and-redo) | `tests/gui/test_undo_history.py` | OK |
| Redo | Edit › Redo (`edit.redo`, `Ctrl+Y`) | [§5](../../USER_MANUAL.md#undo-and-redo) | `tests/gui/test_undo_history.py` | OK |
| Templates by category, with a filter | **Home** (category list and text filter); palette "Open template" | [§3](../../USER_MANUAL.md#which-template-next) | `tests/gui/test_home_categories.py` | OK |
| Customize a template | **Home** › a template › Customize and open... | [§3](../../USER_MANUAL.md#change-a-template-with-the-customize-dialog) | `tests/gui/test_template_wizard.py` | OK |
| General settings (name, epoch, duration, mode) | **Scenario › General** | [§12](../../USER_MANUAL.md#general) | `tests/gui/test_scenario_editor.py` | OK |
| Environment (gravity, space weather, atmosphere) | **Scenario › Environment** | [§12](../../USER_MANUAL.md#environment) | `tests/gui/test_propagation_setup_dialog.py` | OK |
| Task rates, gravity order, your own atmosphere table, constant density, ephemeris | **Scenario › Environment** | [§12](../../USER_MANUAL.md#environment) | `tests/gui/test_dynamics_fields.py` | OK |
| A selectable model where it is used: shadowing bodies, atmospheric gases, margin policy | **Scenario › Environment**; **Comms › Link budget**; the propellant budget | [§12](../../USER_MANUAL.md#environment) | `tests/gui/test_model_choice.py` | OK |
| Overrides: a value, a message from a file or a plugin's module in place of what the build makes, with a reason | **Run › Pipeline** › module › **Override...** (a value), **Drive from a file...** (a message) and **Replace with a plugin...** (a module); the Trace panel's **Override...**; **Scenario › JSON** (the `overrides` list); Run asks before a plugin's module runs | [Overrides](../user-manual/overrides.md) | `tests/test_overrides.py`, `tests/gui/test_override_consent.py`, `tests/gui/test_pipeline_view.py`, `tests/gui/test_calculation_panel.py` | OK |
| The space-weather file the run reads, before the run | Tools › Space-weather file of the run (`tools.space_weather_file`); **Scenario › Environment** (under the space-weather fields) | [§12](../../USER_MANUAL.md#environment) | `tests/gui/test_cli_features_gui.py::test_the_environment_page_names_the_file_spaceweather_resolve_names` | OK |
| Mission sequence | **Scenario › Mission sequence** | [Mission sequence](../user-manual/mission-sequence.md) | `tests/gui/test_mission_sequence_editor.py` | OK |
| Ground stations | **Scenario › Ground stations** | [§12](../../USER_MANUAL.md#ground-stations) | `tests/gui/test_ground_station_editor.py` | OK |
| Links between two terminals: crosslinks, downlinks and uplinks with Doppler, light time and data volume | **Scenario › Links** | [§14](../../USER_MANUAL.md#links-between-two-terminals) | `tests/gui/test_link_editor.py` | OK |
| Docking: two spacecraft joined at their ports, the capture and the separation | **Scenario › Docking** | [§16](../../USER_MANUAL.md#docking-and-separation) | `tests/gui/test_docking_editor.py` | OK |
| Contact studies: how two spacecraft touch at their ports, or how one touches flat ground | **Scenario › Contact** › **Run study** | [§16](../../USER_MANUAL.md#contact-studies) | `tests/gui/test_contact_editor.py` | OK |
| Payloads: what an instrument of each kind gives (camera, thermal infrared camera, imaging radar, signal receiver, weather profiles from GNSS, altimeter, camera for other satellites and debris, broadband antenna with several beams), in its design case and along the last run | **Scenario › Payloads** › **Add** | [§14](../../USER_MANUAL.md#payloads) | `tests/gui/test_payload_editor.py` | OK |
| Payloads: pass the data, the power, the heat and the detector on to the run and the plan | **Scenario › Payloads** › **Pass on** | [§14](../../USER_MANUAL.md#payloads) | `tests/gui/test_payload_editor.py` | OK |
| What a run sends to a ground tool, and the names, units and ranges of a program's commands | **Scenario › Ground link** › List the packets, **Apply** | [Ground link](../user-manual/ground-link.md#change-what-the-run-sends) | `tests/gui/test_ground_link_editor.py` | OK |
| How the messages of the flight software go to NASA cFS | **Scenario › NASA cFS** › List the messages, **Apply** | [cFS](../user-manual/cfs.md#change-what-goes-to-cfs) | `tests/gui/test_cfs_editor.py` | OK |
| NASA cFS decides the mode changes | **Scenario › NASA cFS** › Decided by, **Apply** | [cFS](../user-manual/cfs.md#let-cfs-decide-the-mode-changes) | `tests/gui/test_cfs_editor.py` | OK |
| Add a ground station | Tools › Scenario › Add ground station (`scenario.add_ground_station`) | [§12](../../USER_MANUAL.md#ground-stations) | `tests/gui/test_feature_access_gui.py::test_the_scenario_commands_click_the_pages_buttons` | Fixed (FA-3) |
| Project configuration and parameters | **Scenario › Assumptions** | [Project configuration](../user-manual/project-configuration.md) | `tests/gui/test_assumptions_page.py` | OK |
| Plugins loaded | **Scenario › Assumptions** (the plugins line) | [Plugins](../user-manual/plugins.md) | `tests/gui/test_assumptions_page.py` | OK |
| The scenario as text (code editor) | **Scenario** › Form · JSON; palette "Go to › Scenario › JSON" | [§5](../../USER_MANUAL.md#edit-the-scenario-as-text-the-json-page) | `tests/gui/test_json_editor.py` | OK |
| What the scenario does | View › Explain (`view.explain`); **Scenario › Overview** | [§8](../../USER_MANUAL.md#explain-what-the-scenario-does) | `tests/gui/test_scenario_explainer_widget.py` | OK |
| Problems of the scenario | View › Problems (`view.problems`, `Ctrl+J`) | [§8](../../USER_MANUAL.md#the-problems-panel) | `tests/gui/test_panels.py` | OK |
| The field in focus: value, range, help | View › Inspector (`view.inspector`, `Ctrl+I`) | [§4](../../USER_MANUAL.md#the-panels) | `tests/gui/test_workspace.py` | OK |
| How a number was computed | View › Trace (`view.calculation`) | [§8](../../USER_MANUAL.md#the-trace-panel) | `tests/gui/test_calculation_panel.py` | OK |
| A scenario field's unit, default, allowed values, help and docs page | Click into the field: the **Inspector**'s Scenario field sheet | [Trace a number](../user-manual/trace-a-number.md#see-where-an-input-value-came-from) | `tests/gui/test_inspector.py::test_a_spacecrafts_dry_mass_shows_its_unit_default_and_help` | OK |
| Where a scenario field's value came from | Click into the field: the **Inspector**'s Source sheet (origin, last change, value mark) | [Trace a number](../user-manual/trace-a-number.md#see-where-an-input-value-came-from) | `tests/gui/test_inspector.py::test_an_edited_field_names_its_history_entry` | OK |
| The module attributes that a scenario field sets | Click into the field: the **Inspector**'s Used by table | [See the pipeline](../user-manual/see-the-pipeline.md#see-which-modules-use-a-field) | `tests/gui/test_inspector.py::test_a_spacecraft_field_names_the_module_attributes_that_use_it` | OK |
| How the run integrates, its tasks and modules, and what it does not model | View › Explain (`view.explain`); **Scenario › Overview**: the Simulation section | [Explain](../models/explain.md#the-simulation-section) | `tests/gui/test_scenario_explainer_widget.py::test_the_simulation_section_shows_values_tables_and_notes` | OK |
| A run's calculation report (Markdown and HTML) | **Exports › All exports › Calculation report...**; `run --out-dir DIR --explain` | [Trace a number](../user-manual/trace-a-number.md#keep-the-traces-of-a-run) | `tests/test_trace_report.py`; `tests/gui/test_exports_page.py` | OK |
| A run's traces and series' lineage as a file (`trace.json`) | Written with every run folder, saved run and **Export all** | [Trace a number](../user-manual/trace-a-number.md#keep-the-traces-of-a-run) | `tests/test_trace_export.py` | OK |
| How the focused number was computed; why a plotted value is what it is | View › How was this computed? (`view.how_computed`, `Ctrl+Shift+I`); the context menu's How was this computed? (Overview cards) and Why this value? (the readout of **Results › Plots**) | [§8](../../USER_MANUAL.md#the-trace-panel) | `tests/gui/test_trace_affordance.py` | OK |
| Operations section: horizon, geometry, activity types, targets, requests, station and spacecraft planning, scheduler, what-if events, verification | **Scenario › Operations** and its pages, while the scenario has the section; the table pages have Add, Duplicate and Remove | [Operations](../user-manual/operations.md#edit-the-operations-section) | `tests/gui/test_operations_form.py::test_every_page_of_an_operations_template_saves_it_byte_for_byte` | OK |
| Add or remove the operations section | Tools › Scenario › Add operations section (`scenario.add_operations`); **Run › Plan**: the empty state's Add operations section; **Scenario › Operations** › Remove operations section | [Operations](../user-manual/operations.md#edit-the-operations-section) | `tests/gui/test_operations_form.py::test_a_scenario_without_the_section_has_no_node_and_run_plan_adds_one` | OK |
| Add an activity type, a target, a request or a what-if event | Tools › Scenario › Add activity type (`scenario.add_activity_type`), Add target (`scenario.add_target`), Add request (`scenario.add_request`), Add what-if event (`scenario.add_what_if`); each page's Add | [Operations](../user-manual/operations.md#edit-the-operations-section) | `tests/gui/test_operations_form.py::test_the_operations_commands_run_from_the_palette` | OK |
| Import targets from a CSV or GeoJSON file | **Scenario › Operations › Targets** › Import... | [Operations](../user-manual/operations.md#edit-the-operations-section) | `tests/gui/test_operations_form.py::test_import_reads_the_targets_of_a_csv_file` | Fixed (FA-23) |

## Spacecraft

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| Add a spacecraft | Tools › Scenario › Add spacecraft (`scenario.add_spacecraft`); **Scenario › Spacecraft** › Add | [§5](../../USER_MANUAL.md#building-your-own-scenario-step-by-step) | `tests/gui/test_feature_access_gui.py::test_the_scenario_commands_click_the_pages_buttons` | Fixed (FA-3) |
| A spacecraft from a ready-made one | Tools › Scenario › New spacecraft from the satellite gallery... (`scenario.spacecraft_from_template`); **Scenario › Spacecraft** › Choose a satellite... | [The satellite gallery](../user-manual/satellite-gallery.md) | `tests/gui/test_satellite_gallery_dialog.py` | Fixed (FA-3) |
| Swap a spacecraft's satellite for another | **Scenario › Spacecraft › (name) › 3D model** › Choose another satellite... | [The satellite gallery](../user-manual/satellite-gallery.md#put-another-satellite-in-place-of-yours) | `tests/gui/test_satellite_gallery_dialog.py` | OK |
| Save a spacecraft of your own to the gallery | Tools › Scenario › Save spacecraft to the satellite gallery... (`scenario.save_satellite`); **Scenario › Spacecraft** › Save to gallery...; **Scenario › Spacecraft › (name) › 3D model** › Save to gallery... | [Save your own satellite](../user-manual/satellite-gallery.md#save-your-own-satellite) | `tests/gui/test_own_satellites_gui.py::test_a_satellite_saved_in_one_scenario_is_used_in_the_next` | OK |
| Rename, describe or delete a saved satellite | **Scenario › Spacecraft** › Choose a satellite... › Name and description..., Delete... | [Change or delete a saved satellite](../user-manual/satellite-gallery.md#change-or-delete-a-saved-satellite) | `tests/gui/test_own_satellites_gui.py::test_a_new_name_and_a_deletion` | OK |
| Walker constellation | Tools › Scenario › Generate Walker constellation... (`scenario.generate_constellation`) | [Orbit keeping and formations](../user-manual/orbit-keeping-and-formations.md) | `tests/gui/test_constellation_dialog.py` | Fixed (FA-3) |
| Phasing formation | Tools › Scenario › Generate phasing formation... (`scenario.generate_phasing_formation`) | [§13](../../USER_MANUAL.md#formation-control-laws) | `tests/gui/test_phasing_formation_dialog.py` | Fixed (FA-3) |
| ROE formation | Tools › Scenario › Generate ROE formation... (`scenario.generate_roe_formation`) | [§13](../../USER_MANUAL.md#formations-in-relative-orbital-elements) | `tests/gui/test_roe_formation_dialog.py` | Fixed (FA-3) |
| The orbit area: each spacecraft's orbit, period, lifetime and delta-V | Go › Go to Orbit and lifetime (`go.orbit`, `Ctrl+Shift+2`) › Overview: Edit orbit, Open lifetime, Open propellant budget, Open Monte Carlo | [Orbit keeping and formations](../user-manual/orbit-keeping-and-formations.md) | `tests/gui/test_orbit_workspace.py` | OK |
| Orbit design: find an orbit by what it has to do | **Orbit › Orbit design**: Orbit, Cycle, Altitude, Sun-synchronous, Frozen, Inclination, Perigee altitude, Over the south; the table and the map; Local time of the ascending node or Longitude, Spacecraft, Use for spacecraft | [Find an orbit](../user-manual/orbit-keeping-and-formations.md#find-an-orbit) | `tests/gui/test_orbit_design_page.py` | OK |
| The three generators on one page | **Orbit › Constellations and formations**: Generate Walker constellation..., Generate phasing formation..., Generate ROE formation... | [Orbit keeping and formations](../user-manual/orbit-keeping-and-formations.md) | `tests/gui/test_orbit_workspace.py` | OK |
| Orbit (Keplerian, Cartesian, TLE, mean elements, halo, Lyapunov, Lissajous or short-period orbit around L1 to L5) | **Scenario › Spacecraft › (name) › Orbit** | [§12](../../USER_MANUAL.md#spacecraft) | `tests/gui/test_orbit_ic_widget.py` | OK |
| Orbit from a CCSDS OPM or OMM | **Orbit** › Import CCSDS OPM/OMM... | [Orbit files](../user-manual/orbit-files.md) | `tests/gui/test_ccsds_gui.py::test_an_import_on_a_spacecraft_page_reaches_the_scenario` | OK |
| Sensors and actuators, faults | **Sensors and actuators** | [Attitude and hardware](../user-manual/attitude-and-hardware.md) | `tests/gui/test_sensor_actuator_editor.py` | OK |
| Attitude control and the flight software mode | **Attitude** | [Attitude and hardware](../user-manual/attitude-and-hardware.md) | `tests/gui/test_spacecraft_editor.py` | OK |
| The attitude controller of a spacecraft, its values and a low-pass filter on the torque | **Attitude** › Controller | [Choosing and testing a controller](../../USER_MANUAL.md#choosing-and-testing-a-controller) | `tests/gui/test_controller_choice.py` | OK |
| A controller of your own: gains, a gain matrix or a state space, filters, limits | **Attitude** › Controller › Your own design | [Designing your own controller](../../USER_MANUAL.md#designing-your-own-controller) | `tests/gui/test_controller_design.py` | OK |
| A control law of your own in C: starter files, build, test beside other controllers, whole mission | **Attitude › Controller test** › Control law in C..., Your programs; **Software › Firmware** › Fly in SIL Mode... | [Writing your own control law in C](../../USER_MANUAL.md#writing-your-own-control-law-in-c) | `tests/gui/test_firmware_wizard.py` | OK |
| The frequency response of the attitude loop, and its margins over an uncertain inertia | **Attitude › Control margins**: the two charts; Inertia uncertain by, Calculate the spread | [Control margins](../../USER_MANUAL.md#control-margins) | `tests/gui/test_controller_design.py` | OK |
| A turn that settles, flown with one controller or several | **Attitude › Controller test**: Turn, About, Settled within, Length of a run, Compare with, Run the test, Use this controller, Save... | [Choosing and testing a controller](../../USER_MANUAL.md#choosing-and-testing-a-controller) | `tests/gui/test_controller_choice.py` | OK |
| Attitude gains from bandwidth and damping | **Attitude** › Gains from bandwidth and damping: Bandwidth, Damping ratio, Design on, Apply design | [Control margins](../../USER_MANUAL.md#gains-from-bandwidth-and-damping) | `tests/gui/test_gain_design.py` | OK |
| Navigation error | **Navigation** › Navigation error | [§12](../../USER_MANUAL.md#navigation-error) | `tests/gui/test_spacecraft_editor.py` | OK |
| Power, propulsion, RF link, antenna pattern | **Power** (power system); **Orbit control and propulsion**; **Communications** (RF link, antenna pattern) | [Power, link and data](../user-manual/power-link-and-data.md) | `tests/gui/test_spacecraft_editor.py` | OK |
| Data handling and downlink | **Communications** › Data handling | [§14](../../USER_MANUAL.md#data-handling-and-the-downlink) | `tests/gui/test_data_handling_editor.py` | OK |
| Flexible solar arrays | **Power** › Flexible solar arrays | [§12](../../USER_MANUAL.md#flexible-solar-arrays) | `tests/gui/test_solar_array_editor.py` | OK |
| Station keeping and formation control | **Orbit control and propulsion** (optional groups) | [§13](../../USER_MANUAL.md#formation-control-laws) | `tests/gui/test_roe_formation_editor.py` | OK |
| Optical navigation | **Navigation** › Optical navigation | [§13](../../USER_MANUAL.md#optical-navigation) | `tests/gui/test_optical_navigation_editor.py` | OK |
| Small bodies and landmarks | **Scenario › Environment**; **Navigation** › Landmark navigation | [§13](../../USER_MANUAL.md#small-bodies-and-landmark-navigation) | `tests/gui/test_small_body_editors.py` | OK |
| AD10 budget inputs | **Orbit control and propulsion** › Delta-V and propellant budget inputs | [Lifetime and budget](../user-manual/lifetime-and-budget.md) | `tests/gui/test_budget_widget.py` | OK |

## 3D model

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| The 3D model editor | Tools › 3D Model... (`tools.model_3d`); **Scenario** header › 3D Model... | [§15](../../USER_MANUAL.md#a-3d-model-of-the-spacecraft) | `tests/gui/test_model_editor.py` | OK |
| The 3D model editor as pages of the main window | Go › Go to Spacecraft model (`go.model`, `Ctrl+5`) › Parts, Mass properties, ..., Use; the rail's **Model** | [3D model](../user-manual/3d-model.md) | `tests/gui/test_model_workspace.py` | OK |
| Each spacecraft's model at a glance (parts, mass, facets, values applied, launcher fit) | Go › Go to Spacecraft model (`go.model`, `Ctrl+5`) › Overview; Open 3D model | [§4](../../USER_MANUAL.md#the-spacecraft-model-area) | `tests/gui/test_model_workspace_overview.py` | OK |
| The spacecraft's mass and drag section, and the model's results (surface exposure, brightness) | Go › Go to Spacecraft model (`go.model`, `Ctrl+5`) › Mass and drag, Results | [§4](../../USER_MANUAL.md#the-spacecraft-model-area) | `tests/gui/test_model_workspace.py` | OK |
| Parts, meshes (.obj), materials, faces | 3D Model... › its tabs | [3D model](../user-manual/3d-model.md) | `tests/gui/test_model_editor_window.py` | OK |
| Mounted equipment | 3D Model... › Equipment | [Model analyses](../user-manual/model-analyses.md) | `tests/gui/test_model_analyses_pages.py` | OK |
| Apply the model's mass properties | **3D model** › Apply the model | [§15](../../USER_MANUAL.md#a-3d-model-of-the-spacecraft) | `tests/gui/test_model_editor.py` | OK |
| Export the model as .obj or glTF | 3D Model... › Export mesh...; palette "Export › 3D model" | [3D model](../user-manual/3d-model.md) | `tests/gui/test_export_files.py` | OK |
| IDM-CIC import | 3D Model... › Import IDM-CIC model... | [IDM-CIC](../user-manual/idm-cic.md) | `tests/gui/test_idm_import_dialog.py` | OK |
| Design checks | Run › Design Checks (`analyses.design_checks`); **Spacecraft model › Design checks** | [§15](../../USER_MANUAL.md#analyses-built-on-the-3d-model) | `tests/gui/test_design_checks_page.py` | OK |
| Model analyses (shading, exposure, brightness, ...) | **3D model** › Model analyses; after a run, the surface exposure and the brightness in **Spacecraft model › Results**, the array shading in **Power › Results**, the antenna obstruction in **Comms › Results**; the disturbance torques and the actuator sizing in **Attitude › Actuator sizing**, the sensor blinding in **Attitude › Results** | [Model analyses](../user-manual/model-analyses.md) | `tests/gui/test_model_analyses_pages.py` | OK |

## Budgets

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| The attitude area: each spacecraft's attitude, the pointing budget, the control margins | Go › Go to Attitude and pointing (`go.attitude`, `Ctrl+Shift+3`) › Overview, Attitude, Sensors and actuators, Navigation, Pointing budget, Control margins, Controller test, Actuator sizing, Results | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_attitude_workspace.py` | OK |
| Add an equipment item | Tools › Budgets › Add equipment item (`budgets.add_item`, `Ctrl+Shift+N`); **Spacecraft model › Equipment list** | [Budgets](../user-manual/budgets.md) | `tests/gui/test_budgets_area.py` | OK |
| Remove an equipment item | Tools › Budgets › Remove equipment item (`budgets.remove_item`, `Ctrl+Del`) | [Budgets](../user-manual/budgets.md) | `tests/gui/test_budgets_area.py` | OK |
| Copy a budget as CSV | Tools › Budgets › Copy as CSV (`budgets.copy_csv`, `Ctrl+Shift+C`) | [Budgets](../user-manual/budgets.md) | `tests/gui/test_budgets_area.py` | OK |
| Power budget per system mode | **Power › Power budget** | [Budgets](../user-manual/budgets.md) | `tests/gui/test_budgets_area.py` | OK |
| The power area: each spacecraft's power, its power system, the power modes, the power budget, the energy balance, the power results | Go › Go to Power (`go.power`, `Ctrl+Shift+4`) › Overview, Power system, Power modes, Power budget, Energy balance, Results | [Budgets](../user-manual/budgets.md#the-power-area) | `tests/gui/test_power_workspace.py` | OK |
| The system modes as the run's bus load, with the hold power per attitude mode | **Power › Power modes** › Bus load in the run; **Scenario › Mission sequence** › Assignment, controller power | [Budgets](../user-manual/budgets.md#use-the-system-modes-in-a-run) | `tests/gui/test_power_workspace.py` | OK |
| The budget report as PDF, Markdown or CSV | File › Export budget report... (`file.export_budget_report`) | [Budgets](../user-manual/budgets.md#export-one-budget-report) | `tests/gui/test_ccsds_gui.py::test_export_budget_report_writes_the_format_chosen` | OK |
| Mass budget | **Spacecraft model › Mass budget** | [Budgets](../user-manual/budgets.md) | `tests/gui/test_budgets_area.py` | OK |
| Add a pointing budget | Tools › Pointing Budget › Add pointing budget (`budgets.pointing.add_budget`) | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_feature_access_gui.py::test_the_pointing_commands_show_the_page_and_act` | Fixed (FA-2) |
| Add a pointing requirement | Tools › Pointing Budget › Add pointing requirement (`budgets.pointing.add_requirement`, `Ctrl+Shift+E`) | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_feature_access_gui.py::test_the_pointing_commands_show_the_page_and_act` | Fixed (FA-2) |
| Remove a pointing requirement | Tools › Pointing Budget › Remove pointing requirement (`budgets.pointing.remove_requirement`) | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_feature_access_gui.py::test_every_command_is_in_the_palette_and_runs_from_it` | Fixed (FA-2) |
| Add a pointing contributor | Tools › Pointing Budget › Add pointing contributor (`budgets.pointing.add_contributor`, `Ctrl+Shift+T`) | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_feature_access_gui.py::test_the_pointing_commands_show_the_page_and_act` | Fixed (FA-2) |
| Remove a pointing contributor | Tools › Pointing Budget › Remove pointing contributor (`budgets.pointing.remove_contributor`) | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_feature_access_gui.py::test_every_command_is_in_the_palette_and_runs_from_it` | Fixed (FA-2) |
| The scenario's sensors as contributors | Tools › Pointing Budget › Add scenario sensors to pointing budget (`budgets.pointing.add_sensors`) | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_budgets_pointing.py` | Fixed (FA-2) |
| Wheel imbalance jitter as contributors | Tools › Pointing Budget › Add wheel jitter to pointing budget (`budgets.pointing.add_wheel_jitter`) | [§15](../../USER_MANUAL.md#the-pointing-error-budget) | `tests/gui/test_budgets_pointing.py` | OK |
| Delta-V and propellant budget | Run › Budget (`analyses.budget`); **Orbit › Delta-V and propellant** | [Lifetime and budget](../user-manual/lifetime-and-budget.md) | `tests/gui/test_budget_widget.py` | OK |
| Launch delays and altitude trade | **Orbit › Delta-V and propellant** › Launch delays, Altitude trade | [Lifetime and budget](../user-manual/lifetime-and-budget.md) | `tests/gui/test_budget_widget.py` | OK |

## Thermal

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| The thermal model (nodes, faces, conductors, heaters, cases) | **Scenario › Spacecraft › (name) › 3D model** › Thermal model | [§15](../../USER_MANUAL.md#thermal-analysis) | `tests/gui/test_thermal_pages.py::test_the_group_round_trips_the_section_exactly` | OK |
| Generate the thermal model from the 3D model | Thermal model › Generate from the 3D model | [Thermal](../user-manual/thermal.md) | `tests/gui/test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest` | OK |
| Solve on the last run | Run › Thermal (`analyses.thermal`) › Solve | [§15](../../USER_MANUAL.md#thermal-analysis) | `tests/gui/test_thermal_pages.py::test_run_thermal_solves_shows_and_saves` | OK |
| Sweep, sensitivity, thermal Monte Carlo | **Run › Thermal** › Studies | [Thermal](../user-manual/thermal.md) | `tests/gui/test_thermal_views.py` | OK |
| Temperatures on the 3D View | **Run › Thermal** › Show on 3D View | [§15](../../USER_MANUAL.md#thermal-analysis) | `tests/gui/test_thermal_views.py` | OK |
| The thermal area: each spacecraft's model, the analysis | Go › Go to Thermal (`go.thermal`, `Ctrl+8`) › Thermal model, Analysis | [§15](../../USER_MANUAL.md#thermal-analysis) | `tests/gui/test_workspaces.py` | OK |
| Thermal in a window of its own | View › Own Windows › Open Thermal in own window (`view.window.thermal`) | [§4](../../USER_MANUAL.md#open-a-view-in-its-own-window) | `tests/gui/test_own_windows.py` | OK |

## Operations

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| Plan the operations | Run › Plan (`analyses.plan`) › Plan | [§14](../../USER_MANUAL.md#operations-planning) | `tests/gui/test_plan_page.py::test_the_page_plans_and_shows_the_plan` | OK |
| Lock, unlock, delete, move an activity | **Run › Plan** › Lock, Unlock, Delete; drag in the chart | [Operations](../user-manual/operations.md) | `tests/gui/test_plan_page.py::test_lock_unlock_delete_and_move` | OK |
| Lose a pass, replan, compare plans | **Run › Plan** › Lose this pass, Replan, Compare with... | [Operations](../user-manual/operations.md) | `tests/gui/test_plan_page.py::test_lose_a_pass_replans_and_compares` | OK |
| Fly and verify | **Run › Plan** › Fly and verify | [Operations](../user-manual/operations.md) | `tests/gui/test_plan_page.py::test_fly_and_verify_from_the_page` | OK |
| Robustness batch, export, save and open a plan | **Run › Plan** › Run robustness, Export..., Save plan..., Open plan... | [Operations](../user-manual/operations.md) | `tests/gui/test_plan_page.py::test_robustness_export_save_and_open` | OK |
| A scenario without an operations section | **Run › Plan**: the empty state's Open Template 35 and Add operations section | [§14](../../USER_MANUAL.md#operations-planning) | `tests/gui/test_empty_states.py::test_the_plan_page_says_what_a_plan_is_and_offers_the_template` | OK |
| Edit the activities, requests, scheduler and what-if events | **Scenario › Operations** › Activity types, Requests, Scheduler, What-if events (the **JSON** page shows the same text) | [Operations](../user-manual/operations.md#edit-the-operations-section) | `tests/gui/test_operations_form.py::test_a_form_edit_reaches_the_json_page_and_back` | OK |
| Plan with the section as edited in the form | **Scenario › Operations**, then **Run › Plan** › Plan | [Operations](../user-manual/operations.md#edit-the-operations-section) | `tests/gui/test_operations_form.py::test_a_request_edited_in_the_form_changes_the_plan` | OK |

## Run

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| Run | Run › Run (`run.run`, `Ctrl+R`); the top bar's Run | [§6](../../USER_MANUAL.md#start-a-run) | `tests/gui/test_home_palette_run.py` | OK |
| Cancel a run | Run › Cancel run (`run.cancel`, `Esc`) | [§6](../../USER_MANUAL.md#cancel-a-run) | `tests/gui/test_run_feedback.py` | OK |
| Single run | Run › Run Mode › Single run (`run.mode.single`) | [§6](../../USER_MANUAL.md#start-a-run) | `tests/gui/test_run_page.py` | OK |
| Monte Carlo batch | Run › Run Mode › Monte Carlo (`run.mode.monte_carlo`) | [§11](../../USER_MANUAL.md#run-a-batch) | `tests/gui/test_run_page.py` | OK |
| Software in the loop | Run › Run Mode › SIL (flight software in the loop) (`run.mode.sil`); **Software › SIL criteria** edits what the runs are judged on, their faults and the commands to the program | [§16](../../USER_MANUAL.md#running-the-flight-software-in-the-loop) | `tests/gui/test_sil_widgets.py`, `tests/gui/test_firmware_editor.py` | OK |
| Modules and pointing modes of a spacecraft's flight software | **Software › Modules and modes** | [§16](../../USER_MANUAL.md#choosing-modules-and-pointing-modes) | `tests/gui/test_flight_software_editor.py`, `tests/test_fsw_chain.py` | OK |
| Parameter sweep | Run › Run Mode › Sweep (`run.mode.sweep`); the variables on **Scenario › Sweep** | [§11](../../USER_MANUAL.md#parameter-sweeps) | `tests/gui/test_sweep_gui.py::test_the_sweep_page_edits_the_section_and_counts_the_points` | OK |
| Solve for values (targeting) | Run › Run Mode › Solve (`run.mode.solve`); the variables and goals on **Scenario › Solve** | [§11](../../USER_MANUAL.md#solving-for-values-targeting) | `tests/gui/test_solve_gui.py::test_the_solve_page_edits_its_variables_and_goals` | OK |
| Debug run (step and inspect) | Run › Debug › Debug run (step and inspect) (`run.mode.debug`) | [§6](../../USER_MANUAL.md#start-a-run) | `tests/gui/test_inspect_panel.py` | OK |
| Continue a debug run | Run › Debug › Continue (`run.debug.continue`, `F5`) | [§6](../../USER_MANUAL.md#start-a-run) | `tests/gui/test_inspect_panel.py` | OK |
| Pause a debug run | Run › Debug › Pause (`run.debug.pause`, `F6`) | [§6](../../USER_MANUAL.md#start-a-run) | `tests/gui/test_inspect_panel.py` | OK |
| Step a debug run | Run › Debug › Step (`run.debug.step`, `F10`) | [§6](../../USER_MANUAL.md#start-a-run) | `tests/gui/test_inspect_panel.py` | OK |
| Run a debug run to a time | Run › Debug › Run to (`run.debug.run_to`) | [§6](../../USER_MANUAL.md#start-a-run) | `tests/gui/test_inspect_panel.py` | OK |
| Live plot while running | Run › Live plot (`run.live_plot`) | [§10](../../USER_MANUAL.md#while-it-runs) | `tests/gui/test_run_page.py` | OK |
| The 3D View while running | **Run › Run** › Show in 3D View while running | [§10](../../USER_MANUAL.md#while-it-runs) | `tests/gui/test_live_run_3d.py` | OK |
| A run that a ground tool follows and commands | **Run › Run** › Ground link: the switch, Transport, Port, Take commands from the ground tool; during the run, **Ground link of this run** | [Ground link](../user-manual/ground-link.md) | `tests/gui/test_ground_link_window.py`, `tests/gui/test_ground_link_section.py` | OK |
| A run on the Software Bus of NASA cFS | **Run › Run** › NASA cFS: the switch, the ports, Test the connection; during the run, **cFS in this run** | [cFS](../user-manual/cfs.md) | `tests/gui/test_cfs_window.py` | OK |
| Files for a ground tool: XTCE, Yamcs, AIT-Core | **Run › Run** › Ground link: Write files... | [Ground link](../user-manual/ground-link.md) | `tests/gui/test_ground_link_section.py` | OK |
| Files for NASA cFS: headers, schedule entry, XTCE | **Run › Run** › NASA cFS: Write files for cFS... | [cFS](../user-manual/cfs.md) | `tests/gui/test_cfs_window.py` | OK |
| The commands of a plan, flown by NASA cFS | **Run › Run** › NASA cFS: With the commands of the plan, Start them with the run; **cFS in this run** › Commands: Start the plan | [cFS](../user-manual/cfs.md#fly-a-plan-from-cfs) | `tests/gui/test_cfs_window.py` | OK |
| Reference data check | Tools › Check reference data (`run.check_data`) | [Reference data](../user-manual/reference-data.md) | `tests/gui/test_data_panel_widget.py` | OK |
| Reference data downloads and imports | Tools › Reference Data... (`tools.reference_data`) | [Reference data](../user-manual/reference-data.md) | `tests/gui/test_data_panel_widget.py` | OK |
| The modules of the scenario in execution order: sort, filter, copy | **Run › Pipeline** (Go to › Run › Pipeline in the palette) | [See the pipeline](../user-manual/see-the-pipeline.md#read-the-table) | `tests/gui/test_pipeline_view.py::test_run_pipeline_is_reachable_from_the_palette` | OK |
| The pipeline as a lane graph, with zoom | **Run › Pipeline** › Graph | [See the pipeline](../user-manual/see-the-pipeline.md#read-the-graph) | `tests/gui/test_pipeline_view.py::test_graph_shows_the_lane_graph_in_place_of_the_table` | OK |
| One spacecraft at a time in the graph | **Run › Pipeline** › Graph: the spacecraft list | [See the pipeline](../user-manual/see-the-pipeline.md#read-the-graph) | `tests/gui/test_pipeline_view.py::test_a_large_record_shows_one_spacecraft_at_a_time` | OK |
| A module's parameters as built, with the source of each, its messages and its model page | Click a module of **Run › Pipeline**: the module inspector | [See the pipeline](../user-manual/see-the-pipeline.md#inspect-a-module) | `tests/gui/test_pipeline_view.py::test_a_module_chosen_in_the_graph_shows_in_the_inspector` | OK |
| The pipeline before a run, with Cancel | **Run › Pipeline** before a run | [See the pipeline](../user-manual/see-the-pipeline.md#open-the-pipeline-page) | `tests/gui/test_pipeline_view.py::test_the_page_fills_before_a_run` | OK |
| The build summary of a run | **Run › Log** | [The pipeline](../models/dynamics-run-control.md#the-pipeline) | `tests/test_cli.py::test_a_run_writes_pipeline_json_and_logs_the_build_summary` | OK |
| End of life: lifetime and deorbit | Run › End of Life (`analyses.end_of_life`); **Orbit › Lifetime and disposal** | [Lifetime and budget](../user-manual/lifetime-and-budget.md) | `tests/gui/test_lifetime_widget.py` | OK |
| Lifetime against altitude (a sweep) | **Orbit › Lifetime and disposal › Lifetime against altitude**: Altitudes, Keep Sun-synchronous, Sweep altitudes | [Lifetime and budget](../user-manual/lifetime-and-budget.md#lifetime-against-altitude) | `tests/gui/test_lifetime_sweep_section.py` | OK |
| How often each place on the Earth is seen | **Orbit › Coverage**: Spacecraft, Field of view (also a payload of **Scenario › Payloads**), Elevation at least, Spacecraft at once, Sun at least, Latitude, Longitude, Cells; Show, the map with its tooltip, the table; Save CSV... | [Coverage and revisit](../../USER_MANUAL.md#coverage-and-revisit) | `tests/gui/test_coverage_page.py` | OK |
| How well the orbit of a run can be known | **Orbit › Orbit knowledge**: Spacecraft, Tracked by, Range, Range bias, Range rate, Angles, GNSS position, One every, Stop after, the start and the model; Save CSV... | [See how well the orbit can be known](../user-manual/orbit-keeping-and-formations.md#see-how-well-the-orbit-can-be-known) | `tests/gui/test_orbit_knowledge_page.py` | OK |
| A TLE from a run | **Orbit › TLE from a run**: Spacecraft, Fit from, to, Epoch at the, Catalogue number, Designator; Copy, Save TLE... | [A TLE from a run](../user-manual/orbit-files.md#get-a-tle-from-a-run) | `tests/gui/test_tle_page.py` | OK |
| Trapped radiation belts | **Orbit › Radiation belts**: Spacecraft, Solar activity, Magnetic field, Particle, Above, Get electron maps..., Save... | [Radiation belts](../user-manual/lifetime-and-budget.md#radiation-belts) | `tests/gui/test_radiation_belts_page.py` | OK |
| Radiation dose behind a shield | **Orbit › Radiation belts › Dose**: Dose in, Shield shape, Aluminium, Mission, the chart, Save dose... | [Radiation belts](../user-manual/lifetime-and-budget.md#radiation-belts) | `tests/gui/test_radiation_dose_view.py` | OK |
| Re-entry casualty estimate | **Orbit › Lifetime and disposal › Re-entry casualty (preliminary)** | [§15](../../USER_MANUAL.md#analyses-built-on-the-3d-model) | `tests/gui/test_lifetime_widget.py` | OK |
| Every run, failed ones too | **Run › History** | [§6](../../USER_MANUAL.md#the-run-history) | `tests/gui/test_run_record.py` | OK |
| The session's log | **Run › Log** | [§6](../../USER_MANUAL.md#the-log) | `tests/gui/test_run_messages.py` | OK |

## Results

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| Headline figures and provenance | Go › Go to Results (`go.results`, `Ctrl+4`) › **Overview** | [§7](../../USER_MANUAL.md#the-overview-of-a-run) | `tests/gui/test_results_overview.py` | OK |
| Every recorded series as a plot | **Results › Plots**; palette "Show series" | [§7](../../USER_MANUAL.md#plots) | `tests/gui/test_command_palette.py::test_the_palette_shows_a_series_of_the_result` | OK |
| Run from an empty run view | **Results › Plots**, **3D View**, the map, **Timeline**, **Compare**, **Dashboard**: the empty state's Run | [§7](../../USER_MANUAL.md#open-the-results-of-a-run) | `tests/gui/test_feature_access_gui.py::test_the_run_views_empty_states_lead_to_their_action` | Fixed (FA-6) |
| 3D View | **Results › 3D View** | [§10](../../USER_MANUAL.md#the-3d-view) | `tests/gui/test_mission_view.py` | OK |
| Orbit and attitude values in the 3D View | **Results › 3D View** › Show › Orbit values, Attitude values, System values, Every value (`Shift+V`, or click the section), Values of, Attitude relative to, Copy values (`V`) | [§10](../../USER_MANUAL.md#orbit-and-attitude-values) | `tests/gui/test_mission_view.py`, `cpp/tests/test_native_view3d.py` | OK |
| What the cameras see on the ground, and the ground they have covered | **Results › 3D View** › Show › What the cameras see on the ground, Ground the cameras have covered (the globe and the 2D map) | [§10](../../USER_MANUAL.md#what-the-cameras-see) | `tests/test_footprint.py`, `tests/gui/test_ground_map.py`, `cpp/tests/test_native_view3d.py` | OK |
| Targets on the globe and the 2D map, and when a camera has them in view | **Results › 3D View** › Show › Targets (Scenario › Operations); **Timeline** › Targets in view | [§10](../../USER_MANUAL.md#targets-on-the-map) | `tests/test_target_views.py`, `tests/gui/test_map_targets.py` | OK |
| Picture times of a place, and a target from it | Click a place on the map of **Results › 3D View**; **Add target** on its bar | [§10](../../USER_MANUAL.md#targets-on-the-map) | `tests/gui/test_map_targets.py` | OK |
| Show the globe | View › 3D View › Show globe (`view.3d_view.globe`) | [§10](../../USER_MANUAL.md#the-2d-map) | `tests/gui/test_ground_map.py` | OK |
| Show the 2D map | View › 3D View › Show map (`view.3d_view.map`) | [§10](../../USER_MANUAL.md#the-2d-map) | `tests/gui/test_ground_map.py` | OK |
| Show the globe and the map | View › 3D View › Show globe and map (`view.3d_view.both`) | [§10](../../USER_MANUAL.md#the-2d-map) | `tests/gui/test_ground_map.py` | OK |
| The 3D View in its own window | View › Own Windows › Open 3D View in own window (`view.window.3d_view`) | [§4](../../USER_MANUAL.md#open-a-view-in-its-own-window) | `tests/gui/test_own_windows.py` | OK |
| The map in its own window | View › Own Windows › Open map in own window (`view.window.map`) | [§4](../../USER_MANUAL.md#open-a-view-in-its-own-window) | `tests/gui/test_own_windows.py` | OK |
| Live status readouts | **Results › Dashboard**; empty: Run, Open Template 19 | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_mission_dashboard_widget.py` | Fixed (FA-6) |
| The Comms area: each spacecraft's radio, the ground stations, the links, the link budget, the link margins of the run | Go › Go to Communications (`go.comms`, `Ctrl+Shift+5`) › Overview, Ground stations, Links, Spacecraft radio and data, Eb/N0 and attenuation, Link budget, Sun outages, Results | [§4](../../USER_MANUAL.md#the-comms-area) | `tests/gui/test_comms_workspace.py` | OK |
| The downlink's Eb/N0 table and attenuation table | **Comms › Eb/N0 and attenuation** | [Power, link and data](../user-manual/power-link-and-data.md#use-an-ebn0-table-and-an-attenuation-table) | `tests/gui/test_comms_workspace.py::test_the_downlink_takes_a_published_eb_n0_and_an_attenuation_table` | OK |
| The link budget at a chosen geometry | **Comms › Link budget**; Tools › Link budget at a geometry... (`tools.link_budget`); **Results › Dashboard** › What if...; its Show calculation | [§14](../../USER_MANUAL.md#data-handling-and-the-downlink) | `tests/gui/test_cli_features_gui.py::test_the_link_budget_window_gives_link_budgets_numbers` | OK |
| When the Sun stands behind a spacecraft, as a ground station sees it | **Comms › Sun outages**: The run shown or A geostationary satellite; Save CSV...; the outages of a run on the Timeline | [§14](../../USER_MANUAL.md#sun-outages) | `tests/gui/test_sun_outage_page.py` | OK |
| Mission output (Report steps) | **Results › Output**; empty: Go to Mission Sequence | [§7](../../USER_MANUAL.md#the-output-view) | `tests/gui/test_feature_access_gui.py::test_the_run_views_empty_states_lead_to_their_action` | Fixed (FA-6) |
| Compare runs | **Results › Compare** | [§7](../../USER_MANUAL.md#compare-runs) | `tests/gui/test_compare_tab.py` | OK |
| The packets, commands and events of the ground link, and the run again with its commands | **Results › Ground Link** › Repeat with these commands | [Ground link](../user-manual/ground-link.md) | `tests/gui/test_ground_link_view.py` | OK |
| The messages, commands and events of cFS in a run | **Results › cFS** | [cFS](../user-manual/cfs.md) | `tests/gui/test_cfs_window.py` | OK |
| A run with cFS again, without cFS | **Results › cFS** › Repeat without cFS, then **Run** | [cFS](../user-manual/cfs.md#repeat-a-run-without-cfs) | `tests/gui/test_cfs_window.py` | OK |
| Events: passes, eclipses, burns | Go › Go to Timeline (`go.timeline`, `Ctrl+6`) | [§7](../../USER_MANUAL.md#the-timeline) | `tests/gui/test_event_timeline_widget.py` | OK |
| Results shown are from an older scenario | the banner over the run views, with Re-run | [§6](../../USER_MANUAL.md#when-the-scenario-changed-after-a-run) | `tests/gui/test_stale_results_and_window_size.py` | OK |
| Next sample | Go › Time Cursor › Next sample (`cursor.next_sample`, `Alt+Right`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| Previous sample | Go › Time Cursor › Previous sample (`cursor.previous_sample`, `Alt+Left`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| Ten samples on | Go › Time Cursor › Ten samples on (`cursor.ten_samples_on`, `Alt+Shift+Right`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| Ten samples back | Go › Time Cursor › Ten samples back (`cursor.ten_samples_back`, `Alt+Shift+Left`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| Next event | Go › Time Cursor › Next event (`cursor.next_event`, `Alt+PgDown`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| Previous event | Go › Time Cursor › Previous event (`cursor.previous_event`, `Alt+PgUp`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| Start of the run | Go › Time Cursor › Start of the run (`cursor.start_of_the_run`, `Alt+Home`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| End of the run | Go › Time Cursor › End of the run (`cursor.end_of_the_run`, `Alt+End`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_keyboard_cursor.py` | OK |
| Clear the time cursor | Go › Time Cursor › Clear time cursor (`run.clear_cursor`, `Alt+Backspace`) | [§7](../../USER_MANUAL.md#the-time-cursor) | `tests/gui/test_results_cursor.py` | OK |

## Monte Carlo

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| Dispersions (also of any module attribute, with the Basilisk paths each one writes), runs, processes, seed, requirements | **Scenario › Monte Carlo** | [§11](../../USER_MANUAL.md#run-a-batch) | `tests/gui/test_monte_carlo_editor.py` | OK |
| Run the batch | Run › Run Mode › Monte Carlo, then Run | [§11](../../USER_MANUAL.md#run-a-batch) | `tests/gui/test_run_page.py` | OK |
| Open a saved batch | Run › Open Monte Carlo results... (`run.open_monte_carlo`) | [§11](../../USER_MANUAL.md#open-earlier-results) | `tests/gui/test_monte_carlo_results_widget.py::test_a_saved_batch_shows_tiles_plots_and_a_sortable_run_table` | OK |
| Run one case again | Run › Run this case (`run.monte_carlo_case`, `Ctrl+Shift+R`) | [§11](../../USER_MANUAL.md#run-one-case-again) | `tests/gui/test_monte_carlo_results_widget.py::test_the_main_window_runs_a_case_again_or_says_why_not` | OK |
| Requirements, statistics, sensitivity | **Results › Monte Carlo** › Requirements, Statistics, Sensitivity | [§11](../../USER_MANUAL.md#the-monte-carlo-view) | `tests/gui/test_monte_carlo_results_widget.py::test_the_sensitivity_tab_sorts_the_correlations_by_size` | OK |
| A sweep's points: table, chart, Export CSV, Fly this point | **Results › Sweep** (Open sweep... reads a folder) | [§11](../../USER_MANUAL.md#parameter-sweeps) | `tests/gui/test_sweep_gui.py::test_run_in_sweep_mode_shows_the_points_draws_them_exports_and_flies_one_again` | OK |
| A solve's runs, values and goals; Apply solved values, Export JSON | **Results › Solve** | [§11](../../USER_MANUAL.md#solving-for-values-targeting) | `tests/gui/test_solve_gui.py::test_run_in_solve_mode_lists_the_runs_and_apply_writes_the_values_as_one_undoable_edit` | OK |
| The batch report and the runs table | **Results › Monte Carlo** › Export report..., Export table CSV... | [§11](../../USER_MANUAL.md#the-report-of-a-batch) | `tests/gui/test_monte_carlo_results_widget.py::test_export_report_asks_for_the_file_and_its_format` | OK |

## Import and export

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| Every export in one table | Go › Go to Exports (`go.reports`, `Ctrl+7`) › **All exports** | [§4](../../USER_MANUAL.md#the-timeline-and-exports-areas) | `tests/gui/test_reports_and_settings.py::test_a_row_opens_the_view_that_makes_it` | OK |
| Every export by name in the palette | palette "Export › (name)": the view that makes it | [§4](../../USER_MANUAL.md#the-command-palette) | `tests/gui/test_feature_access_gui.py::test_every_page_settings_section_and_export_of_the_palette_opens` | Fixed (FA-5) |
| Plot data, images, every shown plot | **Results › Plots** › Export... › Export CSV..., Save PNG..., Save SVG..., Export all | [§7](../../USER_MANUAL.md#export-the-results) | `tests/gui/test_export_files.py` | OK |
| Reproduction bundle | File › Export reproduction bundle... (`file.export_bundle`); **Results › Plots** › Export... › Export all | [§7](../../USER_MANUAL.md#export-the-results) | `tests/gui/test_feature_access_gui.py::test_the_run_exports_are_in_the_file_menu_while_a_run_is_shown` | Fixed (FA-4) |
| Ephemeris as CCSDS OEM | File › Export ephemeris as CCSDS OEM... (`file.export_oem`); **Results › Plots** › Export... › Export all | [Orbit files](../user-manual/orbit-files.md) | `tests/gui/test_ccsds_gui.py::test_the_shown_run_exports_its_ephemeris_as_oem` | Fixed (FA-4) |
| Starting orbits as CCSDS OPM or OMM | File › Export orbits as CCSDS... (`tools.ccsds_export`) | [Orbit files](../user-manual/orbit-files.md) | `tests/gui/test_ccsds_gui.py::test_export_orbits_writes_a_conforming_opm_per_spacecraft` | OK |
| Check a CCSDS file | Tools › Check a CCSDS file... (`tools.ccsds_check`) | [Orbit files](../user-manual/orbit-files.md) | `tests/gui/test_ccsds_gui.py::test_the_check_dialog_lists_each_issue` | OK |
| Events, mission output | **Timeline** › Export CSV...; **Results › Output** › Export CSV... | [§7](../../USER_MANUAL.md#export-the-results) | `tests/gui/test_export_files.py` | OK |
| The software area: the projects and the SIL runs | Go › Go to Software (`go.software`, `Ctrl+9`) › Projects, SIL runs | [§16](../../USER_MANUAL.md#16-flight-software-and-software-in-the-loop) | `tests/gui/test_workspaces.py` | OK |
| Flight software project | Tools › Flight Software (`tools.flight_software`) › Software › Projects › Export... | [§16](../../USER_MANUAL.md#exporting-the-flight-software) | `tests/gui/test_fsw_workbench_widget.py` | OK |
| Firmware in the loop: your firmware projects, their build and their tests | Tools › Firmware (`tools.firmware`) › **Software › Firmware** (its Setup tab edits a project); the palette's New firmware test... (`software.new_firmware_test`), Build firmware (`software.build_firmware`) and Run firmware tests (`software.run_firmware_tests`) | [Testing your own firmware](../user-manual/firmware-in-the-loop.md) | `tests/gui/test_firmware_page.py`, `tests/gui/test_firmware_wizard.py`, `tests/gui/test_firmware_editor.py` | OK |
| A complete flight software in C for your spacecraft, to read, change and fly | **Software › Firmware** › Source › Create Starter Files; the palette's New firmware test... (`software.new_firmware_test`) | [Write your flight software in C](../user-manual/flight-software-in-c.md) | `tests/test_flight_software_in_c.py`, `tests/gui/test_flight_software_from_an_empty_scenario.py` | OK |
| A run comparison as JSON | File › Export run comparison... (`file.export_comparison`); **Results › Compare** › Export JSON...; Exports › All exports › Run comparison | [§7](../../USER_MANUAL.md#compare-runs) | `tests/gui/test_cli_features_gui.py::test_compare_export_writes_what_compare_out_writes` | OK |
| A project file (.smsproj): the scenarios of a folder, their files and histories, the last runs on request | File › Export project... (`file.export_project`) | [Send or receive a project](../user-manual/project-file.md#export-a-project) | `tests/gui/test_project_file_gui.py::test_export_project_writes_the_file_project_export_writes` | OK |
| Read a project file into a folder, with its report | File › Import project... (`file.import_project`) | [Send or receive a project](../user-manual/project-file.md#import-a-project) | `tests/gui/test_project_file_gui.py::test_import_project_reads_the_file_and_shows_its_report_as_a_note_list` | OK |
| A scenario as a Python script: its values in a marked block, the script blocks in theirs | File › Export script... (`file.export_script`) | [Scenario scripts](../user-manual/scripts.md) | `tests/gui/test_script_export_gui.py::test_export_script_writes_what_export_script_writes` | OK |
| The values of a script back into the scenario: the differences first, one undoable edit | File › Import script values... (`file.import_script`) | [Scenario scripts](../user-manual/scripts.md#bring-the-values-back) | `tests/gui/test_script_export_gui.py::test_import_shows_the_differences_and_apply_is_one_undoable_edit` | OK |
| A round trip through a script changes exactly the values edited in its blocks | File › Export script..., then File › Import script values... | [Scenario scripts](../user-manual/scripts.md#bring-the-values-back) | `tests/gui/test_script_export_gui.py::test_a_round_trip_changes_exactly_the_values_edited_in_the_blocks` | OK |
| An analysis page's numbers as a Python script | **Copy as script** on the lifetime, propellant budget, link budget, design checks, re-entry, power, mass and pointing budget, Lifetime against altitude, thermal, model analyses, control margins, controller test and plan pages, Results › Compare and Results › Monte Carlo | [Scenario scripts](../user-manual/scripts.md#copy-an-analysis-as-a-script) | `tests/gui/test_copy_as_script.py` | OK |
| Show a CCSDS OEM, and an AEM for its attitude, as a run without simulating | File › Open ephemeris as run... (`file.open_ephemeris`) | [Orbit files](../user-manual/orbit-files.md#show-an-ephemeris-as-a-run) | `tests/gui/test_open_ephemeris_gui.py::test_an_ephemeris_opens_as_a_run_of_an_unsaved_scenario` | OK |
| How far apart a spacecraft is in two runs | **Results › Compare › Trajectory**: Show plot, Save CSV...; **Add ephemeris...** for a CCSDS OEM file | [§7](../../USER_MANUAL.md#compare-runs) | `tests/gui/test_trajectory_compare.py` | OK |
| Run a reproduction bundle again and compare | File › Reproduce a bundle... (`file.reproduce_bundle`); **Exports** › Reproduce a bundle...; the report and both runs in **Results › Compare** | [§9](../../USER_MANUAL.md#reproduce-a-bundle) | `tests/gui/test_cli_features_gui.py::test_reproduce_a_bundle_prints_reproduces_lines_and_compares_the_runs` | OK |

## Settings

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| The Settings area | Edit › Settings... (`edit.settings`, `Ctrl+,`) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_menu_bar.py::test_edit_settings_opens_the_settings_area` | OK |
| Theme: system | View › Theme: System (`view.theme.system`); **Settings › Appearance** | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_settings_page.py::test_the_theme_is_a_segmented_control` | OK |
| Theme: light | View › Theme: Light (`view.theme.light`) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_settings_page.py::test_the_theme_is_a_segmented_control` | OK |
| Theme: dark | View › Theme: Dark (`view.theme.dark`) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_dark_theme.py` | OK |
| Theme: dim | View › Theme: Dim (`view.theme.dim`); **Settings › Appearance** | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_dim_theme.py::test_view_theme_dim_applies_at_once_and_settings_offers_it` | OK |
| UI scale, reduce motion | **Settings › Appearance** | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_reports_and_settings.py::test_the_ui_scale_is_kept_for_the_next_start` | OK |
| Work offline, the network log | **Settings › Network**; `SPACEMISSIONSTUDIO_OFFLINE` | [Network](network.md) | `tests/gui/test_network_gui.py` | OK |
| The change history's author | **Settings › Change history** | [Change history](../user-manual/change-history.md) | `tests/gui/test_settings_page.py` | OK |
| Reference data | **Settings › Reference data** | [Reference data](../user-manual/reference-data.md) | `tests/gui/test_data_panel_widget.py` | OK |
| The C compiler of firmware in the loop: the choice, Find compilers and each probe | **Settings › Firmware** | [Firmware in the loop, 10.1](../developer/firmware-in-the-loop-design.md#101-the-order) (the User Manual's chapter comes with slice FIL-24) | `tests/gui/test_settings_page.py::test_find_compilers_searches_in_a_worker_and_lists_each_with_its_probe` | OK |
| Layout check boxes | **Settings › Layout** | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_settings_page.py::test_a_layout_check_box_follows_its_command` | OK |
| Reset the layout | View › Reset layout (`view.reset_layout`) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_panels.py` | OK |
| Find a setting; the list of the sections | **Settings**; the palette (Settings › section › setting) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_preferences.py::test_find_a_setting_keeps_the_sections_that_have_the_words` | OK |
| At start, Home's Learn, the folder for your files | **Settings › Start and files** | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_preferences.py::test_the_folder_for_my_files_is_where_a_new_scenario_is_saved` | OK |
| Save before a run; what opens at its end; the notification; the cores kept free; the saved runs kept | **Settings › Runs** | [§4](../../USER_MANUAL.md#settings-for-runs) | `tests/gui/test_preferences.py` | OK |
| Plot units, time axis, the colours, size and footer of exported plots | **Settings › Plots** | [§4](../../USER_MANUAL.md#settings-for-plots) | `tests/gui/test_preferences.py::test_an_exported_plot_is_light_and_of_the_size_chosen` | OK |
| A shortcut of your own | **Settings › Keyboard** | [§4](../../USER_MANUAL.md#your-own-shortcuts) | `tests/gui/test_preferences.py::test_an_own_shortcut_runs_its_command_beside_the_apps_own` | OK |
| All settings of the app to and from a file; back to the defaults | **Settings › Back up and reset** | [§4](../../USER_MANUAL.md#back-up-and-reset) | `tests/gui/test_preferences.py::test_loading_a_file_applies_it_to_the_open_window` | OK |
| Plugins off | `SPACEMISSIONSTUDIO_PLUGINS=0` (no setting: it is for an administrator) | [Plugins](../user-manual/plugins.md) | `tests/test_plugins.py` | OK |

## Help

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| The User Manual, offline | Help › User Manual (`help.manual`, `F1`); the rail's Help | [§18](../../USER_MANUAL.md#18-where-to-go-next) | `tests/gui/test_help.py` | OK |
| How the app computes, from scenario to number | Help › How SpaceMissionStudio Computes (`help.how_computes`) | [§4](../../USER_MANUAL.md#menus) | `tests/gui/test_help.py::test_how_spacemissionstudio_computes_opens_its_page_with_links_to_the_models` | OK |
| The PDF editions of the documents (installers only) | Help › PDF documents (`help.pdf_documents`); off, with the reason, where none are installed | [§18](../../USER_MANUAL.md#18-where-to-go-next) | `tests/gui/test_help.py::test_help_pdf_documents_opens_the_installed_folder_or_says_why_it_is_off` | OK |
| The built-in templates and their sample files (template 43's mesh), to import or copy | Help › Template files (`help.template_files`) | [§4](../../USER_MANUAL.md#menus) | `tests/gui/test_template_recreatability.py::test_help_template_files_opens_the_folder_of_the_templates_and_meshes` | OK |
| Keyboard shortcuts | Help › Keyboard shortcuts (`help.shortcuts`, `Ctrl+/`) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_settings_page.py::test_the_keyboard_table_fills_the_width` | OK |
| The command palette | View › Command palette... (`help.palette`, `Ctrl+K`) | [§4](../../USER_MANUAL.md#the-command-palette) | `tests/gui/test_command_palette.py` | OK |
| About | Help › About SpaceMissionStudio (`help.about`) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_feature_access_gui.py::test_every_command_is_in_the_palette_and_runs_from_it` | OK |
| The disclaimer, and the sources of the engine, the data and the methods | Help › Disclaimer and sources... (`help.disclaimer`); Settings › About | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_licences_dialog.py::test_help_shows_the_disclaimer_and_its_link_to_the_sources` | OK |
| Third-party licences | Help › Third-party licences... (`help.licences`) | [§4](../../USER_MANUAL.md#settings) | `tests/gui/test_licences_dialog.py` | OK |
| A field's help | the Inspector; hover in **Scenario › JSON** | [§4](../../USER_MANUAL.md#fields-and-drop-down-lists) | `tests/gui/test_json_editor.py` | OK |

## Window and keyboard

| Feature | GUI path | Manual | Test | Status |
|---|---|---|---|---|
| Home | Go › Go to Home (`go.home`, `Ctrl+1`) | [§4](../../USER_MANUAL.md#the-navigation-rail) | `tests/gui/test_shell.py` | OK |
| Scenario | Go › Go to Scenario (`go.scenario`, `Ctrl+2`) | [§4](../../USER_MANUAL.md#the-navigation-rail) | `tests/gui/test_shell.py` | OK |
| Run | Go › Go to Run (`go.run`, `Ctrl+3`) | [§4](../../USER_MANUAL.md#the-navigation-rail) | `tests/gui/test_shell.py` | OK |
| The view shown in its own window | View › Own Windows › Open in own window (`view.breakout`, `Ctrl+Shift+D`) | [§4](../../USER_MANUAL.md#open-a-view-in-its-own-window) | `tests/gui/test_breakout.py` | OK |
| The menu bar shown or hidden | View › Menu bar (`view.menu_bar`) | [§4](../../USER_MANUAL.md#menus) | `tests/gui/test_menu_bar.py::test_the_menu_bar_can_be_hidden_and_the_choice_is_kept` | OK |
| Every status-bar entry | View › Status bar: all details (`view.status_details`) | [§4](../../USER_MANUAL.md#notes-and-the-status-bar) | `tests/gui/test_shell_chrome.py` | OK |
| The rail as icons only | View › Navigation: icons only (`view.rail_icons`) | [§4](../../USER_MANUAL.md#the-navigation-rail) | `tests/gui/test_shell.py` | OK |
| Quit | File › Quit (`file.quit`; the platform's keys) | [§4](../../USER_MANUAL.md#menus) | `tests/gui/test_main_window.py` | OK |
| Every command runs from the palette | `Ctrl+K`, then its name | [§4](../../USER_MANUAL.md#the-command-palette) | `tests/gui/test_feature_access_gui.py::test_every_command_is_in_the_palette_and_runs_from_it` | OK |

## CLI

Each `spacemissionstudio` command, each of its flags, and the place
where a user of the app does the same
([Use the command line](../user-manual/command-line.md)).

A command is "CLI only" only when the owner agrees. Such a command
serves scripts, batch jobs or an administrator, and the app gives the
result in another way. No command is CLI only (FA-15).

| Command | Flags | GUI counterpart | Test | Status |
|---|---|---|---|---|
| `validate` | `--explain` | The Problems panel (`Ctrl+J`); a problem's rule in its tooltip | `tests/test_cli.py` | OK |
| `run` | `--out-dir` `--oem` `--oem-stride` `--oem-interpolation` `--allow-scripts` `--bundle` `--explain` `--save` `--store` `--ground-link` `--ground-commands` `--repeat-commands` `--ground-link-wait` `--cfs` `--cfs-spacecraft` `--cfs-copy` `--cfs-lockstep` `--cfs-plan` | Run (`Ctrl+R`); Results › Plots › Export... › Export all (CSV, bundle, OEM with its stride and interpolation); the run's script steps ask first; Show calculation; every run is kept (Run › History). `--store` (another run store) is for scripts; **Run › Run** › Ground link (`--ground-link`, `--ground-commands`); **Results › Ground Link** › Repeat with these commands (`--repeat-commands`); in the app the wait ends with **Start without it**, not with a time (`--ground-link-wait`); a run with cFS (`--cfs` and its options): **Run › Run** › NASA cFS | `tests/test_cli.py` | OK |
| `pipeline` | `--format` | **Run › Pipeline**: the table (`text`), the graph (`dot`), and the module inspector's parameters as built (the journal of `json`). Run › Log shows the build summary of each run | `tests/test_cli.py` | OK |
| `export-script` | `--out` | File › Export script...: the file that `--out` names | `tests/gui/test_script_export_gui.py::test_export_script_writes_what_export_script_writes` | OK |
| `import-script` | `--out` `--dry-run` | File › Import script values...: the differences first (`--dry-run`), then Apply into the open scenario, saved with File › Save or Save as (`--out`) | `tests/gui/test_script_export_gui.py::test_import_shows_the_differences_and_apply_is_one_undoable_edit` | OK |
| `runs` | `--store` | **Run › History** | `tests/test_cli.py` | OK |
| `compare` | `--store` `--trajectory` `--csv` `--out` | **Results › Compare**; its tab Trajectory and Save CSV... (`--trajectory`, `--csv`); Export JSON... (File › Export run comparison...) writes the `--out` file. `--store` (another run store) is for scripts | `tests/gui/test_cli_features_gui.py::test_compare_export_writes_what_compare_out_writes` | OK |
| `assumptions` | `--area` `--changed` `--yaml` | **Scenario › Assumptions** (the areas, the changed ones in bold, New... writes a configuration file) | `tests/test_cli.py` | OK |
| `reproduce` | `--out-dir` `--rtol` `--allow-scripts` | Exports › Reproduce a bundle... (File menu): the check, the run with progress and Cancel, the report, both runs in Results › Compare; script blocks run only after the dialog (`--allow-scripts`). The new run is kept in Run › History, not in a folder (`--out-dir`); the tolerance is the default 1e-6 (`--rtol` is for scripts) | `tests/gui/test_cli_features_gui.py::test_reproduce_a_bundle_prints_reproduces_lines_and_compares_the_runs` | OK |
| `monte-carlo` | `--archive-dir` `--overwrite` `--allow-scripts` `--case` `--out-dir` `--runs` `--processes` `--add-cases` `--summarize` `--csv` `--report` `--sil` `--sil-step-timeout` | Run Mode › Monte Carlo (archive folder on **Run › Run**, runs and processes in **Scenario › Monte Carlo**); Run this case; Open Monte Carlo results...; Export table CSV..., Export report...; `--add-cases` is for the command line only (decision MC-49); **Run › Run** › Fly every case with your flight software in the loop (`--sil`; its programs and `--sil-step-timeout` are those of the SIL form) | `tests/test_monte_carlo_report.py` | OK |
| `sweep` | `--out` `--overwrite` `--processes` `--allow-scripts` `--csv` `--summarize` `--point` `--out-dir` | Run Mode › Sweep (the folder on **Run › Run**, the variables on **Scenario › Sweep**); **Results › Sweep**: Open sweep..., Export CSV..., Fly this point | `tests/gui/test_sweep_gui.py::test_run_in_sweep_mode_shows_the_points_draws_them_exports_and_flies_one_again` | OK |
| `solve` | `--processes` `--allow-scripts` `--apply` `--json` | Run Mode › Solve (the variables and goals on **Scenario › Solve**); **Results › Solve**: Apply solved values, Export JSON... | `tests/gui/test_solve_gui.py::test_run_in_solve_mode_lists_the_runs_and_apply_writes_the_values_as_one_undoable_edit` | OK |
| `lifetime` | `--spacecraft` `--deorbit-perigee-km` `--max-years` `--forecast-percentile` `--drag-coeff` `--out` `--explain` | **Orbit › Lifetime and disposal**: its fields, Export JSON..., Show calculation | `tests/test_lifetime.py` | OK |
| `model` | `--spacecraft` `--apply` `--export-obj` `--export-gltf` `--export-stk-gltf` | Tools › 3D Model...; Apply the model; Export mesh... (glTF for STK) | `tests/test_model3d.py` | OK |
| `check-design` | `--spacecraft` `--samples` `--explain` `--out` `--tables` | **Spacecraft model › Design checks**: Check, Save...; each finding's rule; the samples are the parameter in **Scenario › Assumptions** | `tests/test_design_checks.py` | OK |
| `budgets` | `--spacecraft` `--csv` `--explain` `--pointing` `--run` `--store` `--batch` `--report` | **Power › Power budget**; **Spacecraft model › Mass budget**; **Attitude › Pointing budget**; Copy as CSV; the findings with their rules; **Measured from Run N** (the last run; `--run` reads a saved run, `--store` the run store); **Measured over the Monte Carlo batch** (the batch shown; `--batch` reads a batch's folder); File › Export budget report... (`--report`) | `tests/test_budgets_import_and_cli.py` | OK |
| `wheel-jitter` | `--spacecraft` `--run` `--speed` `--spectrum` | **Attitude › Pointing budget › Add Wheel Jitter** (the estimate per wheel; the check run is for the command line, its result is the same within a few per cent) | `tests/test_wheel_jitter.py` | OK |
| `model-analyses` | `--spacecraft` `--out` `--tables` `--wheel-margin` | **Spacecraft model › Results** › Save...; Margin on the cyclic momentum (`--wheel-margin`, also on **Attitude › Actuator sizing**) | `tests/test_run_analyses.py` | OK |
| `thermal` | `--spacecraft` `--case` `--no-sizing` `--out` `--tables` `--network` `--generate` `--replace` `--element-size` `--sweep` `--sensitivity` `--relative` `--monte-carlo` `--seek` `--goal` `--measured` `--fit` | **Run › Thermal**: the case, Size the heaters, Save... (Thermal network for other tools...), Studies, Goal seek, Measured temperatures (Compare, Fit); Thermal model › Generate from the 3D model | `tests/test_thermal_studies.py` | OK |
| `plan opportunities` | `--geometry` `--from-run` `--csv` | **Run › Plan** › Plan (Geometry from the last run); the windows on the Timeline and in Export... | `tests/test_operations_opportunities.py` | OK |
| `plan schedule` | `--geometry` `--from-run` `--seed` `--iterations` `--plan-out` `--out` | **Run › Plan** › Plan, Save plan..., Export...; the seed and iterations are on **Scenario › Operations › Scheduler** | `tests/test_operations_scheduler.py` | OK |
| `plan verify` | `--geometry` `--from-run` `--strict` `--out` | **Run › Plan** › Fly and verify; the flags in Problems | `tests/test_operations_flight.py` | OK |
| `plan export` | `--geometry` `--from-run` `--out` | **Run › Plan** › Export... | `tests/test_operations_exports.py` | OK |
| `plan replan` | `--from` `--plan-out` `--geometry` `--from-run` `--out` | **Run › Plan** › Replan, Lose this pass | `tests/test_operations_phase3.py` | OK |
| `plan robustness` | `--runs` `--seed` `--lost-pass-probability` `--margin-sigma-db` `--slew-spread` `--soc-range` `--replan` `--out` | **Run › Plan** › Robustness: its fields, Run robustness, Save batch... | `tests/test_operations_phase3.py` | OK |
| `plan compare` | `--out` | **Run › Plan** › Compare with... | `tests/test_operations_phase3.py` | OK |
| `reentry` | `--spacecraft` `--population-density` `--out` | **Orbit › Lifetime and disposal › Re-entry casualty (preliminary)**: Population density, Save... | `tests/test_reentry.py` | OK |
| `budget` | `--spacecraft` `--run` `--launch-delays` `--altitudes` `--out` `--explain` | **Orbit › Delta-V and propellant**: Compute budget (after a run for orbit control), Launch delays, Altitude trade, Show calculation, Copy as CSV. `--out` (JSON) is for scripts | `tests/test_propellant_budget.py` | OK |
| `radiation-belts` | `--spacecraft` `--run` `--store` `--solar` `--field` `--out` | **Orbit › Radiation belts**: Spacecraft, Solar activity, Magnetic field, Save... (the last run, or the run opened) | `tests/test_trapped_radiation.py` | OK |
| `radiation-dose` | `--spacecraft` `--run` `--store` `--solar` `--field` `--material` `--shape` `--shield` `--years` `--out` | **Orbit › Radiation belts › Dose**: Dose in, Shield shape, Aluminium, Mission, Save dose... The choices above the tabs select the belts | `tests/test_radiation_dose.py` | OK |
| `control-margins` | `--spacecraft` `--gains-only` `--max-gain` `--min-gain` `--out` | **Attitude › Control margins**: Spacecraft, Gains from ... to ..., Run the test, Save...; the read-out shows without a run (`--gains-only`) | `tests/gui/test_attitude_control_tools.py` | OK |
| `controller-test` | `--spacecraft` `--turn` `--axis` `--band` `--duration` `--controllers` `--programs` `--run-build-commands` `--out` | **Attitude › Controller test**: Spacecraft, Turn, About, Settled within, Length of a run, Compare with, Your programs, Run the test, Save... | `tests/gui/test_controller_choice.py` | OK |
| `link-budget` | `--spacecraft` `--station` `--range-km` `--elevation-deg` `--pointing-deg` `--explain` `--out` | Comms › Link budget, also Tools › Link budget at a geometry... (Results › Dashboard › What if...): Spacecraft, Ground station, Range or the orbit's slant range, Elevation, Pointing error; Show calculation (`--explain`). `--out` (JSON) is for scripts | `tests/gui/test_cli_features_gui.py::test_the_link_budget_window_gives_link_budgets_numbers` | OK |
| `network` | `--offline` | **Settings › Network** › Work offline | `tests/test_network.py` | OK |
| `kernels-status` | none | Tools › Check reference data; Tools › Reference Data... › Download... | `tests/test_cli.py` | OK |
| `earth-orientation` | `--fetch` `--import` `--rollback` | Tools › Reference Data... › Download..., Import..., Roll back | `tests/gui/test_data_panel_widget.py` | OK |
| `plugins` | none | **Scenario › Assumptions** (the plugins loaded) | `tests/test_plugins.py` | OK |
| `history` | `--spacecraft` `--field` | File › Change History... (its spacecraft and field filters) | `tests/test_history.py` | OK |
| `project export` | `--out` `--results` | File › Export project...: Scenarios in, Project file (`--out`), Include the last run of each scenario (`--results`) | `tests/test_cli.py`, `tests/gui/test_project_file_gui.py::test_export_project_writes_the_file_project_export_writes` | OK |
| `project import` | none | File › Import project...: the file, the folder, then the report window | `tests/test_cli.py`, `tests/gui/test_project_file_gui.py::test_import_project_reads_the_file_and_shows_its_report_as_a_note_list` | OK |
| `small-bodies` | `--fetch` `--import` | Tools › Reference Data... › Download..., Import... | `tests/gui/test_data_panel_widget.py` | OK |
| `ephemeris` | `--fetch` `--import` | Tools › Reference Data... › Download..., Import...; **Scenario › Environment** › Download DE440... | `tests/gui/test_dynamics_fields.py::test_the_ephemeris_choice_offers_de440s_download_while_it_is_missing` | OK |
| `gaseous-attenuation` | `--fetch` `--import` | Tools › Reference Data... › Download..., Import... | `tests/test_gaseous_attenuation.py` | OK |
| `radiation-maps` | `--fetch` `--import` `--accept-licence` | Tools › Reference Data... › Download..., Import...; **Orbit › Radiation belts** › Get electron maps... `--accept-licence` answers the question for a script | `tests/test_trapped_radiation.py` | OK |
| `ccsds-validate` | none | Tools › Check a CCSDS file... | `tests/test_ccsds_files.py` | OK |
| `ccsds-export` | `--out` | File › Export orbits as CCSDS... | `tests/test_ccsds_files.py` | OK |
| `ccsds-import` | `--spacecraft` `--set-epoch` `--out` | **Orbit** › Import CCSDS OPM/OMM... (asks before it moves the scenario epoch) | `tests/gui/test_ccsds_gui.py` | OK |
| `idm-info` | `--configuration` `--body-element` | 3D Model... › Import IDM-CIC model... (the dialog lists the elements and configurations) | `tests/test_idm_import.py` | OK |
| `idm-import` | `--spacecraft` `--configuration` `--stowed-configuration` `--body-element` `--apply-facets` `--origin` `--devices` `--bus-load` `--solar-panels` `--property-map` `--battery` `--budgets` `--out` | 3D Model... › Import IDM-CIC model...: each option in the dialog | `tests/gui/test_idm_import_dialog.py` | OK |
| `export-fsw` | `--spacecraft` `--out` `--steps` `--overwrite` `--record` | **Software › Projects** › Export... (recorded in the scenario) | `tests/gui/test_fsw_workbench_widget.py` | OK |
| `fsw-status` | none | **Software › Projects**: each card's status (up to date, stale) | `tests/gui/test_fsw_workbench_widget.py` | OK |
| `fil build` | `--project` `--device` `--compiler` `--expect-sources` `--run-build-commands` | **Software › Firmware** › Build (Ctrl+B there; the palette's Build firmware): the project picked in the list (`--project`), on its first wheel (`--device`), with the compiler of Settings › Firmware (`--compiler`); `--expect-sources` is the command line's alone, for scripted checks; the question **Run the commands** is the app's `--run-build-commands` (slice SW-20) | `tests/gui/test_firmware_page.py`, `tests/test_cli_fil.py` | OK |
| `fil test` | `--project` `--device` `--compiler` `--expect-sources` `--run-build-commands` `--case` `--seed` `--out` `--junit` `--summary-md` `--also-32-bit` | **Software › Firmware** › Tests › Run Tests (Ctrl+Shift+B there; the palette's Run firmware tests): every case of the project with seed 0 (`--case`, `--seed` are the command line's alone); Report › Export Evidence... (`--out`); `--junit` and `--summary-md` are the command line's alone, for CI (slice SW-13); `--also-32-bit` is the command line's alone for now (slice FIL-40) | `tests/gui/test_firmware_page.py`, `tests/test_cli_fil.py` | OK |
| `fil size` | `--project` `--device` `--target` `--zig` `--max-flash` `--fixed-point` | Command line only for now: the size and the fixed-point checks need zig, which the installers carry (slice FIL-22) | `tests/test_fil_budget.py`, `tests/test_fil_fixed_point.py` | OK |
| `fil report` | `--html` | **Software › Firmware** › Report › Open Report... (a saved `fil_report.json`); Export Evidence... writes its HTML page (`--html`) | `tests/gui/test_firmware_page.py`, `tests/test_cli_fil.py` | OK |
| `sil` | `--spacecraft` `--binary` `--transport` `--deadline-ms` `--step-timeout` `--handshake-timeout` `--report` `--residuals-csv` `--max-error` `--debug` `--wrapper` `--wheel-firmware` `--trace-dir` `--tests` `--junit` `--summary-md` `--pace` `--also` `--telemetry-port` `--telemetry-interval` `--run-build-commands` `--ground-link` `--ground-commands` `--repeat-commands` `--ground-link-wait` `--cfs` `--cfs-spacecraft` `--cfs-copy` `--cfs-lockstep` `--cfs-plan` | Run Mode › SIL; **Run › Run** (spacecraft, program, options, Pace, Telemetry to UDP port, Also fly: `--also`); Software › SIL runs › Save report...; **Run › Run** › Debug mode and Start through (`--debug`, `--wrapper`); Software › SIL runs › Program output › Replay Offline (each run is recorded: `--trace-dir`); `--wheel-firmware`, with its `--run-build-commands`, only on the command line for now (slice FIL-19); the test files and their JUnit and Markdown outputs (`--tests`, `--junit`, `--summary-md`, slice SW-13) are for scripted checks in CI; **Run › Run** › Checks runs one test file after its own tick, and the SIL runs page shows the scenario's criteria verdicts and the checks'; **Run › Run** › Ground link (`--ground-link`, `--ground-commands`); **Results › Ground Link** › Repeat with these commands (`--repeat-commands`); in the app the wait ends with **Start without it**, not with a time (`--ground-link-wait`); **Run › Run** › NASA cFS (`--cfs`, its spacecraft and the copy); `--cfs-lockstep` is for scripts | `tests/gui/test_sil_widgets.py`, `tests/gui/test_cfs_window.py` | OK |
| `ground-link files` | `--out` `--ground-link` `--tool` `--sil` | **Run › Run** › Ground link: Write files..., with the transport, the port and the programs of the page | `tests/test_ground_link_command.py`, `tests/gui/test_ground_link_section.py` | OK |
| `ground-link describe` | `--sil` | **Scenario › Ground link** › List the packets | `tests/test_ground_link_command.py`, `tests/gui/test_ground_link_editor.py` | OK |
| `cfs status` | `--cfs` | **Run › Run** › NASA cFS: Test the connection | `cpp/tests/test_cfs_run.py`, `cpp/tests/test_cfs_real.py`, `tests/gui/test_cfs_window.py` | OK |
| `cfs describe` | `--spacecraft` `--sil` | **Scenario › NASA cFS** › List the messages; during a run, **Send a command...** | `cpp/tests/test_cfs_run.py`, `tests/gui/test_cfs_editor.py` | OK |
| `cfs files` | `--out` `--spacecraft` `--sil` `--plan` | **Run › Run** › NASA cFS: Write files for cFS... | `tests/test_cfs_files.py`, `tests/gui/test_cfs_window.py` | OK |
| `cfs send` | `--cfs` `--command-base` | **Run › Run** › cFS in this run › Commands: Send a command... | `cpp/tests/test_cfs_run.py`, `cpp/tests/test_cfs_real.py`, `tests/gui/test_cfs_window.py` | OK |
| `cfs start-plan` | `--cfs` | **Run › Run** › cFS in this run › Commands: Start the plan | `cpp/tests/test_cfs_run.py`, `cpp/tests/test_cfs_real.py`, `tests/gui/test_cfs_window.py` | OK |
| `spaceweather-resolve` | none | **Scenario › Environment**: the file the run reads, its days, the data file and the notes (Tools › Space-weather file of the run) | `tests/gui/test_cli_features_gui.py::test_the_environment_page_names_the_file_spaceweather_resolve_names` | OK |
| `spaceweather-download` | `--dataset` | Tools › Reference Data... › Download... › Space weather (the full file) | `tests/test_spaceweather.py` | OK |
| `sun-outages` | `--longitude-deg` `--from` `--days` `--frequency-ghz` `--loss-db` `--angle-deg` `--csv` | **Comms › Sun outages**: each option in the page; Save CSV... (`--csv`) | `tests/test_sun_outage.py` | OK |
| `contact` | `--study` `--csv` | **Scenario › Contact**: **Run study** and **Save CSV...** | OK |
| `payloads` | `--payload` `--along-run` `--run` `--store` `--spacecraft` `--csv` `--pass-on` `--node` `--out` | **Scenario › Payloads**, its **Save CSV...** and **Pass on** | OK |
| `orbit-knowledge` | `--run` `--store` `--spacecraft` `--stations` `--range-m` `--range-bias-m` `--range-rate-m-s` `--angle-deg` `--gnss-m` `--interval-s` `--until-day` `--start-position-m` `--start-velocity-m-s` `--drag-pct` `--acceleration-m-s2` `--csv` | **Orbit › Orbit knowledge**: each option in the page; Save CSV... (`--csv`) | `tests/test_orbit_knowledge.py` | OK |
| `make-tle` | `--spacecraft` `--from-day` `--to-day` `--epoch` `--number` `--designator` `--store` `--out` | **Orbit › TLE from a run**: each option in the page; Save TLE... (`--out`) | `tests/test_tle_fit.py` | OK |
| `coverage` | `--run` `--store` `--spacecraft` `--elevation-deg` `--cone-deg` `--payload` `--item` `--at-least` `--sun-elevation-deg` `--latitude-deg` `--longitude-deg` `--cell-deg` `--csv` | **Orbit › Coverage**: each option in the page (the last run, or the run opened); Save CSV... (`--csv`) | `tests/test_coverage.py` | OK |
| `orbit-design` | `--cycle-days` `--altitude-km` `--inclination-deg` `--frozen` `--perigee-km` `--south` `--scenario` `--spacecraft` `--pick` `--ltan` `--longitude-deg` `--out` | **Orbit › Orbit design**: each option in the page; Use for spacecraft (`--scenario`, `--out`) | `tests/test_orbit_finder.py` | OK |
| `generate-constellation` | `--out` `--template-spacecraft` `--total-satellites` `--planes` `--phasing-factor` `--altitude-km` `--inclination-deg` `--pattern` `--eccentricity` `--arg-periapsis-deg` `--raan-offset-deg` `--name-prefix` `--phasing-keeping` `--phasing-control-law` `--append` | Tools › Scenario › Generate Walker constellation...: each option in the dialog | `tests/gui/test_constellation_dialog.py` | OK |
| `generate-phasing-formation` | `--out` `--chief` `--follower-name` `--template-spacecraft` `--radial-km` `--along-track-km` `--cross-track-km` `--reconfiguration-interval-days` `--tolerance-fraction` `--restore-tolerance-fraction` `--correction-window-days` `--max-drift-days` `--max-delta-semi-major-axis-km` `--station-keeping-target-altitude-km` `--station-keeping-deadband-km` `--thrust-n` `--isp-s` `--propellant-kg` `--eclipse-sunlit-threshold` `--min-on-time-s` `--eccentricity-neutral-burns` `--control-law` | Tools › Scenario › Generate phasing formation...: each option in the dialog | `tests/gui/test_phasing_formation_dialog.py` | OK |
| `generate-roe-formation` | `--out` `--chief` `--follower-name` `--template-spacecraft` `--roe` `--safe` `--control-law` | Tools › Scenario › Generate ROE formation...: each option in the dialog | `tests/gui/test_roe_formation_dialog.py` | OK |
| `gui` | none | the app itself | `tests/gui/test_app.py` | OK |
| `snapshot` | `--at` `--out-dir` `--camera` `--size` `--allow-scripts` | Results › 3D View › Show › Export frames... (numbered PNG files over a span) | `tests/gui/test_mission_view.py::test_snapshot_writes_stills_at_the_times_asked` | OK |

Some flags are for scripts only. The rows above name them:

- `run --store`, `runs --store` and `compare --store`: a run store that
  is not the app's;
- `budget --out` and `link-budget --out`: the budget as JSON;
- `reproduce --out-dir` and `--rtol`: the new run's folder (the app keeps
  the run in **Run › History**) and another tolerance;
- `spaceweather-download --dataset SW-Last5Years`: the smaller file.

In the app, the file dialogs do the work of the other `--out` and
`--out-dir` flags.

## Scenario fields without a form

`tests/gui/test_field_editability.py` (decision FA-25) changes each field
of the scenario file through its widget, as a user does. Then it reads
the scenario back as Save does.

The file has 1331 fields. 1019 pass the test. 32 always hold a record and
pass through that record's fields. 280 are on this list, with their
reason. The test keeps the list (`NOT_IN_A_FORM`) and the code in step.

| Field | Why the strict test does not change it in a form | Status |
|---|---|---|
| `schema_version`, and `version` of the thermal, budgets, operations and payloads sections | The format version: written on save, one value | OK |
| `configuration` | Not in the file: read from the file that `config_file` names | OK |
| `config_file` | Scenario › Assumptions picks the file in a file dialog | OK |
| `fsw_exports[]` (`spacecraft`, `path`, `config_digest`, `exported_utc`, `basilisk_revision`, `parts`) | Written by Software › Projects › Export...; a record, not an input | OK |
| `value_marks[]` (7 fields) | Written by a form's compute buttons and Give a reason... | OK |
| `presets[]` (4 fields) | Written by Choose a satellite... | OK |
| `imports[]` (9 fields) | Written by an import from a CCSDS or IDM-CIC file | OK |
| `meshes[]` of a 3D model (4 fields), a part's `mesh_index` and `mesh_group` | Set by Import mesh... and the units and axis it asks for; a mesh goes with its last part | OK |
| `source_id` of a part, an equipment item and a budget item | The item's ID in an imported IDM-CIC model | OK |
| `source_file`, `source_sha256`, `source_path` of a model's mass properties | Set by Import mass properties... | OK |
| `payloads.items[].optical`, `.infrared`, `.radar`, `.receiver`, `.occultation`, `.altimeter`, `.surveillance`, `.broadband` | The record of the kind: it is there when the kind is, and the form has its fields | OK |
| `parts[].shape`, `mission_sequence[].kind`, `payloads.items[].kind` | Chosen in Add's menu, which offers each value; an item keeps it | OK |
| `parts[].color` | The colour button opens the colour dialog, which its own test drives | OK |
| `mission_sequence[].children` | Add inside and Remove on the step picked; its own test drives them | OK |
| `element_frame` of an orbit | Element plane converts the elements as it switches, so the other fields change with it; its own test drives it | OK |
| `stowed[].part`, `face_properties[].face`, `power_margins[].maturity` | The row's key: the part picked, the face or the category of the row | OK |
| `power_margins[]`, `buses[]` of a budgets section | A margin needs two cells to go (its value and its source), a bus the bus row picked; their own tests drive them | OK |
| `policy` of a mass budget, `envelope` of a launcher | The library has one policy, and no sourced envelope yet (decision D-11 of the model analyses) | OK |
| `source` of the space weather | "local_file" needs a file chosen in a file dialog | OK |
| `sensor` of a pointing contributor | Names a sensor of the spacecraft; Add Scenario Sensors sets it | OK |
| `momentum_dumping`, `magnetic_momentum_management` | The tick works, but the validation ties each to the actuators: no template lets the tick alone validate | OK |
| `kind` of a thermal conductor, `source` of a dissipation, `parts` of a node | The cell offers the values, but each change needs a second cell first | OK |
| `locked[]` of the operations section (8 fields) | A plan product: Run › Plan locks and unlocks (decision FA-19) | OK |
| `firmware` and each field of its `projects` (schema 23): among them `plant`, `last_build`, `source` (`defines`, `include_dirs`, `extra_flags`, `warnings_as_errors`) and `cases` (`between_runs`, `initial_speed`, `initial_speed_scale`, `profile` with `start_value` and `phase_deg`, `faults` with `unit`, the torque rod or thruster) and `bus` (`kind`, `can_id`, `extended`, `apid`; slice FIL-43); the `sil` list with its criteria, `faults` and `commands` (`arguments`) | **New Firmware Test...** adds a project: what it tests, the folder, the entry functions, include folders, defines and the C standard (slice FIL-10). **Software › Firmware › Setup** edits the rest of the project: the source and build settings, the own build (`build` with its `commands` and `program`, slice SW-20), the bus, the plant values and the own cases with their criteria, faults, profile and dispersions; Apply checks them (decision FE-1). **Software › SIL criteria** edits each spacecraft's SIL criteria, boundary faults and commands (decision FE-5). `last_build` is a record Build writes | OK |
| `flight_software` of a spacecraft (`chain` with `module` and `params`, `modes` with `name`, `fsw_mode` and `fsw_params`, `transitions` with `from_mode`, `to_mode`, `signal`, `test`, `value` and `hold_s`) | **Attitude** › Controller edits the controller; **Software › Modules and modes** edits them all (slice SW-22), in its own tables and not in the spacecraft's form. `tests/gui/test_flight_software_editor.py` | OK |
| `navigation_error.*_step_*`, `*_bound_*` | Only for the names check of `tests/test_feature_access.py`: the Navigation error group makes its fields from the channel list, so the names are not in the code. The strict test changes each one | OK |

## What the tests check

- `tests/gui/test_feature_access_gui.py`: every command of the window has
  its palette entry and runs from it (the test answers the dialogs at
  once). The palette's pages, settings and exports open. This page names
  every command with the keys it has. The paths that the audit added
  work end to end.
- `tests/test_feature_access.py`: every command-line command and flag has
  its row in [CLI](#cli), with a path in the app. A "CLI only" row needs
  its reason, and its command on the short list of the test (the list is
  empty). Each manual link and each test that this page names exists.
  The status counts of [Summary](#summary) are correct. The GUI code
  names every scenario field, or
  [Scenario fields without a form](#scenario-fields-without-a-form)
  lists it.
- `tests/gui/test_field_editability.py`: each page of `PAGES` opens a
  template in the Scenario area, the 3D model editor or the Budgets
  area. It changes each field there through its widget, as a user does,
  and reads the scenario back as Save does (`tests/field_probe.py`). A
  value must take the value set, in the unit the form shows. A choice
  must offer each allowed value.
- The same test: a list of records must take Add and Remove, and an
  optional record its tick. A page claims each field, or
  [Scenario fields without a form](#scenario-fields-without-a-form)
  gives its reason, never both. A reason names a backlog item or a test
  that exists.
- A page with too many edits for one test is probed in parts, which the
  test workers share out (`PARTS`, decision CI-16). Between them the
  parts change each widget once and prove each claim of the page.
- `tests/gui/test_cli_features_gui.py`: the paths of `compare --out`,
  `spaceweather-resolve`, `link-budget` and `reproduce` work end to end,
  with the command line's numbers.
- `tests/gui/test_menu_bar.py`: every command is in exactly one menu.

---

**Next:** [Capabilities and verification](capabilities.md) ·
[Use the command line](../user-manual/command-line.md) ·
[Documentation index](../README.md)
