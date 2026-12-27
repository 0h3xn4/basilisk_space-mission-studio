### Changed

- **The Windows version needs no file from Microsoft** (decision WIN-3).
  Python, Qt, NumPy, pandas and Basilisk in the setup program are now
  built with the open-source compiler GCC. The Visual C++ runtime is gone
  from the installed app, and the installation works without it on the
  computer. The versions stay the same, except for Qt (6.12.1 in place of
  6.11.2) and Python (3.14.11 in place of 3.14.8) on Windows. For the same seed, sensor noise takes other values
  than in earlier Windows versions. It now has the values of the Linux
  version, except for the gyro and the magnetometer.
- **`packaging/install.ps1` needs no Python on the computer.** It installs
  the same Python and Basilisk as the setup program. Its flags `-Python`
  and `-BasiliskWheel` are gone; `-Stack` names a downloaded archive.

### Removed

- **The optional STEP reader cannot be added to the Windows app.** Its
  package `cascadio` exists only for Python builds with Visual C++. On
  Windows, import STL, OBJ or glTF, or use the reader in your own Python.
- **Settings › Firmware no longer looks for Visual Studio** (decision
  WIN-6). On Windows, the app builds your firmware with GCC or Clang from
  the `PATH`, or with its bundled compiler. If you chose `cl.exe` before,
  clear the choice in **Settings › Firmware**.
