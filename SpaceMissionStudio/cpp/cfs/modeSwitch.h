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

/// The switch between the pointing modes of a run with cFS (docs/cfs/CFS_PLAN.md, 7.3): the same work as
/// engine/mode_manager.py, which stays for the runs without cFS, and the modes that a command asks for.
#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
#include "architecture/msgPayloadDefC/EclipseMsgPayload.h"
#include "architecture/msgPayloadDefC/NavAttMsgPayload.h"
#include "architecture/msgPayloadDefC/PowerStorageStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/RWSpeedMsgPayload.h"

#include <array>
#include <cstdint>
#include <map>
#include <vector>

/// @brief The guidance of one mode.
class ModeGuidance {
  public:
    ReadFunctor<AttGuidMsgPayload> guidInMsg;  //!< its attitude error
};

/// @brief Passes on the guidance of the mode in force. The modes have numbers from 0, the spacecraft's own first.
class ModeSwitch : public SysModel {
  public:
    /// @brief What a transition can look at, as schema.flight_software.MODE_SIGNALS.
    enum Signal { PointingError, BodyRate, WheelSpeed, Battery, Sunlight, TimeInMode, ElapsedTime };
    /// @brief A transition from any mode.
    static constexpr int AnyMode = -1;
    /// @brief How many signals there are.
    static constexpr int Signals = ElapsedTime + 1;

    /// @brief The next mode; it must live longer than this module.
    /// @param guidance its guidance
    void addMode(ModeGuidance* guidance) { guidance_.push_back(guidance); }
    /// @brief The next transition. In each step the first one that is due acts.
    /// @param from the mode that it leaves, or AnyMode
    /// @param to the mode that it starts
    /// @param signal the number of its Signal
    /// @param above whether the signal must be above the value, else below it
    /// @param value the value, in the unit of the signal
    /// @param holdS for how long [s]
    void addTransition(int from, int to, int signal, bool above, double value, double holdS);

    /// @brief Takes all transitions away.
    void clearTransitions() { transitions_.clear(); }

    /// @brief Starts in the first mode.
    /// @param currentSimNanos the time in ns
    void Reset(std::uint64_t currentSimNanos) override;
    /// @brief Looks at the transitions, and passes on the guidance.
    /// @param currentSimNanos the time in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// @brief Starts a mode by a command.
    /// @param mode its number; it must be one of the modes
    /// @param currentSimNanos the time in ns
    void command(int mode, std::uint64_t currentSimNanos);

    Message<AttGuidMsgPayload> attGuidOutMsg;                  //!< the guidance of the mode in force
    ReadFunctor<NavAttMsgPayload> navInMsg;                    //!< for the body rate
    ReadFunctor<PowerStorageStatusMsgPayload> batteryInMsg;    //!< for the battery
    ReadFunctor<EclipseMsgPayload> eclipseInMsg;               //!< for the sunlight
    ReadFunctor<RWSpeedMsgPayload> rwSpeedsInMsg;              //!< for the wheel speeds

    double battery_capacity_ws = 0.0;         //!< [W*s] of the battery
    std::vector<double> wheel_limits_rad_s;   //!< [rad/s] each wheel's largest speed
    double record_interval_s = 0.0;           //!< [s] between two entries of the logs; 0: each step
    bool decides = true;                      //!< false: the app LC of cFS decides, and dueLog tells when this would have
    int active = 0;                           //!< the mode in force
    std::vector<double> tLog;                 //!< [s] when each entry of the logs was made
    std::vector<double> modeLog;              //!< the mode in force
    std::vector<double> pointingErrorDegLog;  //!< [deg] the angle from the attitude it asks for
    std::vector<double> switchLog;            //!< of each switch: time [s], transition (-1: a command), mode
    std::vector<double> dueLog;               //!< while another one decides: time [s], transition

#ifndef SWIG
    /// The value of each Signal in the last step, in this order; no number: this run does not have it.
    const std::array<float, Signals>& signals() const { return signals_; }
#endif

  private:
#ifndef SWIG
    struct Transition {
        int from, to, signal;
        bool above;
        double value, hold_s;
    };

    double error_deg();
    void read_signals(double t);
    double signal(int which, double t);
    bool due(std::size_t index, double t);
    void start(int mode, int transition, double t);

    std::vector<ModeGuidance*> guidance_;
    std::vector<Transition> transitions_;
    std::map<std::size_t, double> held_from_;  // transition: since when its condition holds [s]
    std::array<float, Signals> signals_{};
    bool told_ = false;                        // dueLog has the change that the mode in force waits for
    double since_s_ = 0.0;                     // when the mode in force began
    bool logged_ = false;
    double last_log_s_ = 0.0;
#endif
};
