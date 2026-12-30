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

/* A user's own attitude controller (SpaceMissionStudio, decision CTL-7): one
 * law for gains per axis, a gain matrix and a state space, with filters and
 * limits. The numbers are the user's table, which the app fills in. It has
 * the form of one of Basilisk's C modules, and stands where mrpFeedback does.
 *
 * With e the rotation vector from the reference to the body [rad], w the rate
 * error [rad/s] and q the integral of e [rad*s], each step computes
 *
 *     v = -(gain [e, w, q] + C x),   x := A x + B [e, w]
 *
 * then the filters about each axis, the feedforward and the limit.
 */
#ifndef SMS_DESIGNED_CONTROLLER_H
#define SMS_DESIGNED_CONTROLLER_H

#include "architecture/utilities/bskLogging.h"
#include "cMsgCInterface/AttGuidMsg_C.h"
#include "cMsgCInterface/CmdTorqueBodyMsg_C.h"
#include "cMsgCInterface/RWArrayConfigMsg_C.h"
#include "cMsgCInterface/RWSpeedMsg_C.h"
#include "cMsgCInterface/VehicleConfigMsg_C.h"
#include <stdint.h>

/*! @brief The table, and what the law keeps from one step to the next. */
typedef struct
{
    double gain[3][9];              //!< [-] about each axis: on e [N*m/rad], w [N*m*s/rad] and q [N*m/(rad*s)]
    double stepTime;                //!< [s] from one step to the next
    double integralLimit[3];        //!< [rad*s] the largest q
    double deadbandAngle[3];        //!< [rad] an axis with less error, and less rate error than below, rests
    double deadbandRate[3];         //!< [rad/s] of the deadband
    double maxTorque[3];            //!< [N*m] the largest torque about an axis; 0: no limit
    double knownTorque[3];          //!< [N*m] an outside torque to take out
    int32_t gyroscopic;             //!< [-] 1: take out the gyroscopic torque of the body and its wheels
    int32_t referenceAcceleration;  //!< [-] 1: add the torque that the reference's own motion needs
    int32_t filterCount;            //!< [-] filters in use
    int32_t filterAxes[8];          //!< [-] the axes that each filters: 1 x + 2 y + 4 z
    double filterValues[8][5];      //!< [-] b0, b1, b2, a1 and a2 of each filter
    int32_t stateCount;             //!< [-] states in use
    double stateA[24][24];          //!< [-] A, discrete at the step
    double stateB[24][6];           //!< [-] B
    double stateC[3][24];           //!< [-] C

    double integral[3];             //!< [rad*s] q
    int32_t atLimit[3];             //!< [-] 1: the torque was at its limit
    double states[24];              //!< [-] x
    double filterStates[8][6];      //!< [-] two for each axis
    double inertia[9];              //!< [kg*m^2] of the vehicle, from its message
    RWArrayConfigMsgPayload wheels; //!< [-] from their message

    AttGuidMsg_C guidInMsg;             //!< the attitude error
    VehicleConfigMsg_C vehConfigInMsg;  //!< the inertia
    RWArrayConfigMsg_C rwParamsInMsg;   //!< the wheels (optional, for their gyroscopic torque)
    RWSpeedMsg_C rwSpeedsInMsg;         //!< their speeds (optional)
    CmdTorqueBodyMsg_C cmdTorqueOutMsg; //!< the torque command

    BSKLogger* bskLogger; //!< BSK Logging
} designedControllerConfig;

#ifdef __cplusplus
extern "C"
{
#endif

    void SelfInit_designedController(designedControllerConfig* configData, int64_t moduleID);
    void Reset_designedController(designedControllerConfig* configData, uint64_t callTime, int64_t moduleID);
    void Update_designedController(designedControllerConfig* configData, uint64_t callTime, int64_t moduleID);

#ifdef __cplusplus
}
#endif

#endif
