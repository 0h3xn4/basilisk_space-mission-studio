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

/* The law is in designedController.h. */
#include "designedController.h"

#include <math.h>
#include <string.h>

static void cross(const double a[3], const double b[3], double out[3])
{
    out[0] = a[1] * b[2] - a[2] * b[1];
    out[1] = a[2] * b[0] - a[0] * b[2];
    out[2] = a[0] * b[1] - a[1] * b[0];
}

static void times(const double m[9], const double v[3], double out[3])
{
    for (int i = 0; i < 3; ++i) {
        out[i] = m[3 * i] * v[0] + m[3 * i + 1] * v[1] + m[3 * i + 2] * v[2];
    }
}

static double limited(double value, double limit)
{
    return value > limit ? limit : (value < -limit ? -limit : value);
}

/* [rad] the rotation vector of an MRP, the shorter way round */
static void rotationVector(const double sigma[3], double e[3])
{
    const double norm = sqrt(sigma[0] * sigma[0] + sigma[1] * sigma[1] + sigma[2] * sigma[2]);
    double scale = 4.0;
    if (norm > 1.0) {
        scale = -4.0 * atan(1.0 / norm) / norm; /* the shadow set: -sigma / norm^2, of length 1 / norm */
    } else if (norm > 1.0e-9) {
        scale = 4.0 * atan(norm) / norm;
    }
    for (int i = 0; i < 3; ++i) {
        e[i] = scale * sigma[i];
    }
}

/* C x, and then the next x */
static void internalStates(designedControllerConfig* c, const double error[9], double out[3])
{
    double next[24];
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < c->stateCount; ++j) {
            out[i] += c->stateC[i][j] * c->states[j];
        }
    }
    for (int i = 0; i < c->stateCount; ++i) {
        next[i] = 0.0;
        for (int j = 0; j < c->stateCount; ++j) {
            next[i] += c->stateA[i][j] * c->states[j];
        }
        for (int j = 0; j < 6; ++j) {
            next[i] += c->stateB[i][j] * error[j];
        }
    }
    for (int i = 0; i < c->stateCount; ++i) {
        c->states[i] = next[i];
    }
}

static double filtered(designedControllerConfig* c, int axis, double value)
{
    for (int k = 0; k < c->filterCount; ++k) {
        if (c->filterAxes[k] & (1 << axis)) {
            const double* f = c->filterValues[k];
            double* z = &c->filterStates[k][2 * axis];
            const double y = f[0] * value + z[0];
            z[0] = f[1] * value - f[3] * y + z[1];
            z[1] = f[2] * value - f[4] * y;
            value = y;
        }
    }
    return value;
}

/* [N*m*s] of the wheels, in the body frame */
static void wheelMomentum(designedControllerConfig* c, const double omega_BN_B[3], double momentum[3])
{
    if (c->wheels.numRW > 0) {
        const RWSpeedMsgPayload speeds = RWSpeedMsg_C_read(&c->rwSpeedsInMsg);
        for (int i = 0; i < c->wheels.numRW; ++i) {
            const double* axis = &c->wheels.GsMatrix_B[3 * i];
            double rate = speeds.wheelSpeeds[i]; /* [rad/s] of the wheel, and of the body about its axis */
            for (int k = 0; k < 3; ++k) {
                rate += axis[k] * omega_BN_B[k];
            }
            for (int k = 0; k < 3; ++k) {
                momentum[k] += axis[k] * c->wheels.JsList[i] * rate;
            }
        }
    }
}

/* [N*m] what the law adds without an error: the known torque, the gyroscopic torque and the reference's motion */
static void feedforward(designedControllerConfig* c, const AttGuidMsgPayload* guidance, double u[3])
{
    double omega_BN_B[3], momentum[3], added[3], acceleration[3];
    for (int i = 0; i < 3; ++i) {
        omega_BN_B[i] = guidance->omega_BR_B[i] + guidance->omega_RN_B[i];
        u[i] -= c->knownTorque[i];
    }
    if (c->gyroscopic) {
        times(c->inertia, omega_BN_B, momentum);
        wheelMomentum(c, omega_BN_B, momentum);
        cross(omega_BN_B, momentum, added);
        for (int i = 0; i < 3; ++i) {
            u[i] += added[i];
        }
    }
    if (c->referenceAcceleration) {
        cross(omega_BN_B, guidance->omega_RN_B, added);
        for (int i = 0; i < 3; ++i) {
            acceleration[i] = guidance->domega_RN_B[i] - added[i];
        }
        times(c->inertia, acceleration, added);
        for (int i = 0; i < 3; ++i) {
            u[i] += added[i];
        }
    }
}

