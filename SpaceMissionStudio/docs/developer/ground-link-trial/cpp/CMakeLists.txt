# The trial's C++ link as a Basilisk extension (bsk-sdk 2.13.0). The app
# does not build it. README.md has the commands.
cmake_minimum_required(VERSION 3.26)
project(ground_link_trial CXX C)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Python3 REQUIRED COMPONENTS Interpreter Development.Module NumPy)
execute_process(COMMAND "${Python3_EXECUTABLE}" -c "import bsk_sdk; print(bsk_sdk.cmake_config_dir(), end='')"
                OUTPUT_VARIABLE bsk-sdk_DIR COMMAND_ERROR_IS_FATAL ANY)
find_package(bsk-sdk CONFIG REQUIRED)
find_package(Threads REQUIRED)

bsk_add_swig_module(
  TARGET groundLink
  INTERFACE groundLink.i
  SOURCES groundLink.cpp
  INCLUDE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}"
  LINK_LIBS Threads::Threads
  OUTPUT_DIR "${CMAKE_CURRENT_BINARY_DIR}/python")
