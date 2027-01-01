## The app is compared with outside programs, and six results change (2027-01-01)

Burki asked on 2027-01-01 to validate each feature, setting and simulation
against existing, established and trusted programs. On the same day Burki
chose "Merge all six" for the fixes that change results.

- **EXV-1. What counts as a reference.** A program or a published value that
  others made. A comparison with Basilisk or with the project's own code does
  not count, because the app runs on them. Where nothing was at hand, the page
  says so.
- **EXV-2. The results of the outside programs are stored, not the
  programs.** Each file names the program, its version and its inputs. So the
  comparisons run with each change of the app, without the other programs, and
  nobody has to accept their licences. NASA's 42 gave no stored result.
- **EXV-3. Measured, not claimed.** The pages are made from the measured
  differences and from the settings that the tests really used. A test fails
  if a page is out of date, if a difference has no case, or if a new setting
  has no answer.
- **EXV-4. Planets use the gravity constants of JPL's DE440** (EV-3, EV-4;
  NAIF's `gm_de440.tpc`, in `constants.py`). This is for the body that is
  orbited. A planet that pulls from far away keeps the constant with its
  moons. The Earth, the Moon and the Sun keep Basilisk's values.
- **EXV-5. Of two Lambert solutions, the smaller burn flies** (EV-2).
- **EXV-6. Not changed.** Eclipses take the Earth as a sphere (EV-1). The
  series of control moment gyros are one step late, as Basilisk writes them
  (EV-5). Files with more than 16 digits in a number are refused, as the
  standard asks (EV-9). NRLMSISE-00 takes the magnetic index of the day
  (EV-11).
