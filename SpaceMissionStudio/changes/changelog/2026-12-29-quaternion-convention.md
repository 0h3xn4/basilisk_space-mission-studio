### Changed

- **Quaternions are shown as Markley and Crassidis write them.** The 3D
  view, the plots, the readout, **Compare** and **Results › Output** now
  show the vector part first and the scalar part last: q1, q2, q3 and
  "q4 (scalar)". The 3D view of 2.36.0 showed the scalar part first, as
  "q0 (scalar)". The attitude is the same: only the order and the names
  changed, not the signs. The results, the saved runs, the CSV files and
  the firmware interface keep their order, with the scalar part first.
- **The Sun sensors' fields of view are off at first in the 3D view.**
  Their wide cones hid the spacecraft. **Show › Sun sensor fields of
  view** shows them. **Fields of view and plumes** sets the others, as
  before.

### Documentation

- The manual, the glossary and the sources define the convention of the
  quaternions. The developer documentation asks for it in new work.
