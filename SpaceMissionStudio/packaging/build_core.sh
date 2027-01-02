#!/usr/bin/env bash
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
# Builds the C++ libraries of today's app into the package folder below
# FOLDER, FOLDER/spacemissionstudio/_native/:
#   sms_core    the calculations (cpp/core, decision CPP-7)
#   sms_plots   the plots (cpp/plots, decision CPP-8)
#   sms_view3d  the 3D views (cpp/view3d, decisions CPP-9 and CPP-10)
#   sms_style   the app's look (cpp/style, decision CPP-11)
#   sms_pages   the scenario's forms (cpp/controls, cpp/pages, decision CPP-12)
#   ground_link the ground link, an extension of Basilisk (cpp/ground_link,
#               decision GL-28), as a folder of one library and two .py files
#   step_modules  the modules of a run that work in each step, an extension
#               of Basilisk too (cpp/step_modules, decision STEP-1)
#   controller  the user's own controller and the torque rods' module, an extension of Basilisk too
#               (cpp/controller, decision CTL-7), as such a folder
#
# Usage:
#   ./build_core.sh FOLDER
#
# Linux: FOLDER is the site-packages of the bundled Python. The libraries
# must run on every system the package is for, so a newer C library than
# the one control.in asks for stops the build. Needs GCC 13 or later, CMake
# 3.25 or later and OpenGL's headers (libgl-dev), which Qt's CMake files
# look for, and python3 has to be the Python of the bundle, 3.14 with its
# headers (SMS_PYTHON names another one). Qt itself, with its headers, comes from qt_for_cpp.sh, or from
# the folder SMS_QT names.
#
# Windows: run it in MSYS2's UCRT64 shell, with the packages that
# windows/gcc/install_packages.sh installs: the compiler and the Qt of the
# bundled Python (decision WIN-9). bundle_python.py --native takes the
# libraries from FOLDER, so its checks see them.
#
# SMS_CPP names another folder with the C++ code: that of a release.

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
package="$1/spacemissionstudio"
test -d "$package" || { echo "no spacemissionstudio in $1" >&2; exit 1; }

build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
windows="" library=so extension=so
case "$(uname -s)" in MINGW* | MSYS*) windows=yes library=dll extension=pyd ;; esac
cpp="${SMS_CPP:-$script_dir/../cpp}"
qt="${SMS_QT:-}"
if [ -z "$qt" ] && [ -n "$windows" ]; then
    test "${MSYSTEM:-}" = UCRT64 || { echo "run this in MSYS2's UCRT64 shell, not in ${MSYSTEM:-another one}" >&2; exit 1; }
    qt=$(cygpath -m /ucrt64)
elif [ -z "$qt" ]; then
    qt=$("$script_dir/qt_for_cpp.sh" "$build/qt" | tail -1)
fi
cmake ${windows:+-G Ninja} -S "$cpp" -B "$build/cpp" -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$qt" >/dev/null
cmake --build "$build/cpp" --parallel --target sms_core sms_plots sms_view3d sms_style sms_pages

allowed=$(sed -n 's/^Depends: libc6 (>= \([0-9.]*\)).*/\1/p' "$script_dir/deb/DEBIAN/control.in")
install_library() {  # FILE FOLDER: checks FILE and puts it into FOLDER, without its debug names
    local made needed
    if [ -n "$windows" ]; then
        made="GCC $(gcc -dumpfullversion), Qt $(qmake6 -query QT_VERSION)"
    else
        needed=$(objdump -T "$1" | grep -o 'GLIBC_[0-9.]*' | sed 's/GLIBC_//' | sort -uV | tail -1)
        if [ "$(printf '%s\n' "$allowed" "$needed" | sort -V | tail -1)" != "$allowed" ]; then
            echo "$(basename "$1") needs glibc $needed, the package promises $allowed (control.in)" >&2
            exit 1
        fi
        made="glibc $needed, $(objdump -T "$1" | grep -o 'GLIBCXX_[0-9.]*' | sort -uV | tail -1)"
    fi
    install -D -m 644 --strip --strip-program=strip "$1" "$2/$(basename "$1")"
    echo "C++: $2/$(basename "$1") ($made)"
}
for name in libsms_core libsms_plots libsms_view3d libsms_style libsms_pages; do
    install_library "$build/cpp/bin/$name.$library" "$package/_native"
done
# The extensions have a build of their own: they need Basilisk's bsk-sdk, SWIG, NumPy and Python, and no Qt.
extension_tools() {
    local python="${SMS_PYTHON:-python3}"
    "$python" -c "import sys; sys.exit(sys.version_info[:2] != (3, 14))" \
        || { echo "an extension of Basilisk needs Python 3.14, $python is $("$python" --version)" >&2; exit 1; }
    local tools="$build/tools" name
    local install=("$python" -m pip install --quiet --disable-pip-version-check)
    "$python" -m pip --version >/dev/null 2>&1 || install=(uv pip install --quiet --python "$python")  # as build_wheel.sh
    # On Windows, MSYS2 has SWIG and NumPy (windows/gcc/packages.lock).
    local wanted=(bsk-sdk)
    [ -n "$windows" ] || wanted+=(numpy swig)
    for name in "${wanted[@]}"; do grep "^$name==" "$script_dir/constraints-extension-hashes.txt"; done > "$build/tools.txt"
    "${install[@]}" --require-hashes --only-binary :all: --no-deps --target "$tools" -r "$build/tools.txt"
}
# build_extension FOLDER MODULE...: the modules of cpp/FOLDER, into the package's _native/FOLDER.
build_extension() {
    local python="${SMS_PYTHON:-python3}" tools="$build/tools" folder="$1" module
    shift
    [ -d "$tools" ] || extension_tools
    [ -z "$windows" ] || tools=$(cygpath -m "$tools")
    export PYTHONPATH="$tools"
    cmake ${windows:+-G Ninja} -S "$cpp/$folder" -B "$build/$folder" \
        -DPython3_EXECUTABLE="$("$python" -c "import pathlib, sys; print(pathlib.Path(sys.executable).as_posix())")" >/dev/null
    cmake --build "$build/$folder" --parallel
    unset PYTHONPATH
    for module in "$@"; do
        install_library "$build/$folder/$folder/_$module.$extension" "$package/_native/$folder"
        install -m 644 "$build/$folder/$folder/$module.py" "$package/_native/$folder/"
    done
    install -m 644 "$build/$folder/$folder/_bsk_compatibility.py" "$package/_native/$folder/"
}
if [ -d "$cpp/ground_link" ]; then build_extension ground_link sms_ground_link; else echo "no ground link in this release's C++ code"; fi
if [ -d "$cpp/step_modules" ]; then build_extension step_modules sms_step_modules; fi
if [ -d "$cpp/controller" ]; then build_extension controller designedController rodMomentumManagement; fi
