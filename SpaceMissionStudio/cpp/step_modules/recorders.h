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
/// Modules that only record: the sloshing propellant and the disturbance torques.

#pragma once

#include "loggedModule.h"
#include "rotations.hpp"

#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/CmdForceBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/MagneticFieldMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <array>
#include <cstdint>
#include <string>
#include <vector>

class DynamicEffector;
class DynamicObject;

/// @brief Records states of a spacecraft by their names.
class StateRecorder : public LoggedModule {
  public:
    StateRecorder() = default;
    ~StateRecorder() override = default;

    /// @brief The spacecraft.
    /// @param spacecraft it must live longer than this module
    void setSpacecraft(DynamicObject* spacecraft) { spacecraft_ = spacecraft; }

    /// @brief One more state.
    /// @param name its name in Basilisk's dynamics manager, and of its log
    void addState(const std::string& name) { names_.push_back(name); }

    /// @brief Empties the logs.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The states of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

#ifndef SWIG
  private:
    DynamicObject* spacecraft_ = nullptr;
    std::vector<std::string> names_;
#endif
};

/// @brief Records the four disturbance torques of a spacecraft about its centre of mass.
class DisturbanceTorques : public LoggedModule {
  public:
    DisturbanceTorques() = default;
    ~DisturbanceTorques() override = default;

    /// @brief The spacecraft's constants.
    /// @param inertia its nine numbers in kg*m^2
    /// @param centreOfMass from the body's origin in m
    /// @param dipole of the magnetic torque in A*m^2
    void setBody(const std::vector<double>& inertia, const std::vector<double>& centreOfMass,
                 const std::vector<double>& dipole);

    /// @brief The effector of the air's force.
    /// @param effector it must live longer than this module
    void setAir(DynamicEffector* effector) { sources_[0].effector = effector; }

    /// @brief The effector of the sunlight's force.
    /// @param effector it must live longer than this module
    void setSunlight(DynamicEffector* effector) { sources_[1].effector = effector; }

    /// @brief The torques of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    double mu = 0.0;                                         //!< [m^3/s^2] of the planet
    ReadFunctor<SCStatesMsgPayload> stateInMsg;              //!< the spacecraft
    ReadFunctor<SpicePlanetStateMsgPayload> planetInMsg;     //!< the planet, or not linked: at the origin
    ReadFunctor<MagneticFieldMsgPayload> fieldInMsg;         //!< the magnetic field, or not linked
    ReadFunctor<CmdForceBodyMsgPayload> airForceInMsg;       //!< the air's force of a module of this extension
    ReadFunctor<CmdTorqueBodyMsgPayload> airTorqueInMsg;     //!< its torque
    ReadFunctor<CmdForceBodyMsgPayload> sunlightForceInMsg;  //!< the sunlight's force of a module of this extension
    ReadFunctor<CmdTorqueBodyMsgPayload> sunlightTorqueInMsg; //!< its torque

#ifndef SWIG
  private:
    struct Source {
        const char* forceLog;
        const char* torqueLog;
        DynamicEffector* effector;
    };

    std::array<Source, 2> sources_{ { { "aeroForce", "aero", nullptr }, { "srpForce", "srp", nullptr } } };
    sms::steps::Matrix inertia_{};
    sms::steps::Vector centre_{}, dipole_{};
#endif
};
