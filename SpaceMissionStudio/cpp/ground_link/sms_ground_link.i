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

/* The ground link for Python: only what sets it up and reads its state. */
%module sms_ground_link

%include "architecture/utilities/bskException.swg"
%default_bsk_exception();

%{
#include "groundLink.h"
#include "groundCommands.h"
#include "groundTelemetry.h"
#include "portTelemetry.h"
#include "cfsModules.h"
#include "silExchange.h"
#include "firmwareBenches.h"
%}

%pythoncode %{
from Basilisk.architecture.swig_common_model import *
%}
%include "std_string.i"
%include "std_vector.i"
%template() std::vector<double>;
%template() std::vector<int>;
%include "stdint.i"
%include "swig_conly_data.i"
%include "sys_model.i"
%include "groundLink.h"
%include "groundTelemetry.h"
%include "portTelemetry.h"

%include "architecture/msgPayloadDefC/DeviceCmdMsgPayload.h"
%include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
%include "architecture/msgPayloadDefC/RWAvailabilityMsgPayload.h"
struct DeviceCmdMsg_C;
struct DeviceStatusMsg_C;
struct RWAvailabilityMsg_C;
%include "device_switch.h"
%ignore ProgramLink::nextForProgram;  /* for C++ only */
%ignore GroundCommands::nextForProgram;
%ignore CfsCommands::nextForProgram;
%include "program_link.hpp"
%include "groundCommands.h"

/* The link to NASA cFS (cpp/cfs). */
%include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
%include "architecture/msgPayloadDefC/EclipseMsgPayload.h"
%include "architecture/msgPayloadDefC/NavAttMsgPayload.h"
%include "architecture/msgPayloadDefC/PowerStorageStatusMsgPayload.h"
%include "architecture/msgPayloadDefC/RWSpeedMsgPayload.h"
struct AttGuidMsg_C;
struct EclipseMsg_C;
struct NavAttMsg_C;
struct PowerStorageStatusMsg_C;
struct RWSpeedMsg_C;
%include "cfsBus.h"
%naturalvar ModeSwitch::wheel_limits_rad_s;  /* a list of Python for it */
%include "modeSwitch.h"
%include "cfsModules.h"

/* The exchange with a flight software program (cpp/sil). */
%include "silStream.h"
%include "silExchange.h"

/* The firmware of devices, on their benches and in the closed loop (cpp/firmware). */
%include "architecture/msgPayloadDefC/ArrayMotorTorqueMsgPayload.h"
%include "architecture/msgPayloadDefC/MTBCmdMsgPayload.h"
%include "architecture/msgPayloadDefC/MTBMsgPayload.h"
%include "architecture/msgPayloadDefC/MagneticFieldMsgPayload.h"
%include "architecture/msgPayloadDefC/THRArrayOnTimeCmdMsgPayload.h"
struct ArrayMotorTorqueMsg_C;
struct MTBCmdMsg_C;
struct MTBMsg_C;
struct MagneticFieldMsg_C;
struct THRArrayOnTimeCmdMsg_C;
class DynamicObject;
%include "firmwareLink.h"
%include "firmwareBenches.h"

%pythoncode %{
import sys
protectAllClasses(sys.modules[__name__])
%}
