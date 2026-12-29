## Thermal infrared camera as a payload (PAY-13 and PAY-14, 2026-12-29)

- **PAY-13 (cooled and uncooled in one kind):** `detector` tells whether the
  camera counts photons with a cooled detector, or has a microbolometer.
  Each has its own values in the form. A cooled one is computed from
  Planck's law. A microbolometer is scaled from the NEdT of its datasheet.
  **Why:** the choice between the two is the first one that a designer
  makes, so it must be easy to compare them. A datasheet of a
  microbolometer does not give the values for a model from first principles.
- **PAY-14 (the cooler's heat goes to the thermal model by hand):** the page
  computes the power of the cooler from the temperature of its radiator,
  which the user types. **Pass on** gives the heat to a node. **Why:** the
  temperature of the radiator depends on this heat, and the thermal model
  computes it. One or two rounds are enough, and nothing in the thermal
  model changes without the user (decision PAY-7).
