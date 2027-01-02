/*

  SpaceMissionStudio

  Licensor: 0h3xn4 (https://github.com/0h3xn4)

  Licensed under the EUPL

  SPDX-License-Identifier: EUPL-1.2

  The European Union Public Licence v. 1.2 is in the files LICENSE
  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
  of every package. Third-party components, each under its own licence,
  are listed in THIRD_PARTY_NOTICES.

*/

/* The momentum management with the magnetic torque rods for Python: only what sets it up. */
%module rodMomentumManagement

%include "architecture/utilities/bskException.swg"
%default_bsk_exception();

%{
#include "rodMomentumManagement.h"
%}

%include "swig_c_wrap.i"
%c_wrap(rodMomentumManagement);

%include "architecture/msgPayloadDefC/ArrayMotorTorqueMsgPayload.h"
struct ArrayMotorTorqueMsg_C;
%include "architecture/msgPayloadDefC/MTBArrayConfigMsgPayload.h"
struct MTBArrayConfigMsg_C;
%include "architecture/msgPayloadDefC/MTBCmdMsgPayload.h"
struct MTBCmdMsg_C;
%include "architecture/msgPayloadDefC/RWArrayConfigMsgPayload.h"
struct RWArrayConfigMsg_C;
%include "architecture/msgPayloadDefC/RWSpeedMsgPayload.h"
struct RWSpeedMsg_C;
%include "architecture/msgPayloadDefC/TAMSensorBodyMsgPayload.h"
struct TAMSensorBodyMsg_C;

%pythoncode %{
import sys
protectAllClasses(sys.modules[__name__])
%}
