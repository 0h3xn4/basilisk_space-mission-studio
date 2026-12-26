## Template detail follow-ups (2026-12-25)

Follow-up FU-TD of the December 2026 template detail review (wave 2 left
these for later). The work ran under the owner's standing permission
(2026-12-13).

### TD-F-1: template 03's budget asks for 15 years and the graveyard orbit

The budget's defaults (5 years, an uncontrolled re-entry) do not fit a
geostationary satellite: the re-entry alone cost 1481 m/s. Fifteen years is
a usual comsat life, and AD10 Sec. 6.3.1.3 gives the GEO disposal. The tank
capacity stays 0, the budget's own total, so the page shows what 15 years
need rather than a shortfall against the 50 kg the 45-day run carries.

### TD-F-2: template 03's equipment list is held by its 3D model

Each item has `mass_in_model` on: the stock model already carries the
500 kg, so the list adds no mass and the run does not change. The list
sums to the dry mass, so the two agree.

### TD-F-3: the claim on template 03's budget says "about"

The run has 4 east-west and 2 north-south burns in 45 days, so Earth
orientation data move the budget by 1 %: 546 m/s and 143 kg with them,
552 m/s and 145 kg without (the tests have none). The description says
about 550 m/s and 145 kg, and the test allows both.

### TD-F-4: 43's mounts are equipment of the model, not a new sensor

Template 43 is uncontrolled and has no sensors. Its magnetometer head and
camera aperture are mounted as model equipment without mass (the parts
hold it), so the run and its lesson on mass properties stay as they were.

### TD-F-5: template 32's exclusion angles are in the generator

Decision SKY-8 set the star tracker's exclusion angles and the blinding
analysis in the template file only. The generator now writes them, so
template 32 can be generated again without losing them.
The same holds for its description: SKY-8 named the blinding and the Sky
View only in the template file, and the generator now writes that text.
