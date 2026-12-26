### Added

- **Element moves and Nastran meshes** (thermal coherence review S5,
  decisions EE-01 to EE-06). On the thermal model's Mesh tab, **Add
  element move** splits a meshed node. The elements you number get a
  temperature of their own and keep their heat
  capacity. The 3D model editor reads the shell elements of Nastran bulk
  data files (`.bdf`, `.nas`). The element type **Imported** keeps an
  imported mesh's own triangles as the elements. Both are opt-in in
  thermal section version 11.
