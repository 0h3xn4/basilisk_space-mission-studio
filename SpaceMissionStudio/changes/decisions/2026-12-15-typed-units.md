## Typed units in number fields (model editor review ME-01, slice S3, 2026-12-15)

Burki chose all of wave 1 of the model editor review (card 2026-12-15
13:41 UTC), including S3, knowing that it changes every number field of
the app.

- **UT-1 The field's suffix is its unit.** A field reads the unit it
  shows (`units.suffix`: " m", "°", " kg·m²") as its own; a typed unit is
  converted to it (`units.convert_typed`). Why: every form already puts
  its unit in the suffix (M4a, `units_into_fields`), so no form changes.
  A field without a suffix takes a number only, and says so.
- **UT-2 The value is shown in the field's unit after the edit.** `12 mm`
  becomes "0.012 m". Why: HF-14, one display unit per quantity; the file
  keeps its unit. The optional mm display for the editor (review S3) is
  left out: it is a setting and the editor is S1+S2's file.
- **UT-3 Exact factors.** Factors are fractions and pi is kept apart, so
  `3 ft` is 0.9144 (not 0.9144000000000001) and `10 RPM` is 60 °/s. Why:
  the field shows the shortest exact text of the value it holds.
- **UT-4 A unit the field cannot take is held, never dropped.** The box
  shows the text, keeps the value from before the edit and is marked as
  an error (the HF-03 and HF-04 mechanism), so Problems lists it and Run
  stays off. The message names the quantities and the units the field
  takes. While the text can still become a unit (`3 f` before `3 ft`) the
  mark waits for the end of the edit.
- **UT-5 Units are matched by quantity** (length, mass, time, angle,
  temperature, current, data), so compound units convert (`g*cm^2` to
  kg·m², `mN*m` to N·m). Temperatures with their own zero (°C, °F)
  convert only as a unit alone. A name of two letters or more is read in
  another letter case when that case names one unit only (`MM`, `KG`);
  one letter is not (`k` is not K, `t` is not T).
- **UT-6 Whole-number fields** take a converted value only when it is a
  whole number (`1.5 min` is 90000 ms; `0.5 ms` is refused, not rounded).
- **UT-7 What a held text with its own unit shows:** the box hides its
  suffix while it shows "12 kg", so it does not read "12 kg m";
  `suffix()` still gives the field's unit, and the suffix comes back when
  the text is corrected or a value is set.
- **Not changed:** files, results, `value()` of every field for numbers
  typed without a unit, `6,928` refused (HF-04).
