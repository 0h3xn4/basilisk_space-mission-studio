# Flight software in C for @SPACECRAFT@

This is a complete attitude flight software. It reads the sensors of the
spacecraft, estimates its attitude, chooses a mode, and commands the
reaction wheels and the magnetic torque rods. SpaceMissionStudio wrote it
for your spacecraft. From now on the files are yours: change what you like.

It is a simple, readable example for simulation. It is not qualified flight
software: test and review it for any other use.

## Build it and fly it

1. Open **Software › Firmware** in SpaceMissionStudio and press **Build**.
2. Press **Fly in SIL Mode...** and start the run. The simulation then
   flies with the commands of this code.
3. Look at the values that the code sends, such as `mode`, in **Software ›
   SIL runs** on the tab **Residuals**, under **Flight software**.
4. Change a value in `mission_config.h`, build again, and compare.

## Where to start reading

Read the files in this order:

| File | What it does |
| --- | --- |
| `flight_software.c` | One step from the sensors to the commands. Start here. |
| `mode_manager.c` | The modes, and when one goes over to another. |
| `mission_config.h` | The values that you can change, with their units. |
| `spacecraft.h` | What the sensors give and what the actuators take. |
| `attitude_estimator.c` | The attitude and the gyro bias: a Kalman filter. |
| `sun_vector.c` | The direction of the Sun from the Sun sensors. |
| `guidance.c` | Where the body should point. |
| `control.c` | The torque to get there, for the wheels and the rods. |
| `vector_math.c` | Vectors, matrices and quaternions. |
| `fsw_adapter.c` | The connection to the simulation. |

Only `fsw_adapter.c` knows the simulation. The other files are plain C11
without dynamic memory, so you can move them to a flight computer and write
drivers in the place of the adapter.

## The modes

| Mode | Number | Sensors | What it does |
| --- | --- | --- | --- |
| DETUMBLE | 0 | gyro, magnetometer | The torque rods stop the turn after the separation. |
| SAFE | 1 | gyro, Sun sensors | The solar cells turn to the Sun. In eclipse the body keeps still. |
| EARTH | 2 | star tracker, gyro, GNSS | The body points at the Earth. |

- The software starts in DETUMBLE and goes on to SAFE when the body turns
  slowly.
- Only the command `set_mode` goes on to EARTH: `set_mode` with the number
  2. Add it under **Software › SIL criteria**.
- It goes back to SAFE by itself without a star tracker or a position, and
  back to DETUMBLE when the body turns too fast.

## Things to try

- Make the turns faster: raise `SLEW_RATE_MAX_RAD_S` in `mission_config.h`.
- Point another side at the Earth: change `EARTH_AXIS`.
- Let the star tracker fail: add a fault on its signal under
  **Software › SIL criteria**, and watch the code go to SAFE.
- Add a mode: give it a name in `mode_manager.h`, a target in
  `find_target()` in `flight_software.c`, and a command to reach it.

## Good to know

- A quaternion has its vector first and its scalar last, and turns inertial
  into body components (Markley and Crassidis, 2014).
- The position comes from the simulation's navigation, which stands for a
  GNSS receiver. It has the navigation error that you set for the spacecraft.
- The simulation compares the run with the flight software of the app. This
  code points in its own way, so the differences are not errors. Use the
  pointing error and your own criteria. The pointing error is measured
  against the **FSW mode** of the spacecraft in the app. Choose
  **Orbit-frame (nadir) pointing** there to compare it with EARTH.
- The Sun direction is only as good as the Sun sensors. Give each side of
  the body one that sees at least 120 degrees.
- The code commands the rods in the same step in which it reads the
  magnetometer. On a real spacecraft the rods disturb the magnetometer, so
  the two have to take turns.
- `fsw_adapter.c` names the sensors of the spacecraft. When you remove or
  rename one in the app, let the app write the files again into an empty
  folder, and copy the new `fsw_adapter.c` over.

## Sources

- F. L. Markley and J. L. Crassidis, *Fundamentals of Spacecraft Attitude
  Determination and Control*, Springer, 2014: quaternions, the attitude
  filter, the wheels and the momentum unloading.
- E. J. Lefferts, F. L. Markley and M. D. Shuster, "Kalman Filtering for
  Spacecraft Attitude Estimation", Journal of Guidance, Control, and
  Dynamics 5(5), 1982.
- R. L. Farrenkopf, "Analytic Steady-State Accuracy Solutions for Two
  Common Spacecraft Attitude Estimators", Journal of Guidance and Control
  1(4), 1978: the gyro noise.
- S. W. Shepperd, "Quaternion from Rotation Matrix", Journal of Guidance
  and Control 1(3), 1978.
- B. Wie, *Space Vehicle Dynamics and Control*, 2nd edition, AIAA, 2008:
  the turn with a limited rate.
- G. Avanzini and F. Giulietti, "Magnetic Detumbling of a Rigid
  Spacecraft", Journal of Guidance, Control, and Dynamics 35(4), 2012.

The code is written from these equations. No code of theirs is in it.

## Your rights, and the limits

The files in this folder are yours to use as you like, without conditions
and without any warranty. The header files that the app adds to each build
come from Basilisk and have its own licence (ISC).

The code runs on your computer with your rights. The app isolates the
process and limits its memory, but it does not stop the code from reading
or writing your files. Build only code that you trust.
