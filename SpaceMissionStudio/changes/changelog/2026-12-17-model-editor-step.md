### Added

- **STEP files in the 3D model editor** (model editor review 2026-12, slice S11). **Import mesh...** also reads STEP files (`.step`, `.stp`) when the optional STEP reader is installed: `pip install "spacemissionstudio[step]"` (cascadio, which meshes the solids with Open CASCADE). Each product of the assembly becomes a part, placed and coloured as in the file, in metres. The installers do not include it, and without it the import says how to install it. Nothing changes in the scenario format: the file's extension says how it is read.
