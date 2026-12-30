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
/// Modules that stand between two modules of Basilisk and change what the one
/// tells the other: the air's density, a torque command, the sunlight.

#pragma once

#include "loggedModule.h"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/ArrayMotorTorqueMsgPayload.h"
#include "architecture/msgPayloadDefC/AtmoPropsMsgPayload.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/EclipseMsgPayload.h"

#include <array>
#include <cstdint>
#include <deque>
#include <memory>
#include <vector>

/// @brief The air's density for each spacecraft, times one factor.
class DensityFactor : public SysModel {
  public:
    DensityFactor() = default;
    ~DensityFactor() override = default;

    /// @brief One more spacecraft: its messages are the last ones.
    void addSpacecraft();

    /// @brief Checks the factor; a message that is there already is passed on.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Passes the messages on.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    double scale = 1.0;                                      //!< the factor
    std::vector<ReadFunctor<AtmoPropsMsgPayload>> atmoInMsgs; //!< of the atmosphere
    std::vector<Message<AtmoPropsMsgPayload>*> atmoOutMsgs;   //!< with the factor

#ifndef SWIG
  private:
    std::vector<std::unique_ptr<Message<AtmoPropsMsgPayload>>> kept_;
#endif
};

/// @brief The torque command of some steps before, times a gain: for the margins of an attitude controller.
class LoopStage : public LoggedModule {
  public:
    LoopStage() = default;
    ~LoopStage() override = default;

    /// @brief Starts with no command; the settings are checked where they are made.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The command of a step, and the attitude error for the log.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    double gain = 1.0;                              //!< on the command
    int delay_steps = 0;                            //!< steps of the module's task
    ReadFunctor<CmdTorqueBodyMsgPayload> cmdInMsg;  //!< the controller's command
    ReadFunctor<AttGuidMsgPayload> guidInMsg;       //!< the attitude error
    Message<CmdTorqueBodyMsgPayload> cmdTorqueOutMsg; //!< the command for the actuators

#ifndef SWIG
  private:
    std::deque<std::array<double, 3>> before_; // [N*m]
#endif
};

/// @brief What a wheel's motor adds to its command.
class WheelBias {
  public:
    double torque = 0.0; //!< [N*m]
};

/// @brief The torque command of the wheels, with a constant torque more for each wheel.
class WheelBiases : public SysModel {
  public:
    WheelBiases() = default;
    ~WheelBiases() override = default;

    /// @brief Checks the torques, and passes the command on.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Passes the command on.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<WheelBias> wheels;                    //!< one for each wheel
    ReadFunctor<ArrayMotorTorqueMsgPayload> cmdInMsg; //!< the command
    Message<ArrayMotorTorqueMsgPayload> cmdOutMsg;    //!< the command of the motors
};

/// @brief A spacecraft's sunlight with the shadows of all bodies: the product of what each one leaves.
class EclipseProduct : public SysModel {
  public:
    EclipseProduct() = default;
    ~EclipseProduct() override = default;

    /// @brief The sunlight of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<ReadFunctor<EclipseMsgPayload>> eclipseInMsgs; //!< one for each body
    Message<EclipseMsgPayload> eclipseOutMsg;                  //!< all of them together
};
