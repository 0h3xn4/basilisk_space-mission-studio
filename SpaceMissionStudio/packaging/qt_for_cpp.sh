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
# Downloads Qt with its headers, in the version of the PySide6 that
# constraints.txt pins, for the C++ libraries that run inside PySide6
# (decision CPP-4). The files are Qt's own open-source builds (LGPL); the
# download tool checks each one against the checksum Qt publishes. Nothing of
# them goes into a package: the libraries use the Qt of PySide6's wheels.
#
# Usage:
#   ./qt_for_cpp.sh FOLDER      # its last line of output is Qt's folder

set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
version=$(sed -n 's/^PySide6==//p' "$script_dir/constraints.txt")
mkdir -p "$1"
tool=$(mktemp -d)
trap 'rm -rf "$tool"' EXIT
python3 -m venv "$tool"
"$tool/bin/python" -m pip install --quiet aqtinstall==3.3.0
"$tool/bin/python" -m aqt install-qt linux desktop "$version" linux_gcc_64 --outputdir "$1" \
    --archives qtbase qtsvg icu
echo "$(cd "$1" && pwd)/$version/gcc_64"
