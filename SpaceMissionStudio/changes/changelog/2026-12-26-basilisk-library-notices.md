### Fixed

- **The installers name the libraries inside Basilisk.** MuJoCo, OpenCV,
  Protocol Buffers, ZeroMQ, Eigen, CSPICE, FlatBuffers, libjpeg, libpng
  and zlib come inside Basilisk's packages, which carry no licence text
  for them. The notices of the `.deb` and of the Windows setup program
  now have each one with its licence (decision LIC-1). The installers
  before 2.34.0 had these libraries without the notices.
