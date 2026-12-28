### Fixed

- **Meshed thermal parts sit where their group sits** (decision MG-1).
  The thermal mesh left out the place and the turn of a part's group, and
  the angle of a joint. A meshed part of such a group was solved at a
  wrong place, so its sunlight and its view to other parts were wrong.
  **Temperatures change** in a scenario with a meshed part in a moved or
  turned group. No template has one. Parts without a mesh were right.
