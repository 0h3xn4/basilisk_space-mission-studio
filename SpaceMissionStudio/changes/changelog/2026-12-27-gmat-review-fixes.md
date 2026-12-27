### Fixed

- **Drag around Mars or another body is reported before the run.** Only the
  Earth has an atmosphere model. A scenario with drag on around another body
  passed every check, and then the run stopped with an error. The Problems
  panel and `spacemissionstudio validate` now name the spacecraft and say to
  turn drag off. Such a scenario still opens.

### Changed

- **The Jacchia-Roberts atmosphere divides its polynomials with our own
  code.** The old lines followed a function of GMAT that names a book whose
  code is not free. Every density is the same, to the last bit.

### Documentation

- The known limitations now say that a run has no relativity and no tides,
  with an estimate of the effect.
- The page on physical constants no longer says that the app designs repeat
  ground tracks.
- The orbit files page says which version of GMAT reads which OEM version.
