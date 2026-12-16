## A detailed thermal example, template 48 (2026-12-16)

Burki asked on 2026-12-16 for a thermal example with more nodes, better
fidelity and accuracy, and chose "Richer model, today's solver" on the
decision card: a new template of about 40 nodes, with no change to the
thermal solver or the file format, and no change to the results of the
other templates. The model is built by `scripts/_template_detailed_thermal.py`,
called by `scripts/_generate_templates.py` (`build_48_eo_detailed_thermal`).

- **DT-1. Template 48 is template 26's Earth-observation microsatellite
  (550 km, Sun-synchronous, nadir pointing) with its own 3D model and a
  39-node thermal model.** Each unit inside the bus is a part of the
  model (not visible, not in the surface model) and a node of its own;
  the six bus panels are nodes without parts, so their faces carry the
  sunlight. **Why:** a detailed thermal model is built on the 3D model
  the run flies, as template 33's is, so the run's orientation and
  eclipses drive it.
- **DT-2. The conductors come from sourced coefficients:** a filled
  (`library.FILLED_JOINT_W_M2_K`) or bare (`BARE_JOINT_W_M2_K`) bolted
  joint over each unit's mounting area, the panels' edges and the
  focal plane's copper strap as material conductors, the battery on
  isolators (0.2 W/K) and the mirrors and tank on flexures and tabs.
  Aluminium 6061-T6 uses NIST's fits (trc.nist.gov/cryogenics): its
  specific heat as a table, its conductivity as a constant (151.3 W/m/K
  at 0 degC). **Why:** a table of conductivity per conductor made each
  step rebuild the conductance matrix and the Solve took over 10 minutes;
  from 0 to 30 degC the fit rises by under 3 % (151.3 to 155.7 W/m/K).
- **DT-3. The radiation inside the bus is a grey-body estimate:** each
  unit exchanges with the panels it does not sit on in proportion to
  their areas (effective emissivity of the unit's and the panels'
  0.88), and the panels with each other by area; exchanges under
  0.012 m^2 are dropped and the rest scaled to keep the total. **Why:**
  the thermal model computes no view factors inside the bus; the
  builder's docstring calls it an estimate, and a ray-traced exchange is
  the thermal review's slice R8.
- **DT-4. Two thermostatic heaters only (the battery strings, on at
  3 degC, off at 6 degC); the mirror, focal plane, tank, lines and
  thruster valve heaters are constant dissipations ("control heaters").**
  **Why:** with nine thermostats next to tightly coupled nodes, the heaters
  cycled, the orbit-periodic start did not converge in 100 orbits, the
  half-step check was about 3 K and the heater sizing took over 15
  minutes. Real heaters of this kind are proportional controllers that
  hold a near-constant mean power, which a constant dissipation stands
  for.
- **DT-5. The radiators are flush panels on their faces (`_flush_panel`),
  not the stock radiator that stands 2 mm off.** **Why:** standing off,
  the radiator's inner face was exposed to space, which doubled its
  radiating area.
- **DT-6. End of life is a case of its own, made with case overrides:**
  the radiators' white paint becomes its UV-aged entry
  (`white_paint_a276_uv_1036esh`), the MLI's outer layer
  `kapton_al_siox_1mil_uv_2400esh`. **Why:** the begin- and end-of-life
  hot cases side by side show what ageing does (about 8 K on every unit).
