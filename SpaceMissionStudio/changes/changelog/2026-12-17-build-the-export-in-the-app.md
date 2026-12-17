### Added

- **Build the exported flight software in the app** (FSW review SW-06,
  FSW-UX-02; firmware-in-the-loop slices FIL-04 and FIL-05). **Build**
  on an export's card in **Software › Projects** (`Ctrl+B`) builds
  `fsw_host` and `fsw_adapter_host` with the compiler of
  **Settings › Firmware**, in a worker with **Cancel Build**. No CMake
  or terminal is needed. The card names the programs, the compiler and
  the time, and lists each compiler warning or error with its file,
  line and flag. The build reads a snapshot of the folder, compiles in
  parallel with a time limit per file, and reuses a build of the same
  files, flags and compiler. Each build writes a record, `build.json`
  (ICD-09): the compiler, each command line, the findings and a SHA-256
  of every source and program. The SIL form takes the newest app build
  from that record when its SHA-256 still matches, and its **Kind** row
  says "built in the app".
