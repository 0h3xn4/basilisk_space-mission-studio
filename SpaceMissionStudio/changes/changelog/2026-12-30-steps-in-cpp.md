### Changed

- **Runs take less time.** Fourteen modules that the app adds to a run, and that
  work in each of its steps, are in C++ now. The first 0.2 days of 54 examples
  took 240 s together instead of 411 s. The robotic arm example takes 10 s
  instead of 35 s. Both installers have the new modules, and an install from
  source uses the Python ones.
- **The same digits on every processor, in these modules.** On a
  processor with AVX-512, the results are the same as before, bit for bit,
  except for the last digit of three outputs. These are the angle from an
  antenna's boresight, the link margin and the error of the contact pointing.
  On another processor, 13 of the 54 examples move by less than two computers
  differed before. The largest: a magnetic rod's command by 0.07 % of its
  peak, and an accelerometer's reading by 0.1 %, from rounding alone.
