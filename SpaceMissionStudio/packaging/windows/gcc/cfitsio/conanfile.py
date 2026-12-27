#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
"""CFITSIO as MSYS2 builds it with GCC (NASA's download server did not answer)."""
import glob
import os

from conan import ConanFile
from conan.tools.files import copy


class Cfitsio(ConanFile):
    name, version = "cfitsio", "4.6.3"
    package_type = "shared-library"
    settings = "os", "arch", "compiler", "build_type"

    def package(self):
        root = "C:/msys64/ucrt64"
        folder = os.path.dirname(glob.glob(root + "/include/**/fitsio.h", recursive=True)[0])
        for header in ("fitsio.h", "fitsio2.h", "longnam.h", "drvrsmem.h"):
            copy(self, header, folder, os.path.join(self.package_folder, "include"))
        copy(self, "libcfitsio*.dll.a", root + "/lib", os.path.join(self.package_folder, "lib"))
        copy(self, "libcfitsio*.dll", root + "/bin", os.path.join(self.package_folder, "bin"))

    def package_info(self):
        self.cpp_info.libs = ["cfitsio"]
