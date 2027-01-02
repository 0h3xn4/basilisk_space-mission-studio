# Test your own firmware

Test the C code of a device against a model of that device, next to the
simulation (firmware in the loop). The first device is the reaction
wheel. The app builds your code, runs it in its own process and judges
it with test cases. It also flies the scenario with your code on the
spacecraft's wheels.

## Before you start

- A scenario with a spacecraft that has reaction wheels, saved to a file.
- A C compiler. The app finds one by itself; **Settings › Firmware**
  shows which. The `.deb` and the Windows setup program bring their own,
  zig. Its first use takes about 40 s, as zig builds its C library once.
- Your code runs on your computer with your rights. The app limits its
  memory and processor time and gives it a clean environment. It does
  not stop the code from reading or writing your files. Build only code
  that you trust.

## Create a firmware test

1. Click **Software** on the navigation rail, then **Firmware**.
2. Click **New Firmware Test...**.
3. Choose what to test: one wheel, all wheels, the attitude flight
   software, or only its control law
   ([Writing your own control law in C](../../USER_MANUAL.md#writing-your-own-control-law-in-c)).
   The attitude flight software can start empty or complete
   ([Write your flight software in C](flight-software-in-c.md)).
4. Choose your folder.
   Or click **Create Starter Files** for files that build as they are.
   A file that is already there is kept.
5. Name your entry functions, include folders and defines.
   Click **Next**.
6. Read the review and the trust text, then click **Create**.
   You should see the project in the list. The scenario is unsaved.
   **Edit › Undo** takes the project back.

## Change a project

1. Pick the project in the list, then click the **Setup** tab.
2. Change what you need. The tab holds the source and build settings,
   the bus, the plant values and the project's own test cases.
3. Click a case to see its criteria, faults, profile and dispersions
   below it. Each list has its own **Add** and **Remove** buttons.
4. Click **Apply**.
   You should see "Applied." under the tab. The scenario is unsaved.
   **Edit › Undo** takes the change back.

A value that the app refuses is named under the tab with its place,
and the scenario does not change. **Revert** shows the scenario's
values again. A blank plant value is the default.

A project without cases of its own runs the standard cases. Click
**Copy the standard cases** to make them the project's own and change
them. The copied cases are the same as before until you change one.

## Build and run the tests

1. Pick the project in the list.
2. Click **Build Firmware** (`Ctrl+B`).
   You should see the compiler, the flags and each warning on the
   **Build** tab.
3. Click **Run Firmware Tests** (`Ctrl+Shift+B`).
   It builds again first when a source file changed. The **Tests** tab
   fills as each case ends.
4. Read the **Report** tab: the verdicts, the plots and the program's
   output.
5. Click **Export Evidence...** and choose a folder.
   You should see `fil_report.json`, `fil_report.html` and a CSV file
   per case there.

![Software › Firmware after Run Firmware Tests: the wheel project passed its 15 cases, and the Report tab shows the summary, the verdicts and the plot of RW-02, the torque step](../images/firmware_page.png)

### How long it takes

Measured with the reference firmware on a 4-core Intel Xeon at 2.1 GHz
with Linux (slice FIL-25, 2026-12-25):

| Step | GCC 13 | zig 0.17.1 |
|---|---|---|
| The first build | 0.7 s | 38 s: zig builds its C library once |
| A build after a change | under 1 s | 0.4 s |
| A build that is reused | 0.2 s | 0.6 s |
| The 15 standard bench cases | 6.8 s | 6.6 s |
| One step of your code: median, 99th percentile | 0.13 µs, 0.34 µs | 0.08 µs, 0.39 µs |

The step time is your computer's, not the device's. Your own code takes
longer when it does more each step.

## The wheel's interface

Each device step, your code gets the inputs and sets the outputs. The
starter files hold the header with every field and its unit.

| Inputs | Outputs |
|---|---|
| `time_ns`, `cmd_mode` (0 idle, 1 torque, 2 speed), `cmd_seq`, `cmd_torque_Nm`, `cmd_speed_rad_s` | `drive_mode` (0 off, 1 current, 2 voltage) |
| `speed_meas_rad_s`, `encoder_count`, `current_meas_A` | `current_cmd_A`, `voltage_cmd_V` |
| `bus_voltage_V`, `temperature_degC` | `status_flags` |

`cmd_seq` counts up with each new command. Stop the wheel when it stays
the same for too long (case RW-10).

## The torque rods' interface

A spacecraft with one to three torque rods can also test the code that
drives them. One firmware drives all the rods; each per-rod field is an
array of three, and `num_rods` says how many are fitted.

| Inputs | Outputs |
|---|---|
| `time_ns`, `cmd_seq`, `dipole_cmd_Am2[3]` | `drive_mode` (0 off, 1 PWM, 2 coil current) |
| `field_meas_T[3]`, `coil_current_meas_A[3]` | `duty[3]`, `polarity[3]`, `current_cmd_A[3]` |
| `bus_voltage_V`, `temperature_degC` | `status_flags` |

The plant averages the PWM: each coil sees polarity times duty times
the bus voltage. The coil's resistance rises by 0.393 % per kelvin, so
hot rods carry less current for the same duty. Basilisk's
`MtbEffector` turns each rod's dipole into the torque in the field.

Set the coil in the project's `plant`: `coil_resistance_ohm`,
`coil_inductance_H`, `current_max_A`, `bus_voltage_V` and the others.
`dipole_per_amp_Am2_per_A` left at 0 gives each rod its largest dipole
at 80 % of the current limit.

The standard cases are MTB-01 to MTB-09. They check power on, a dipole
step, the polarity and the torque's sign, and three rods on a sine.
They also check saturation, a bus drop, hot rods, a lost command and the
step time. A limit with the scale `dipole_max` is a fraction of the
named rod's largest dipole.

The fault cases MTB-10 to MTB-12 open rod 1's coil for half a second
and bias rod 0's current sensor. The last flips a bit of a dipole
command. Your
code should flag the open coil (status bit 5) and keep each rod within
its limits. A case of your own can use the rods' faults: `coil_open`
and `current_bias` (with an optional `unit`, the rod), `magnetometer_off`,
`magnetometer_stuck` and `bit_flip`. The coil's values can be spread
over many runs, as for the wheel.

## The thrusters' interface

A spacecraft with one to eight thrusters can test the code that drives
their valves. One firmware drives all the valves; each per-thruster
field is an array of eight, and `num_thrusters` says how many are
fitted.

| Inputs | Outputs |
|---|---|
| `time_ns`, `cmd_seq`, `on_time_cmd_s[8]` | `open_at_ns[8]`, `close_at_ns[8]` |
| `valve_state[8]` (each valve's position switch), `bus_voltage_V` | `status_flags` |

Each step, your code says when each valve's driver opens and closes,
in nanoseconds from the step's start. A time at or past the step's end
is no edge: `FIL_THR_NEVER` keeps the driver open into the next step.

The valve opens 5 ms after its driver and shuts 2 ms after it.
Basilisk's `thrusterDynamicEffector` then ramps the thrust: 2 ms up and
3 ms down, by default. A driver opened for only the on-time thus gives
about 5 % too little impulse on a 50 ms pulse. A pulse shorter than the open
delay never opens the valve. Below 20 V on the bus, no valve opens.

Set the valve in the project's `plant`: `open_delay_s`, `close_delay_s`,
`on_ramp_s`, `off_ramp_s`, `min_on_time_s`, `pull_in_voltage_V`,
`bus_voltage_V` and `tick_s`. The tick is the valve timer's step, 0.5 ms
by default. The device period must be a whole number of ticks.

The standard cases are THR-01 to THR-08. They check a pulse train's
impulse and on-times under the minimum. They also check on-times longer
than the period, steady firing, two thrusters at once, a lost command,
a bus drop and the step time. An impulse is judged against the impulse
the commands asked. An on-time with the scale `period` is a fraction of
the device period.

The fault cases THR-09 to THR-11 stick one valve shut or open and flip
a bit of an on-time. Your code should flag a stuck valve (status bit 3)
from its position switch. A case of your own can use the thrusters'
faults: `valve_stuck_closed` and `valve_stuck_open` (with an optional
`unit`, the thruster), and `bit_flip`.

## The Sun sensors' interface

A spacecraft with one to eight coarse Sun sensor cells can test the
code that turns their currents into the Sun's direction. One firmware
reads all the cells. The configuration gives each cell's normal, its
field of view and the current in full Sun.

| Inputs | Outputs |
|---|---|
| `time_ns`, `cell_current_A[8]` | `sun_vector_B[3]` (a unit vector), `valid`, `cells_used` |
| | `status_flags` |

The bench has no spacecraft. It turns the body at the rate a case sets
and moves the Sun and the shadow as the case says. Each cell is
Basilisk's `coarseSunSensor`, with its noise from the scenario. Basilisk's
`cssWlsEst` reads the same cells, and the report plots both errors. A
cell below 2 % of full Sun counts as dark for `cssWlsEst`.

Set the cells in the project's `plant`: `full_sun_current_A` (1 mA by
default) and `noise_scale`, which multiplies each cell's noise. A Monte
Carlo case can spread `noise_scale`.

The standard cases are CSS-01 to CSS-05. They check the Sun along each
axis, a slow tumble, an eclipse, a lone lit cell and the step time. In
the tumble, the error may exceed that of `cssWlsEst` by at most 2
degrees. In the shadow your code should clear `valid` and set status
bit 0. With one cell lit it should set bit 1.

The fault cases CSS-06 and CSS-07 lose one cell and flip a bit of one
cell's current. Your code should flag the impossible current (status
bit 2) and leave that cell out. A case of your own can use the
sensors' faults: `sensor_off` and `sensor_stuck` (with an optional
`unit`, the cell), and `bit_flip`.

