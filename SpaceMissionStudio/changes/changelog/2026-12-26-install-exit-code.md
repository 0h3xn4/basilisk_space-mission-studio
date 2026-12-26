### Fixed

- **`install.ps1` no longer reports a failed installation when only the
  download of the support data failed.** The script went on and said what
  to do, but left the exit code of the download for its caller. The
  command `spacemissionstudio kernels-status` downloads the data later.
