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
/// The loads in the joints of an arm or a boom: `engine/joint_loads.py` says
/// how they follow from the motion (decisions MB-34 to MB-36).

#pragma once

#include "rotations.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/ConstDynEffectorMsgPayload.h"
#include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"

#include <cstdint>
#include <optional>
#include <vector>

/// @brief Reads the parts of one chain at the ends of the steps that end at a
/// record time, and keeps the loads of its joints.
class JointLoads : public SysModel {
  public:
    JointLoads() = default;

    /// @brief Adds the next segment, from the body outward.
    /// @param mass in kg
    /// @param inertia in kg m^2 about its center of mass, by rows
    /// @param point about which its joint's torque is, in m from its center of mass
    /// @param origin of its frame, in m from its center of mass
    void addSegment(double mass, const double inertia[3][3], const double point[3], const double origin[3]);

    /// @brief Adds a port of a docking.
    /// @param segment that carries it
    void addPort(int segment);

    /// @brief Forgets what it kept.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Reads the parts, and keeps the loads at a record time.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> recordTimes() const { return times_; }     //!< [s] of the records
    std::vector<double> forces() const { return forces_; }   //!< [N] three for each joint of each record
    std::vector<double> torques() const { return torques_; } //!< [N m] the same

    ReadFunctor<SCStatesMsgPayload> scInMsg;                         //!< the spacecraft's state
    std::vector<ReadFunctor<SCStatesMsgPayload>> segmentInMsgs;      //!< each segment's
    std::vector<ReadFunctor<ConstDynEffectorMsgPayload>> gripInMsgs; //!< each port's load
    std::vector<ReadFunctor<DeviceStatusMsgPayload>> joinedInMsgs;   //!< whether it is joined
    double logInterval = 0.0;                                        //!< [s] between two records

#ifndef SWIG
  private:
    using Vector = sms::steps::Vector;
    using Matrix = sms::steps::Matrix;
    struct Segment {
        double mass;
        Matrix inertia;
        Vector point, origin;
    };
    struct Part { // inertial, from the center of mass of the spacecraft
        Matrix turn;
        Vector center, speed, spin;
    };
    struct Grip {
        Vector force{}, torque{};
    };
    struct State {
        uint64_t now;
        Vector speed, pushed;
        std::vector<Part> parts;
        std::vector<Grip> grips;
    };

    State read(uint64_t now);
    void load(const State& before, const State& after, std::vector<double>& forces, std::vector<double>& torques) const;
    void keep(uint64_t now, const std::vector<double>& forces, const std::vector<double>& torques);
    bool due(uint64_t now) const;

    std::vector<Segment> segments_;
    std::vector<int> ports_;
    std::optional<State> before_;
    std::optional<uint64_t> last_;
    std::vector<double> times_, forces_, torques_;
#endif
};
