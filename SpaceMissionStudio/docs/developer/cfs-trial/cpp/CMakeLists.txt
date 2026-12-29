# The trial's link to cFS as a Basilisk extension (bsk-sdk 2.13.0), and the
# programs that measure cFS and a pipe without Basilisk. The app does not build it.
# README.md has the commands.
cmake_minimum_required(VERSION 3.26)
project(cfs_trial CXX C)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_package(Threads REQUIRED)

foreach(probe cfs_probe cfs_sbn_probe pipe_probe)
  add_executable(${probe} ${probe}.cpp)
  target_compile_options(${probe} PRIVATE -Wall -Wextra -Wpedantic -Werror)
  target_link_libraries(${probe} PRIVATE Threads::Threads)
endforeach()

find_package(Python3 REQUIRED COMPONENTS Interpreter Development.Module NumPy)
execute_process(COMMAND "${Python3_EXECUTABLE}" -c "import bsk_sdk; print(bsk_sdk.cmake_config_dir(), end='')"
                OUTPUT_VARIABLE bsk-sdk_DIR COMMAND_ERROR_IS_FATAL ANY)
find_package(bsk-sdk CONFIG REQUIRED)

bsk_add_swig_module(
  TARGET cfsTrial
  INTERFACE cfsTrial.i
  SOURCES cfsTrial.cpp
  INCLUDE_DIRS "${CMAKE_CURRENT_SOURCE_DIR}"
  LINK_LIBS Threads::Threads
  OUTPUT_DIR "${CMAKE_CURRENT_BINARY_DIR}/python")
set_source_files_properties(cfsTrial.cpp PROPERTIES COMPILE_OPTIONS "-Wall;-Wextra;-Wpedantic;-Werror")
