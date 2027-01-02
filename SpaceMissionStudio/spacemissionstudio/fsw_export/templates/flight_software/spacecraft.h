/* What the flight software knows of its spacecraft, what it reads at each step
 * and what it commands.
 *
 * All vectors are in body axes, unless the name says inertial. This file has no
 * word about the simulation: fsw_adapter.c fills it in there, and your own
 * drivers would on a flight computer.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef SPACECRAFT_H
#define SPACECRAFT_H

#define MAX_WHEELS 12
#define MAX_RODS 12
#define MAX_SUN_SENSORS 32

/* What does not change in flight. */
typedef struct {
    double step_s;              /* [s] from one step to the next */
    double inertia_kg_m2[3][3]; /* [kg*m^2] with the wheels */
    int wheel_count;
    double wheel_axis[MAX_WHEELS][3];       /* [-] spin axis */
    double wheel_inertia_kg_m2[MAX_WHEELS]; /* [kg*m^2] about the spin axis */
    double wheel_torque_max_n_m[MAX_WHEELS]; /* [N*m] */
    int rod_count;                          /* 0: no magnetic torque rods */
    double rod_axis[MAX_RODS][3];           /* [-] */
    double rod_dipole_max_a_m2[MAX_RODS];   /* [A*m^2] */
    int sun_sensor_count;                   /* 0: no Sun sensors */
    double sun_sensor_normal[MAX_SUN_SENSORS][3]; /* [-] */
} SpacecraftData;

/* One step's readings. A reading counts only when its "valid" is 1. */
typedef struct {
    double time_s; /* [s] of the flight computer's clock */
    int gyro_valid;
    double gyro_rad_s[3]; /* [rad/s] body rate */
    int star_tracker_valid;
    double star_tracker_q[4]; /* [-] inertial to body, vector first and scalar last */
    int magnetometer_valid;
    double field_t[3]; /* [T] magnetic field */
    int sun_sensor_valid[MAX_SUN_SENSORS];
    double sun_sensor[MAX_SUN_SENSORS]; /* [-] about the cosine of the angle to the Sun, 0 in the dark */
    int position_valid;              /* from the GNSS receiver */
    double position_inertial_m[3];   /* [m] from the Earth's center */
    double velocity_inertial_m_s[3]; /* [m/s] */
    int wheel_speed_valid;
    double wheel_speed_rad_s[MAX_WHEELS]; /* [rad/s] relative to the body */
} SensorReadings;

/* One step's commands. */
typedef struct {
    double wheel_torque_n_m[MAX_WHEELS]; /* [N*m] of the motor on the wheel; the body gets the opposite */
    double rod_dipole_a_m2[MAX_RODS];    /* [A*m^2] */
} ActuatorCommands;

#endif
