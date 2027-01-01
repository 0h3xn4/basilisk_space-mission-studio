# Write your flight software in C

The app can write a complete attitude flight software in C for your
spacecraft. You read it, change it, build it and fly it in the
simulation. The code reads the sensors and commands the wheels and the
torque rods, as the software on a satellite does:

- an attitude filter joins the star tracker and the gyro;
- the torque rods stop the tumble after the separation;
- a safe mode turns the solar cells to the Sun;
- on your command, the satellite points at the Earth;
- without the star tracker, it goes back to the safe mode by itself.

It is a simple, readable example for simulation. It is not qualified
flight software ([disclaimer](../disclaimer.md)).

**Before you start:** you need a C compiler.
The app finds one by itself, and **Settings › Firmware** shows it
([Test your own firmware](firmware-in-the-loop.md) has the details).

## Fly template 58

1. On **Home**, open **58 - Your own flight software in C**.
2. Save the scenario in an empty folder (`Ctrl+S`).
   The C files go next to it.
3. Click **Software** on the navigation rail, then **Firmware** in its
   list.
4. On the tab **Source**, click **Create Starter Files**.
5. Click **Complete Flight Software in C** in its menu.
   You should see 17 files in the list, without the `README.md`.
6. Click **Build**.
   The badge changes to **Built**.
7. Click **Fly in SIL Mode...**.
   The page **Run › Run** opens with your program chosen.
8. Click **Run**.
   At the end, **Software › SIL runs** opens with the result.

![Software › Firmware for template 58: the project with its C files, built, and the buttons Build and Fly in SIL Mode](../images/flight_software_in_c_source.png)

The satellite starts with a turn of 2.7 deg/s. This is what the code
does:

| Time | Mode | What you see |
|---|---|---|
| 0 min | DETUMBLE (0) | The torque rods brake the turn |
| 39 min | SAFE (1) | The wheels turn the solar cells to the Sun, to within 6 deg |
| 60 min | EARTH (2) | By your command. 10 min later it points at the Earth to better than 0.1 deg |
| 91 min | SAFE (1) | The star tracker failed at 90 min. The gyro carries the attitude for 60 s, then the code goes to safe mode |
| 120 min | EARTH (2) | By your command, with the star tracker back |

To see it, stay on **Software › SIL runs**, open the tab **Residuals**
and look in the group **Flight software**.
**Debug value mode** is the mode, and **Debug value target_error_deg**
is the angle to its target. The tab **Commands and events** of the
page lists each change of the mode with its reason. **Results** shows the
satellite itself, as after each run.

![Software › SIL runs for template 58: the three criteria passed, and on the tab Residuals the mode of the C code over the run](../images/flight_software_in_c_run.png)

The app compares each command with its own flight software. Your code
points in its own way, so these differences are not errors. Judge it by
the pass or fail criteria.

A normal **Run** of this template uses the app's flight software, not
the C code.

## Change the code

The files are yours. Open the folder **flight-software-c** in your editor
and start with `flight_software.c`. It is one step from the sensors to
the commands. The `README.md` in the folder tells what each file does.

1. In `mission_config.h`, set `SLEW_RATE_MAX_RAD_S` to `0.0105`.
   This is 0.6 deg/s, twice the value before.
2. In the app, click **Build**, then **Fly in SIL Mode...** and **Run**.
   The turn to the Earth now takes 5 min, not 10. The wheels run up to
   120 RPM, not 62.

More to try:

- Set `DETUMBLE_END_RAD_S` to `0.01745`. The detumble ends after 21 min.
  The wheels take the rest of the turn and run up to 360 RPM.
- Point another side at the Earth with `EARTH_AXIS`.
- Add a mode of your own. `README.md` says where.

**To send a value of your own to these plots,** call
`fsw_debug("name", value)` in `fsw_adapter.c`.

## Use it for your own spacecraft

All of this also works in a new scenario.

