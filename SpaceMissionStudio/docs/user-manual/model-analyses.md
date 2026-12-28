# Analyses built on the 3D model

Put equipment on the 3D model of a spacecraft and give its stowed
configuration and materials. Then use the checks and analyses of the
model.

Template 32 shows all of them. The methods and their sources are in
[docs/models/model-analyses.md](../models/model-analyses.md) and
[docs/models/reentry.md](../models/reentry.md).

This page names the fields of the scenario file. In the app, the 3D model
editor edits all of them: the tabs **Equipment**, **Stowed**,
**Materials** and **Budget and launcher**, and the part form
([3D model](3d-model.md#equipment-stowed-configuration-materials-and-the-analyses)).
An [IDM-CIC import](idm-cic.md) brings in the parts, the stowed poses
and, from the tab **Devices found**, the sensors and actuators at their
places.

## Mount the equipment

The analyses use what the scenario already gives:

- a thruster's `r_B` and `tHat_B`;
- a coarse sun sensor's `nHat_B` and `fov_deg`;
- the boresight and beamwidth of the RF antenna.

To add what a definition does not have, give it a `mount` (for the RF
link, an `antenna_mount`). A mount holds:

- the part that the device is on;
- its position and boresight in the frame of that part;
- its field of view;
- its Sun, Earth and Moon exclusion angles;
- for a thruster, the plume half-angle.

A mount on a part moves with the part to the stowed configuration.

Equipment that has no definition in the scenario goes in the model's
`equipment` list. Examples are a payload camera, the nozzle of an orbit
thruster, a solar-cell panel, a radiator and a unit with a mass. Each
item has its kind, its mount and, if it has them, its mass, subsystem and
maturity. An IDM-CIC import puts there a thruster whose plume the model
draws as a cone
([Devices found in the model](idm-cic.md#devices-found-in-the-model)).

## Stowed configuration, materials and maturity

| Field | What it does |
|---|---|
| `model.stowed` | A part's position and rotation when stowed. The other parts stay where they are. The stowed configuration has its own mass properties, which the launcher check uses |
| A part's `material` | A material of the library (`config/materials.py`, each value with its NASA source), or one of the model's own `materials` |
| `face_properties` | The material or optical coefficients of one face |
| A part's `maturity` and `subsystem` | They select its AIAA S-120-2006 growth allowance. The maturity is one of: estimated, layout, pre-release design, released design, existing hardware, measured |

When you rename a part, the app renames every reference to it
(`rename_part`). The app refuses a reference to a part that is not
there.

## Check the design (no run)

1. Click **Model** on the navigation rail, then **Design checks** in its
   list (or **Analyses › Design Checks**).
2. Click **Check**.
   You should see these checks:
   - **Field of view obstruction**, deployed and stowed;
   - **Thruster authority (beginning and end of life)**: the torque arms
     and the authority of the thrusters;
   - **Plume impingement (geometry only)**;
   - **Mass budget**;
   - **Launcher envelope**: the stowed spacecraft in the envelope
     `model.launcher`.

   ![Design checks of template 32: two findings at the top, and the tables of the fields of view and of the thruster](../images/design_checks.png)

3. To write the record and the tables to a folder, click **Save...**.

The **Problems** panel shows the findings while you edit. On the command
line:

```
spacemissionstudio check-design my_mission.json --out design.json --tables design_tables
```

## Analyses of a run

The analyses need **Full attitude** mode.

1. Open the spacecraft's **3D model** page in the scenario tree.
2. Tick the group **Model analyses** (`model_analyses` in the file).
3. Tick the analyses that you need:

   | Check box | What it gives |
   |---|---|
   | **Sensor blinding by the Sun, Earth and Moon** | When a sensor sees a bright body |
   | **Antenna obstruction during passes** | When the model blocks the antenna |
   | **Disturbance torques (recorded in the run)** | The torques, with the wheel and magnetorquer sizing |
   | **Solar-cell shading and its power** | The shaded part of the cells, and its effect on the power budget if you choose it |
   | **Atomic oxygen and sun hours per face** | The surface exposure |
   | **Brightness from the ground** | The visual magnitude from the ground stations and your own observer sites |

4. Run the scenario.

| Where | What it shows |
|---|---|
| **Attitude › Actuator sizing** | The disturbance torques, and the momentum and sizing summary |
| **Attitude › Results** | The sensor blinding |
| **Power › Results › Array shading** | The array shading |
| **Comms › Results › Antenna obstruction** | The antenna obstruction |
| **Spacecraft model › Results** | The surface exposure and the brightness from the ground. **Save...** writes every table |
| **Results › Plots** | The series: `<sc>.disturbance.*`, `<sc>.blinding.*`, `<sc>.shading.*`, `<sc>.exposure.*`, `<site>.brightness_of_<sc>.visual_magnitude` |
| **Timeline** | The blinding, obstruction and visibility events |

On the command line:

```
spacemissionstudio model-analyses my_mission.json --out analyses.json --tables analyses_tables
```

## Re-entry casualty (preliminary)

1. Give the parts of the 3D model their materials.
2. Click **Orbit** on the navigation rail, then **Lifetime and disposal**.
3. In the group **Re-entry casualty (preliminary)**, tick
   **Population density** and type a value, if you want the risk.
4. Click **Estimate**.
   You should see the casualty area. With a population density, you also
   see the risk against 1:10,000.

Each part breaks off at 78 km, and the app follows it to the ground. The
result shows the demise-prone bound beside the reported value. It is a
preliminary estimate. It does not replace DAS, DRAMA or SESAM.

```
spacemissionstudio reentry my_mission.json --population-density 25 --out reentry.json
```

## From Python

`api.design_checks(scenario)`, `api.model_analyses(scenario, result)` and
`api.reentry(scenario, population_density_per_km2=...)`. `api.record`
changes each into its record. See [the Python API](../api.md).

---

**Next:** [Thermal analysis](thermal.md) ·
[3D model](3d-model.md)
