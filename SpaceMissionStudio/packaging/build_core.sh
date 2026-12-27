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
#
# Usage:
#   ./build_core.sh FOLDER
#
# Linux: FOLDER is the site-packages of the bundled Python. The libraries
# must run on every system the package is for, so a newer C library than
# the one control.in asks for stops the build. Needs GCC 13 or later, CMake
# 3.25 or later and OpenGL's headers (libgl-dev), which Qt's CMake files
# look for. Qt itself, with its headers, comes from qt_for_cpp.sh, or from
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
windows=""
case "$(uname -s)" in MINGW* | MSYS*) windows=yes ;; esac
qt="${SMS_QT:-}"
if [ -z "$qt" ] && [ -n "$windows" ]; then
    test "${MSYSTEM:-}" = UCRT64 || { echo "run this in MSYS2's UCRT64 shell, not in ${MSYSTEM:-another one}" >&2; exit 1; }
    qt=$(cygpath -m /ucrt64)
elif [ -z "$qt" ]; then
    qt=$("$script_dir/qt_for_cpp.sh" "$build/qt" | tail -1)
fi
cmake ${windows:+-G Ninja} -S "${SMS_CPP:-$script_dir/../cpp}" -B "$build/cpp" -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$qt" >/dev/null
cmake --build "$build/cpp" --parallel --target sms_core sms_plots sms_view3d sms_style sms_pages

allowed=$(sed -n 's/^Depends: libc6 (>= \([0-9.]*\)).*/\1/p' "$script_dir/deb/DEBIAN/control.in")
for name in libsms_core libsms_plots libsms_view3d libsms_style libsms_pages; do
    if [ -n "$windows" ]; then
        library="$build/cpp/bin/$name.dll"
        made="GCC $(gcc -dumpfullversion), Qt $(qmake6 -query QT_VERSION)"
    else
        library="$build/cpp/bin/$name.so"
        needed=$(objdump -T "$library" | grep -o 'GLIBC_[0-9.]*' | sed 's/GLIBC_//' | sort -uV | tail -1)
        if [ "$(printf '%s\n' "$allowed" "$needed" | sort -V | tail -1)" != "$allowed" ]; then
            echo "$name needs glibc $needed, the package promises $allowed (control.in)" >&2
            exit 1
        fi
        made="glibc $needed"
    fi
    installed="$package/_native/$(basename "$library")"
    install -D -m 644 --strip --strip-program=strip "$library" "$installed"
    echo "C++: $installed ($made)"
done
