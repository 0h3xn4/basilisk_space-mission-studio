## Wheel rotor modes (2026-12-27)

`tests/test_wheel_jitter.py` gains nine tests for the rotor modes of a
reaction wheel (WJ-11 to WJ-14): the radial and rocking gains against hand
values, including the gyroscopic term and a flat rotor that never
resonates; the rigid swing and the torque scaled by the gain; a harmonic
that takes the larger whirl; the modes left out without a speed; the
contributor's source and the report; refused params and the wheel factory
that never sees them; and a Basilisk run that leaves the modes out and
says so. The existing tests are unchanged.
