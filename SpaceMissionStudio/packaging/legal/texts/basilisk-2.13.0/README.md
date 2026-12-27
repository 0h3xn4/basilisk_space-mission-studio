# Licence texts of the libraries inside Basilisk's wheels

The installers bundle the PyPI wheels `bsk` 2.13.0 and `bsk-opnav` 2.13.0.
The wheels contain other libraries, as files of their own (MuJoCo) or
linked into Basilisk's modules. The wheels carry a licence text only for
the Rust crates, in `licenses/LICENSES/RUST-THIRD-PARTY.txt`.
`bundle_python.py` copies the texts of this folder into `licenses/` of the
bundled Python, and `components.json` names each library.

How the list was made (2026-12-27):

- The Linux and Windows wheels were opened.
- The versions come from the `conanfile.py` of the `bsk` 2.13.0 source
  archive on PyPI. The version texts inside the modules agree with them.
- OpenCV lists its own parts in its build information. That text is
  inside the module of `bsk-opnav`.
- CFITSIO is inside `_simulationCoreNative`, Rust inside `_mrpPDRust`.
  Protocol Buffers 6 brings Abseil and `utf8_range` with it.

| File | Source |
|---|---|
| `LICENSE.mujoco.txt`, `NOTICES.mujoco.txt` | `LICENSE` and `LICENSES_THIRD_PARTY.md` of MuJoCo's 3.17.0 wheel for Linux on PyPI |
| `LICENSE.opencv.txt` | `COPYRIGHT` and `LICENSE` of OpenCV 4.14.0 |
| `LICENSE.softfloat.txt` | `modules/core/3rdparty/SoftFloat/COPYING.txt` of OpenCV 4.14.0 |
| `LICENSE.flatbuffers.txt` | `3rdparty/flatbuffers/LICENSE.txt` of OpenCV 4.14.0, which contains FlatBuffers 25.9.23 |
| `LICENSE.protobuf.txt` | `LICENSE` of Protocol Buffers 6.33.5 |
| `LICENSE.utf8_range.txt` | `third_party/utf8_range/LICENSE` of Protocol Buffers |
| `LICENSE.abseil.txt` | Abseil's copyright notice, as MuJoCo's wheel gives it, and the text of the Apache License 2.0 |
| `LICENSE.cfitsio.txt` | `licenses/License.txt` of CFITSIO 4.6.4, the next version after the 4.6.3 in the wheels (NASA's server could not be reached; the text is in the `fitsio` 1.4.2 archive on PyPI) |
| `LICENSE.rust-std.txt` | The notices of the standard library in the Rust 1.100.1 release for Linux (`COPYRIGHT-library.html`), as text: the short part, the crates that a normal program links, and the full licence texts |
| `LICENSE.libzmq.txt`, `LICENSE.cppzmq.txt` | `LICENSE` of libzmq 4.3.5 and of cppzmq 4.11.0 |
| `LICENSE.eigen.txt` | `COPYING.MPL2` of Eigen 5.0.1 |
| `LICENSE.libjpeg.txt` | "LEGAL ISSUES" in the README of libjpeg 9f, after the sentence that it asks for |
| `LICENSE.libpng.txt`, `LICENSE.zlib-1.3.2.txt` | `LICENSE` of libpng 1.6.58 and of zlib 1.3.2 |
| `LICENSE.cspice.txt` | The sections on redistribution and the disclaimer of NAIF's rules |

The texts are unchanged, but spaces at line ends and extra empty lines at
the start and the end of a file are removed.

When `bsk` goes to another version, open its wheels again, check each row
and rename this folder. `tests/test_licences_tool.py` fails until the
folder has the version of `packaging/constraints.txt`.