1. Give the spacecraft its hardware in **Scenario › Spacecraft ›
   Sensors and actuators**
   ([Attitude and hardware](attitude-and-hardware.md)):

   | Needed | Useful |
   |---|---|
   | A star tracker | Sun sensors, one on each side, each with a **Field of view (full)** of 120 deg or more |
   | An IMU | A magnetometer |
   | Three reaction wheels or more | Three magnetic torque rods |

2. On its section **Attitude**, set **FSW mode** to **Orbit-frame
   (nadir) pointing**.
   The app then measures your pointing error against the Earth.
3. If it has torque rods, tick **Magnetic momentum management** there.
   Without it, the code cannot command the rods.
4. Save the scenario.
5. In **Software › Firmware**, click **New Firmware Test...**.
6. Choose **complete flight software in C** of your spacecraft, then
   click **Next**.
   If it is not in the list, choose **Attitude flight software**. The
   line below then tells what is missing.
7. Type a name for the folder and click **Create Starter Files**.
8. Click **Next** two times, then **Create**.
9. Click **Build**, then **Fly in SIL Mode...** and **Run**.

The app fills `mission_config.h` with values for your spacecraft. They
are the axis of the solar cells, the noise of its sensors and the gain of
the detumble. The largest turn rate is one that its wheels can do.

## Give it commands, faults and criteria

**Software › SIL criteria** holds what a run tests. For template 58 these
are:

![Software › SIL criteria for template 58: three criteria, the fault of the star tracker and the two commands set_mode](../images/flight_software_in_c_criteria.png)

1. To command a mode, click **Add command**. Type the time, `set_mode`
   and the number of the mode: 0 is DETUMBLE, 1 is SAFE, 2 is EARTH.
   The code refuses a mode that it cannot do, and tells why.
2. To let a sensor fail, click **Add fault**. Choose `dropped`, and type
   the name of its signal, such as `st_1_sensorOutMsg` for the star
   tracker `st-1`.
3. To judge the run, click **Add criterion**. For example, `max_abs` of
   `pointing_error_deg` is at most 0.1 deg from 4500 s to 5400 s.
4. Click **Apply**.

## What your program can read

`fsw_adapter.h` holds each message. The app adds the file to each build.

| Sensor | Name of its message | What is in it |
|---|---|---|
| Star tracker `st-1` | `st_1_sensorOutMsg` | `qInrtl2Case`: the attitude, as a quaternion with the scalar first |
| IMU `imu-1` | `imu_1_sensorOutMsg` | `AngVelPlatform` [rad/s] |
| Sun sensor `css-1` | `css_1_cssDataOutMsg` | `OutputData`: 1 when the Sun is straight ahead. `fsw_adapter_css_1_cssDataOutMsg_nHat_B` is where it looks |
| Magnetometer `mag-1` | `mag_1_tamDataOutMsg` | `tam_S` [T] |
| Navigation | `simpleNav_transOutMsg` | `r_BN_N` [m], `v_BN_N` [m/s]: stands for a GNSS receiver |

Each message has a flag in `fsw_adapter_inputs_written`. It is 0 when the
sensor gave nothing in this step.

The program of an [export](flight-software-and-sil.md#export-the-flight-software)
does not get the sensors: it is the app's own flight software, which
reads the navigation. The starters of an export do not get them either.

## Limits

- The position comes from the simulation's navigation with its error, not
  from a model of a GNSS receiver in the code.
- The code reads the magnetometer in the step in which it commands the
  rods. On a real satellite the rods disturb it, so the two take turns.
- The code knows one rate for all its parts: the step of the flight
  software.
- Your code runs on your computer with your rights. Build only code that
  you trust.

The equations and their sources are in
[the flight software in C](../models/flight-software-and-navigation.md#a-complete-flight-software-in-c).

---

**Next:** [Flight software and SIL](flight-software-and-sil.md) ·
[Test your own firmware](firmware-in-the-loop.md)
