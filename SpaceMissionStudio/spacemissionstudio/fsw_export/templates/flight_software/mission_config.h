/* The values of @SPACECRAFT@: change them here, then build again.
 *
 * SpaceMissionStudio wrote them from the spacecraft as it was at that time. The
 * masses, axes and limits of the wheels, rods and Sun sensors are not here:
 * fsw_adapter.c reads them from the spacecraft at each build.
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#ifndef MISSION_CONFIG_H
#define MISSION_CONFIG_H

/* ---- Pointing: axes of the body, one long and, for the Earth, at a right angle */
#define SUN_AXIS {@SUN_AXIS@}          /* to the Sun in SAFE: @SUN_AXIS_FROM@ */
#define EARTH_AXIS {-1.0, 0.0, 0.0}       /* to the Earth in EARTH */
#define ORBIT_NORMAL_AXIS {0.0, 0.0, 1.0} /* along the normal of the orbit in EARTH */

/* ---- Modes */
#define DETUMBLE_END_RAD_S @DETUMBLE_END@   /* [rad/s] below this rate the detumble ends ... */
#define DETUMBLE_END_HOLD_S 30.0       /* [s] ... when it stays there for so long */
#define DETUMBLE_START_RAD_S @DETUMBLE_START@ /* [rad/s] above this rate it starts again */
#define EARTH_LOSS_HOLD_S 5.0          /* [s] EARTH waits so long for a lost attitude or position */

/* ---- Control */
#define CONTROL_BANDWIDTH_RAD_S @BANDWIDTH@ /* [rad/s] higher: faster and less quiet */
#define CONTROL_DAMPING @DAMPING@          /* [-] 0.7 to 1 */
#define SLEW_RATE_MAX_RAD_S @SLEW@     /* [rad/s] the fastest turn to a target */
#define DETUMBLE_GAIN_N_M_S @DETUMBLE_GAIN@   /* [N*m*s] 2 n (1 + sin(inclination)) J_min: Avanzini and Giulietti */
#define UNLOAD_TIME_S @UNLOAD@         /* [s] the rods take the wheels' momentum out in about this time */

/* ---- Sensors: noise as one standard deviation */
#define STAR_TRACKER_NOISE_RAD @TRACKER_NOISE@       /* [rad] about each axis */
#define STAR_TRACKER_RATE_MAX_RAD_S @TRACKER_RATE@  /* [rad/s] above this rate it is not used */
#define STAR_TRACKER_GATE_SIGMA 7.0          /* [-] a reading further off than this is refused ... */
#define STAR_TRACKER_REFUSED_MAX 5           /* ... and after so many in a row the filter starts again */
#define STAR_TRACKER_TIMEOUT_S 60.0          /* [s] the gyro alone carries the attitude for so long */
#define GYRO_NOISE_RAD_SQRT_S @GYRO_NOISE@        /* [rad/s^0.5] angle random walk */
#define GYRO_BIAS_WALK_RAD_S_SQRT_S 1.0e-9   /* [rad/s^1.5] rate random walk */
#define GYRO_BIAS_START_RAD_S 5.0e-4         /* [rad/s] how large the bias can be at the start */
#define SUN_SENSOR_THRESHOLD 0.1             /* [-] a smaller reading is not the Sun: it can be light from the Earth */

#endif
