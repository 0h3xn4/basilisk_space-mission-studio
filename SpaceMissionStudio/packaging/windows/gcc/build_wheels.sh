#!/usr/bin/env bash
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
# Compiles the Python packages that have compiled code and that PyPI offers for Windows only as Visual C++
# builds, with GCC (MSYS2 UCRT64), at the versions of constraints.txt, from the source files whose SHA-256
# constraints-hashes.txt pins. Also libtiff, which Qt WebEngine loads: MSYS2's needs JBIG-KIT, which is
# under the GPL alone. Run it in the UCRT64 shell with the packages of packages.lock:
#
#     packaging/windows/gcc/build_wheels.sh C:/wheels C:/own
set -euo pipefail
packaging=$(cygpath -m "$(cd "$(dirname "$0")/../.." && pwd)")
wheels=$1 own=$2
export PIP_BREAK_SYSTEM_PACKAGES=1 PIP_DISABLE_PIP_VERSION_CHECK=1
mkdir -p "$(cygpath -u "$wheels")" "$(cygpath -u "$own")"
scratch=$(mktemp -d)

build() {  # name, pip options ...
  local name=$1 log=$scratch/$1.log
  shift
  SECONDS=0
  # the pin with its digests; every build tool comes from MSYS2 or tools.txt
  grep -iE "^$name==" "$packaging/constraints-hashes.txt" > "$scratch/$name.txt"
  python -m pip wheel --no-deps --no-binary :all: --no-build-isolation --require-hashes -w "$wheels" "$@" \
    -r "$(cygpath -m "$scratch/$name.txt")" > "$log" 2>&1 || { tail -60 "$log" | cut -c1-300; echo "$name failed"; exit 1; }
  echo "built $name in $SECONDS s"
}

# Meson starts Visual C++ when the project asks for it (contourpy, pandas), but not when this is set: then it
# takes Visual C++ as started already, and CC and CXX name the compiler.
export CC=gcc CXX=g++ VSINSTALLDIR=none

build markupsafe
build tornado
build PyYAML
build sgp4
build kiwisolver
# protobuf links with -static, under which GCC does not find Python's library: -Bdynamic. Also, upb takes
# POSIX's sigsetjmp for granted when Python's headers define _POSIX_C_SOURCE; Windows has setjmp only
LDFLAGS="-Wl,-Bdynamic" CC="gcc -Dsiglongjmp=longjmp -Dsigsetjmp(buffer,mask)=setjmp(buffer)" build protobuf
# Pillow without the parts that the app does not use and whose libraries are many (AVIF, JPEG 2000, TIFF,
# Raqm) or under the GPL alone (libimagequant)
build pillow -C imagequant=disable -C tiff=disable -C raqm=disable -C avif=disable -C jpeg2000=disable
build contourpy
# NumPy with numpy.patch: it uses its own complex functions, as it does with Visual C++, because those of
# mingw-w64 are correct to 8 digits only near some points; and it does not warn at every start (WIN-7)
SECONDS=0
grep -iE "^numpy==" "$packaging/constraints-hashes.txt" > "$scratch/numpy.txt"
python -m pip download --quiet --no-deps --no-binary :all: --no-build-isolation --require-hashes \
  -d "$(cygpath -m "$scratch/numpy")" -r "$(cygpath -m "$scratch/numpy.txt")"
mkdir "$scratch/numpy-source"
tar xzf "$scratch"/numpy/numpy-*.tar.gz -C "$scratch/numpy-source" --strip-components 1
patch -d "$scratch/numpy-source" -p1 < "$(cygpath -u "$packaging")/windows/gcc/numpy.patch"
python -m pip wheel --no-deps --no-build-isolation -w "$wheels" "$(cygpath -m "$scratch/numpy-source")" \
  > "$scratch/numpy.log" 2>&1 || { tail -60 "$scratch/numpy.log" | cut -c1-300; echo "numpy failed"; exit 1; }
echo "built numpy in $SECONDS s"
python -m pip install --quiet --force-reinstall --no-deps "$wheels"/numpy-*.whl  # those below compile against it
build pyerfa
# pandas has a constant ERROR, as the graphics part of the Windows headers does: NOGDI leaves that part out
CFLAGS="-DNOGDI" CXXFLAGS="-DNOGDI" build pandas
build matplotlib

cd "$scratch"
curl -sSfL --retry 5 --retry-all-errors -o tiff.tar.gz https://download.osgeo.org/libtiff/tiff-4.7.2.tar.gz
echo "672bd7d10aee4606171afb864f3570b83340f6a33e2c186dc0512f7145ffdf6a *tiff.tar.gz" | sha256sum -c -
mkdir tiff && tar xzf tiff.tar.gz -C tiff --strip-components 1
cmake -S tiff -B tiff/build -G Ninja -DCMAKE_BUILD_TYPE=Release -Djbig=OFF -Dtiff-tools=OFF -Dtiff-tests=OFF \
  -Dtiff-contrib=OFF -Dtiff-docs=OFF -Dcxx=OFF > tiff.log 2>&1 || { tail -40 tiff.log; exit 1; }
cmake --build tiff/build > tiff.log 2>&1 || { tail -40 tiff.log; exit 1; }
cp tiff/build/libtiff/libtiff-6.dll "$(cygpath -u "$own")/"
strip -s "$(cygpath -u "$own")/libtiff-6.dll"
cp tiff/LICENSE.md "$(cygpath -u "$own")/LICENSE.libtiff.txt"
echo "built libtiff"
python -m pip install --quiet --force-reinstall --no-deps "$wheels"/pandas-*.whl  # for test_wheels.sh
python -m pip download --quiet --no-deps --only-binary :all: -d "$wheels" "pip==26.3.1"
