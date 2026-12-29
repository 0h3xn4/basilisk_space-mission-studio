### Added

- **The 3D view shows the orbit and the attitude in numbers** (VAL-1 to VAL-6), while a run goes on and in playback. One sheet has the altitude, the speed and the osculating elements. The other has the quaternion and the 3-2-1 Euler angles, from EME2000, RTN or LVLH, and, once the run has finished, the body rate from EME2000 in body axes. Each sheet names its frame. **Show** sets each one on or off, selects the spacecraft and copies the values; `V` hides both. The C++ view computes the numbers, so a run does not wait for them.

### Changed

- **The frames of the 3D view are at recorded times** (VAL-3). Before, a frame between two samples showed a point on the straight line between them, which is inside the orbit. The results of a run do not change.
