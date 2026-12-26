# Radiation dose behind a shield

The trapped protons and electrons leave energy in the parts of a
spacecraft. This page tells how the app estimates that dose behind an
aluminium shield. The app shows it on **Orbit › Radiation belts ›
Dose**. `spacemissionstudio radiation-dose` prints it. Code:
`engine/shielding_dose.py` and `analyses/radiation_dose.py`. Decisions:
DOSE-1 to DOSE-10.

The spectrum of the particles comes from
[Trapped radiation belts](trapped-radiation.md). The analysis changes
nothing in the run and nothing in the scenario. It is for the Earth only.

## What the dose covers

| In the dose | Not in the dose |
|---|---|
| The trapped protons, from 0.1 to 400 MeV | Solar particle events and cosmic rays |
| The trapped electrons, from 0.04 to 7 MeV, after your download of the maps | Magnetic storms |
| The X-rays that the electrons make in the shield (bremsstrahlung) | The nuclear reactions of the protons, and the neutrons that these make |
| An aluminium shield, with one thickness on all sides | Shields of other materials, and the other parts of the spacecraft |

**Without the electron maps there is no total dose.** The app then gives
the dose of the protons only, and says so. Behind a thin shield, the
electrons are most of the dose in many orbits. How to get the maps is in
[The maps](trapped-radiation.md#the-maps).

**In high and polar orbits, solar protons can add a large part.** Get
their dose from a different tool, for example SPENVIS, and add it.

Use the dose to compare orbits and shields, and to select parts early in
a project. It is not a qualification of a part. The app adds no design
margin.

## The method

The method and the tables are those of NIST's program SHIELDOSE-2. Seltzer
described it in NIST's report NISTIR 5477 (1994). The app reads the
tables. It does not contain the program.

1. **The spectrum.** The map gives the mean flux above each energy, along
   the run. Multiplied by 365.25 days, it is the fluence of one year.
   Between two energies, the logarithm of the fluence is linear in the
   energy, as in the map.
2. **The dose in a thick aluminium slab.** NIST's tables give it for
   particles of one energy that come from all directions, at each depth.
   For protons, it comes from the stopping powers and the ranges of ICRU
   Report 49. For electrons and X-rays, it comes from NIST's Monte Carlo
   program ETRAN. The app adds the doses of the energies of the spectrum.
3. **The dose in the material.** A small piece of the selected material
   is behind the shield. More tables of NIST give the ratio of its dose to the
   dose in aluminium.
4. **The shape of the shield.** One more table turns the dose in a thick
   slab into the dose at the back of a thin slab. For a solid sphere, the
   app uses NIST's relation, with the depth `z` and the dose `D` in a thick
   slab:

       D_sphere = 2 D (1 - d ln D / d ln z)

   This is the dose from all directions. NIST's program prints one half of
   it.
5. **The mission.** The dose of one year is multiplied by the length of the
   mission.

The density of the aluminium is 2.70 g/cm³. One krad is 10 Gy.

## The choices

| Choice | Values | Default | Why |
|---|---|---|---|
| **Dose in** | Silicon and ten other materials | Silicon | Electronics |
| **Shield shape** | Centre of a solid sphere, Behind a slab, Inside a thick slab | Centre of a solid sphere | It gives the most dose. The particles come from all directions through the same thickness |
| **Aluminium** | 0.05 to 100 mm | 2 mm | A usual thickness of a small spacecraft with its boxes |
| **Mission** | More than 0, and at most 100 years | 1 year | The dose of each year is the same |

The materials are aluminium, graphite, silicon, air, bone, calcium
fluoride, gallium arsenide, lithium fluoride, silicon dioxide, tissue and
water. The **Solar activity** and the **Magnetic field** of the page
select the maps, as for the flux.

**Behind a slab** is a wide plate with the electronics behind it. The
particles come through the plate only, so the dose is less than half of
that in a sphere. **Inside a thick slab** is the same, but with more
aluminium behind the electronics. It sends some electrons back.

## The accuracy

| Source of error | Size |
|---|---|
| The belt maps | About a factor of 2, and more in low orbits and at the edges of the belts |
| Solar protons and cosmic rays | Not in the dose. They always add to it |
| The other parts of the spacecraft | Not counted. They usually decrease the dose |
| Nuclear reactions of the protons, up to 40 mm | A few percent of the dose of the protons |
| The same, from 70 to 100 mm | 10 % and more |
| Trapped protons above 400 MeV, which the map does not have | About 1 % of the dose behind 40 mm in a low orbit |

NIST's tables also have an approximation of the nuclear reactions. Its
author recommends not to rely on it, so the app does not use it. The sizes
in the table come from this approximation.

## Checks

| Check | Result |
|---|---|
| The dose against NIST's own program, for silicon and water, in the three shapes, from 0.18 to 86 mm | The two slabs: 0.25 %. Sphere: 1 %, and 3 % for the X-rays |
| The same, where the last electrons stop. The dose is 10,000 times smaller there than behind a thin shield | 10 % |
| The ranges in the tables against those that NASA prints (NASA/TM-20230010640, tables 7.1-1 and 7.1-2) | 0.3 % |
| A thin shield: the dose is the fluence multiplied by the stopping power | 1 % |
| Protons that stop in a thick slab: the dose at all depths adds up to their energy | 2 % |

**One error of NIST's data file is corrected.** For ten of the eleven
materials, two tables of the X-rays were in each other's place.
NASA/TM-20230010640, section 7.1.4, describes it. The app has them in the
right places.

The tests are `tests/test_shielding_dose.py`,
`tests/test_radiation_dose.py` and `tests/gui/test_radiation_dose_view.py`.

## Not covered

- **The dose of solar particle events and cosmic rays.**
- **The shield of the real spacecraft.** The app does not trace rays
  through the 3D model to find the thickness in each direction.
- **Shields that are not aluminium.** For a light material, many projects
  use the thickness of aluminium with the same mass per area. The app does
  not do this step, because it can be wrong for electrons and X-rays.
- **Displacement damage and single events.** They need other quantities
  than the dose. The dose here is not the displacement damage dose of the
  [solar-array degradation](link-data-and-power.md#solar-array-degradation-degradation).
- **Planets other than the Earth.**
