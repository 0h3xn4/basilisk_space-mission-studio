## Orbit design helper (OD-1 to OD-8, GMAT review GM-01, 2026-12-27)

The owner approved the first ideas of the second GMAT review on 2026-12-27.

- **OD-1 (own page in the Orbit area):** Orbit › Orbit design, after
  Orbit › Orbit. A dialog over the orbit form would hide the map and the
  list, which are what one compares.
- **OD-2 (rates by quadrature, J2 to J20):** first-order averaged zonals by
  a sum over the true anomaly, plus Brouwer's J2 squared terms. J2 and J3
  alone give TOPEX's frozen eccentricity nine times too large; degree 20
  gives the published one.
- **OD-3 (the start is flown):** the semi-major axis of the start state is
  corrected with about one day of flight in the zonal field, in plain
  Python (0.3 s). A one-cycle run then closes within 2 km, not 4 km.
- **OD-4 (the equator of the date):** the orbit is designed on the mean
  equator of the date and turned to J2000 for the scenario. In 2030 the two
  differ by 0.17 deg.
- **OD-5 (no scenario field):** the page writes the initial orbit, as if it
  was typed. The scenario does not remember the design, so the format does
  not change.
- **OD-6 (one edit):** Use for spacecraft is one edit, and Undo takes it
  back. It changes no force model and no orbit control.
- **OD-7 (the Earth only):** the other central bodies have no Sun-synchronous
  local time in the app and no checked zonal field to degree 20.
- **OD-8 (the map of the radiation belts page):** it draws the ground track
  too. A cycle longer than 3 days shows its first day.
