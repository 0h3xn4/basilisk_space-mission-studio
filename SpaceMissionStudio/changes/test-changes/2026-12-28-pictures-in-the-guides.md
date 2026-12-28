## Pictures in the guides (2026-12-28)

Three new tests, no old test changed.
`tests/gui/test_mission_sequence_editor.py::test_the_form_beside_the_list_has_room_for_three_numbers`
checks the width of a step's form.
`tests/gui/test_model_view_picking.py::test_the_depth_planes_of_the_page_follow_the_camera`
is for PIC-3. It needs WebGL, as the other tests of the drawn view do. It is
skipped where the C++ view draws.
`tests/gui/test_app_shell.py::test_a_thermal_solve_goes_from_the_status_bar_with_its_scenario`
checks that the status bar forgets a solve with its scenario.