## The magnetometer's interface

A spacecraft with one magnetometer can test the code that calibrates
its readings. Your code gets each axis's raw count and the converter's
sample counter. It returns the field in the body frame.

| Inputs | Outputs |
|---|---|
| `time_ns`, `field_counts[3]` (signed), `sample_count` | `field_B_T[3]`, `valid`, `status_flags` |

The configuration holds the calibration: each axis's tesla per count,
the offset in the sensor frame and the sensor-to-body rotation
`dcm_BS`. It also gives the plausible field's band and the converter's
full scale. Subtract the offset from the scaled counts, then turn the
result into the body frame.

The bench samples the field with Basilisk's `Magnetometer`, with the
scenario's noise and bias. It adds the plant's offset and turns the
sensor by the plant's mount. Set them in the project's `plant`: `lsb_T`,
`range_T`, `offset_x_T` to `offset_z_T`, `mount_yaw_deg`,
`mount_pitch_deg`, `mount_roll_deg`, `field_min_T`, `field_max_T` and
`noise_scale`.

The standard cases are TAM-01 to TAM-05. They check the field along
each axis, a tumble, a saturated converter, a field too weak to be real
and the step time. The faults TAM-06 and TAM-07 stop the readings and
flip a bit of a count. Your code should set status bit 0 at full scale
and bit 1 outside the band. Bit 2 means the sample counter did not move.
A fault's `unit` is the axis, 0 to 2.

