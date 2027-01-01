## A faster app (2027-01-01)

Burki asked for it on 2027-01-01, before the videos. Measured first on the
version of that day, on a Linux computer with 4 processors and a software
drawn screen. Basilisk stays as it is, and the results stay the same.

- **FAST-1. A run reads its results only when they are of use.**
  `SimulationService.run_live` flies a run in 60 parts, so that Cancel acts
  soon. It read all results after each part and once more at the end: 61
  times. `SimulationService.partials` now says what the caller needs: the
  results with every part (as before, and the default), never, or a function
  that chooses. A cancelled run still gives what it has computed.

  The window never asks for them with the Live plot off. With it on, its
  `PacedPartials` reads them again only when the last reading was at most a
  fifth of the time since. The clock is in the window, because it sets how
  often a plot is drawn. The engine has none (decision NP-1).
- **FAST-2. The orbital elements of a run's samples are calculated in
  C++** (`cpp/core/orbit_elements.cpp`): Basilisk's `rv2elem` and
  `clMeanOscMap`, term by term. The first source is the Python module
  `orbitalMotion` of Basilisk (AVS Laboratory, University of Colorado
  Boulder, ISC licence). The file keeps its notice. The second source is
  H. Schaub and J. L. Junkins, *Analytical Mechanics of Space Systems*,
  appendix F.

  Checked with 240,000 states: every number is the same to the
  last bit. numpy multiplies three numbers in one of two ways, by the
  processor, and the last digit depends on it. `native.orbit_elements` asks
  numpy which way it takes and does the same. Python still calculates the
  samples with a special case, and all of them in an install from source.
- **FAST-3. The start does not load Basilisk.** A module of the 3D View
  imported it at its top since the steps moved to C++ (STEP-1). That was a
  quarter of the time to Home. Now a run loads it, or the warm-up after the
  window is shown (RESP-7). A test checks that the window's modules do not
  load it.
- **FAST-4. Less repeated work on the scenario.** `schema/plain_dict.py`
  makes the plain copy of a scenario that each save, hash and undo step
  needs, as `dataclasses.asdict` does and in about half the time. The type
  check of a file looks up the types of each class once. The comparison of
  two scenarios skips the parts that are equal as a whole.
- **FAST-5. The rows of a CSV file are written in C++**
  (`cpp/core/csv_rows.cpp`), byte for byte as Python writes them.
- **FAST-6. The window does the same update once.** Opening a scenario
  updated every view five times, once for each field that was filled in.
  Now it does so once, when all fields are in. The end of a run updated them
  twice, and filled most views in one step. Now it is once, and in more
  steps, so that the window answers between them.

  The 3D View and the run's place in the history come in the same step.
- **FAST-7. Two results are found with less work.** The docking results
  calculated the attitude of the joined pair again for each sample, and it is
  the same for all. The check for an impact on a small body tested each
  sample against each facet of its shape. Now it does so only for the samples
  inside the box around the shape.
- **FAST-8. A closed dialog gives its memory back.** The template wizard
  kept about 9 MB each time it was used, and the satellite gallery 5 MB,
  until the app ended. So did the formation, constellation and firmware
  dialogs, with less. Now each is deleted after its last use.
