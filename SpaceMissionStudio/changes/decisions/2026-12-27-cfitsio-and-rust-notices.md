## CFITSIO and Rust inside Basilisk's wheels (LIC-2, 2026-12-27)

- **LIC-2 The notices name CFITSIO and Basilisk's Rust parts.** LIC-1
  missed both. CFITSIO, NASA's library for FITS files, is linked into the
  module `simpleAntenna` of `bsk` 2.12.0. The module `mrpPDRust` contains
  the Rust standard library, `nalgebra` and the crates that it needs.
  `components.json` now has an entry for each, and the installers copy
  their licence texts. The CFITSIO licence is new on the allowlist: it
  permits redistribution and only asks for its notice.

  The Windows build with GCC (WIN-3) has no Rust modules, and its CFITSIO
  is a package of the stack with its own text. So it does not get these
  two entries.
