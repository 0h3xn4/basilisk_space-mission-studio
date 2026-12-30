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

/* The place of a user's own control law in the flight software (SpaceMissionStudio, decision CTL-9): it reads the
 * messages of the controller that it stands for, calls control_law.h's functions and writes the torque command. It
 * has the form of one of Basilisk's C modules. */
#ifndef SMS_USER_CONTROLLER_H
#define SMS_USER_CONTROLLER_H

#include "control_law.h"
#include "architecture/utilities/bskLogging.h"
#include "cMsgCInterface/AttGuidMsg_C.h"
#include "cMsgCInterface/CmdTorqueBodyMsg_C.h"
#include "cMsgCInterface/RWArrayConfigMsg_C.h"
#include "cMsgCInterface/RWSpeedMsg_C.h"
#include "cMsgCInterface/VehicleConfigMsg_C.h"
#include <stdint.h>

/*! @brief The step, and what the law gets. */
typedef struct
{
    double stepTime;       //!< [s] from one step to the next
    ControlLawSetup setup; //!< [-] from the messages, at a reset

    AttGuidMsg_C guidInMsg;             //!< the attitude error
    VehicleConfigMsg_C vehConfigInMsg;  //!< the inertia
    RWArrayConfigMsg_C rwParamsInMsg;   //!< the wheels (optional)
    RWSpeedMsg_C rwSpeedsInMsg;         //!< their speeds (optional)
    CmdTorqueBodyMsg_C cmdTorqueOutMsg; //!< the torque command

    BSKLogger* bskLogger; //!< BSK Logging
} userControllerConfig;

#ifdef __cplusplus
extern "C"
{
#endif

    void SelfInit_userController(userControllerConfig* configData, int64_t moduleID);
    void Reset_userController(userControllerConfig* configData, uint64_t callTime, int64_t moduleID);
    void Update_userController(userControllerConfig* configData, uint64_t callTime, int64_t moduleID);

#ifdef __cplusplus
}
#endif

#endif
