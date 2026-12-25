### Added

- **The installers bring a C compiler for firmware tests (slice
  FIL-22).** The `.deb` and the Windows setup program now carry zig
  0.17.1, cut to what the app builds. **Software › Firmware** finds it
  when the computer has no other compiler. On Linux it builds static
  programs, so no system C library is needed. Its licence texts are in
  `/usr/share/doc/spacemissionstudio/compiler/NOTICES.txt` and in
  `compiler\zig\NOTICES.txt` of the Windows install.
