//
//  SpaceMissionStudio
//
//  Licensor: 0h3xn4 (https://github.com/0h3xn4)
//
//  Licensed under the EUPL
//
//  SPDX-License-Identifier: EUPL-1.2
//
//  The European Union Public Licence v. 1.2 is in the files LICENSE
//  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
//  of every package. Third-party components, each under its own licence,
//  are listed in THIRD_PARTY_NOTICES.
//

/// One spacecraft's link to a ground tool, for a whole run
/// A user's own controller as a module of Basilisk (decision CTL-7): the law of controllerLaw.c with a table that the
/// app writes before the run. No Python runs in its step.
#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/RWArrayConfigMsgPayload.h"
#include "architecture/msgPayloadDefC/RWSpeedMsgPayload.h"
#include "architecture/msgPayloadDefC/VehicleConfigMsgPayload.h"
#include "architecture/utilities/bskLogging.h"

#include "controllerLaw.h"

#include <cstdint>
#include <vector>

/// @brief Turns the attitude error into a torque command, as the user's table says.
class DesignedController : public SysModel {
  public:
    /// @brief The gains, row by row.
    /// @param gain 27 numbers: per body axis those of the angle [N m/rad], the rate [N m s/rad] and the integral
    void setGain(const std::vector<double>& gain);
    /// @brief The law's internal states, discrete at the step: x := A x + B [e, w], and C x added to the law.
    /// @param a n x n numbers, row by row
    /// @param b n x 6 numbers
    /// @param c 3 x n numbers
    void setStates(const std::vector<double>& a, const std::vector<double>& b, const std::vector<double>& c);
    /// @brief Adds a filter on the torque, after those before it.
    /// @param axes the body axes that it filters: 1 x + 2 y + 4 z
    /// @param coefficients b0, b1, b2, a1, a2
    void addFilter(int axes, const std::vector<double>& coefficients);
    /// @brief The limits, three numbers each.
    /// @param integral the largest integral of the error [rad s]
    /// @param torque the largest torque about an axis [N m], 0 for none
    void setLimits(const std::vector<double>& integral, const std::vector<double>& torque);
    /// @brief An axis with less error and less rate error than these rests. Three numbers each.
    /// @param angle [rad]
    /// @param rate [rad/s]
    void setDeadband(const std::vector<double>& angle, const std::vector<double>& rate);
    /// @brief What the law adds without an error.
    /// @param gyroscopic take out the gyroscopic torque of the body and its wheels
    /// @param referenceAcceleration add the torque that the reference's own motion needs
    /// @param knownTorque an outside torque to take out [N m]
    void setFeedforward(bool gyroscopic, bool referenceAcceleration, const std::vector<double>& knownTorque);
    /// @brief The time from one step to the next.
    /// @param stepS [s]
    void setStep(double stepS) { table_.stepS = stepS; }

    /// @brief Reads the inertia and starts the law from zero.
    /// @param currentSimNanos the time in ns
    void Reset(std::uint64_t currentSimNanos) override;
    /// @brief One step of the law.
    /// @param currentSimNanos the time in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    ReadFunctor<AttGuidMsgPayload> guidInMsg;             //!< the attitude error
    ReadFunctor<VehicleConfigMsgPayload> vehConfigInMsg;  //!< the inertia
    ReadFunctor<RWArrayConfigMsgPayload> rwParamsInMsg;   //!< optional: the wheels, for their gyroscopic torque
    ReadFunctor<RWSpeedMsgPayload> rwSpeedsInMsg;         //!< optional: their speeds
    Message<CmdTorqueBodyMsgPayload> cmdTorqueOutMsg;     //!< the torque command
    BSKLogger bskLogger;                                  //!< Basilisk's log

  private:
    SmsControllerTable table_{};
    SmsControllerState state_{};
    RWArrayConfigMsgPayload wheels_{};
};
