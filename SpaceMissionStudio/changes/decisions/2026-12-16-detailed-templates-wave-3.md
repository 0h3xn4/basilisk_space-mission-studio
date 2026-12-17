## Detailed templates, wave 3 (2026-12-16)

Wave 3 of Burki's "Enrich in place, in waves" (template detail review,
`/mnt/project-files/reviews/templates-detail-2026-12.md`, finding
TD-06). It gives the starter 23 and the imagers 26, 35 and 36 a thermal
model, after template 48 showed the detailed one.

- **Decision TD-W3-1: one platform thermal model for 23 and 26.** It is
  made by `_platform_thermal` in `scripts/_generate_templates.py`, so the
  two cannot drift apart. The bus is under MLI. A radiator node takes
  whole bus faces (-x on 23, +y and -y on 26): the radiator panel is not
  in the surface model. Each such face gets the panel's area share of
  OSR optics and MLI for the rest. The avionics (the bus load) reach the
  radiator through an 8 W/K heat pipe.

  The battery dissipates 3 W and sits on 0.15 W/K isolators, so it stays
  warm by itself. Its two heaters (12/15 and 10/12 degC) are only a
  backup and stay off in every case.
- **Decision TD-W3-2: 35 and 36 inherit 26's model.** They fly
  `build_26()`. Their camera draws 25 W, not 15, and runs about 10 K
  warmer (15 to 19 degC against 5 to 9 degC).
  `build_26(detailed=False)`, which template 48 flies, has no thermal
  section and does not change.
- **Decision TD-W3-3: a steered template's thermal numbers get 1 % or
  0.05 K on another standard library.** Those
  templates (TD-W1-6) fly attitudes that move with the library's draws.
  The temperatures follow them, and 1 % of a temperature near 0 degC
  would be millikelvin. Texts still match exactly.
- **Decision TD-W3-4: a body's ephemeris is not a spacecraft.** A thermal
  model records the Sun's and the Earth's positions. The run summary
  counted those as a second spacecraft and put the spacecraft's name in
  every card label of templates 32, 33, 34 and 48. It now leaves out
  every series named `ephemeris.*`.
