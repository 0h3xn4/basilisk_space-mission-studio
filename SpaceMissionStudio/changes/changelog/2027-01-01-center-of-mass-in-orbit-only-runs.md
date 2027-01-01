### Fixed

- **An orbit-only run does not depend on the centre of mass.** Such a run
  has no attitude. With a centre of mass beside the body's origin, the forces
  turned the spacecraft faster and faster, until the run stopped. No template changes (decision E2E-D9).
- **A port that the system refuses is not called "in use"** in the messages
  of the links to cFS and to a ground tool. Windows keeps some ports for
  itself, and Linux those below 1024. The message now says so, and what to
  do (decision E2E-D10).
