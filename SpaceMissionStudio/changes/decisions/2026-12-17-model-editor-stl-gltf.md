## 3D model editor: STL and glTF files (2026-12-17)

Model editor review 2026-12, slice S10. New `model3d/mesh_files.py`; ICD-11 sections 5.3.11.4 to 5.3.11.6.

| ID | Decision | Rationale |
|---|---|---|
| MF-1 | The reader is chosen by the mesh file's extension (`.obj`, `.stl`, `.gltf`, `.glb`, any case); `ModelMeshConfig` gets no `format` field. | No file-format change, as the review proposed; a renamed file would not read anyway. |
| MF-2 | Own readers and writer with numpy only, no new dependency. | The formats are small and documented; the `.obj` reader set the pattern; no licence or packaging work. |
| MF-3 | An STL file is binary when its size is 84 + 50 n (n at byte 80), whatever its header says; otherwise text starting with `solid`. Corners at the same point are joined. | Many exporters start a binary header with "solid"; joining keeps a closed solid closed for the mass properties. |
| MF-4 | glTF is read in metres with +Y up and the model records `units: m`, `up_axis: y`; the import dialog shows them and does not let them change. | The glTF specification fixes both; asking would invite a wrong answer. |
| MF-5 | One part per glTF node with a mesh (primitives joined), with the whole node transform chain applied; a mirroring transform reverses the winding. Only triangle primitives; points and lines are left out with a warning. | A CAD export's assembly tree maps to parts; the parts land where the file puts them. |
| MF-6 | Buffers only from the `.glb`, `data:` URIs or files in the `.gltf`'s own folder; required mesh-compression extensions and sparse accessors are refused with the reason. | The `mtllib` rule (no arbitrary paths). Draco and meshopt need decoders this app does not have. |
| MF-7 | glTF export: one node, mesh and material per part; float32 positions with min and max, uint32 indices, the body's +z as glTF's +y. `.gltf` keeps its buffer as a `data:` URI so the export is one file. | What viewers expect; one file to share. |
| MF-8 | The buttons are now **Import mesh...** and **Export mesh...**; the Exports page row says "OBJ and MTL, or glTF". The export keeps its export-log kind `model_obj`. | The labels name what they now do; one row per export, as the Exports page lists it. |
