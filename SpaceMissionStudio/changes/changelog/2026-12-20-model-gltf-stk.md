### Added

- **glTF for STK** (model editor review 2026-12, slice S15). The model
  editor's **Export mesh...** offers "glTF for STK, with joints and
  attach points", and `spacecraft model --export-stk-gltf FILE` writes
  the same file. Each joint becomes an STK articulation (its "Angle"
  starts at the deployed angle), each mounted item an attach point that
  looks along its boresight, and joints linked to a solar array a solar
  panel group with the power budget's panel efficiency. The plain glTF
  export is unchanged.
