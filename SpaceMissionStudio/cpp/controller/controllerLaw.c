//
//  SpaceMissionStudio
//
//  Licensor: 0h3xn4 (https://github.com/0h3xn4)
//
//  Licensed under the EUPL
//
//  SPDX-License-Identifier: EUPL-1.2
//
//  The European Union Public Licence v. 1.2 is in the files LICENSE
//  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
//  of every package. Third-party components, each under its own licence,
//  are listed in THIRD_PARTY_NOTICES.
//

/// One spacecraft's link to a ground tool, for a whole run
#include "controllerLaw.h"

#include <math.h>
#include <string.h>

static void cross(const double a[3], const double b[3], double out[3])
{
    out[0] = a[1] * b[2] - a[2] * b[1];
    out[1] = a[2] * b[0] - a[0] * b[2];
    out[2] = a[0] * b[1] - a[1] * b[0];
}

static void times(const double m[3][3], const double v[3], double out[3])
{
    int i;
    for (i = 0; i < 3; ++i) {
        out[i] = m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2];
    }
}

static double limited(double value, double limit)
{
    return value > limit ? limit : (value < -limit ? -limit : value);
}

/* [rad] the rotation vector of an MRP, the shorter way round */
static void rotationVector(const double sigma[3], double e[3])
{
    const double square = sigma[0] * sigma[0] + sigma[1] * sigma[1] + sigma[2] * sigma[2];
    const double norm = sqrt(square);
    double scale = 4.0;
    int i;
    if (norm > 1.0) {
        scale = -4.0 * atan(1.0 / norm) / norm; /* the shadow set: -sigma / norm^2, of length 1 / norm */
    } else if (norm > 1.0e-9) {
        scale = 4.0 * atan(norm) / norm;
    }
    for (i = 0; i < 3; ++i) {
        e[i] = scale * sigma[i];
    }
}

/* [N m] what the law adds without an error: the known torque, the gyroscopic torque and the reference's motion */
static void feedforward(const SmsControllerTable* t, const double omega_BR_B[3], const double omega_RN_B[3],
                        const double domega_RN_B[3], const double wheelMomentum[3], double u[3])
{
    double omega_BN_B[3], momentum[3], gyro[3], turning[3], acceleration[3], needed[3];
    int i;
    for (i = 0; i < 3; ++i) {
        omega_BN_B[i] = omega_BR_B[i] + omega_RN_B[i];
        u[i] -= t->knownTorque[i];
    }
    if (t->gyroscopic) {
        times(t->inertia, omega_BN_B, momentum);
        for (i = 0; i < 3; ++i) {
            momentum[i] += wheelMomentum[i];
        }
        cross(omega_BN_B, momentum, gyro);
        for (i = 0; i < 3; ++i) {
            u[i] += gyro[i];
        }
    }
    if (t->referenceAcceleration) {
        cross(omega_BN_B, omega_RN_B, turning);
        for (i = 0; i < 3; ++i) {
            acceleration[i] = domega_RN_B[i] - turning[i];
        }
        times(t->inertia, acceleration, needed);
        for (i = 0; i < 3; ++i) {
            u[i] += needed[i];
        }
    }
}

/* C x, and then the next x */
static void internalStates(const SmsControllerTable* t, SmsControllerState* s, const double error[9], double out[3])
{
    double next[SMS_CONTROLLER_STATES];
    int i, j;
    for (i = 0; i < 3; ++i) {
        for (j = 0; j < t->stateCount; ++j) {
            out[i] += t->c[i][j] * s->x[j];
        }
    }
    for (i = 0; i < t->stateCount; ++i) {
        next[i] = 0.0;
        for (j = 0; j < t->stateCount; ++j) {
            next[i] += t->a[i][j] * s->x[j];
        }
        for (j = 0; j < 6; ++j) {
            next[i] += t->b[i][j] * error[j];
        }
    }
    for (i = 0; i < t->stateCount; ++i) {
        s->x[i] = next[i];
    }
}

static double filtered(const SmsControllerTable* t, SmsControllerState* s, int axis, double value)
{
    int k;
    for (k = 0; k < t->filterCount; ++k) {
        const SmsControllerFilter* f = &t->filter[k];
        if (f->axes & (1 << axis)) {
            double* z = s->z[k][axis];
            const double y = f->b0 * value + z[0];
            z[0] = f->b1 * value - f->a1 * y + z[1];
            z[1] = f->b2 * value - f->a2 * y;
            value = y;
        }
    }
    return value;
}

void smsControllerReset(SmsControllerState* state)
{
    memset(state, 0, sizeof *state);
}

int smsControllerStep(const SmsControllerTable* table, SmsControllerState* state, const double sigma_BR[3],
                      const double omega_BR_B[3], const double omega_RN_B[3], const double domega_RN_B[3],
                      const double wheelMomentum[3], double torque[3])
{
    double error[9], law[3] = {0.0, 0.0, 0.0};
    int i, j, finite = 1;

    rotationVector(sigma_BR, error);
    for (i = 0; i < 3; ++i) {
        error[3 + i] = omega_BR_B[i];
        if (fabs(error[i]) < table->deadbandAngle[i] && fabs(error[3 + i]) < table->deadbandRate[i]) {
            error[i] = 0.0;
            error[3 + i] = 0.0;
        }
        if (!state->limited[i]) { /* an axis at its limit does not wind up its integral */
            state->q[i] = limited(state->q[i] + error[i] * table->stepS, table->integralLimit[i]);
        }
        error[6 + i] = state->q[i];
    }
    internalStates(table, state, error, law);
    for (i = 0; i < 3; ++i) {
        for (j = 0; j < 9; ++j) {
            law[i] += table->gain[i][j] * error[j];
        }
    }
    for (i = 0; i < 3; ++i) {
        torque[i] = filtered(table, state, i, -law[i]);
    }
    feedforward(table, omega_BR_B, omega_RN_B, domega_RN_B, wheelMomentum, torque);
    for (i = 0; i < 3; ++i) {
        const double asked = torque[i];
        finite = finite && isfinite(asked);
        state->limited[i] = 0;
        if (table->maxTorque[i] > 0.0) {
            torque[i] = limited(asked, table->maxTorque[i]);
            state->limited[i] = torque[i] != asked;
        }
    }
    if (!finite) {
        for (i = 0; i < 3; ++i) {
            torque[i] = 0.0;
        }
    }
    return finite;
}
