### Added

- **Thermal network for other tools** (thermal review R11, decisions
  NX-01 to NX-06). **Thermal › Save... › Thermal network for other
  tools...** writes the network of the case shown. You get CSV files for
  the nodes, the conductors and the loads, an ESATAN-style deck (`.d`)
  and a SINDA-style deck (`.sinda`).

  `spacemissionstudio thermal
  --network DIR` writes them for each case solved. In the editor,
  **Import nodes and couplings...** reads nodes and conductors back from
  CSV files in the same columns.
