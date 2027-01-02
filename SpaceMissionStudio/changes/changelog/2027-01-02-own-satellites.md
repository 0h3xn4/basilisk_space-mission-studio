### Added

- **Save your own satellites to the gallery** (OWN-1 to OWN-7). Build a
  spacecraft one time and use it in each new scenario:
  - **Save to gallery...** is under the **Spacecraft** list, on the **3D
    model** page and in **Tools › Scenario**. You give a name, a kind and
    a description, and turn the satellite for its picture.
  - Your satellites come first in the gallery, and **Your own satellites**
    shows them alone. Add one, or put it in place of another, as you do
    with the satellites of the app.
  - The gallery can rename, describe and delete them. To change one, save
    it again with the same name.
  - Saved with it: the 3D model with its imported files, the mass, the
    moving arrays and joints, the wheels, sensors and pointing mode, the
    power, the radio, the data storage, the thermal model and the
    equipment list. The orbit and the maneuvers belong to the scenario,
    and so do the payloads.

### Fixed

- **A copy of a scenario keeps the colors of its 3D files** (OWN-5).
  **Save As**, a save of a satellite of the gallery and a project file
  copied an imported `.obj` or `.gltf` file without the files that it
  reads: the `.mtl` file with the colors, or the data of the `.gltf` file.
  They go with it now.
