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
#
#
#
# Builds NASA cFS for test_cfs_real.py, as the how-to tells a user:
#   cpp/tests/build_cfs.sh FOLDER
# The program is then FOLDER/build-native_std/exe/cpu1/core-cpu1. cFS is cloned from
# its own project and stays in FOLDER: nothing of it goes into the app or its
# repository. The one change is an entry in its schedule table, so that
# CI_LAB reads at each tick of 10 ms.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
folder=${1:?the folder for cFS}
commit=015aaa342a14c4737b507d67cc16f94dc2cf5f68  # of github.com/nasa/cFS, the one that the plan was made with

if [ ! -d "$folder/.git" ]; then
  git init -q "$folder"
  git -C "$folder" fetch -q --depth 1 https://github.com/nasa/cFS.git "$commit"
  git -C "$folder" checkout -q FETCH_HEAD
  git -C "$folder" submodule update -q --init --recursive --depth 1 --jobs 4
fi
python3 "$here/../../docs/developer/cfs-trial/cfs_tables.py" "$folder"
cd "$folder"
make native_std.prep
make -j"$(nproc)" native_std.install
