/*
 ISC License

 Copyright (c) 2021, Autonomous Vehicle Systems Lab, University of Colorado at Boulder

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

/* The law, its source and what this file changes are in rodMomentumManagement.h. The Python module of the same name
 * (engine/rod_momentum.py) does the same operations in the same order, so both give the same bits. */
#include "rodMomentumManagement.h"

#include <math.h>
#include <string.h>

/* [T] the least field across a combination of rods that can be used: below it, they give no torque (as in Basilisk) */
#define LEAST_FIELD 1.0e-11
/* [-] the least determinant of the wheels' axes times their transpose: below it, they do not give a torque about
 * every axis, and the momentum control leaves the rest of the torque alone */
#define LEAST_DETERMINANT 1.0e-12

static double dot(const double a[3], const double b[3])
{
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

static void cross(const double a[3], const double b[3], double out[3])
{
    out[0] = a[1] * b[2] - a[2] * b[1];
    out[1] = a[2] * b[0] - a[0] * b[2];
    out[2] = a[0] * b[1] - a[1] * b[0];
}

/* Two directions across the unit vector u that make a right-handed frame with it: first x second = u */
static void across(const double u[3], double first[3], double second[3])
{
    double axis[3] = { 0.0, 0.0, 0.0 };
    int least = 0; /* the body axis that is farthest from u */
    double length;
    for (int i = 1; i < 3; ++i) {
        if (fabs(u[i]) < fabs(u[least])) {
            least = i;
        }
    }
    axis[least] = 1.0;
    cross(u, axis, first);
    length = sqrt(dot(first, first));
    for (int i = 0; i < 3; ++i) {
        first[i] = first[i] / length;
    }
    cross(u, first, second);
}

/* [A*m^2] The smallest dipoles whose torque is nearest to the wanted one [N*m], in the field [T] */
static void rodDipoles(const MTBArrayConfigMsgPayload* rods, const double field[3], const double wanted[3], double* dipoles)
{
    const int count = rods->numMTB;
    const double size = sqrt(dot(field, field)); /* [T] */
    double u[3], directions[2][3], sides[2], rows[2][MAX_EFF_CNT];
    double squares[2] = { 0.0, 0.0 };
    double product = 0.0;
    if (!(size >= LEAST_FIELD)) {
        return;
    }
    for (int i = 0; i < 3; ++i) {
        u[i] = field[i] / size;
    }
    across(u, directions[0], directions[1]);
    /* The torque of a rod g of 1 A*m^2 about a direction e is e . (g x b) = g . (b x e), and u x first = second,
     * u x second = -first. */
    sides[0] = dot(directions[0], wanted);
    sides[1] = dot(directions[1], wanted);
    for (int j = 0; j < count; ++j) {
        const double g[3] = { rods->GtMatrix_B[j], rods->GtMatrix_B[count + j], rods->GtMatrix_B[2 * count + j] };
        rows[0][j] = size * dot(g, directions[1]);
        rows[1][j] = -size * dot(g, directions[0]);
        squares[0] += rows[0][j] * rows[0][j];
        squares[1] += rows[1][j] * rows[1][j];
        product += rows[0][j] * rows[1][j];
    }
    /* One Jacobi rotation makes the two rows perpendicular */
    if (product != 0.0) {
        const double zeta = (squares[1] - squares[0]) / (2.0 * product);
        const double t = (zeta < 0.0 ? -1.0 : 1.0) / (fabs(zeta) + sqrt(1.0 + zeta * zeta));
        const double c = 1.0 / sqrt(1.0 + t * t);
        const double s = c * t;
        const double side = sides[0];
        sides[0] = c * side - s * sides[1];
        sides[1] = s * side + c * sides[1];
        for (int j = 0; j < count; ++j) {
            const double value = rows[0][j];
            rows[0][j] = c * value - s * rows[1][j];
            rows[1][j] = s * value + c * rows[1][j];
        }
    }
    for (int i = 0; i < 2; ++i) {
        double square = 0.0; /* [T^2] */
        for (int j = 0; j < count; ++j) {
            square += rows[i][j] * rows[i][j];
        }
        if (sqrt(square) >= LEAST_FIELD) {
            const double share = sides[i] / square;
            for (int j = 0; j < count; ++j) {
                dipoles[j] += share * rows[i][j];
            }
        }
    }
}

/* The smallest wheel torques for a torque on the body: the transpose of the axes times the inverse of axes * transpose */
static void wheelShares(rodMomentumManagementConfig* c)
{
    const int count = c->rwConfigParams.numRW;
    const double* axes = c->rwConfigParams.GsMatrix_B; /* three numbers for each wheel */
    double m[3][3], inverse[3][3];
    double determinant;
    memset(c->GsInverse, 0, sizeof c->GsInverse);
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) {
            m[i][j] = 0.0;
            for (int k = 0; k < count; ++k) {
                m[i][j] += axes[3 * k + i] * axes[3 * k + j];
            }
        }
    }
    cross(m[1], m[2], inverse[0]); /* m is symmetric, and so is its inverse */
    cross(m[2], m[0], inverse[1]);
    cross(m[0], m[1], inverse[2]);
    determinant = dot(m[0], inverse[0]);
    if (!(determinant > LEAST_DETERMINANT)) {
        return;
    }
    for (int k = 0; k < count; ++k) {
        for (int i = 0; i < 3; ++i) {
            c->GsInverse[3 * k + i] = dot(inverse[i], &axes[3 * k]) / determinant;
        }
    }
}

