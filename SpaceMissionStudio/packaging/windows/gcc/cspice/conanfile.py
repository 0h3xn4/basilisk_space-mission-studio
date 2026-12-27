#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
"""CSPICE N0067 from NAIF's own Windows source package, compiled with GCC (Conan Center's recipe refuses GCC on Windows)."""
import os
from conan import ConanFile
from conan.tools.cmake import CMake, CMakeToolchain, cmake_layout
from conan.tools.files import copy, get, save


class Cspice(ConanFile):
    name, version = "cspice", "0067"
    package_type = "static-library"
    settings = "os", "arch", "compiler", "build_type"
    options = {"utilities": [False], "shared": [True, False]}
    default_options = {"utilities": False, "shared": False}

    def package_id(self):
        del self.info.options.shared

    def layout(self):
        cmake_layout(self)

    def build(self):
        get(self, "https://naif.jpl.nasa.gov/pub/naif/misc/toolkit_N0067/C/PC_Windows_VisualC_64bit/packages/cspice.zip",
            sha256="98d60b814b412fa55294aeaaeb7dab46d849cc87a8b709ffe835d08de17625dc",
            destination=self.source_folder, strip_root=True)
        save(self, os.path.join(self.source_folder, "CMakeLists.txt"), """cmake_minimum_required(VERSION 3.20)
project(cspice C)
file(GLOB S src/cspice/*.c)
add_library(cspice STATIC ${S})
target_include_directories(cspice PRIVATE include)
target_compile_definitions(cspice PRIVATE _COMPLEX_DEFINED MSDOS OMIT_BLANK_CC NON_ANSI_STDIO)
target_compile_options(cspice PRIVATE -std=gnu17 -fpermissive -w)
set_source_files_properties(src/cspice/zzsecprt.c PROPERTIES COMPILE_OPTIONS -O0)
install(TARGETS cspice)
""")
        CMakeToolchain(self).generate()
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def package(self):
        copy(self, "*.h", os.path.join(self.source_folder, "include"), os.path.join(self.package_folder, "include"))
        copy(self, "*.a", self.build_folder, os.path.join(self.package_folder, "lib"), keep_path=False)

    def package_info(self):
        self.cpp_info.libs = ["cspice"]
