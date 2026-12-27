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
add_library(sms_calc STATIC core/decimation.cpp core/raycast.cpp core/thermal.cpp)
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

find_package(Qt6 6.4 REQUIRED COMPONENTS Core Gui Svg Widgets Test)
set(CMAKE_AUTOMOC ON)

# The engine host's client: Basilisk runs in a Python process of its own (decision CPP-2).
add_library(sms_engine STATIC engine/frames.cpp engine/engine_process.cpp)
target_include_directories(sms_engine PUBLIC engine)
target_link_libraries(sms_engine PUBLIC Qt6::Core)

# The native plots (decisions CPP-4 and CPP-8).
add_library(sms_views STATIC plots/time_plot.cpp plots/figure.cpp plots/figure_view.cpp plots/figure_grid.cpp)
target_include_directories(sms_views PUBLIC plots)
target_link_libraries(sms_views PUBLIC Qt6::Widgets PRIVATE sms_calc Qt6::Svg)
# The same as a library with a C interface, for today's PySide6 window.
add_library(sms_plots SHARED plots/c_api.cpp)
target_compile_definitions(sms_plots PRIVATE SMS_PLOTS_BUILD)
target_link_libraries(sms_plots PRIVATE sms_views)
set_target_properties(sms_plots PROPERTIES SKIP_BUILD_RPATH ON) # it takes the Qt that PySide6 has loaded, no other

add_library(sms_app STATIC app/run_window.cpp)
target_include_directories(sms_app PUBLIC app)
target_link_libraries(sms_app PUBLIC sms_engine sms_views Qt6::Widgets)

add_executable(sms-run-window app/main.cpp)
target_link_libraries(sms-run-window PRIVATE sms_app)

enable_testing()
foreach(name core frames plot figures engine window)
  add_executable(test_${name} tests/test_${name}.cpp)
  target_link_libraries(test_${name} PRIVATE sms_app sms_calc sms_core Qt6::Test)
  target_compile_definitions(test_${name} PRIVATE SMS_SOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/..")
  add_test(NAME ${name} COMMAND test_${name} -o ${CMAKE_BINARY_DIR}/test_${name}.txt,txt -o -,txt)
  set_tests_properties(${name} PROPERTIES TIMEOUT 300)
endforeach()
