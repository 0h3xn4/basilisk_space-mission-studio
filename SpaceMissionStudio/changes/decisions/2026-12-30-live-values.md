## VAL-11 and VAL-12: the missing values of the card (2026-12-30)

- **The owner**, 2026-12-30, on two proposals to add what VAL-10 left out:
  "As per your recommendations please". The limits of the proposals: a run may
  save more values, and the simulation itself does not change.
- **VAL-11. Target pointing records its pointing error**, as
  `<sc>.target_pointing.pointing_error_deg` (`engine/target_pointing.py`).
  - It is the true error, from the true attitude and position. The card, the
    plots and the results have one number for "how well does it point".
  - During the run, only one more recorder of Basilisk works, on a message
    that the guidance reads already. The angle is calculated after the run.
    All other series of template 15 are the same, bit for bit.
  - The pointing budget does not use it. Its measured error is the one that
    the flight software sees (PE-27), and a second source would change its
    results without a word.
  - A saved run from before has no such series. The card then calculates the
    error for the central body and a ground station, and has no row for
    another body.
- **VAL-12. The card has the body rate and the supplies during a run.** This
  replaces VAL-6 and the last point of VAL-10 on them.
  - The probe in C++ (CFS-79) reads the numbers by their address, as it reads
    the position: from the messages of Basilisk, and from the orbit
    controllers of `cpp/step_modules`. No step runs Python for them.
  - `engine/live_readings.py` names the numbers when the run is built. They
    are those that the results record, so the card does not jump when the run
    ends. A test compares the two at each sample.
  - A reading is a sum of numbers, because a spacecraft can have more than one
    tank or controller. The view adds them up, not the run.
  - An impulsive burn and the segments before are one more number of the
    delta-V. The app writes it between two parts of the run, not in a step.
  - The probe in Python does not read them (hard rule NP-1). An installation
    without the extension shows them once the run has finished, and says so.
  - The attitude mode, the wheels and the navigation errors still wait for the
    end of the run. The open section says so only if the scenario has them.