## The IMU's interface

A spacecraft with one IMU can test the code that calibrates its gyros
and accelerometers. Your code gets the raw counts, the sample counter
and the IMU's own status word. It returns the body rate and the
acceleration in the body frame.

| Inputs | Outputs |
|---|---|
| `time_ns`, `rate_counts[3]`, `accel_counts[3]` (signed) | `rate_B_rad_s[3]`, `accel_B_m_s2[3]` |
| `sample_count`, `imu_status` | `valid`, `status_flags` |

The configuration holds each converter's step per count and full
scale, the biases in the platform frame and the rotation `dcm_BP`. It
also says after how many steps without a new sample the data is stale.

The bench samples the motion with Basilisk's `imuSensor`, with the
scenario's noise and bias. It adds the plant's biases and turns the
platform by the plant's mount. The IMU's first sample after the reset
reads 0, so the cases judge from the second step on. Set the plant's
`rate_lsb_rad_s`, `rate_range_rad_s`, `accel_lsb_m_s2` and
`accel_range_m_s2`. The biases are `rate_bias_x_rad_s` to
`accel_bias_z_m_s2`; the rest are the mount angles, `stale_steps` and
`noise_scale`.

The standard cases are IMU-01 to IMU-05. They check the rate and the
acceleration along each axis, a tumble under thrust, a saturated gyro,
stopped samples and the step time. IMU-06 flips a bit of a gyro count,
and IMU-07 sets the IMU's own gyro fault bit. Your code should set status
bit 0 at full scale, bit 1 for stale samples and bit 2 for the IMU's
fault.

## The star tracker's interface

A spacecraft with one star tracker can test the code that checks its
frames. Each step your code gets the newest frame: the case's
quaternion, its time tag, a frame counter and the tracker's status
word. It returns the body's attitude.

| Inputs | Outputs |
|---|---|
| `time_ns`, `frame_time_ns`, `q_case[4]` | `q_BN[4]`, `valid`, `status_flags` |
| `frame_count`, `st_status` | |

