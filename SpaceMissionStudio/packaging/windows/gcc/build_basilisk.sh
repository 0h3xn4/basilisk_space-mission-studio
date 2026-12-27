#!/usr/bin/env bash
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
# Compiles Basilisk 2.13.0 from its own source release with GCC (MSYS2 UCRT64), without a change to its
# source, with the options of its two official wheels (bsk: Vizard and MuJoCo; bsk-opnav: the camera modules).
# Only the experimental Rust example modules are left out: the app does not use them.
# Run it in MSYS2's UCRT64 shell with the packages of packages.lock:
#
#     packaging/windows/gcc/build_basilisk.sh C:/b
#
# The result is C:/b/out: the Basilisk package and the two official packages' metadata, ready for
# packaging/windows_stack.py. A ccache folder in C:/b/ccache makes the second build short.
set -euo pipefail
here=$(cygpath -m "$(cd "$(dirname "$0")" && pwd)")
work=$1
mkdir -p "$(cygpath -u "$work")"
cd "$(cygpath -u "$work")"
mkdir -p out tmp s
export CONAN_HOME=$work/conan TMP=$work/tmp TEMP=$work/tmp PYTHONUTF8=1 PIP_BREAK_SYSTEM_PACKAGES=1
export CCACHE_DIR=$work/ccache CCACHE_MAXSIZE=3G CMAKE_C_COMPILER_LAUNCHER=ccache CMAKE_CXX_COMPILER_LAUNCHER=ccache

fetch() {  # url, SHA-256, file
  [ -f "$3" ] || curl -sSfL --retry 5 --retry-all-errors -o "$3" "$1"
  echo "$2 *$3" | sha256sum -c -
}
pypi=https://files.pythonhosted.org/packages
fetch $pypi/cd/49/d78a91d88b38e57e6f5967e648895ff34e3df7611bcf47ed872bfa128eba/bsk-2.13.0.tar.gz \
  8b57df75ae66c98986dae7ec5467e5b65ad76c10332338ff96fe15562f484ac0 bsk.tar.gz
tar xzf bsk.tar.gz -C s --strip-components 1

python -m pip install --quiet "conan==2.33.0"
python -c "import clang.cindex as c; c.conf.lib" 2>/dev/null \
  || python -m pip install --quiet "clang==$(clang -dumpversion | cut -d. -f1).*"
python -m conans.conan profile detect --force > /dev/null 2>&1
# _GLIBCXX_USE_OLD_GENERATE_CANONICAL: GCC 16 draws random numbers in a new way; this keeps the noise of
# every other build of Basilisk. ZMQ_HAVE_IPC: ZeroMQ's IPC needs a header MinGW-w64 lacks. exclude-libs: as
# with Visual C++, a module does not pass on the symbols of the static libraries linked into it.
cat > "$(cygpath -u "$CONAN_HOME")/profiles/default" <<PROFILE
[settings]
os=Windows
arch=x86_64
build_type=Release
compiler=gcc
compiler.version=$(gcc -dumpversion | cut -d. -f1)
compiler.libcxx=libstdc++11
compiler.cppstd=17
compiler.cstd=gnu17
compiler.threads=posix
compiler.exception=seh
[conf]
tools.cmake.cmaketoolchain:generator=Ninja
tools.build:defines=["_USE_MATH_DEFINES", "__USE_MINGW_ANSI_STDIO=1", "NOMINMAX", "_GLIBCXX_USE_OLD_GENERATE_CANONICAL"]
tools.cmake.cmaketoolchain:extra_variables={"ZMQ_HAVE_IPC": "OFF"}
tools.build:compiler_executables={"c": "C:/msys64/ucrt64/bin/gcc.exe", "cpp": "C:/msys64/ucrt64/bin/g++.exe"}
tools.build:cxxflags=["-Wa,-mbig-obj"]
tools.build:sharedlinkflags=["-Wl,--exclude-libs,libArchitectureUtilities.a:libcMsgCInterface.a"]
PROFILE
for recipe in cspice cfitsio mujoco; do
  python -m conans.conan create "$here/$recipe" > "$recipe.log" 2>&1 || { tail -60 "$recipe.log"; exit 1; }
  echo "built $recipe"
done

cd s
options="--generator Ninja --buildTesting False --strictWarnings False --vizInterface True --mujoco True --opNav True"
if ! python conanfile.py $options > ../basilisk.log 2>&1; then
  grep -E "undefined reference|multiple definition|cannot find|error:|ERROR" ../basilisk.log | cut -c1-300 | sort | uniq -c | sort -rn | head -40
  tail -30 ../basilisk.log | cut -c1-300
  exit 1
fi
ccache -s | head -6
rm -rf ../out/Basilisk && cp -rL dist3/Basilisk ../out/
find ../out/Basilisk \( -name "*.pyd" -o -name "*.dll" \) -exec strip -s {} +

# The official wheels' metadata (name, version, requirements, licence texts), so that pip and the app see
# the packages they know. Every module of those wheels must be there.
cd ..
fetch $pypi/2c/fa/427f3ac2231929b4f0f1abdd5d66fbe8f0faf875625978f41ef2577f644a/bsk-2.13.0-cp39-abi3-win_amd64.whl \
  fedcc8e05b1417aa41c32b1fa992e17713081cab293566edc50625f402982973 bsk.whl
fetch $pypi/73/f6/709c0c881d20ec5c1c13dd7ed56eada0f3c0234d894016b82ceaf8aacfe4/bsk_opnav-2.13.0-cp39-abi3-win_amd64.whl \
  48f8ba98ae2b31a10d74eb59580470b030855e521c4a9c8d415b7d67e9baf7eb bsk_opnav.whl
python -I "$here/adopt_metadata.py" out bsk.whl bsk_opnav.whl
