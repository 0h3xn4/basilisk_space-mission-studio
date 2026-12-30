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
/// The guided approach to a port: `engine/approach.py` says how it flies
/// (decisions MB-25 to MB-30).

#pragma once

#include "rotations.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
#include "architecture/msgPayloadDefC/AttRefMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdForceInertialMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/NavTransMsgPayload.h"
#include "architecture/msgPayloadDefC/SCMassPropsMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/TransRefMsgPayload.h"
#include "architecture/msgPayloadDefC/VehicleConfigMsgPayload.h"

#include <cstdint>
#include <optional>
#include <vector>

/// @brief Writes the references of the approach, and what Basilisk's laws read
/// with them: the state and the mass of the spacecraft.
class ApproachGuidance : public SysModel {
  public:
    ApproachGuidance() = default;

    /// @brief The ports.
    /// @param axes the frame of port 1 in the frame of what carries it, by rows
    /// @param offset from its origin to that of spacecraft 2 when joined, in m
    /// @param joined the attitude of spacecraft 2 in that frame when joined, by rows
    void setPort(const double axes[3][3], const double offset[3], const double joined[3][3]);

    /// @brief The way of port 2 as seen from port 1.
    /// @param standoff in m
    /// @param transferSpeed to the standoff point, in m/s
    /// @param hold there, in s
    /// @param closingSpeed from there, in m/s
    /// @param frequency of the position control, in Hz
    /// @param maxForce in N
    void setApproach(double standoff, double transferSpeed, double hold, double closingSpeed, double frequency,
                     double maxForce);

    /// @brief Forgets the way and what it kept.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Writes the references of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> recordTimes() const { return times_; }   //!< [s] of the records
    std::vector<double> errors() const { return errors_; } //!< [m] from the way, at each

    ReadFunctor<SCStatesMsgPayload> targetInMsg;    //!< what carries port 1
    ReadFunctor<SCStatesMsgPayload> ownInMsg;       //!< spacecraft 2
    ReadFunctor<SCMassPropsMsgPayload> massInMsg;   //!< its mass
    Message<NavTransMsgPayload> navOutMsg;          //!< its position and velocity
    Message<TransRefMsgPayload> refOutMsg;          //!< their references
    Message<AttRefMsgPayload> attRefOutMsg;         //!< the reference attitude
    Message<VehicleConfigMsgPayload> configOutMsg;  //!< the mass for the control
    int64_t startNs = 0;                            //!< [ns] of the approach
    double mu = 0.0;                                //!< [m^3/s^2] of the central body
    double logInterval = 0.0;                       //!< [s] between two records

#ifndef SWIG
  private:
    using Vector = sms::steps::Vector;
    using Matrix = sms::steps::Matrix;
    struct Point {
        Vector place{}, speed{}, acceleration{};
    };
    struct Way {
        Vector start, speed;
        double transfer, close, ramp; // [s]
    };

    double mass(uint64_t now);
    Way way(const Vector& place, const Vector& speed, double acceleration) const;
    Point at(double t) const;
    Point transfer(double t) const;

    Matrix axes_{}, joined_{};
    Vector offset_{};
    double standoff_ = 0.0, transferSpeed_ = 0.0, hold_ = 0.0, closing_ = 0.0, frequency_ = 0.0, maxForce_ = 0.0;
    std::optional<Way> way_;
    std::vector<double> times_, errors_;
#endif
};

/// @brief Limits the force of the position control and lets it act only in the
/// approach, and says which attitude guidance is in force.
class ApproachThrust : public SysModel {
  public:
    ApproachThrust() = default;

    /// @brief Forgets what it kept, and writes no force.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Writes the force and the guidance of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> recordTimes() const { return times_; }        //!< [s] of the records
    std::vector<double> forces() const { return forces_; }      //!< [N] at each
    std::vector<double> deltaVs() const { return deltaVs_; }    //!< [m/s] so far, at each

    ReadFunctor<SCStatesMsgPayload> ownInMsg;           //!< spacecraft 2
    ReadFunctor<SCMassPropsMsgPayload> massInMsg;       //!< its mass
    ReadFunctor<CmdForceInertialMsgPayload> forceInMsg; //!< the force of the position control
    ReadFunctor<DeviceStatusMsgPayload> joinedInMsg;    //!< whether the ports have joined
    ReadFunctor<AttGuidMsgPayload> ownGuidInMsg;        //!< the guidance of the spacecraft's own mode
    ReadFunctor<AttGuidMsgPayload> dockGuidInMsg;       //!< the guidance to the joined attitude
    Message<CmdForceInertialMsgPayload> forceOutMsg;    //!< the force that acts
    Message<CmdTorqueBodyMsgPayload> torqueOutMsg;      //!< with it: it acts at the center of mass
    Message<AttGuidMsgPayload> attGuidOutMsg;           //!< the guidance in force
    int64_t startNs = 0;                                //!< [ns] of the approach
    double maxForce = 0.0;                              //!< [N]
    double logInterval = 0.0;                           //!< [s] between two records

  private:
    void keep(uint64_t now, double size, double mass);

    bool wasJoined_ = false;
    double deltaV_ = 0.0, held_ = 0.0; // [m/s], [m/s^2]
    std::optional<uint64_t> last_;
    std::vector<double> times_, forces_, deltaVs_;
};
