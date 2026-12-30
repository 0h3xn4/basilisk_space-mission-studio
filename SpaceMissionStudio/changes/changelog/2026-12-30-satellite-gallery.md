### Added
- **A gallery of all satellites.** **Choose a satellite...** on the
  **Spacecraft** page shows every satellite of the example missions with a
  picture: 45 satellites in 57 versions, with a filter by name, instrument,
  mass and kind. The chosen one becomes a new spacecraft with its 3D model,
  mass, surfaces and everything it has on board. It takes the place of
  **New from template...**, which had four satellites.
- **Swap a spacecraft's satellite.** **Choose another satellite...** on the
  **3D model** page puts another satellite in place of the one there: only
  its body, or everything on board too. It lists each value that changes
  before it does, and one **Undo** takes it back.
- **A satellite works in a blank scenario.** The gallery compares the
  scenario with the satellite and offers to set what is missing: the
  simulated attitude, the Sun in the gravity model, and the dynamics step of
  its mission.

### Changed
- **A save copies the app's own meshes.** A satellite of the gallery with an
  imported mesh has it copied into `meshes/` beside the scenario.