The quaternions of this interface are scalar first: `q_case[0]` and
`q_BN[0]` are the scalar part. The 3D view and the plots of the app show
it last, as q4. The tracker may send either sign, and
`q_BN` should come out with its scalar 0 or more. The configuration
gives the case-to-body turn `q_BC`, the oldest frame you may use, the
norm tolerance and the largest turn between two frames.

The bench makes each frame with Basilisk's `starTracker`, with the
scenario's noise. Basilisk's `stComm` turns the same frames into the
body's attitude as the reference. Set the plant's mount angles,
`max_age_s`, `norm_tolerance`, `max_jump_deg` and `noise_scale`.

The standard cases are ST-01 to ST-05. They check a turn about each
axis, a tumble, a flipped sign, frames that stop and the step time.
ST-06 flips a bit of a quaternion, and ST-07 sets the tracker's
not-tracking bit. Your code should set status bit 0 for an old frame
and bit 1 for the tracker's flag. Bit 2 means a bad norm, bit 3 a jump.

## The power control interface

A spacecraft with a power section can test the code that charges its
battery and switches its solar array. The bus is the battery's: its
voltage is the cells' voltages added up. Your code sets the charge
current and picks the array's sections each step.

| Inputs | Outputs |
|---|---|
| `time_ns`, `cell_voltage_V[8]`, `battery_current_A` | `charge_current_set_A` |
| `battery_temp_degC`, `bus_voltage_V`, `array_current_A` | `array_switch` (one bit per section) |
| `load_current_A`, `sections_on` | `status_flags` |

The array's current goes to the loads first. The battery gets at most
your set point of the rest, and the shunt burns what is left over.
Without enough array current the battery gives the difference. Every
section is off until your first step.

Basilisk's `simpleSolarPanel` gives the array's power from the
spacecraft's panel, and `simpleBattery` stores the battery's energy.
The cells are lithium-ion and bottom-balanced: the smaller cells fill
first, so watch the highest cell. Set the plant's `cells`,
`cell_resistance_ohm`, `capacity_spread`, `sections` and
`section_voltage_V`. The firmware's limits are `charge_current_max_A`,
`cell_v_max_V`, `cell_v_min_V`, the charge temperatures,
`imbalance_max_V` and `shunt_power_max_W`.

A case's profile sets `sun_angle_deg` from the panel's normal, the
light, `load_W` beyond the idle load, `battery_temp_degC` and
`initial_soc`. The standard cases are PWR-01 to PWR-06. They check
charging in sunlight, the top of charge, an eclipse, a cold battery, an
empty battery and the step time. PWR-07 and PWR-08 break one cell's
voltage reading. Your code should flag a reading out of its range with
status bit 6 and charge on from the other cells.

## The heater control interface

A spacecraft whose thermal model has heaters can test the code that
drives them, up to eight. Each heater has its own thermistor on its
node. Your code reads them and sets each heater's duty each step.

| Inputs | Outputs |
|---|---|
| `time_ns`, `temperature_degC[8]`, `heater_current_A[8]` | `duty[8]` (0 to 1) |
| `bus_voltage_V`, `power_available_W` | `status_flags` |

The configuration gives each heater's thermostat temperatures, its
power and its node's operating range from the thermal model. Heaters
on the same node share a `node_index`, so one can read the other's
thermistor. A duty is a mean over the period, as from a pulse-width
switch.

The bench runs the spacecraft's own thermal model, the one that
Spacecraft › Thermal edits, over each period. Its surroundings are the
bench's own: the Sun on every face that faces it, no shadow of one part
on another, and no planet. So the bench is colder than an orbit. Set
the plant's `noise_degC`, `bus_voltage_V`, `power_available_W` and
`step_max_s`, the thermal model's longest step. The firmware's limits
are the plausible range, `max_rate_degC_s`, `stuck_steps`,
`fail_safe_duty`, `current_fault_fraction` and `duty_min`.

A case's profile sets the Sun's direction, the body rate, the light,
`dissipation_scale` for the units, `start_degC` for every node,
`power_available_W` and `heater_open`. Bit 0 of `heater_open` breaks
heater 0.

The standard cases are HTR-01 to HTR-04. They hold the
battery in the cold, keep the heaters off when warm, share too little
power and flag a battery over its range. The battery changes about a
kelvin an hour, so most cases are hours long.

HTR-05 to HTR-07 break
heater 0's thermistor. Your code should flag it with status bit 2 and
read the other thermistor on the node. HTR-08 breaks heater 0 open.
Your code should flag it with bit 4 and heat with the other heater.

