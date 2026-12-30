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
/// The switch of a docking: `engine/docking.py` says when it joins and
/// releases (decisions MB-1 to MB-24).

#pragma once

#include "rotations.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"

#include <cstdint>

/// @brief Joined from the start or from the capture on, until the release;
/// then the push, for one step. The two events that change other modules are
/// calls to Python (a SWIG director): no other step runs Python.
class DockingControl : public SysModel {
  public:
    DockingControl() = default;
    ~DockingControl() override = default;

    /// @brief The ports.
    /// @param port1 in m from the point that `firstInMsg` gives
    /// @param port2 in m from the body origin of spacecraft 2
    /// @param joined the attitude of spacecraft 2 in the frame of what carries port 1 when joined, by rows
    void setPorts(const double port1[3], const double port2[3], const double joined[3][3]);

    /// @brief Puts spacecraft 2 on the port, called at a reset when it starts there.
    /// @param CurrentSimNanos the time in ns
    virtual void place(uint64_t CurrentSimNanos);

    /// @brief Sets the force of the push, called once at the release.
    virtual void prepare();

    /// @brief The switch at the start.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The switch of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> firstInMsg;   //!< what carries port 1
    ReadFunctor<SCStatesMsgPayload> secondInMsg;  //!< spacecraft 2
    Message<DeviceStatusMsgPayload> joinedOutMsg; //!< whether the ports are joined
    Message<DeviceStatusMsgPayload> pushOutMsg;   //!< whether the push acts
    bool startsDocked = false;                    //!< joined from the start on
    double captureDistance = 0.0;                 //!< [m] between the ports, at most
    double captureAngle = 0.0;                    //!< [rad] at most
    int64_t releaseNs = -1;                       //!< [ns]; -1: never
    double separationSpeed = 0.0;                 //!< [m/s] that the push gives

#ifndef SWIG
  private:
    bool together();
    void write(Message<DeviceStatusMsgPayload>& message, bool on, uint64_t now);

    sms::steps::Vector port1_{}, port2_{};
    sms::steps::Matrix joinedTurn_{};
    bool joined_ = false, done_ = false;
#endif
};
