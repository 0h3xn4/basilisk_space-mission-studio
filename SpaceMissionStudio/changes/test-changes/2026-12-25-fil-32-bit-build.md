## Firmware 32-bit build (slice FIL-40)

- New `test_fil_word_size.py`: zig's 32-bit targets, the `-m32` flags,
  the build key that changes only for a 32-bit build, and MSVC's
  refusal. Also the lines that name a case and a criterion whose
  verdicts differ.
- New in it, with zig and Basilisk: the test firmware
  `tests/data/fil/rw_long_time` passes RW-02 in the 64-bit build. It
  fails it in the 32-bit one, and the reference firmware passes both.
- New `test_fil_fixed_point.py`: the names that do floating point and
  the undefined names of an object. With zig: float code on a Cortex-M0+
  calls helpers and has two conversions, and Q15 integer code passes.
  `fil size --fixed-point` fails the reference firmware with status 5.
