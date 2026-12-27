#!/usr/bin/env bash
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
# Compiles Basilisk 2.12.0 from its own source release with GCC (MSYS2 UCRT64), without a change to its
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
fetch $pypi/5d/16/dc6f9e0a398a7270baff79867e865440bff26fe0f71b12d0e286a4a7ba37/bsk-2.12.0.tar.gz \
  d152f7177cfabcc780d63eaa5b316c70f821c98b781b670a8ec6ecccf9466bf1 bsk.tar.gz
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
options="--generator Ninja --buildTesting False --vizInterface True --mujoco True --opNav True"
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
fetch $pypi/c1/32/a5987c53d84f9f31a37989e4d23bcd7bd79283781f37f9e0e85cc8e349ba/bsk-2.12.0-cp39-abi3-win_amd64.whl \
  4e1d27a830e11a24e6ba5eab49ef63382de135e5fbbadf37ee6ef2a3236615cd bsk.whl
fetch $pypi/5b/02/bda5160e5ec7ce871840154d83a3a02615422df774be363a27902ec27341/bsk_opnav-2.12.0-cp39-abi3-win_amd64.whl \
  9dc12e58957276df5ffb1beacd4eee069bf1d56482398760b516ec9d97150a7b bsk_opnav.whl
python -I "$here/adopt_metadata.py" out bsk.whl bsk_opnav.whl
