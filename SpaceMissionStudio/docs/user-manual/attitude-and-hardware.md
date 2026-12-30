# Point the spacecraft, with real sensors and actuators

Make a spacecraft point at a target, give it sensors and actuators, and
add the torques that disturb it.

**Before you start:** set **Simulation mode** to **Full attitude** on
the **General** page. In **Orbit only**, a spacecraft has a position but
no orientation, and the pages **Attitude** and **Sensors and
actuators** are not shown.

## Choose where it points

1. Open the spacecraft's **Attitude** page in the scenario tree.
2. Choose the **FSW mode**:

   | FSW mode | Code | Points |
   |---|---|---|
   | **(none – no attitude control)** | | Nowhere: the spacecraft turns freely under the torques that are on |
   | **Inertial hold** | `inertial3D` | At one fixed attitude relative to the stars |
   | **Orbit-frame (nadir) pointing** | `hillPoint` | Along the orbit frame |
   | **Velocity pointing** | `velocityPoint` | Body y along the velocity, z along the orbit normal (template **41**) |
   | **Sun pointing** | `sunSafePoint` | A body axis at the Sun |
   | **Target pointing** | `locationPointing` | A body axis (**Pointing axis**) at a ground station or a celestial body |
   | **Spin-stabilised** | `spinStabilised` | Spins about **Spin axis** and turns that axis to an inertial direction or the Sun |
   | **Momentum bias (nadir)** | `momentumBias` | **Nadir axis** at the central body, with one biased wheel along the negative orbit normal |

3. Set the settings of the mode under **Pointing parameters**.
4. Set how the spacecraft starts under **Initial attitude / body rate**.

With **Target pointing**, the run records the angle between the **Pointing
axis** and the true direction to the target
(`<name>.target_pointing.pointing_error_deg`). It is on **Results › Plots**
and on the card of the 3D view.

**Control gains (MRP feedback)** holds the gains of the controller. A
gain that you do not tick shows the value that the controller uses. It
is the Basilisk reference (K 3.5 and P 30, for a 900 kg·m² spacecraft),
scaled by the mean moment of inertia of this spacecraft. For
10 kg·m², that is K 0.039 and P 0.33. The line above the gains tells how
the app calculated them. A gain that you tick is used as you type it.

The two last modes have their own controllers, and the control gains do
not apply to them:

- **Spin-stabilised** needs thrusters or no actuators (an ideal torque).
  Spin about the axis of largest inertia. Set **Initial attitude / body
  rate** to start it spinning, or let the controller spin it up.
- **Momentum bias (nadir)** needs exactly one reaction wheel. Give the
  wheel a **Start wheel speed**: that is its bias speed. The wheel holds
  pitch. Magnetic torque rods, if you add them, steady roll and yaw and
  keep the wheel at its bias speed (Earth only).

For a spacecraft that points at the Sun and turns to a ground station
during each pass, do not choose an FSW mode. Tick
**Comms pointing: Sun-pointing, ground station when in view** on the
**Communications** page (template **19**).

## Add sensors and actuators

1. Open the spacecraft's **Sensors and actuators** page.
2. Click **Add** and choose the kind of device:

   | Kind | Devices |
   |---|---|
   | Sensors | Star tracker, IMU, coarse sun sensor, magnetometer, thermal, GNSS receiver, fine sun sensor, accelerometer |
   | Actuators | Reaction wheel, thruster, magnetic torque rod, control moment gyro |

3. To use a real device, choose it under **Start from a real device**
   in the form of the device.
   The list holds devices that you can buy.
4. Click **Apply device values**.
   You should see the numbers of that device in the form. You can also
   type your own numbers.

The run uses the **Minimum on-time** of a thruster only when you also tick
**Apply the minimum on-time**.

Without actuators, the controller's torque is applied directly (an ideal
actuator).

Control moment gyros come in sets of two or more, without other control
actuators. They follow any pointing mode with the same controller as
reaction wheels. They need a short **Dynamics step**: the run, and
**Scenario checks**, tell you the largest step that they accept.

**Choose a satellite...** under the **Spacecraft** list gives a complete
satellite of 100 to 500 kg, most of them with sensors, wheels and torque
rods ([The satellite gallery](satellite-gallery.md)).

