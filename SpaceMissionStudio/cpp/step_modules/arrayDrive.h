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
/// The drive of a solar array that follows the Sun: `engine/array_drive.py` says
/// how it works.

#pragma once

#include "logs.hpp"
#include "rotations.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/HingedRigidBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <cstdint>
#include <optional>
#include <vector>

/// @brief The rate that turns the cell side to the Sun, for the effector that
/// carries the array, and with two axes the tip about the hinge line.
class SolarArrayDrive : public SysModel {
  public:
    SolarArrayDrive() = default;
    ~SolarArrayDrive() override = default;

    /// @brief The drive's axis and the cell normal at the angle 0, both unit vectors in the body frame.
    void setAxes(const std::vector<double>& axis, const std::vector<double>& normal);
    /// @brief The end stops in rad. A drive without a call has none.
    void setStops(double low, double high);
    /// @brief The gain in 1/s on the angle still to go, and the angle in rad between the Sun and the axis at which the
    /// drive stops.
    void setRules(double gain, double alongAxis);

    /// @brief The drive at rest, with the first tip.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The command of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> recordTimes() const { return times_; } //!< [s] of the records
    std::vector<double> targets() const { return targets_; }   //!< [rad] NaN while the drive stops
    std::vector<double> commands() const { return commands_; } //!< [rad/s]
    std::vector<double> sunAngles() const { return angles_; }  //!< [rad] between the cell normal and the Sun

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;           //!< the spacecraft
    ReadFunctor<SpicePlanetStateMsgPayload> sunInMsg;       //!< the Sun
    ReadFunctor<HingedRigidBodyMsgPayload> angleInMsg;      //!< the drive's angle
    ReadFunctor<SCStatesMsgPayload> panelStateInMsg;        //!< the panel
    Message<HingedRigidBodyMsgPayload> refOutMsg;           //!< the drive's rate
    Message<HingedRigidBodyMsgPayload> elevationRefOutMsg;  //!< the tip and its rate
    double maxRateRadS = 0.0;                               //!< [rad/s]
    bool twoAxis = false;                                   //!< whether the array also tips
    double elevationLimitRad = 0.0;                         //!< [rad]
    double elevationInitRad = 0.0;                          //!< [rad]
    double logInterval = 0.0;                               //!< [s] between two records

#ifndef SWIG
  private:
    using Vector = sms::steps::Vector;

    std::optional<double> sunAngle(const Vector& sun) const;
    double command(double rate, double left, double step) const;
    void tip(const Vector& sun, double drive, double step, uint64_t nanos);

    Vector axis_{}, normal_{}, side_{};
    double gain_ = 0.0;                          // [1/s]
    double alongAxis_ = 0.0;                     // [rad]
    std::optional<std::array<double, 2>> stops_; // [rad]
    std::optional<double> last_;                 // [s]
    std::optional<double> lastTarget_;           // [rad]
    double elevation_ = 0.0;                     // [rad]
    double elevationRate_ = 0.0;                 // [rad/s]
    sms::steps::LogThinner thinner_;
    std::vector<double> times_, targets_, commands_, angles_;
#endif
};
