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

/// The commands of a ground tool in a run (docs/models/ground-link.md).

#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/DeviceCmdMsgPayload.h"
#include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/RWAvailabilityMsgPayload.h"

#include "command.hpp"
#include "groundLink.h"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

/// @brief The commands of a whole run: which there are, the record, and what they have set.
///
/// A long run has a new GroundCommands in each segment; they share this.
class CommandState {
  public:
    /// @brief What a command does.
    enum Effect { Nothing, WheelAvailable, DevicePower, Program };

    /// @brief Makes one without commands.
    /// @param commandApid the APID of the command packets
    /// @param answerApid the APID of the answers
    /// @param description the identifier that each command must have
    CommandState(int commandApid, int answerApid, std::uint32_t description);

    /// @brief Adds a command; the arguments that follow belong to it.
    /// @param code its number
    /// @param name its name
    /// @param effect what it does: a number of Effect
    void addCommand(int code, const std::string& name, int effect);
    /// @brief Adds an argument to the command added last.
    /// @param octets 8: a 64-bit float, 1: a choice in one byte
    /// @param lowest the lowest value allowed
    /// @param highest the highest value allowed
    void addArgument(int octets, double lowest, double highest);

    /// @brief Whether commands from the link act; else each one is refused.
    /// @param on the answer
    void takeCommands(bool on) { live_ = on; }
    /// @brief Writes each command into a file before it acts. The file is made now.
    /// @param path the file, in UTF-8
    void recordTo(const std::string& path);
    /// @brief Repeats the commands of a record at their steps. Commands from the link are then refused.
    /// @param record the text of the record
    void repeat(const std::string& record);

    /// @brief The commands that acted, one in each line.
    /// @return the text of the record
    std::string record() const;
    /// @brief The commands of a record whose time the run has not reached.
    /// @return their number
    int notReached() const;

  private:
    friend class GroundCommands;

    sms::link::CommandTable table_;
    std::uint16_t answerApid_;
    bool live_ = false, repeats_ = false, started_ = false;
    std::uint64_t lastNs_ = 0;
    std::string path_, record_;
    mutable std::mutex shown_;  // record_ and next_ change only with it held: another thread may ask for them
    std::vector<std::pair<std::uint64_t, sms::link::Command>> waiting_;  // of the record that is repeated
    std::size_t next_ = 0;
    RWAvailabilityMsgPayload wheels_{};  // all 0: available
    std::vector<bool> off_;              // of each device
};

/// @brief The two messages with which a command switches an instrument or a transmitter.
class DeviceSwitch {
  public:
    Message<DeviceCmdMsgPayload> cmdOutMsg;     //!< 1 while the device is on: for its data
    Message<DeviceStatusMsgPayload> offOutMsg;  //!< 1 while a command has it off: for its power
};

/// @brief First in a step: takes the commands that have arrived, checks, records and answers them, and sets its messages.
class GroundCommands : public SysModel {
  public:
    /// @brief What the module works on; both must live longer than it.
    /// @param link the link of the run
    /// @param state the commands of the run
    /// @param offsetNs the time from the start of the run to the start of this simulation, in ns
    void setLink(GroundLink* link, CommandState* state, std::uint64_t offsetNs);
    /// @brief The next device of the command for devices; it must live longer than this module.
    /// @param device its messages
    void addDevice(DeviceSwitch* device) { devices_.push_back(device); }

    /// @brief Writes the messages as the commands so far have set them.
    /// @param currentSimNanos the time in ns
    void Reset(std::uint64_t currentSimNanos) override;
    /// @brief Takes the commands of this step.
    /// @param currentSimNanos the time of the step in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// @brief The next command for the flight software program, as its line of the record.
    ///
    /// Its answer goes out with answerProgram().
    /// @return the line; "" when there is none
    std::string nextForProgram() const;
    /// @brief What the program said to the command of nextForProgram().
    /// @param accepted whether it takes the command
    void answerProgram(bool accepted);

    Message<RWAvailabilityMsgPayload> rwAvailOutMsg;  //!< Which wheels the flight software may use

  private:
    struct ForProgram {
        std::string line;
        sms::link::Command command;
        bool answer;
    };

    void take(const sms::link::Command& command, bool answer, std::uint64_t currentSimNanos);
    void writeDevice(std::size_t index, std::uint64_t currentSimNanos);
    void done(const sms::link::Command& command, bool answers);

    GroundLink* link_ = nullptr;
    CommandState* state_ = nullptr;
    std::uint64_t offsetNs_ = 0, nowNs_ = 0;
    std::vector<DeviceSwitch*> devices_;
    std::vector<ForProgram> forProgram_;
};
