# Space basics

The ideas that you need to read the results of the app, in plain words.
You need no mathematics. If you know orbits, go to
[Start here](start-here.md).

The example on this page is template 22: one satellite of 150 kg, 550 km
above the ground, for one day.

![One orbit: the satellite flies around the Earth, is in eclipse in the shadow of the Earth, and makes a pass above a ground station](images/orbit_basics.svg)

## The orbit

A satellite falls around the Earth all the time. It moves so fast that it
never comes down. The path that it follows is its **orbit**.

| Term | Plain meaning | Template 22 |
|---|---|---|
| **Altitude** | The height above the ground | 550 km |
| **Period** | The time for one turn around the Earth | About 96 min, so 15 turns each day |
| **Speed** | A lower orbit is faster | About 7.6 km/s |
| **Inclination** | The angle between the orbit and the equator. At 0° the satellite stays above the equator. At 90° it flies over the poles. | 97.6° |
| **Eccentricity** | The shape: 0 is a circle, more is an ellipse | 0 |
| **Epoch** | The date and time when the scenario starts, in UTC | 2030-01-01, 08:30 |

Some orbits have names:

| Name | What it is | Used for |
|---|---|---|
| **LEO** (low Earth orbit) | Below about 2000 km | Images of the Earth, science, many small satellites |
| **SSO** (Sun-synchronous orbit) | A LEO that crosses each latitude at the same local solar time | Images with the same light each day |
| **GEO** (geostationary orbit) | 35 786 km above the equator. The satellite stays above one point. | Television, weather |

## What changes an orbit

A simple orbit never changes. A real one does. These effects are
**perturbations**, and you can turn each one on or off:

- **The shape of the Earth.** The Earth is wider at the equator, so the
  plane of the orbit turns slowly.
- **Drag.** Above 500 km there is still a little air. It makes the
  satellite come down over the years. It is stronger when the Sun is
  active.
- **The Sun and the Moon.** Their gravity pulls on the satellite.
- **Solar radiation pressure.** Sunlight pushes on the satellite, very
  weakly.

## Passes and eclipses

A **ground station** is an antenna on the ground. It can speak to the
satellite only while the satellite is above its horizon. This time is a
**pass**. In template 22, the first pass over Berlin takes 8 min, and
there are four passes in the day.

An **eclipse** is the time in the shadow of the Earth. The solar panels
give no power then, so the battery must supply the satellite. In template
22, each eclipse takes about 35 min.

The **Timeline** (`Ctrl+6`) shows the passes and the eclipses of a run.

## Burns and delta-V

To change an orbit, a satellite fires a thruster. This is a **burn** or a
**maneuver**. **Delta-V** is the change of speed that the burn gives, in
m/s. It is the price of each maneuver. The delta-V of all the maneuvers
sets how much propellant the satellite needs.

## Attitude

The orbit tells where the satellite is. The **attitude** tells in which
direction it points. A camera must point to the ground, a solar panel to
the Sun, an antenna to the station.

| Part | What it does |
|---|---|
| **Sensors** (star tracker, sun sensor, gyro, magnetometer) | Measure the attitude |
| **Actuators** (reaction wheels, torque rods, thrusters) | Turn the satellite |
| **Flight software** | Reads the sensors and commands the actuators |

The app has two modes. **Orbit only** calculates where each satellite is.
It is fast. **Full attitude** also calculates where it points. Start with
**Orbit only**.

## Power, radio and heat

- **Power budget:** the energy from the solar panels against the energy
  that the equipment uses. The battery bridges each eclipse.
- **Link budget:** is the radio signal strong enough? The answer is the
  **link margin** in dB. A margin above zero means that the link works.
- **Thermal analysis:** do the parts stay between their lowest and
  highest temperatures, in the Sun and in the shadow?

## How sure is a result?

Real values are never exact: the mass, the air density and the first
orbit all have errors. A **Monte Carlo** batch runs the same mission many
times with small random changes. It shows how much the results spread.

## Try it

[Run a template](user-manual/run-a-template.md) shows each of these ideas
in template 22, in a few minutes. The [glossary](glossary.md) gives the
exact meaning of each term.

---

**Next:** [Start here](start-here.md) ·
[Run a template](user-manual/run-a-template.md) ·
[Glossary](glossary.md)
