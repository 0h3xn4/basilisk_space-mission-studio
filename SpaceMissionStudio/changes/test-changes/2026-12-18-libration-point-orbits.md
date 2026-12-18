## Libration-point orbits: the fourth orbit type and frame R (2026-12-18)

- `tests/gui/test_orbit_switch.py::test_the_type_is_a_segmented_control`
  expects four buttons: "Libration point" follows the three it listed.
- `tests/test_frames.py::test_every_frame_has_a_unique_name_mnemonic_and_origin`
  expects frame R in the definitions, and
  `test_frame_rotations_are_orthonormal_and_right_handed` expects the
  fourth orbit type and checks that frame R's axes are a proper rotation.
  Nothing these tests checked before is checked less.
