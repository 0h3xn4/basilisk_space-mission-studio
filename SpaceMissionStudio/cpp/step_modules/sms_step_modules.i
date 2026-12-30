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
/* The modules of a run that work in each step, for Python: it sets them up.
   A docking and an arm call Python at an event that changes another module of
   Basilisk, such as a release (a SWIG director). Every other step of theirs,
   and every step of the other modules, runs in C++ only. */
%module(directors="1", threads="1") sms_step_modules

%include "architecture/utilities/bskException.swg"
%default_bsk_exception();

%{
#include "approach.h"
#include "dockingControl.h"
#include "geodeticAccess.h"
#include "jointLoads.h"
#include "movePlan.h"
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
%include "architecture/msgPayloadDefC/ArrayEffectorLockMsgPayload.h"
%include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
%include "architecture/msgPayloadDefC/AttRefMsgPayload.h"
%include "architecture/msgPayloadDefC/CmdForceInertialMsgPayload.h"
%include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/ConstDynEffectorMsgPayload.h"
%include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
%include "architecture/msgPayloadDefC/HingedRigidBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/LinearTranslationRigidBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/NavTransMsgPayload.h"
%include "architecture/msgPayloadDefC/SCMassPropsMsgPayload.h"
%include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
%include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"
%include "architecture/msgPayloadDefC/TransRefMsgPayload.h"
%include "architecture/msgPayloadDefC/VehicleConfigMsgPayload.h"
struct AccessMsg_C;
struct ArrayEffectorLockMsg_C;
struct AttGuidMsg_C;
struct AttRefMsg_C;
struct CmdForceInertialMsg_C;
struct CmdTorqueBodyMsg_C;
struct ConstDynEffectorMsg_C;
struct DeviceStatusMsg_C;
struct HingedRigidBodyMsg_C;
struct LinearTranslationRigidBodyMsg_C;
struct NavTransMsg_C;
struct SCMassPropsMsg_C;
struct SCStatesMsg_C;
struct SpicePlanetStateMsg_C;
struct TransRefMsg_C;
struct VehicleConfigMsg_C;

%template() std::vector<double>;

%feature("director:except") {
    if ($error != nullptr) {
        throw Swig::DirectorMethodException();
    }
}
%feature("director") DockingControl;
%feature("nodirector") DockingControl::SelfInit;
%feature("nodirector") DockingControl::IntegratedInit;
%feature("nodirector") DockingControl::Reset;
%feature("nodirector") DockingControl::UpdateState;
%feature("director") MovePlan;
%feature("nodirector") MovePlan<HingedRigidBodyMsgPayload>::SelfInit;
%feature("nodirector") MovePlan<HingedRigidBodyMsgPayload>::IntegratedInit;
%feature("nodirector") MovePlan<LinearTranslationRigidBodyMsgPayload>::SelfInit;
%feature("nodirector") MovePlan<LinearTranslationRigidBodyMsgPayload>::IntegratedInit;
%feature("nodirector") MovePlan::Reset;
%feature("nodirector") MovePlan::UpdateState;

%include "approach.h"
%include "dockingControl.h"
%include "geodeticAccess.h"
%include "jointLoads.h"
%include "movePlan.h"
%include "planetOrientation.h"
%include "spacecraftCopies.h"
%template(HingedMovePlan) MovePlan<HingedRigidBodyMsgPayload>;
%template(SlidingMovePlan) MovePlan<LinearTranslationRigidBodyMsgPayload>;

%pythoncode %{
import sys
protectAllClasses(sys.modules[__name__])
%}
