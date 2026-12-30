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
/* The modules of a run that work in each step, for Python: it sets them up. */
%module sms_step_modules

%include "architecture/utilities/bskException.swg"
%default_bsk_exception();

%{
#include "geodeticAccess.h"
#include "planetOrientation.h"
#include "spacecraftCopies.h"
%}

%pythoncode %{
from Basilisk.architecture.swig_common_model import *
%}
%include "std_string.i"
%include "std_vector.i"
%include "stdint.i"
%include "swig_conly_data.i"
%include "sys_model.i"

%include "architecture/msgPayloadDefC/AccessMsgPayload.h"
%include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
%include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"
struct AccessMsg_C;
struct SCStatesMsg_C;
struct SpicePlanetStateMsg_C;
%include "geodeticAccess.h"
%include "planetOrientation.h"
%include "spacecraftCopies.h"

%pythoncode %{
import sys
protectAllClasses(sys.modules[__name__])
%}