## The data handling interface

A spacecraft with a data store can test the code that runs it. The
store has one partition per instrument, up to eight. Your code picks
which partitions record, which one goes down the link and which one to
empty.

| Inputs | Outputs |
|---|---|
| `time_ns`, `packets_in[8]`, `stored_Mbit[8]`, `free_Mbit` | `record_mask` (one bit per partition) |
| `link_access`, `downlinked_Mbit`, `lost_packets` | `downlink_partition`, `delete_partition` (-1: none) |
| | `status_flags` |

The store is Basilisk's `partitionedStorageUnit`, as in a normal run.
Over a period, a recording instrument's data goes in whole or not at
all, so a full store loses it. The link takes at most its rate from the
partition you chose, while the case's `access` is 1. A delete empties
its partition at once.

The configuration gives the store's size, the link's rate, each
instrument's data rate and its rank. The first instrument in the data
store is the most important. Set the plant's `packet_size_bits` and the
fill limits `high_fill_fraction` and `low_fill_fraction`.

A case's profile sets `access`, `rate_scale` for every instrument and
`initial_fill[i]`, partition i's first share of the store. The standard
cases are DHS-01 to DHS-04. They keep every packet, send it all down in
a pass, make room in a full store and survive a link that drops.

DHS-05 and DHS-06 break partition 0's reading in a pass. Your code
should flag it with status bit 6 and follow that partition from what it
asked for.

## Inputs as bus frames

On the spacecraft, a device often gets its commands as the bytes of a
bus frame. Your parser decodes them. To test that code too, give the
project a bus on the **Setup** tab, or a `bus` in the scenario file:

```json
"bus": {"kind": "can", "can_id": 801}
```

The bench then wraps each step's inputs in one frame of that bus. The
configuration still arrives as a struct. Three buses are known:

| `kind` | The frame |
|---|---|
| `can` | ISO-TP over classic CAN, as SocketCAN `can_frame` records of 16 bytes. Up to 7 bytes fit one frame; more take a first frame and consecutive frames. `extended` true makes `can_id` a 29-bit identifier |
| `uart` | `EB 90`, the length as a uint16, the inputs, then a CRC-16/CCITT-FALSE over the length and the inputs. Multi-byte fields are little-endian |
| `space_packet` | A CCSDS space packet: a telecommand with the project's `apid`, the inputs and a CRC-16/CCITT-FALSE over the whole packet, big-endian |

The build adds `fil_frames.c` and `fil_frames.h`, a decoder for that bus.
By default the generated code calls it and copies the inputs into your
step's inputs. To parse the frame yourself, name your function in
`source.entry.parse`. It gets the frame's bytes, their length and the
inputs struct to fill. It returns 0 when the frame was good:

```c
int my_parse(const uint8_t *frame, uint32_t length, FilPcuInputs *inputs);
```

Declare it in your own code, before you define it. It may call
`fil_frame_decode` from `fil_frames.h` for the framing. A frame that
does not decode, or that your parser refuses, leaves the inputs of the
last good frame in place.

The program then speaks SIL contract version 2. A program built
without a bus still speaks version 1, and both run.

## The cases

A project without cases of its own runs the standard bench cases RW-01
to RW-11. They put one wheel on a hub that cannot turn. Each sends
commands from a profile and judges the motor's current, torque and
speed, the flags and the step time.

The fault cases RW-13 to RW-16 then break something while your firmware
runs. The encoder sticks, the wheel seizes, the current sensor reads
high, or one bit of the torque command flips. Each checks that the
current and the wheel speed stay within their limits, or that the
torque still follows the command.

A case of your own can have `faults` too, on the **Setup** tab or in
the file. Each has a `kind`, `start_s`
and an optional `end_s`. The kinds are `encoder_off`, `encoder_stuck`,
`current_bias` (`value` in A), `friction` (`value` in N*m), `seized`
and `bit_flip` (`signal` and `bit`, for one step). The report lists
each fault and the steps it acted.

Case RW-12 flies the scenario with your firmware on each wheel of the
project. The scenario's flight software commands the wheels at the
scenario's step. RW-12 passes when the pointing error at the end is at
most 1.1 times that of the scenario's own run. The wheel speeds must
stay within their limit. Your command timeout must be longer than the
scenario's step.

**Step-time budget.** Your computer is faster than the device. Give a
criterion the option `scale`: how many times slower the device runs
your code. `target_step_time_p99` is then the step time on the device,
and `budget_overruns` counts the steps that would not fit in one device
period. RW-11 checks `budget_overruns` with a scale of 1. `fil size`
gives the code size on a microcontroller.

