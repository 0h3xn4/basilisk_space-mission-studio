#!/bin/bash
# PROTOTYPE: cross-compile libslam and NEPTUNE (tag) for Windows x86_64 with mingw-w64 gfortran.
set -euo pipefail
SRC=/tmp/neptune-build/neptune-tag
W=/tmp/neptune-build/win
mkdir -p $W
cat > $W/toolchain.cmake <<'TC'
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_Fortran_COMPILER x86_64-w64-mingw32-gfortran)
set(CMAKE_C_COMPILER x86_64-w64-mingw32-gcc)
set(CMAKE_FIND_ROOT_PATH /usr/x86_64-w64-mingw32)
TC
rm -rf $W/slam && cp -r $SRC/libslam $W/slam && rm -rf $W/slam/build $W/slam/include $W/slam/lib
cd $W/slam && mkdir build && cd build
cmake -DCMAKE_TOOLCHAIN_FILE=$W/toolchain.cmake -DCMAKE_BUILD_TYPE=Release -DENABLE_OpenMP_SUPPORT=OFF -DENABLE_POSTGRESQL_SUPPORT=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 .. > ../cmake.log 2>&1
cmake --build . -j4 > ../build.log 2>&1
cmake --install . > ../install.log 2>&1
cd .. && ln -sfn build/include include && ln -sfn build/lib lib
echo SLAM_OK; find . -name "*.dll*" | head
