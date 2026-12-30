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
/// The switch between two attitude guidances, one to the Sun and one to a
/// ground station: `engine/fsw.py` says how it is used.

#pragma once

#include "busLoad.h"
#include "logs.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AccessMsgPayload.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"

#include <cstdint>
#include <optional>
#include <vector>

/// @brief Repeats the guidance to the station while the station sees the
/// spacecraft, and the one to the Sun otherwise. The transmitter's power is a
/// call to Python (a SWIG director), when it changes.
class CommsPointing : public SysModel, public ModeSource {
  public:
    CommsPointing() = default;
    ~CommsPointing() override = default;

    /// @brief Switches the transmitter's power, called when it changes.
    /// @param on whether the station sees the spacecraft
    virtual void transmit(bool on);

    /// @brief The transmitter without power.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The guidance of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> recordTimes() const { return times_; } //!< [s] of the records
    std::vector<double> modes() const { return modes_; }       //!< 1: to the station
    std::vector<double> errors() const { return errors_; }     //!< [deg] from the guidance in use

    ReadFunctor<AccessMsgPayload> accessInMsg;     //!< the station's access
    ReadFunctor<AttGuidMsgPayload> sunGuidInMsg;   //!< the guidance to the Sun
    ReadFunctor<AttGuidMsgPayload> commsGuidInMsg; //!< the guidance to the station
    Message<AttGuidMsgPayload> attGuidOutMsg;      //!< the one in use
    bool activeComms = false;                      //!< whether it is the one to the station
    bool drivesPower = false;                      //!< the transmitter's power counts
    double logInterval = 0.0;                      //!< [s] between two records

#ifndef SWIG
    int mode() const override { return activeComms ? 1 : 0; }

  private:
    std::optional<bool> powered_;
    sms::steps::LogThinner thinner_;
    std::vector<double> times_, modes_, errors_;
#endif
};
