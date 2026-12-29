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
%}

%pythoncode %{
from Basilisk.architecture.swig_common_model import *
%}
%include "std_string.i"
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
%include "groundCommands.h"

%pythoncode %{
import sys
protectAllClasses(sys.modules[__name__])
%}
