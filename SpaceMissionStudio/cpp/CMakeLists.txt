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
# SpaceMissionStudio's C++ part (README.md in this folder). Built with GCC
# on Linux and on Windows (MSYS2's UCRT64), never with Visual C++
# (decision CPP-5).

cmake_minimum_required(VERSION 3.25)
project(SpaceMissionStudioCpp LANGUAGES CXX)

if(MSVC)
  message(FATAL_ERROR "Build with GCC (MSYS2 UCRT64 on Windows): Visual C++ brings Microsoft's runtime files (CPP-5).")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
# No -ffast-math and no contraction to fused operations: the ported calculations give the numbers of the Python ones.
add_compile_options(-Wall -Wextra -Wpedantic -Werror -ffp-contract=off)

# The calculations: standard C++ only, no Qt (decision CPP-3).
add_library(sms_calc STATIC core/csv_rows.cpp core/decimation.cpp core/orbit_elements.cpp core/raycast.cpp core/thermal.cpp)
target_include_directories(sms_calc PUBLIC core)
# The same as a library with a C interface, for today's Python app (ctypes).
add_library(sms_core SHARED core/c_api.cpp)
target_include_directories(sms_core PUBLIC core)
target_compile_definitions(sms_core PRIVATE SMS_CORE_BUILD)
target_link_libraries(sms_core PRIVATE sms_calc)
if(WIN32) # GCC's own libraries go into the file: Windows has none of them. A Linux system has them, for Qt as well.
  target_link_options(sms_core PRIVATE -static)
endif()

option(SMS_WINDOW "Build the C++ window, its plots and all tests (needs Qt)" ON)
if(NOT SMS_WINDOW) # only the calculations
  return()
endif()

find_package(Qt6 6.6 REQUIRED COMPONENTS Core Gui Svg Widgets Test)
set(CMAKE_AUTOMOC ON)

# The engine host's client: Basilisk runs in a Python process of its own (decision CPP-2).
add_library(sms_engine STATIC engine/frames.cpp engine/engine_process.cpp)
target_include_directories(sms_engine PUBLIC engine)
target_link_libraries(sms_engine PUBLIC Qt6::Core)

# The texts under the pointer, in the plots and in the 3D views.
add_library(sms_text STATIC text/template_text.cpp)
target_include_directories(sms_text PUBLIC text)
target_link_libraries(sms_text PUBLIC Qt6::Core)

# The native plots (decisions CPP-4 and CPP-8).
add_library(sms_views STATIC plots/time_plot.cpp plots/figure.cpp plots/figure_view.cpp plots/figure_grid.cpp)
target_include_directories(sms_views PUBLIC plots)
target_link_libraries(sms_views PUBLIC Qt6::Widgets PRIVATE sms_calc sms_text Qt6::Svg)
# The same as a library with a C interface, for today's PySide6 window.
add_library(sms_plots SHARED plots/c_api.cpp)
target_compile_definitions(sms_plots PRIVATE SMS_PLOTS_BUILD)
target_link_libraries(sms_plots PRIVATE sms_views)
set_target_properties(sms_plots PROPERTIES SKIP_BUILD_RPATH ON) # it takes the Qt that PySide6 has loaded, no other

# The native 3D views (decision CPP-9): OpenGL through Qt Gui, in a thread of their own.
add_library(sms_scenes STATIC view3d/camera.cpp view3d/craft_values.cpp view3d/footprint.cpp view3d/gl.cpp view3d/globe.cpp
                              view3d/mission_data.cpp view3d/mission_scene.cpp view3d/mission_view.cpp view3d/model_figure.cpp
                              view3d/model_view.cpp view3d/renderer.cpp view3d/scene_thread.cpp view3d/scene_widget.cpp)
target_include_directories(sms_scenes PUBLIC view3d)
target_link_libraries(sms_scenes PUBLIC Qt6::Widgets PRIVATE sms_text)
add_library(sms_view3d SHARED view3d/c_api.cpp)
target_compile_definitions(sms_view3d PRIVATE SMS_VIEW3D_BUILD)
target_link_libraries(sms_view3d PRIVATE sms_scenes)
set_target_properties(sms_view3d PROPERTIES SKIP_BUILD_RPATH ON)

# The app's look, from its style sheet (decision CPP-11).
add_library(sms_look STATIC style/sheet.cpp style/look.cpp style/sheet_style.cpp)
target_include_directories(sms_look PUBLIC style)
target_link_libraries(sms_look PUBLIC Qt6::Widgets PRIVATE Qt6::Svg)
add_library(sms_style SHARED style/c_api.cpp)
target_compile_definitions(sms_style PRIVATE SMS_STYLE_BUILD)
target_link_libraries(sms_style PRIVATE sms_look)
set_target_properties(sms_style PROPERTIES SKIP_BUILD_RPATH ON)

# The controls of every form: number fields that read units, errors under a field, one label column on a page.
add_library(sms_controls STATIC controls/check_list.cpp controls/choice_field.cpp controls/field_error.cpp controls/flow_layout.cpp
                                controls/form.cpp controls/form_grid.cpp controls/form_params.cpp
                                controls/json_path.cpp controls/number_field.cpp
                                controls/number_list.cpp controls/readouts.cpp controls/record_list.cpp controls/table_editor.cpp
                                controls/units.cpp controls/value_editor.h)
target_include_directories(sms_controls PUBLIC controls)
target_link_libraries(sms_controls PUBLIC Qt6::Widgets)

# The pages of the scenario (decision CPP-12).
add_library(sms_forms STATIC pages/attitude_control.cpp pages/attitude_page.cpp pages/attitude_timeline.cpp pages/communications_page.cpp pages/device_list.cpp
                             pages/devices_page.cpp pages/contact_page.cpp pages/docking_page.cpp pages/environment_page.cpp pages/ground_station_page.cpp pages/link_page.cpp pages/mission_step_page.cpp pages/model_choice.cpp pages/model_part_page.cpp pages/mass_page.cpp pages/navigation_page.cpp
                             pages/orbit_page.cpp pages/pages.cpp pages/param_editor.cpp pages/params_page.cpp
                             pages/power_page.cpp pages/propulsion_page.cpp pages/spacecraft_tables.cpp pages/study_pages.cpp)
target_include_directories(sms_forms PUBLIC pages)
target_link_libraries(sms_forms PUBLIC sms_controls)
add_library(sms_pages SHARED pages/c_api.cpp)
target_compile_definitions(sms_pages PRIVATE SMS_PAGES_BUILD)
target_link_libraries(sms_pages PRIVATE sms_forms)
set_target_properties(sms_pages PROPERTIES SKIP_BUILD_RPATH ON)

add_library(sms_app STATIC app/run_window.cpp)
target_include_directories(sms_app PUBLIC app)
target_link_libraries(sms_app PUBLIC sms_engine sms_views Qt6::Widgets)

add_executable(sms-run-window app/main.cpp)
target_link_libraries(sms-run-window PRIVATE sms_app)

enable_testing()
foreach(name core frames plot figures view3d style controls engine window)
  add_executable(test_${name} tests/test_${name}.cpp)
  target_link_libraries(test_${name} PRIVATE sms_app sms_calc sms_core sms_forms sms_look sms_scenes Qt6::Test)
  target_compile_definitions(test_${name} PRIVATE SMS_SOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/..")
  add_test(NAME ${name} COMMAND test_${name} -o ${CMAKE_BINARY_DIR}/test_${name}.txt,txt -o -,txt)
  set_tests_properties(${name} PROPERTIES TIMEOUT 300)
endforeach()
