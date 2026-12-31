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
   Some call Python at an event that changes another module of Basilisk, such
   as the release of a docking or a transmitter that starts, and for a decision
   of a debug run (a SWIG director). Every other step of theirs, and every step
   of the other modules, runs in C++ only. */
%module(directors="1", threads="1") sms_step_modules

%include "architecture/utilities/bskException.swg"
%default_bsk_exception();

%{
#include "approach.h"
#include "arrayDrive.h"
#include "attitudeModes.h"
#include "attitudeTimeline.h"
#include "busLoad.h"
#include "commsPointing.h"
#include "dockingControl.h"
#include "downlink.h"
#include "facetForces.h"
#include "formationControl.h"
#include "geodeticAccess.h"
#include "jacchiaRoberts.h"
#include "jointLoads.h"
#include "landmarks.h"
#include "liveView.h"
#include "messageStages.h"
#include "missionPlan.h"
#include "modeSwitch.h"
#include "movePlan.h"
#include "orbitBurns.h"
#include "planetOrientation.h"
#include "recorders.h"
#include "sensors.h"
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
%include "architecture/msgPayloadDefC/ArrayMotorTorqueMsgPayload.h"
%include "architecture/msgPayloadDefC/AtmoPropsMsgPayload.h"
%include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
%include "architecture/msgPayloadDefC/AttRefMsgPayload.h"
%include "architecture/msgPayloadDefC/CameraConfigMsgPayload.h"
%include "architecture/msgPayloadDefC/CmdForceBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/CmdForceInertialMsgPayload.h"
%include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/ConstDynEffectorMsgPayload.h"
%include "architecture/msgPayloadDefC/DataNodeUsageMsgPayload.h"
%include "architecture/msgPayloadDefC/DeviceCmdMsgPayload.h"
%include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
%include "architecture/msgPayloadDefC/EarthRadiationMsgPayload.h"
%include "architecture/msgPayloadDefC/EclipseMsgPayload.h"
%include "architecture/msgPayloadDefC/EphemerisMsgPayload.h"
%include "architecture/msgPayloadDefC/GroundStateMsgPayload.h"
%include "architecture/msgPayloadDefC/HingedRigidBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/LandmarkMsgPayload.h"
%include "architecture/msgPayloadDefC/LinearTranslationRigidBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/MTBCmdMsgPayload.h"
%include "architecture/msgPayloadDefC/MagneticFieldMsgPayload.h"
%include "architecture/msgPayloadDefC/NavAttMsgPayload.h"
%include "architecture/msgPayloadDefC/NavTransMsgPayload.h"
%include "architecture/msgPayloadDefC/OpNavCirclesMsgPayload.h"
%include "architecture/msgPayloadDefC/PowerStorageStatusMsgPayload.h"
%include "architecture/msgPayloadDefC/RWSpeedMsgPayload.h"
%include "architecture/msgPayloadDefC/SCMassPropsMsgPayload.h"
%include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
%include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"
%include "architecture/msgPayloadDefC/TAMSensorBodyMsgPayload.h"
%include "architecture/msgPayloadDefC/TransRefMsgPayload.h"
%include "architecture/msgPayloadDefC/VehicleConfigMsgPayload.h"
%include "architecture/msgPayloadDefC/WindMsgPayload.h"
%include "architecture/msgPayloadDefCpp/DataStorageStatusMsgPayload.h"
struct AccessMsg_C;
struct ArrayEffectorLockMsg_C;
struct ArrayMotorTorqueMsg_C;
struct AtmoPropsMsg_C;
struct AttGuidMsg_C;
struct AttRefMsg_C;
struct CameraConfigMsg_C;
struct CmdForceBodyMsg_C;
struct CmdForceInertialMsg_C;
struct CmdTorqueBodyMsg_C;
struct ConstDynEffectorMsg_C;
struct DataNodeUsageMsg_C;
struct DeviceCmdMsg_C;
struct DeviceStatusMsg_C;
struct EarthRadiationMsg_C;
struct EclipseMsg_C;
struct EphemerisMsg_C;
struct GroundStateMsg_C;
struct HingedRigidBodyMsg_C;
struct LandmarkMsg_C;
struct LinearTranslationRigidBodyMsg_C;
struct MTBCmdMsg_C;
struct MagneticFieldMsg_C;
struct NavAttMsg_C;
struct NavTransMsg_C;
struct OpNavCirclesMsg_C;
struct PowerStorageStatusMsg_C;
struct RWSpeedMsg_C;
struct SCMassPropsMsg_C;
struct SCStatesMsg_C;
struct SpicePlanetStateMsg_C;
struct TAMSensorBodyMsg_C;
struct TransRefMsg_C;
struct VehicleConfigMsg_C;
struct WindMsg_C;

%template() std::vector<double>;
%template() std::vector<int>;

%feature("director:except") {
    if ($error != nullptr) {
        throw Swig::DirectorMethodException();
    }
}
%feature("director") CommsPointing;
%feature("nodirector") CommsPointing::SelfInit;
%feature("nodirector") CommsPointing::IntegratedInit;
%feature("nodirector") CommsPointing::Reset;
%feature("nodirector") CommsPointing::UpdateState;
%feature("director") DataLedger;
%feature("nodirector") DataLedger::SelfInit;
%feature("nodirector") DataLedger::IntegratedInit;
%feature("nodirector") DataLedger::Reset;
%feature("nodirector") DataLedger::UpdateState;
%feature("director") LinkGate;
%feature("nodirector") LinkGate::SelfInit;
%feature("nodirector") LinkGate::IntegratedInit;
%feature("nodirector") LinkGate::Reset;
%feature("nodirector") LinkGate::UpdateState;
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

%feature("director") ConstantThrust;
%feature("nodirector") ConstantThrust::SelfInit;
%feature("nodirector") ConstantThrust::IntegratedInit;
%feature("nodirector") ConstantThrust::Reset;
%feature("nodirector") ConstantThrust::UpdateState;
%feature("director") FiniteBurn;
%feature("nodirector") FiniteBurn::SelfInit;
%feature("nodirector") FiniteBurn::IntegratedInit;
%feature("nodirector") FiniteBurn::Reset;
%feature("nodirector") FiniteBurn::UpdateState;
%feature("director") FormationBridge;
%feature("nodirector") FormationBridge::SelfInit;
%feature("nodirector") FormationBridge::IntegratedInit;
%feature("nodirector") FormationBridge::Reset;
%feature("nodirector") FormationBridge::UpdateState;
%feature("director") GeoStationKeeping;
%feature("nodirector") GeoStationKeeping::SelfInit;
%feature("nodirector") GeoStationKeeping::IntegratedInit;
%feature("nodirector") GeoStationKeeping::Reset;
%feature("nodirector") GeoStationKeeping::UpdateState;
%feature("director") LibrationStationKeeping;
%feature("nodirector") LibrationStationKeeping::SelfInit;
%feature("nodirector") LibrationStationKeeping::IntegratedInit;
%feature("nodirector") LibrationStationKeeping::Reset;
%feature("nodirector") LibrationStationKeeping::UpdateState;
%feature("director") PhasingKeeping;
%feature("nodirector") PhasingKeeping::SelfInit;
%feature("nodirector") PhasingKeeping::IntegratedInit;
%feature("nodirector") PhasingKeeping::Reset;
%feature("nodirector") PhasingKeeping::UpdateState;
%feature("director") RoeFormation;
%feature("nodirector") RoeFormation::SelfInit;
%feature("nodirector") RoeFormation::IntegratedInit;
%feature("nodirector") RoeFormation::Reset;
%feature("nodirector") RoeFormation::UpdateState;
%feature("director") StationKeeping;
%feature("nodirector") StationKeeping::SelfInit;
%feature("nodirector") StationKeeping::IntegratedInit;
%feature("nodirector") StationKeeping::Reset;
%feature("nodirector") StationKeeping::UpdateState;
%feature("director") EarthRadiationPush;
%feature("nodirector") EarthRadiationPush::SelfInit;
%feature("nodirector") EarthRadiationPush::IntegratedInit;
%feature("nodirector") EarthRadiationPush::Reset;
%feature("nodirector") EarthRadiationPush::UpdateState;
class DynamicEffector;
%feature("director") BusLoad;
%feature("nodirector") BusLoad::SelfInit;
%feature("nodirector") BusLoad::IntegratedInit;
%feature("nodirector") BusLoad::Reset;
%feature("nodirector") BusLoad::UpdateState;
%feature("director") PlanTimeline;
%feature("nodirector") PlanTimeline::SelfInit;
%feature("nodirector") PlanTimeline::IntegratedInit;
%feature("nodirector") PlanTimeline::Reset;
%feature("nodirector") PlanTimeline::UpdateState;
%feature("director") GnssReceiver;
%feature("nodirector") GnssReceiver::SelfInit;
%feature("nodirector") GnssReceiver::IntegratedInit;
%feature("nodirector") GnssReceiver::Reset;
%feature("nodirector") GnssReceiver::UpdateState;
%feature("director") FineSunSensor;
%feature("nodirector") FineSunSensor::SelfInit;
%feature("nodirector") FineSunSensor::IntegratedInit;
%feature("nodirector") FineSunSensor::Reset;
%feature("nodirector") FineSunSensor::UpdateState;
%feature("director") BlindedNavigation;
%feature("nodirector") BlindedNavigation::SelfInit;
%feature("nodirector") BlindedNavigation::IntegratedInit;
%feature("nodirector") BlindedNavigation::Reset;
%feature("nodirector") BlindedNavigation::UpdateState;
%feature("director") DiskCamera;
%feature("nodirector") DiskCamera::SelfInit;
%feature("nodirector") DiskCamera::IntegratedInit;
%feature("nodirector") DiskCamera::Reset;
%feature("nodirector") DiskCamera::UpdateState;
%feature("director") LandmarkKalman;
%feature("nodirector") LandmarkKalman::SelfInit;
%feature("nodirector") LandmarkKalman::IntegratedInit;
%feature("nodirector") LandmarkKalman::Reset;
%feature("nodirector") LandmarkKalman::UpdateState;
class DynamicObject;
class HubEffector;
%nodefaultctor ModeSource;
/* lists of Python for the numbers of the switch */
%naturalvar ModeSwitch::wheel_limits_rad_s;
%naturalvar ModeSwitch::tLog;
%naturalvar ModeSwitch::modeLog;
%naturalvar ModeSwitch::pointingErrorDegLog;
%naturalvar ModeSwitch::switchLog;
%naturalvar ModeSwitch::dueLog;
%include "busLoad.h"

%include "approach.h"
%include "arrayDrive.h"
%include "loggedModule.h"
%include "attitudeModes.h"
%include "attitudeTimeline.h"
%include "facetForces.h"
%include "jacchiaRoberts.h"
%include "modeSwitch.h"
%include "messageStages.h"
%include "missionPlan.h"
%include "recorders.h"
%include "sensors.h"
%include "landmarks.h"
%include "liveView.h"
%include "commsPointing.h"
%include "dockingControl.h"
%include "downlink.h"
%include "geodeticAccess.h"
%include "jointLoads.h"
%include "movePlan.h"
%include "orbitControl.h"
%include "stationKeeping.h"
%include "formationControl.h"
%include "orbitBurns.h"
%include "planetOrientation.h"
%include "spacecraftCopies.h"
%template(WheelBiasVector) std::vector<WheelBias>;
%template(HingedMovePlan) MovePlan<HingedRigidBodyMsgPayload>;
%template(SlidingMovePlan) MovePlan<LinearTranslationRigidBodyMsgPayload>;

%pythoncode %{
import sys
protectAllClasses(sys.modules[__name__])
%}
