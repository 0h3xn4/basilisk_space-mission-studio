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
# Builds the C++ libraries of today's app into the package folder of a
# bundled Python, SITE_PACKAGES/spacemissionstudio/_native/:
#   sms_core    the calculations (cpp/core, decision CPP-7)
#   sms_plots   the plots (cpp/plots, decision CPP-8)
#   sms_view3d  the 3D views (cpp/view3d, decisions CPP-9 and CPP-10)
#   sms_style   the app's look (cpp/style, decision CPP-11)
#   sms_pages   the scenario's forms (cpp/controls, cpp/pages, decision CPP-12)
# They must run on every system the package is for, so a newer C library
# than the one control.in asks for stops the build.
#
# Usage:
#   ./build_core.sh SITE_PACKAGES
#
# Needs GCC 13 or later, CMake 3.25 or later and OpenGL's headers
# (libgl-dev), which Qt's CMake files look for. Qt itself, with its headers,
# comes from qt_for_cpp.sh, or from the folder SMS_QT names.

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
package="$1/spacemissionstudio"
test -d "$package" || { echo "no spacemissionstudio in $1" >&2; exit 1; }

build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
qt="${SMS_QT:-}"
if [ -z "$qt" ]; then
    qt=$("$script_dir/qt_for_cpp.sh" "$build/qt" | tail -1)
fi
cmake -S "$script_dir/../cpp" -B "$build/cpp" -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$qt" >/dev/null
cmake --build "$build/cpp" --parallel --target sms_core sms_plots sms_view3d sms_style sms_pages

allowed=$(sed -n 's/^Depends: libc6 (>= \([0-9.]*\)).*/\1/p' "$script_dir/deb/DEBIAN/control.in")
for name in libsms_core.so libsms_plots.so libsms_view3d.so libsms_style.so libsms_pages.so; do
    library="$build/cpp/bin/$name"
    needed=$(objdump -T "$library" | grep -o 'GLIBC_[0-9.]*' | sed 's/GLIBC_//' | sort -uV | tail -1)
    if [ "$(printf '%s\n' "$allowed" "$needed" | sort -V | tail -1)" != "$allowed" ]; then
        echo "$name needs glibc $needed, the package promises $allowed (control.in)" >&2
        exit 1
    fi
    install -D -m 644 --strip --strip-program=strip "$library" "$package/_native/$name"
    echo "C++: $package/_native/$name (glibc $needed)"
done
