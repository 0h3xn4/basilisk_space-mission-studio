## A TLE from a run (TF-1 to TF-7, GMAT review GM-06, 2026-12-27)

- **TF-1 (a fit, not a conversion):** a TLE holds SGP4 mean elements. One
  state gives them with an error of kilometres, so the elements are fitted
  to a part of the run. The Orbit form still converts nothing to a TLE.
- **TF-2 (own least squares, not Vallado's or GMAT's):** GMAT's differential
  corrector for TLEs uses routines of *Numerical Recipes*, whose licence
  forbids their use here. The fit is NumPy's least squares on numerical
  derivatives, with the SGP4 of the `sgp4` package, which the app already
  has.
- **TF-3 (equinoctial elements):** the node and the perigee mean nothing for
  an equatorial or a circular orbit. The fit does not need them.
- **TF-4 (from one revolution to the whole part):** a fit that begins with
  the whole part can end one revolution away. The part grows four times at
  a time.
- **TF-5 (`B*` only when it shows):** below three standard errors it is
  zero, and the others are fitted again. A part shorter than 1.25 days gets
  none. In runs at 430 and 550 km, half a day gave a false `B*` and a TLE
  about 40 km away a day later, against 2 to 4 km with zero. From 1.5 days
  the fitted value was the better one wherever it showed.
- **TF-6 (the accuracy is that of the two lines):** the page reads the lines
  back and compares them with the whole run. The user sees the error of what
  they give away, also after the part fitted.
- **TF-7 (three days from the start, 99999):** three days are a usual part
  for a low orbit and show the drag. 99999 is the usual number for an object
  that has none.
