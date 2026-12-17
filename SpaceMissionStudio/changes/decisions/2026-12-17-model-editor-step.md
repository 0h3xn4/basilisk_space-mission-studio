## 3D model editor: STEP files (2026-12-17)

Model editor review 2026-12, slice S11. `model3d/mesh_files.read_step`; ICD-11 section 5.3.11.7.

| ID | Decision | Rationale |
|---|---|---|
| ST-1 | The STEP reader is cascadio 0.1.1 (MIT), in a new optional extra `step`, pinned exactly; the installers, the `.deb` and the setup program leave it out. | Recommended on the S11 card and taken under the owner's standing permission. The hard rule puts new dependencies in the `gui` extra; this one stays out of every install by default instead, because its wheel is about 28 MB and contains Open CASCADE (LGPL-2.1 with the OCCT exception), which the installers then never bundle. cadquery-ocp would be about 100 MB. |
| ST-2 | CI's test job installs the `step` extra (cascadio pinned in `constraints-dev.txt`), so the real STEP tests run there and pip-audit checks it; the Windows jobs do not. | Evidence that the reader works, without a skipped test in CI. The tests that need it use `pytest.importorskip`, so a plain install still passes. |
| ST-3 | STEP goes through cascadio to a `.glb` in memory, read by the existing glTF reader; the mesh record keeps the `.step` path. | One reader of node trees, names and colours; no temporary files; the scenario names the source the user chose. |
| ST-4 | A STEP file is read in metres (cascadio writes metres, whatever the file's unit) and keeps its own axes; the import fixes `units: m` and asks only for the up axis. | Measured: a 1000 mm box reads 1.0 m long, and the axes are not turned to glTF's +Y. |
| ST-5 | Meshing: relative deflection 0.002 of the edge length and 0.15 rad between facets on a curve (42 sides on a cylinder, 0.4 % less volume); one thread (`use_parallel=False`). | Mass properties within half a percent at any model size; the editor already reads in a worker, and one thread keeps the GUI's other workers responsive. |
| ST-6 | A model with a STEP mesh is always derived in the worker, and the file is meshed again when the scenario opens (no cache on disk). | Meshing takes longer than design rule 6's 50 ms; a cache file would be a new file format. |
| ST-7 | No reader installed: the import stops with an ObjError that names the install command and the formats that need nothing (glTF, STL, `.obj`). | The user learns the fix where the problem shows. |