/* The sum over the wheels of each one's axis times its number, in the body frame */
static void toBody(const RWArrayConfigMsgPayload* wheels, const double* values, double out[3])
{
    for (int i = 0; i < 3; ++i) {
        out[i] = 0.0;
        for (int k = 0; k < wheels->numRW; ++k) {
            out[i] += wheels->GsMatrix_B[3 * k + i] * values[k];
        }
    }
}

/*! @brief Makes the output messages.
 @param configData the settings
 @param moduleID the module's number
*/
void SelfInit_rodMomentumManagement(rodMomentumManagementConfig* configData, int64_t moduleID)
{
    (void)moduleID;
    MTBCmdMsg_C_init(&configData->mtbCmdOutMsg);
    ArrayMotorTorqueMsg_C_init(&configData->rwMotorTorqueOutMsg);
}

/*! @brief Reads the wheels and the rods.
 @param configData the settings
 @param callTime [ns] the time
 @param moduleID the module's number
*/
void Reset_rodMomentumManagement(rodMomentumManagementConfig* configData, uint64_t callTime, int64_t moduleID)
{
    (void)callTime;
    (void)moduleID;
    if (!RWArrayConfigMsg_C_isLinked(&configData->rwParamsInMsg)) {
        _bskError(configData->bskLogger, "Error: rodMomentumManagement.rwParamsInMsg is not connected.");
    }
    if (!MTBArrayConfigMsg_C_isLinked(&configData->mtbParamsInMsg)) {
        _bskError(configData->bskLogger, "Error: rodMomentumManagement.mtbParamsInMsg is not connected.");
    }
    if (!TAMSensorBodyMsg_C_isLinked(&configData->tamSensorBodyInMsg)) {
        _bskError(configData->bskLogger, "Error: rodMomentumManagement.tamSensorBodyInMsg is not connected.");
    }
    if (!RWSpeedMsg_C_isLinked(&configData->rwSpeedsInMsg)) {
        _bskError(configData->bskLogger, "Error: rodMomentumManagement.rwSpeedsInMsg is not connected.");
    }
    if (!ArrayMotorTorqueMsg_C_isLinked(&configData->rwMotorTorqueInMsg)) {
        _bskError(configData->bskLogger, "Error: rodMomentumManagement.rwMotorTorqueInMsg is not connected.");
    }
    configData->rwConfigParams = RWArrayConfigMsg_C_read(&configData->rwParamsInMsg);
    configData->mtbConfigParams = MTBArrayConfigMsg_C_read(&configData->mtbParamsInMsg);
    if (configData->rwConfigParams.numRW < 0 || configData->rwConfigParams.numRW > MAX_EFF_CNT
        || configData->mtbConfigParams.numMTB < 0 || configData->mtbConfigParams.numMTB > MAX_EFF_CNT) {
        _bskError(configData->bskLogger, "Error: rodMomentumManagement has no valid number of wheels or rods.");
    }
    wheelShares(configData);
}

