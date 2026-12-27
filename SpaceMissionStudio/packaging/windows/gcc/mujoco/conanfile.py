#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
"""MuJoCo 3.17.0 from Google DeepMind's source release, compiled with GCC (their own recipe downloads a Visual C++ build)."""
import os

from conan import ConanFile
from conan.tools.files import copy, get


class Mujoco(ConanFile):
    name = "mujoco"
    version = "3.17.0"
    package_type = "shared-library"
    settings = "os", "arch"

    def build(self):
        get(self, "https://github.com/google-deepmind/mujoco/archive/refs/tags/3.17.0.tar.gz",
            sha256="cc96b572d9b8cc257ea963546f39b91a93166f10a3d25839e841e922b84b3905", strip_root=True)
        off = " ".join(f"-D{name}=OFF" for name in ("MUJOCO_BUILD_TESTS", "MUJOCO_BUILD_EXAMPLES", "MUJOCO_BUILD_SIMULATE",
                                                    "MUJOCO_TEST_PYTHON_UTIL"))
        flags = "-D__USE_MINGW_ANSI_STDIO=1 -Wno-error=format -Wno-error=format-extra-args"
        self.run(f'cmake -S . -B b -G Ninja -DCMAKE_BUILD_TYPE=Release {off} "-DCMAKE_C_FLAGS={flags}" "-DCMAKE_CXX_FLAGS={flags}"')
        self.run("cmake --build b")

    def package(self):
        copy(self, "*.h", os.path.join(self.build_folder, "include"), os.path.join(self.package_folder, "include"))
        copy(self, "*.dll", os.path.join(self.build_folder, "b", "bin"), os.path.join(self.package_folder, "bin"))
        copy(self, "libmujoco.dll.a", os.path.join(self.build_folder, "b", "lib"), os.path.join(self.package_folder, "lib"))

    def package_info(self):
        self.cpp_info.libs = ["mujoco"]
