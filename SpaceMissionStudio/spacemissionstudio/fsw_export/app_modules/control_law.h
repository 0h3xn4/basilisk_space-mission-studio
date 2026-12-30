/*
 ISC License

 Copyright (c) 2026, Autonomous Vehicle Systems Lab, University of Colorado at Boulder

 Permission to use, copy, modify, and/or distribute this software for any
 purpose with or without fee is hereby granted, provided that the above
 copyright notice and this permission notice appear in all copies.

 THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
 WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
 MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
 ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
 WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
 ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
 OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
*/

/* A control law of your own (SpaceMissionStudio, decision CTL-9). The app
 * calls the two functions below in the flight software that it builds: it
 * makes the attitude error, and turns your torque into commands for the
 * wheels or thrusters. You write the law between them.
 *
 * Vectors are in the body frame. Do not change this file: each build has
 * the app's own copy.
 */
#ifndef SMS_CONTROL_LAW_H
#define SMS_CONTROL_LAW_H

#define CONTROL_LAW_VERSION 1
#define CONTROL_LAW_MAX_WHEELS 36

/* What stays the same during a run. */
typedef struct {
    double step_s;                                       /* [s] from one step to the next */
    double inertia_kg_m2[3][3];                          /* [kg*m^2] of the spacecraft about its centre of mass */
    int wheel_count;                                     /* [-] wheels whose speeds the law gets; can be 0 */
    double wheel_axis[CONTROL_LAW_MAX_WHEELS][3];        /* [-] the spin axis of each wheel */
    double wheel_inertia_kg_m2[CONTROL_LAW_MAX_WHEELS];  /* [kg*m^2] of each wheel about its spin axis */
    double wheel_max_torque_n_m[CONTROL_LAW_MAX_WHEELS]; /* [N*m] of each wheel's motor */
} ControlLawSetup;

/* What the law gets in each step. */
typedef struct {
    double time_s;                                    /* [s] since the start of the run */
    double error_rad[3];                              /* [rad] rotation vector from the target attitude to the body */
    double rate_error_rad_s[3];                       /* [rad/s] the body's rate minus the target's */
    double body_rate_rad_s[3];                        /* [rad/s] of the body in the inertial frame */
    double target_rate_rad_s[3];                      /* [rad/s] of the target attitude in the inertial frame */
    double target_acceleration_rad_s2[3];             /* [rad/s^2] that keeps the body at a moving target */
    double wheel_speed_rad_s[CONTROL_LAW_MAX_WHEELS]; /* [rad/s] of each wheel, relative to the body */
} ControlLawInput;

#ifdef __cplusplus
extern "C" {
#endif

/* Called once before the first step, and again at a reset. */
void control_law_init(const ControlLawSetup *setup);

/* Called in each step: write the torque on the body [N*m] into torque_n_m. It is zero when you get it.
 * A value that is not a number stops the run. */
void control_law_step(const ControlLawInput *input, double torque_n_m[3]);

#ifdef __cplusplus
}
#endif

#endif
