## Thermal network exchange (NX-01 to NX-06, 2026-12-20)

Thermal review R11 (backlog package P8). Thermal engineers check a
model in ESATAN-TMS or SINDA/FLUINT, or start from one made there. The
app could only save its own record.

- **NX-01 The export is the network as the results show it.** One set
  of files per case: the nodes, the couplings and the loads that the
  solver used for that case. A meshed model writes its named nodes, as
  the results and the heat-flow table do. The element network stays
  inside the app.
- **NX-02 Three CSV files are the exchange format.** `_nodes.csv`,
  `_conductors.csv` (`GL` in W/K, `GR` as ε·A·F in m²) and
  `_loads.csv` (absorbed and internal heat against time). Both tools and
  a spreadsheet read CSV. The decks are derived from the same rows.
- **NX-03 The decks are starting points.** The ESATAN-style and the
  SINDA-style decks follow the published input formats (`$NODES`,
  `$CONDUCTORS`; `HEADER NODE DATA`, `CONDUCTOR DATA`, radiation
  conductors as `SIGMA*eAF`). Neither tool was available to run them,
  so each deck says on its first lines to check it before use. The
  heaters are comments, because each tool writes thermostats in its own
  logic blocks.
- **NX-04 Radiation to space is a GR to a boundary node `SPACE`.** Its
  value is the node's ε·A to space, at 3 K. With ray-traced exchange it
  is the share that reaches space. A heat pipe is a `GL` at its operating
  conductance, with its off conductance and range in the `how` column.
- **NX-05 The import merges into the model, it does not replace it.**
  A node with a model node's name keeps its parts and mesh and takes the
  file's capacitance, ranges and initial temperature. A new name adds a
  node. A conductor or radiative link with a model item's name replaces
  it. A coupling to a node that neither the model nor the file has
  refuses the whole import, so nothing changes half-way. A `GR` to
  `SPACE` is left out with a note: the faces' optics give it.
- **NX-06 No file format change.** The import writes ordinary thermal
  section records (conductors of kind `value`, radiative links), so the
  section version does not change. The CLI gets `thermal --network DIR`.
