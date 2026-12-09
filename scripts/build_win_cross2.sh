#!/bin/bash
# PROTOTYPE: cross-compile NEPTUNE (tag) and the wrapper for Windows x86_64.
set -euo pipefail
SRC=/tmp/neptune-build/neptune-tag
W=/tmp/neptune-build/win
rm -rf $W/nep && mkdir -p $W/nep && cp -r $SRC/CMakeLists.txt $SRC/src $SRC/tests $SRC/documentation $SRC/validation $W/nep/
cd $W/nep && mkdir -p lib include && cp $W/slam/lib/libslam-Fortran.dll* lib/ && ln -sfn $W/slam/include/SLAM include/SLAM
mkdir build && cd build
cmake -DCMAKE_TOOLCHAIN_FILE=$W/toolchain.cmake -DCMAKE_BUILD_TYPE=Release -DENABLE_OPI_SUPPORT=OFF -DSKIP_MSIS_2=ON -DENABLE_PFUNIT=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 .. > ../cmake.log 2>&1
cmake --build . -j4 > ../build.log 2>&1 || { tail -20 ../build.log; exit 1; }
cmake --install . > ../install.log 2>&1 || true
cd .. && find . -name "*.dll*" -o -name "*.exe" | grep -v CMakeFiles | head
x86_64-w64-mingw32-gfortran -O2 -shared -I$W/nep/include/NEPTUNE -Iinclude/SLAM -Ibuild/include -o $W/sms_neptune.dll /tmp/neptune-build/proto/sms_neptune_c.f90 -L$W/nep/lib -L$W/nep/build/lib -L$W/nep/bin -Llib -lneptune -lslam-Fortran 2>&1 | head -5
ls -la $W/sms_neptune.dll
