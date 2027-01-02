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

/* Bias-momentum control of the reaction wheels with magnetic torque rods
 * (SpaceMissionStudio, decisions ROD-1 to ROD-6).
 *
 * The law, its inputs and its outputs are those of Basilisk's module
 * mtbMomentumManagement (Autonomous Vehicle Systems Lab, University of
 * Colorado at Boulder, ISC licence, the notice above), which implements
 * E. Hogan and H. Schaub, "Three-Axis Attitude Control Using Redundant
 * Reaction Wheels with Continuous Momentum Dumping", Journal of Guidance,
 * Control, and Dynamics 38(10), 2015. This file is changed: it is not
 * Basilisk's, and Basilisk's authors have not reviewed it.
 *
 * What is different is how the rods' dipoles m are found. Both solve
 *
 *     b x (G m) = -t
 *
 * in the least-squares sense with the smallest m: b is the field, G has the
 * rods' axes as its columns and t is the torque that the rods should give.
 * Basilisk iterates (svdcmp), and now and then the iteration does not end in
 * 30 tries: the command of that step is then wrong. No rod can push along b,
 * so only two of the three equations say anything. This file writes those two
 * in two directions across b, and one rotation then makes their rows
 * perpendicular. The answer comes from a fixed number of operations.
 */
#ifndef SMS_ROD_MOMENTUM_MANAGEMENT_H
#define SMS_ROD_MOMENTUM_MANAGEMENT_H

#include "architecture/utilities/bskLogging.h"
#include "architecture/utilities/macroDefinitions.h"
#include "cMsgCInterface/ArrayMotorTorqueMsg_C.h"
#include "cMsgCInterface/MTBArrayConfigMsg_C.h"
#include "cMsgCInterface/MTBCmdMsg_C.h"
#include "cMsgCInterface/RWArrayConfigMsg_C.h"
#include "cMsgCInterface/RWSpeedMsg_C.h"
#include "cMsgCInterface/TAMSensorBodyMsg_C.h"
#include <stdint.h>

/*! @brief The settings, the messages, and the numbers of the last step. The names are those of mtbMomentumManagement. */
typedef struct
{
    double wheelSpeedBiases[MAX_EFF_CNT]; //!< [rad/s] the speeds that the wheels should have
    double cGain;                         //!< [1/s] gain on the wheels' momentum error

    RWArrayConfigMsg_C rwParamsInMsg;         //!< the wheels
    MTBArrayConfigMsg_C mtbParamsInMsg;       //!< the rods
    TAMSensorBodyMsg_C tamSensorBodyInMsg;    //!< the measured field in the body frame
    RWSpeedMsg_C rwSpeedsInMsg;               //!< the wheels' speeds
    ArrayMotorTorqueMsg_C rwMotorTorqueInMsg; //!< the wheels' torques from the attitude control

    MTBCmdMsg_C mtbCmdOutMsg;                  //!< the rods' dipoles
    ArrayMotorTorqueMsg_C rwMotorTorqueOutMsg; //!< the wheels' torques with their part of the momentum control

    BSKLogger* bskLogger;                  //!< BSK Logging
    double tauDesiredMTB_B[3];             //!< [N*m] torque of the rods on the body
    double tauDesiredRW_B[3];              //!< [N*m] torque of the wheels on the body, from the momentum control
    double hDeltaWheels_W[MAX_EFF_CNT];    //!< [N*m*s] momentum error of each wheel
    double hDeltaWheels_B[3];              //!< [N*m*s] momentum error of the wheels in the body frame
    double tauDesiredRW_W[MAX_EFF_CNT];    //!< [N*m] torque of each wheel, from the momentum control
    double tauIdealRW_W[MAX_EFF_CNT];      //!< [N*m] torque of each wheel that would take its error out
    double tauIdealRW_B[3];                //!< [N*m] the same in the body frame: what the rods should give
    double wheelSpeedError_W[MAX_EFF_CNT]; //!< [rad/s] speed of each wheel less its bias
    double GsInverse[3 * MAX_EFF_CNT];     //!< [-] the smallest wheel torques for a body torque, three numbers a wheel
    RWArrayConfigMsgPayload rwConfigParams;   //!< [-] the wheels, from their message
    MTBArrayConfigMsgPayload mtbConfigParams; //!< [-] the rods, from their message
} rodMomentumManagementConfig;

#ifdef __cplusplus
extern "C"
{
#endif

    void SelfInit_rodMomentumManagement(rodMomentumManagementConfig* configData, int64_t moduleID);
    void Reset_rodMomentumManagement(rodMomentumManagementConfig* configData, uint64_t callTime, int64_t moduleID);
    void Update_rodMomentumManagement(rodMomentumManagementConfig* configData, uint64_t callTime, int64_t moduleID);

#ifdef __cplusplus
}
#endif

#endif