/*! @brief The rods' dipoles of a step, and the wheels' torques that go with them.
 @param configData the settings
 @param callTime [ns] the time
 @param moduleID the module's number
*/
void Update_rodMomentumManagement(rodMomentumManagementConfig* configData, uint64_t callTime, int64_t moduleID)
{
    const RWArrayConfigMsgPayload* wheels = &configData->rwConfigParams;
    const MTBArrayConfigMsgPayload* rods = &configData->mtbConfigParams;
    const TAMSensorBodyMsgPayload field = TAMSensorBodyMsg_C_read(&configData->tamSensorBodyInMsg);
    const RWSpeedMsgPayload speeds = RWSpeedMsg_C_read(&configData->rwSpeedsInMsg);
    ArrayMotorTorqueMsgPayload torques = ArrayMotorTorqueMsg_C_read(&configData->rwMotorTorqueInMsg);
    MTBCmdMsgPayload command = MTBCmdMsg_C_zeroMsgPayload();
    double dipole[3] = { 0.0, 0.0, 0.0 }; /* [A*m^2] of all rods, in the body frame */
    double missing[3];                    /* [N*m] what the rods give more than asked */

    for (int k = 0; k < wheels->numRW; ++k) {
        configData->wheelSpeedError_W[k] = speeds.wheelSpeeds[k] - configData->wheelSpeedBiases[k];
        configData->hDeltaWheels_W[k] = wheels->JsList[k] * configData->wheelSpeedError_W[k];
        configData->tauIdealRW_W[k] = -configData->cGain * configData->hDeltaWheels_W[k];
    }
    toBody(wheels, configData->hDeltaWheels_W, configData->hDeltaWheels_B);
    toBody(wheels, configData->tauIdealRW_W, configData->tauIdealRW_B);

    rodDipoles(rods, field.tam_B, configData->tauIdealRW_B, command.mtbDipoleCmds);
    for (int j = 0; j < rods->numMTB; ++j) {
        if (command.mtbDipoleCmds[j] > rods->maxMtbDipoles[j]) {
            command.mtbDipoleCmds[j] = rods->maxMtbDipoles[j];
        } else if (command.mtbDipoleCmds[j] < -rods->maxMtbDipoles[j]) {
            command.mtbDipoleCmds[j] = -rods->maxMtbDipoles[j];
        }
        for (int i = 0; i < 3; ++i) {
            dipole[i] += rods->GtMatrix_B[i * rods->numMTB + j] * command.mtbDipoleCmds[j];
        }
    }
    cross(dipole, field.tam_B, configData->tauDesiredMTB_B);

    /* The wheels give back what the rods do to the body, and take their own errors out where that turns nothing */
    for (int i = 0; i < 3; ++i) {
        missing[i] = configData->tauDesiredMTB_B[i] - configData->tauIdealRW_B[i];
    }
    for (int k = 0; k < wheels->numRW; ++k) {
        configData->tauDesiredRW_W[k] = configData->tauIdealRW_W[k] + dot(&configData->GsInverse[3 * k], missing);
        torques.motorTorque[k] += configData->tauDesiredRW_W[k];
    }
    toBody(wheels, configData->tauDesiredRW_W, configData->tauDesiredRW_B);
    for (int i = 0; i < 3; ++i) {
        configData->tauDesiredRW_B[i] = -configData->tauDesiredRW_B[i];
    }

    MTBCmdMsg_C_write(&command, &configData->mtbCmdOutMsg, moduleID, callTime);
    ArrayMotorTorqueMsg_C_write(&torques, &configData->rwMotorTorqueOutMsg, moduleID, callTime);
}