/*! @brief Makes the output message.
 @param configData the table
 @param moduleID the module's number
*/
void SelfInit_designedController(designedControllerConfig* configData, int64_t moduleID)
{
    (void)moduleID;
    CmdTorqueBodyMsg_C_init(&configData->cmdTorqueOutMsg);
}

/*! @brief Reads the inertia and the wheels, and starts the law from zero.
 @param configData the table
 @param callTime [ns] the time
 @param moduleID the module's number
*/
void Reset_designedController(designedControllerConfig* configData, uint64_t callTime, int64_t moduleID)
{
    (void)callTime;
    (void)moduleID;
    if (!AttGuidMsg_C_isLinked(&configData->guidInMsg)) {
        _bskError(configData->bskLogger, "Error: designedController.guidInMsg wasn't connected.");
    }
    if (!VehicleConfigMsg_C_isLinked(&configData->vehConfigInMsg)) {
        _bskError(configData->bskLogger, "Error: designedController.vehConfigInMsg wasn't connected.");
    }
    if (RWArrayConfigMsg_C_isLinked(&configData->rwParamsInMsg) != RWSpeedMsg_C_isLinked(&configData->rwSpeedsInMsg)) {
        _bskError(configData->bskLogger, "Error: designedController needs both rwParamsInMsg and rwSpeedsInMsg, or none.");
    }
    if (!(configData->stepTime > 0.0) || configData->filterCount < 0 || configData->filterCount > 8
        || configData->stateCount < 0 || configData->stateCount > 24) {
        _bskError(configData->bskLogger, "Error: designedController has no valid stepTime, filterCount or stateCount.");
    }
    const VehicleConfigMsgPayload vehicle = VehicleConfigMsg_C_read(&configData->vehConfigInMsg);
    memcpy(configData->inertia, vehicle.ISCPntB_B, sizeof configData->inertia);
    if (RWArrayConfigMsg_C_isLinked(&configData->rwParamsInMsg)) {
        configData->wheels = RWArrayConfigMsg_C_read(&configData->rwParamsInMsg);
    } else {
        configData->wheels.numRW = 0;
    }
    memset(configData->integral, 0, sizeof configData->integral);
    memset(configData->atLimit, 0, sizeof configData->atLimit);
    memset(configData->states, 0, sizeof configData->states);
    memset(configData->filterStates, 0, sizeof configData->filterStates);
}

/*! @brief One step of the law. A torque that is not a number ends the run.
 @param configData the table
 @param callTime [ns] the time
 @param moduleID the module's number
*/
void Update_designedController(designedControllerConfig* configData, uint64_t callTime, int64_t moduleID)
{
    const AttGuidMsgPayload guidance = AttGuidMsg_C_read(&configData->guidInMsg);
    CmdTorqueBodyMsgPayload command = CmdTorqueBodyMsg_C_zeroMsgPayload();
    double* torque = command.torqueRequestBody;
    double error[9], law[3] = { 0.0, 0.0, 0.0 };
    int finite = 1;

    rotationVector(guidance.sigma_BR, error);
    for (int i = 0; i < 3; ++i) {
        error[3 + i] = guidance.omega_BR_B[i];
        if (fabs(error[i]) < configData->deadbandAngle[i] && fabs(error[3 + i]) < configData->deadbandRate[i]) {
            error[i] = 0.0;
            error[3 + i] = 0.0;
        }
        /* an axis at its limit does not wind up its integral, but lets it go back */
        if (!configData->atLimit[i] || error[i] * configData->integral[i] < 0.0) {
            configData->integral[i] =
              limited(configData->integral[i] + error[i] * configData->stepTime, configData->integralLimit[i]);
        }
        error[6 + i] = configData->integral[i];
    }
    internalStates(configData, error, law);
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 9; ++j) {
            law[i] += configData->gain[i][j] * error[j];
        }
        torque[i] = filtered(configData, i, -law[i]);
    }
    feedforward(configData, &guidance, torque);
    for (int i = 0; i < 3; ++i) {
        const double asked = torque[i];
        finite = finite && isfinite(asked);
        if (configData->maxTorque[i] > 0.0) {
            torque[i] = limited(asked, configData->maxTorque[i]);
        }
        configData->atLimit[i] = torque[i] != asked;
    }
    if (!finite) {
        _bskError(configData->bskLogger, "designedController: the torque command is not a number. The loop is unstable, "
                                         "or a value of the controller is too large.");
    }
    CmdTorqueBodyMsg_C_write(&command, &configData->cmdTorqueOutMsg, moduleID, callTime);
}
