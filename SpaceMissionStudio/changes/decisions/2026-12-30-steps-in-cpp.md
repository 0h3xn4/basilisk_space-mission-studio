## The app's own modules of each step in C++ (2026-12-30)

The user asked for the app in C++, because it is slow. On 2026-12-29 they
chose to move the app's own Python code of each step too. It took 40 % of the
time of the examples. Basilisk stays as it is, and its runs are still built
with its own Python interface.

- **STEP-1. An extension of Basilisk, made in Basilisk's own way.**
  `cpp/step_modules` uses Basilisk's `bsk-sdk`, as the ground link does
  (GL-28).
- **STEP-2. The Python versions stay, for an install from source.** Building
  the extension needs a C++ compiler, which a user of the source may not
  have. `engine/step_modules.py` takes the C++ class or the Python one, and
  the class that the app uses has the same name and settings in both cases.
  A test compares the two, so nobody can change only one of them.
- **STEP-3. The numbers of a run stay the same.** The C++ code multiplies and
  adds in the order that NumPy's library OpenBLAS uses on a processor with
  AVX-512. There all 54 examples gave the same numbers, bit for bit. On
  another processor NumPy takes other routines, so two
  computers already gave different digits. 53 of the 54 examples did so, most
  in the last digit only.

  NumPy has its own logarithm, arc cosine and arc tangent on such a processor,
  and the C++ code has those of the C library. So the last digit of two angles
  and of the link margin can move (templates 19, 26, 35, 36 and 48). No other
  output does.
- **STEP-4. The number of each module comes from Basilisk's own count.** An
  extension counts its modules from 1 again. Two modules of a run would then
  have one number, and a message names its author by that number.
- **STEP-5. One rounding on every processor.** The C++ modules give the same
  digits everywhere. On a processor without AVX-512, 41 of the 54 examples
  stay the same, bit for bit. The other 13 have magnetic rods, flexible
  arrays, an arm or drag on the attitude, which make a rounding error grow. They move
  as much as they did between two computers (`docs/changes.md`).
- **STEP-6. The first five modules are those that most runs have.** Two of them
  give the planets' orientation and the spacecraft's state in the middle of a
  step. The others are the position for the atmosphere, the access of a
  ground station, and the renamed planet of an eclipse. They took 72 % of
  the time of all Python modules.

  The next six are those of an arm, a docking and an approach, because their
  examples need the smallest steps. The last three belong to the downlink:
  the link gate, the data ledger and the contact pointing.
- **STEP-7. An event that changes another module stays in Python.** A docking
  puts a spacecraft on the port, and a joint gets a new profile, by setting
  values of Basilisk's own modules. A transmitter's power changes in the same
  way. The C++ module calls Python for that event alone, with a SWIG
  director, as Basilisk does for its own Python modules.

  The decisions of a debug run and a plugin's own model of the atmosphere are
  such calls too. No other step calls Python.
