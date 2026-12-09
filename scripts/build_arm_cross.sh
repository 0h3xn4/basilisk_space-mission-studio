#!/bin/bash
# PROTOTYPE: cross-compile libslam and NEPTUNE (fork, 9c4b4ca) for Linux aarch64.
set -euo pipefail
SRC=/tmp/neptune-build/fork
A=/tmp/neptune-build/arm
mkdir -p $A
cat > $A/toolchain.cmake <<'TC'
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)
set(CMAKE_Fortran_COMPILER aarch64-linux-gnu-gfortran)
set(CMAKE_C_COMPILER aarch64-linux-gnu-gcc)
TC
rm -rf $A/slam && cp -r $SRC/libslam $A/slam && rm -rf $A/slam/build $A/slam/include $A/slam/lib
cd $A/slam && mkdir build && cd build
cmake -DCMAKE_TOOLCHAIN_FILE=$A/toolchain.cmake -DCMAKE_BUILD_TYPE=Release -DENABLE_OpenMP_SUPPORT=OFF -DENABLE_POSTGRESQL_SUPPORT=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 .. > ../cmake.log 2>&1
cmake --build . -j4 > ../build.log 2>&1 || { tail -20 ../build.log; exit 1; }
cmake --install . > ../install.log 2>&1
cd .. && ln -sfn build/include include && ln -sfn build/lib lib
rm -rf $A/nep && mkdir -p $A/nep && cp -r $SRC/CMakeLists.txt $SRC/src $SRC/tests $SRC/documentation $SRC/validation $A/nep/
cd $A/nep && mkdir -p lib include && cp $A/slam/lib/libslam-Fortran.so lib/ && ln -sfn $A/slam/include/SLAM include/SLAM
mkdir build && cd build
cmake -DCMAKE_TOOLCHAIN_FILE=$A/toolchain.cmake -DCMAKE_BUILD_TYPE=Release -DENABLE_OPI_SUPPORT=OFF -DSKIP_MSIS_2=ON -DENABLE_PFUNIT=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 .. > ../cmake.log 2>&1
cmake --build . -j4 > ../build.log 2>&1 || { tail -20 ../build.log; exit 1; }
cd .. && find . -name "libneptune.so" | head -2
aarch64-linux-gnu-gfortran -O2 -fPIC -shared -I$A/nep/build/include/NEPTUNE -I$A/nep/include/NEPTUNE -Iinclude/SLAM -o $A/libsms_neptune.so /tmp/neptune-build/proto/sms_neptune_c.f90 -L$A/nep/build/lib -L$A/nep/lib -Llib -lneptune -lslam-Fortran 2>&1 | head -3
file $A/libsms_neptune.so
