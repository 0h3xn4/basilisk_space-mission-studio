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
# For the test of the files that the app writes: the schedule table as cFS has it, and the headers that an app
# of the sample mission compiles with, one folder for each -I.
beside=build-native_std/exe/cpu1/for_tests
rm -rf "$beside"
mkdir -p "$beside"
git show HEAD:./sample_defs/tables/sch_lab_table.c > "$beside/sch_lab_table.c"
number=100
for include in $(tr ' ' '\n' < build-native_std/native/default_cpu1/apps/sch_lab/CMakeFiles/sch_lab.dir/flags.make | sed -n 's/^-I//p'); do
  number=$((number + 1))
  mkdir "$beside/include_$number"
  find "$include" -maxdepth 1 -name '*.h' -exec cp {} "$beside/include_$number/" \;
done
