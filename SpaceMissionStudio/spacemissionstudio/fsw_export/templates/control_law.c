/* The control law of @SPACECRAFT@, for you to change. SpaceMissionStudio
 * wrote it as a start: it turns the spacecraft with the gains of the
 * controller that it had. control_law.h has every value that the law gets.
 *
 *     torque = -(KP error + KD rate error + KI integral of the error)
 *              + the gyroscopic torque + the torque for a moving target
 *
 * This file is yours: use it as you like, without conditions and without any
 * warranty. It is for simulation; test and review it for any other use.
 */
#include "control_law.h"

/* Your values about the body's x, y and z axes. */
static const double KP[3] = {@KP@}; /* [N*m/rad] */
static const double KD[3] = {@KD@}; /* [N*m*s/rad] */
static const double KI[3] = {@KI@}; /* [N*m/(rad*s)] */
static const double INTEGRAL_LIMIT = @LIMIT@; /* [rad*s] about each axis */

/* What the law keeps from one step to the next. */
static ControlLawSetup spacecraft;
static double integral[3]; /* [rad*s] */

void control_law_init(const ControlLawSetup *setup)
{
    int i;
    spacecraft = *setup;
    for (i = 0; i < 3; i++) {
        integral[i] = 0.0;
    }
}

void control_law_step(const ControlLawInput *input, double torque_n_m[3])
{
    double momentum[3];      /* [N*m*s] of the body and its wheels */
    double gyroscopic[3];    /* [N*m] */
    const double *w = input->body_rate_rad_s;
    int i, k;

    for (i = 0; i < 3; i++) {
        momentum[i] = 0.0;
        for (k = 0; k < 3; k++) {
            momentum[i] += spacecraft.inertia_kg_m2[i][k] * w[k];
        }
    }
    for (k = 0; k < spacecraft.wheel_count; k++) {
        const double *axis = spacecraft.wheel_axis[k];
        const double speed = input->wheel_speed_rad_s[k] + axis[0] * w[0] + axis[1] * w[1] + axis[2] * w[2];
        for (i = 0; i < 3; i++) {
            momentum[i] += axis[i] * spacecraft.wheel_inertia_kg_m2[k] * speed;
        }
    }
    gyroscopic[0] = w[1] * momentum[2] - w[2] * momentum[1];
    gyroscopic[1] = w[2] * momentum[0] - w[0] * momentum[2];
    gyroscopic[2] = w[0] * momentum[1] - w[1] * momentum[0];

    for (i = 0; i < 3; i++) {
        integral[i] += input->error_rad[i] * spacecraft.step_s;
        if (integral[i] > INTEGRAL_LIMIT) {
            integral[i] = INTEGRAL_LIMIT;
        } else if (integral[i] < -INTEGRAL_LIMIT) {
            integral[i] = -INTEGRAL_LIMIT;
        }
        torque_n_m[i] = -(KP[i] * input->error_rad[i] + KD[i] * input->rate_error_rad_s[i] + KI[i] * integral[i]);
        torque_n_m[i] += gyroscopic[i];
        for (k = 0; k < 3; k++) {
            torque_n_m[i] += spacecraft.inertia_kg_m2[i][k] * input->target_acceleration_rad_s2[k];
        }
    }
}
