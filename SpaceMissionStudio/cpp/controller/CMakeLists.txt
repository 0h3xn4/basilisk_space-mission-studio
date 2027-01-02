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
# The app's flight software modules in C as an extension of Basilisk: a user's own
# controller (decision CTL-7) and the magnetic torque rods (decision ROD-2). It is
# built as the ground link's extension (cpp/ground_link/CMakeLists.txt):
#
#     cmake -G Ninja -S cpp/controller -B /tmp/controller -DPython3_EXECUTABLE=/path/to/python
#
# with a Python that finds bsk-sdk, SWIG and NumPy (build-requirements.txt).
# packaging/build_core.sh builds it for the installers.
cmake_minimum_required(VERSION 3.26)
project(SmsController LANGUAGES C CXX)

if(MSVC)
  message(FATAL_ERROR "Build with GCC (MSYS2 UCRT64 on Windows): Visual C++ brings Microsoft's runtime files (CPP-5).")
endif()

set(CMAKE_C_STANDARD 99)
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

# The modules' C is a part of the Python package: the flight software export writes it into its projects too.
set(module "${CMAKE_CURRENT_SOURCE_DIR}/../../spacemissionstudio/fsw_export/app_modules")
set(folder "${CMAKE_BINARY_DIR}/controller")
foreach(name designedController rodMomentumManagement)
  set(sources "${module}/${name}.c")
  bsk_add_swig_module(
    TARGET ${name}
    INTERFACE ${name}.i
    SOURCES ${sources}
    INCLUDE_DIRS "${module}"
    OUTPUT_DIR "${folder}")
  # No fused operations: the Python module of the torque rods gives the same bits (decision ROD-2).
  set_source_files_properties(${sources} PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-Wpedantic;-Werror;-ffp-contract=off")
  if(WIN32)
    target_link_options(${name} PRIVATE -static)  # as sms_core: no DLL of GCC beside it
  else()
    target_sources(${name} PRIVATE ../ground_link/older_libstdcxx.cpp)
  endif()
endforeach()
# The app asks this file whether Basilisk fits before it loads the extension.
bsk_add_extension_compatibility_guard(EXTENSION_NAME SpaceMissionStudio-controller OUTPUT_DIR "${folder}")
