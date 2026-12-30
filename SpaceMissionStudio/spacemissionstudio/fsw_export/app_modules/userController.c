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

/* See userController.h. The law is the user's control_law.c. */
#include "userController.h"

#include <math.h>
#include <string.h>

static void cross(const double a[3], const double b[3], double out[3])
{
    out[0] = a[1] * b[2] - a[2] * b[1];
    out[1] = a[2] * b[0] - a[0] * b[2];
    out[2] = a[0] * b[1] - a[1] * b[0];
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

/*! @brief Makes the output message.
 @param configData the module
 @param moduleID the module's number
*/
void SelfInit_userController(userControllerConfig* configData, int64_t moduleID)
{
    (void)moduleID;
    CmdTorqueBodyMsg_C_init(&configData->cmdTorqueOutMsg);
}

/*! @brief Reads the inertia and the wheels, and starts the user's law.
 @param configData the module
 @param callTime [ns] the time
 @param moduleID the module's number
*/
void Reset_userController(userControllerConfig* configData, uint64_t callTime, int64_t moduleID)
{
    ControlLawSetup* setup = &configData->setup;
    (void)callTime;
    (void)moduleID;
    if (!AttGuidMsg_C_isLinked(&configData->guidInMsg) || !VehicleConfigMsg_C_isLinked(&configData->vehConfigInMsg)) {
        _bskError(configData->bskLogger, "Error: userController.guidInMsg or vehConfigInMsg wasn't connected.");
    }
    const VehicleConfigMsgPayload vehicle = VehicleConfigMsg_C_read(&configData->vehConfigInMsg);
    memset(setup, 0, sizeof *setup);
    setup->step_s = configData->stepTime;
    for (int i = 0; i < 9; ++i) {
        setup->inertia_kg_m2[i / 3][i % 3] = vehicle.ISCPntB_B[i];
    }
    if (RWArrayConfigMsg_C_isLinked(&configData->rwParamsInMsg) && RWSpeedMsg_C_isLinked(&configData->rwSpeedsInMsg)) {
        const RWArrayConfigMsgPayload wheels = RWArrayConfigMsg_C_read(&configData->rwParamsInMsg);
        setup->wheel_count = wheels.numRW < CONTROL_LAW_MAX_WHEELS ? wheels.numRW : CONTROL_LAW_MAX_WHEELS;
        for (int i = 0; i < setup->wheel_count; ++i) {
            memcpy(setup->wheel_axis[i], &wheels.GsMatrix_B[3 * i], sizeof setup->wheel_axis[i]);
            setup->wheel_inertia_kg_m2[i] = wheels.JsList[i];
            setup->wheel_max_torque_n_m[i] = wheels.uMax[i];
        }
    }
    control_law_init(setup);
}

/*! @brief One step of the user's law. A torque that is not a number ends the run.
 @param configData the module
 @param callTime [ns] the time
 @param moduleID the module's number
*/
void Update_userController(userControllerConfig* configData, uint64_t callTime, int64_t moduleID)
{
    const AttGuidMsgPayload guidance = AttGuidMsg_C_read(&configData->guidInMsg);
    CmdTorqueBodyMsgPayload command = CmdTorqueBodyMsg_C_zeroMsgPayload();
    ControlLawInput input;
    double transport[3];

    memset(&input, 0, sizeof input);
    input.time_s = (double)callTime * 1.0e-9;
    rotationVector(guidance.sigma_BR, input.error_rad);
    for (int i = 0; i < 3; ++i) {
        input.rate_error_rad_s[i] = guidance.omega_BR_B[i];
        input.target_rate_rad_s[i] = guidance.omega_RN_B[i];
        input.body_rate_rad_s[i] = guidance.omega_BR_B[i] + guidance.omega_RN_B[i];
    }
    cross(input.body_rate_rad_s, input.target_rate_rad_s, transport);
    for (int i = 0; i < 3; ++i) {
        input.target_acceleration_rad_s2[i] = guidance.domega_RN_B[i] - transport[i];
    }
    if (configData->setup.wheel_count > 0) {
        const RWSpeedMsgPayload speeds = RWSpeedMsg_C_read(&configData->rwSpeedsInMsg);
        memcpy(input.wheel_speed_rad_s, speeds.wheelSpeeds,
               (size_t)configData->setup.wheel_count * sizeof input.wheel_speed_rad_s[0]);
    }
    control_law_step(&input, command.torqueRequestBody);
    if (!isfinite(command.torqueRequestBody[0]) || !isfinite(command.torqueRequestBody[1])
        || !isfinite(command.torqueRequestBody[2])) {
        _bskError(configData->bskLogger, "control_law_step gave a torque that is not a number. The loop is unstable, "
                                         "or a value in control_law.c is wrong.");
    }
    CmdTorqueBodyMsg_C_write(&command, &configData->cmdTorqueOutMsg, moduleID, callTime);
}
