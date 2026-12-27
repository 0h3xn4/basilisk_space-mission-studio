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
# Builds the C++ calculations (cpp/core, decision CPP-7) into the package
# folder of a bundled Python: SITE_PACKAGES/spacemissionstudio/_native/.
# Needs GCC 13 or later and CMake 3.25 or later, no Qt. The library must run
# on every system the package is for, so a newer C library than the one
# control.in asks for stops the build.
#
# Usage:
#   ./build_core.sh SITE_PACKAGES

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
package="$1/spacemissionstudio"
test -d "$package" || { echo "no spacemissionstudio in $1" >&2; exit 1; }

build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
cmake -S "$script_dir/../cpp" -B "$build" -DCMAKE_BUILD_TYPE=Release -DSMS_WINDOW=OFF >/dev/null
cmake --build "$build" --parallel --target sms_core

library="$build/bin/libsms_core.so"
allowed=$(sed -n 's/^Depends: libc6 (>= \([0-9.]*\)).*/\1/p' "$script_dir/deb/DEBIAN/control.in")
needed=$(objdump -T "$library" | grep -o 'GLIBC_[0-9.]*' | sed 's/GLIBC_//' | sort -uV | tail -1)
if [ "$(printf '%s\n' "$allowed" "$needed" | sort -V | tail -1)" != "$allowed" ]; then
    echo "$library needs glibc $needed, the package promises $allowed (control.in)" >&2
    exit 1
fi
install -D -m 644 --strip --strip-program=strip "$library" "$package/_native/libsms_core.so"
echo "C++ calculations: $package/_native/libsms_core.so (glibc $needed)"
