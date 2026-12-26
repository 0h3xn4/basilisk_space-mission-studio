## Element moves and Nastran meshes (EE-01 to EE-06, 2026-12-25)

Thermal coherence review S5 (backlog package P8). No element of a
meshed node could get a temperature of its own. A finite element mesh
could not be brought in. The coordinator
picked the opt-in section version 11 on 2026-12-25, under Burki's
standing permission.

- **EE-01 Thermal section version 11, opt-in.** It adds
  `element_moves` and the mesh element type `imported`. A section that
  uses neither saves at its old version, so existing models and the
  templates stay byte-identical.
- **EE-02 A move names elements by number and records the cut.** The
  numbers are the `k` of "bus #k" in the node as cut, before any move.
  The move keeps a 12-character fingerprint of that node's elements:
  their count and centroids to 0.1 mm. When the node is cut otherwise,
  Solve refuses the move. **Why:** a number on another cut names
  another element, and the temperatures would move without notice.
- **EE-03 The element type `imported` keeps an imported mesh's own
  triangles.** Nothing is cut or joined. A shape part is refused with
  the reason. A Nastran quadrilateral is two triangle elements.
- **EE-04 Moved elements keep their heat capacity.** An element keeps
  its share of the node it was cut in, so a split moves the mass with
  the elements. A node made of moved elements only needs no mass of its
  own. Its temperature is the capacity-weighted mean of its elements.
- **EE-05 Nastran bulk data is read for its shells.** `GRID` points in
  the basic system and `CTRIA3`, `CQUAD4`, `CTRIA6` and `CQUAD8` by
  their corners, in small, large or free field. Each property is a
  part. Solid and beam elements are named as left out. Another
  coordinate system and `INCLUDE` are refused. **Why:** a shell mesh is
  the surface a thermal model needs; a guess at a transform would be
  wrong without notice.
- **EE-06 A split from the Mesh tab.** **Add element move** makes a new
  node like the selected one, without parts, and moves element #1 into
  it. The user types the numbers to move. **Take the
  current cut** keeps the numbers on a new cut. Elements move only
  between meshed nodes, and not from a node that received moved
  elements. Merging stays as before: give the node's parts to the other
  node.
