# Licence texts of the libraries inside Basilisk's wheels

The installers bundle the PyPI wheels `bsk` 2.12.0 and `bsk-opnav` 2.12.0.
The wheels contain other libraries, as files of their own (MuJoCo) or
linked into Basilisk's modules. The wheels carry no licence text for them.
`bundle_python.py` copies the texts of this folder into `licenses/` of the
bundled Python, and `components.json` names each library.

How the list was made (2026-12-26):

- The Linux and Windows wheels were opened, and the `.deb` of 2.32.0.
- The versions come from the `conanfile.py` of the `bsk` 2.12.0 source
  archive on PyPI. The version texts inside the modules agree with them.
- OpenCV lists its own parts in its build information. That text is
  inside the modules of `bsk-opnav`.
- CFITSIO and Rust were found on 2026-12-27 (decision LIC-2). CFITSIO is
  inside the module `simpleAntenna`. Rust is inside `mrpPDRust`. The texts
  of its crates are in the wheel, in `licenses/LICENSES/RUST-THIRD-PARTY.txt`.

| File | Source |
|---|---|
| `LICENSE.mujoco.txt`, `NOTICES.mujoco.txt` | `LICENSE` and `THIRD_PARTY_NOTICES` of MuJoCo's 3.11.0 release for Linux |
| `LICENSE.opencv.txt` | `COPYRIGHT` and `LICENSE` of OpenCV 4.13.0 |
| `LICENSE.softfloat.txt` | `modules/core/3rdparty/SoftFloat/COPYING.txt` of OpenCV 4.13.0 |
| `LICENSE.flatbuffers.txt` | `LICENSE` of FlatBuffers 25.9.23 |
| `LICENSE.protobuf.txt` | `LICENSE` of Protocol Buffers 3.21.12 |
| `LICENSE.libzmq.txt`, `LICENSE.cppzmq.txt` | `LICENSE` of libzmq 4.3.5 and of cppzmq 4.11.0 |
| `LICENSE.cfitsio.txt` | `licenses/License.txt` of CFITSIO 4.6.4, the next version after the 4.6.3 in the wheels (NASA's server could not be reached; the text is in the `fitsio` 1.4.2 archive on PyPI) |
| `LICENSE.rust-std.txt` | The notices of the standard library in the Rust 1.98.1 release for Linux (`COPYRIGHT-library.html`), as text: the short part, the crates that a normal program links, and the full licence texts |
| `LICENSE.eigen.txt` | `COPYING.MPL2` of Eigen 3.4.0 |
| `LICENSE.libjpeg.txt` | "LEGAL ISSUES" in the README of libjpeg 9f, after the sentence that it asks for |
| `LICENSE.libpng.txt`, `LICENSE.zlib-1.3.2.txt` | `LICENSE` of libpng 1.6.58 and of zlib 1.3.2 |
| `LICENSE.cspice.txt` | The sections on redistribution and the disclaimer of NAIF's rules |

The texts are unchanged, but spaces at line ends and extra empty lines at
the file ends are removed.

When `bsk` goes to another version, open its wheels again, check each row
and rename this folder. `tests/test_licences_tool.py` fails until the
folder has the version of `packaging/constraints.txt`.
