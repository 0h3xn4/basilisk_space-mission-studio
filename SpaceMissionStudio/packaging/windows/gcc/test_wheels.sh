#!/usr/bin/env bash
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
# Runs NumPy's and pandas' own tests on the packages that build_wheels.sh compiled: NumPy's developers call a
# GCC build for Windows experimental.
#
#     packaging/windows/gcc/test_wheels.sh C:/out/wheels
set -euo pipefail
export PIP_BREAK_SYSTEM_PACKAGES=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -m pip install --quiet --force-reinstall --no-deps "$1"/numpy-*.whl "$1"/pandas-*.whl
python -m pip install --quiet "hypothesis==6.130.0" pytest pytest-xdist python-dateutil tzdata
# Some of NumPy's tests compile an extension with Meson: with this compiler, not Visual C++
export CC=gcc CXX=g++ VSINSTALLDIR=none

run() {  # name, pytest arguments ...: stops with the failures that known-test-failures.txt does not list
  local name=$1 log=/tmp/$1.log
  shift
  python -m pytest -n 4 -q -p no:cacheprovider "$@" > "$log" 2>&1 || true
  grep -E "^(FAILED|ERROR) " "$log" | cut -c1-250 || true
  tail -1 "$log"
  grep -qE "[0-9]+ passed" "$log" || { tail -40 "$log"; exit 1; }
  grep -E "^(FAILED|ERROR) " "$log" | cut -d' ' -f2 | sed 's|.*/site-packages/||' | sort -u > "/tmp/$name.failed" || true
  grep -v '^#' "$here/known-test-failures.txt" | sort -u | comm -13 - "/tmp/$name.failed" > "/tmp/$name.new"
  if [ -s "/tmp/$name.new" ]; then echo "== failures of $name that are not known:"; cat "/tmp/$name.new"; new=1; fi
}

new=
here=$(cd "$(dirname "$0")" && pwd)
cd /tmp
run numpy --pyargs numpy -m "not slow"
# pandas' source package leaves out most of its test data; the tests that need it are skipped. Its tests
# of dateutil's time zones also fail with the usual Python and pandas for Windows (tried on 2026-12-27).
pandas=$(python -c "import pandas; print(pandas.__path__[0])")
run pandas --no-strict-data-files --confcutdir="$pandas" "$pandas"/tests/{io/parser,indexing,arithmetic,tslibs} \
  -k "not dateutil" -m "not slow and not network and not db and not single_cpu and not clipboard"
[ -z "$new" ]