A spacecraft from IDM-CIC brings its own devices. The import finds the
star trackers, gyros, sun sensors, magnetometers, reaction wheels and
magnetorquers by their names. It adds the ones that you tick, placed and
turned as in the model
([Devices found in the model](idm-cic.md#devices-found-in-the-model)).

### Sun sensors and reflected sunlight

Coarse sun sensors read zero in the shadow of a planet. To include the
sunlight that the Earth or Mars reflects onto them, tick
**Reflected sunlight on the sun sensors (albedo)** on the
**Environment** page. A sensor that faces the Earth can see a quarter of
the direct sunlight. This moves a Sun heading estimated from the sensors
away from the Sun (template 14, "Try changing"). The plot
`{spacecraft}.sensor.{sensor}.albedo` shows the share of each sensor.

### Sensor faults

A sun sensor, a magnetometer and a thermal sensor can have a fault
(`fault_mode`, or `measurement_fault_mode` for the thermal sensor):

- stuck at a value, or at the largest output;
- spiking;
- random.

The fault changes the reading in the results. It also reaches the
flight software where the flight software reads the sensors. These are
the Sun heading from the sun sensors, and the magnetometer of the
torque-rod momentum management. Template **47** flies two spacecraft side by side,
one with three faulty sensors. Its flight software reads the true
state, so there the faults change the readings only.

## Unload the wheels

The momentum of the wheels slowly increases. Two groups on the
**Attitude** page unload them. Use one or the
other, not both:

| Group | How | Template |
|---|---|---|
| **Momentum dumping (RW desaturation via thrusters)** | Thruster pulses | **12** |
| **Magnetic momentum management (RW desaturation via torque rods)** | Torque rods against the Earth's magnetic field | **13** |

## Add disturbances

| Disturbance | Where | Template |
|---|---|---|
| **Enable gravity gradient torque** | **Mass and drag** page | **10** |
| **Surface facets (attitude-dependent drag / SRP)**: drag and solar pressure that depend on the attitude and can turn the spacecraft | **Mass and drag** page. A 3D model of the spacecraft can make them, with its mass properties ([`model`](command-line.md#3d-models)) | **21** |
| **Flexible solar arrays** that swing when the spacecraft turns | **Power** page | **27** |
| **Propellant slosh**: liquid in a tank that moves as a spring-mass or a pendulum and pushes back on the body | **Power** page, under **Propellant slosh** | none yet |
| **Arms and booms**: segments that turn or slide during the run and push back on the body | **Mass and drag** page, under **Arms and booms** | none yet |

## Make the navigation imperfect

By default, the flight software gets the true state.

1. On the **Navigation** page, tick
   **Navigation error (what the flight software is told)**.
2. Set the errors: a bounded random-walk error on the attitude, the
   rate, the Sun heading, the position and the velocity.

Template **41** shows how far the errors turn the spacecraft. A rate
error turns it more than an attitude error of the same size.

## Choose a controller and test it

The pointing mode says where to point. The controller says how to get
there. As an example, limit the turn rate of a spacecraft:

1. Open template **07**, or a scenario of your own with an **FSW mode**
   and reaction wheels.
2. Go to **Attitude › Attitude**. In the group **Controller**, pick
   **Steering law (MRP) with a rate servo**.
3. Under **Steering law**, tick **Largest rate** and type `0.3` deg/s.
4. Go to **Attitude › Controller test** and set **Turn** to `110` deg.
5. **MRP feedback** is ticked, to compare with. Click **Run the test**.

The chart shows the attitude error of both. The table shows the price of
the limit: the steering law turns more slowly and settles later, and it
asks the wheels for less torque. To take a controller from the table, pick
its row and click **Use this controller**.

The other controllers have their default values. Tune one before you
decide between two. Template **57** has this controller.

## Design a controller of your own

As an example, damp a flexible part and see what it costs:

1. In the group **Controller**, pick **Your own design**. The gains start
   as those of the controller before it.
2. Set **Frequency** to `0.005` Hz and **Damping** to `0.7`. Click **Calculate
   the gains**.
3. Click **Add filter**. In the new row, pick `notch` and type the
   frequency of the flexible part, for example `0.1` Hz.
4. Read **What your design gives**. You should see a phase margin above
   30 deg about each axis, and no warning.
5. Go to **Attitude › Controller test** and click **Run the test**.

You can also paste a gain matrix or a state space from MATLAB or Python:
pick it as the **Law**. The Controller test flies your law in the whole
simulation. The numbers in the form are only for small turns.

## Write a control law in C

1. Save the scenario. On **Attitude › Controller test**, click **Control
   law in C...**.
2. Click **Create Starter Files**, go on to the review, and click
   **Create**.
3. Click **Run the test**. The starter flies about as your controller does.
4. Open `control_law/control_law.c`, make each value of `KD` twice as
   large, and save the file.
5. Click **Run the test** again. You should see less overshoot.

## Templates to learn from

| Template | What it shows |
|---|---|
| 06 | Ideal pointing |
| 07 | The same with real hardware |
| 11 | Thrusters |
| 14 | The Sun direction from sun sensors |
| 15 | Pointing at the Moon |
| 57 | A steering law that limits the turn rate |
| 41 | Velocity pointing, a magnetometer and navigation errors |
| 47 | Sensor faults |

**More detail:** User Manual chapter 12,
[Navigation error](../../USER_MANUAL.md#navigation-error),
[Choosing and testing a controller](../../USER_MANUAL.md#choosing-and-testing-a-controller),
[Designing your own controller](../../USER_MANUAL.md#designing-your-own-controller),
[Writing your own control law in C](../../USER_MANUAL.md#writing-your-own-control-law-in-c) and
[Flexible solar arrays](../../USER_MANUAL.md#flexible-solar-arrays).

---

**Next:** [Power, link and data](power-link-and-data.md) ·
[Flight software and SIL](flight-software-and-sil.md)
