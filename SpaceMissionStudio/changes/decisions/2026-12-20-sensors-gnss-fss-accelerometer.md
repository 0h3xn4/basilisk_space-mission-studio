## GNSS receiver, fine sun sensor, accelerometer and star tracker blinding in the loop (SEN-1 to SEN-8, 2026-12-20)

Burki asked for every idea of the 42 review ("All of them", 2026-12-18,
and 2026-12-20: no idle or future-work items). This is the sensors group:
I42-07 and I42-08. 42 is NOSA 1.3: its ideas are used, none of its code.

- **SEN-1 Schema step 17.** The three sensor kinds and
  `navigation_error.blinded_drift_deg_h` are new values a version 16
  reader refuses, so the file version steps; `_migrate_16_to_17` only
  sets the version. The drift is written only when set, so the templates
  change only on their version line.
- **SEN-2 The GNSS receiver and the fine sun sensor are SMS modules**
  (`engine.sensor_models`): Basilisk 2.12.0 has neither. They log their
  outputs at the record interval, as the other SMS modules do, and draw
  their noise from their own seed (`engine.seeds`). The GNSS fix is in
  the run's inertial frame (Earth-centred), not Earth-fixed: the run's
  other positions are in that frame, and a user can compare them
  directly. Without a fix the outputs are NaN, so a plot shows a gap.
- **SEN-3 The accelerometer is Basilisk's `imuSensor`** with only its
  accelerometer read: it already measures the acceleration that is not
  gravity at the body point, with noise, bias, saturation and
  quantization. A second module would repeat it.
- **SEN-4 The fine sun sensor ignores albedo, and needs any sunlight.**
  A fine sun sensor's narrow aperture rejects the planet's light; it
  reads in penumbra too (illumination above 1e-6, the blinding check's
  umbra). The GNSS outage is an altitude limit and an antenna zenith
  angle (90 deg by default), not a model of the GNSS constellation: the
  simplest rule that gives the outages the review asked for.
- **SEN-5 Blinding drift, not a filter.** SMS has no attitude filter, on
  purpose. While every star tracker with exclusion angles is blinded the
  navigated attitude turns away from the truth at `blinded_drift_deg_h`
  about an axis drawn at the start of the period; it is corrected at
  once on reacquisition. Simple, honest about the pointing during
  blinding, and with no new filter to tune.
- **SEN-6 Blinded is the model analyses' condition** (the same exclusion
  angles from the star tracker's mount, the bodies' angular radii, the
  Sun only outside umbra), computed in the loop. A run and its blinding
  analysis then agree.
- **SEN-7 The rate and position are untouched.** The gyros measure the
  rate; the drift is in the attitude only, and the Sun heading turns
  with it. The navigation error series include the drift.
- **SEN-8 A drift without a tracker that can be blinded is a finding**
  (`navigation.blinding_no_tracker`), not a validation error: the form's
  value can be set before the star tracker's mount, and the run is still
  valid (the drift never starts).
- The device catalogue's European countries include Switzerland (the
  Safran MS1002 accelerometer): geographic Europe, as the catalogue's
  docstring defines it.