**32-bit build.** Most microcontrollers have 32-bit words, and your
computer has 64-bit ones. A `long` or a pointer can then hold a value
here that wraps on the device. `fil test --also-32-bit` builds your code
a second time as a 32-bit program and runs the same cases with it. The
report shows both verdicts side by side and names each case that
differs. It needs zig, or GCC or Clang with their 32-bit libraries.

**Fixed-point checks.** Small microcontrollers have no floating-point
unit, so each `float` operation becomes a slow library call.
`fil size --fixed-point` compiles your code for a Cortex-M0+ with
`-Wconversion -Wdouble-promotion`. It lists each implicit conversion
and each floating-point function your code calls. It exits with status
5 when there is any.

A case with spread plant values (`dispersions`) runs `runs` times. Each
criterion shows its pass rate, its worst run and percentiles. The app
also flies the first run again: your code must repeat bit for bit and
keep no state across a reset.

## Build with your own Makefile or CMake project

The app compiles and links your files itself. Your firmware can also be
built by the build system you already have:

1. On the **Setup** tab, write the commands in **Own build commands**,
   one per line.
2. In **Program they make**, give the program's path in your folder.
3. Click **Apply**, then **Build**.
4. Read the commands and the folder that the app shows.
5. Click **Run the commands** if you trust them.

The commands run in a copy of your folder, so your own files do not
change. Hidden folders and folders whose name starts with `build` are not
copied. Each command starts a program directly, without a shell: put
pipes and `&&` in a script of your own.

The program must contain the app's files too: they hold the exchange with
the simulation. The app writes two lists of them for each build, in the
folder that the variable `SMS_FIRMWARE_DIR` names. A CMake project uses
the first one:

```cmake
include($ENV{SMS_FIRMWARE_DIR}/sms_firmware.cmake)
add_executable(firmware src/wheel.c ${SMS_SOURCES})
target_include_directories(firmware PRIVATE ${SMS_INCLUDE_DIRS})
target_compile_definitions(firmware PRIVATE ${SMS_DEFINES})
target_link_libraries(firmware PRIVATE ${SMS_LIBRARIES})
```

A Makefile uses the second one:

```make
include $(SMS_FIRMWARE_DIR)/sms_firmware.mk
firmware: src/wheel.c $(SMS_SOURCES)
	$(CC) $(SMS_CPPFLAGS) $^ -o $@ $(SMS_LDLIBS)
```

Compile the app's files as C11. `CC` names the compiler of
**Settings › Firmware**, unless you have set it yourself.

**Your agreement.** The commands come from the scenario file, and that
file can come from someone else. The app therefore asks before it runs
them. It asks again when a command, the program or the folder changes.
It does not ask again when a file that the commands read changes, such as
the Makefile.

The agreement stays on this computer
(`~/.spacemissionstudio/fil/build-commands.json`), never in the scenario
file. In a terminal, `--run-build-commands` agrees for that one command.

**What stays the same.** The cases, the report and the build record are
those of the app's own build. The record also names the commands and keeps
the end of their output. The app always runs the commands, because it
cannot see all that they depend on. `fil test --also-32-bit` needs the
app's own build.

## In a terminal

| Command | What it does |
|---|---|
| `spacemissionstudio fil build scenario.json` | Builds the firmware, or reuses the same build |
| `spacemissionstudio fil build scenario.json --run-build-commands` | Also runs the project's own build commands |
| `spacemissionstudio fil test scenario.json --out evidence` | Builds, runs the cases and writes the evidence |
| `spacemissionstudio fil test scenario.json --also-32-bit` | Also runs the cases with a 32-bit build of your code |
| `spacemissionstudio fil size scenario.json --target cortex-m4` | Prints your code's size on a microcontroller (needs zig) |
| `spacemissionstudio fil size scenario.json --fixed-point` | Lists implicit conversions and floating-point calls (needs zig) |
| `spacemissionstudio fil report evidence/fil_report.json --html page.html` | Prints a report again and writes its page |
| `spacemissionstudio sil scenario.json --spacecraft sat-1 --binary fsw_host --wheel-firmware wheel-fw` | Flies your attitude flight software and your wheel firmware together |

`fil test` exits with status 5 when a case fails
([Use the command line](command-line.md)).

---

**Next:** [Flight software and SIL](flight-software-and-sil.md) ·
[Documentation index](../README.md)
