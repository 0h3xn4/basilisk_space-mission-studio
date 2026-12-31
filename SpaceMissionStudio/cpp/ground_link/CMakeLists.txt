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
# The ground link as an extension of Basilisk: modules in C++ outside its
# source tree, in Basilisk's own way (bsk-sdk). A build of its own, because
# it needs Python, SWIG and bsk-sdk, and no Qt:
#
#     cmake -G Ninja -S cpp/ground_link -B /tmp/link -DPython3_EXECUTABLE=/path/to/python
#
# with a Python that finds bsk-sdk, SWIG and NumPy (build-requirements.txt).
# packaging/build_core.sh builds it for the installers.
cmake_minimum_required(VERSION 3.26)
project(SmsGroundLink LANGUAGES C CXX)

if(MSVC)
  message(FATAL_ERROR "Build with GCC (MSYS2 UCRT64 on Windows): Visual C++ brings Microsoft's runtime files (CPP-5).")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

if(WIN32)
  add_compile_definitions(_USE_MATH_DEFINES)  # M_PI for the sources of bsk-sdk, which sets it for Visual C++ only
endif()

find_package(Python3 REQUIRED COMPONENTS Interpreter Development.Module NumPy)
execute_process(COMMAND "${Python3_EXECUTABLE}" -c
                        "import bsk_sdk, pathlib; print(pathlib.Path(bsk_sdk.cmake_config_dir()).as_posix(), end='')"
                OUTPUT_VARIABLE bsk-sdk_DIR COMMAND_ERROR_IS_FATAL ANY)
find_package(bsk-sdk CONFIG REQUIRED)

set(sources groundCommands.cpp groundLink.cpp groundTelemetry.cpp portTelemetry.cpp ../link/transport.cpp ../link/fine_timer.cpp
    ../cfs/adapter.c ../cfs/cfsBus.cpp ../cfs/cfsRecord.cpp ../cfs/cfsModules.cpp ../cfs/modeSwitch.cpp  # the link to NASA cFS
    ../sil/silExchange.cpp ../sil/silStream.cpp ../sil/session.cpp ../sil/stream.cpp  # the exchange with a flight software program
    ../firmware/firmwareLink.cpp ../firmware/firmwareBenches.cpp)  # the firmware of devices
set(folder "${CMAKE_BINARY_DIR}/ground_link")
bsk_add_swig_module(
  TARGET sms_ground_link
  INTERFACE sms_ground_link.i
  SOURCES ${sources}
  INCLUDE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}/../link"
               "${CMAKE_CURRENT_SOURCE_DIR}/../cfs" "${CMAKE_CURRENT_SOURCE_DIR}/../sil"
               "${CMAKE_CURRENT_SOURCE_DIR}/../firmware"
  OUTPUT_DIR "${folder}")
set_source_files_properties(${sources} PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-Wpedantic;-Werror")
# The comparison gives the same bits on each processor: no sum and product in one operation.
set_property(SOURCE ../sil/silExchange.cpp ../firmware/firmwareBenches.cpp APPEND PROPERTY COMPILE_OPTIONS "-ffp-contract=off")
if(WIN32)
  target_link_libraries(sms_ground_link PRIVATE ws2_32 winmm)  # sockets, and timers to the millisecond (fine_timer.hpp)
  target_link_options(sms_ground_link PRIVATE -static)  # as sms_core: no DLL of GCC beside it
else()
  target_sources(sms_ground_link PRIVATE older_libstdcxx.cpp)
endif()
# The app asks this file whether Basilisk fits before it loads the extension.
bsk_add_extension_compatibility_guard(EXTENSION_NAME SpaceMissionStudio-ground-link OUTPUT_DIR "${folder}")
