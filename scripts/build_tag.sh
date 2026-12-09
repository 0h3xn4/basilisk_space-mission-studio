#!/bin/bash
# Build libslam and NEPTUNE (tag v2026-06-30) in Release mode, OPI off.
set -euo pipefail
ROOT=/tmp/neptune-build/neptune-tag
cd "$ROOT/libslam"
rm -rf build && mkdir build && cd build
cmake -DCMAKE_BUILD_TYPE=Release -DCMAKE_Fortran_COMPILER=gfortran -DENABLE_OpenMP_SUPPORT=OFF -DENABLE_POSTGRESQL_SUPPORT=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ..
cmake --build . -j4
cmake --install .
cd ..
ln -sfn build/include include
ln -sfn build/lib lib
cd "$ROOT"
mkdir -p lib include
ln -sf ../libslam/lib/libslam-Fortran.so lib/
ln -sfn ../libslam/include/SLAM include/SLAM
rm -rf build && mkdir build && cd build
cmake -DCMAKE_BUILD_TYPE=Release -DCMAKE_Fortran_COMPILER=gfortran -DENABLE_OPI_SUPPORT=OFF -DSKIP_MSIS_2=ON -DENABLE_PFUNIT=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 ..
cmake --build . -j4
cmake --install .
echo BUILD_OK
