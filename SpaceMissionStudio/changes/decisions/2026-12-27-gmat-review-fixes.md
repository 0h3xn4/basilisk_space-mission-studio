## Fixes from the second GMAT review (GMF-1 to GMF-5, 2026-12-27)

The second review of GMAT found five small problems in this app.

- **GMF-1 (drag without an atmosphere is a pre-run warning, not a schema
  error):** the rule is `drag.no_atmosphere`. `load_scenario` refuses what
  the schema refuses, so an error there would stop a saved scenario from
  opening. The exit status of `validate` stays 0, as for the other setups
  that a run refuses (`space_weather.unreadable`).
- **GMF-2 (own code for the division by a root):** `_deflate` in
  `engine/jacchia_roberts.py` followed GMAT's `deflate_polynomial`, whose
  comment names *Numerical Recipes in C*. `_without_root` is written from the
  definition of the quotient. It does the same additions in the same order:
  20,000 random cases gave the same bits before and after.
- **GMF-3 to GMF-5 (documentation only):** the constants page, the OEM
  versions that GMAT reads, and relativity and tides in the known
  limitations. GMAT itself was not run for GMF-4.
