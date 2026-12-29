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

/// How a command of a link switches an instrument or a transmitter.
#pragma once

#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/DeviceCmdMsgPayload.h"
#include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"

#include <cstdint>

/// @brief The two messages with which a command switches an instrument or a transmitter.
class DeviceSwitch {
  public:
    Message<DeviceCmdMsgPayload> cmdOutMsg;     //!< 1 while the device is on: for its data
    Message<DeviceStatusMsgPayload> offOutMsg;  //!< 1 while a command has it off: for its power

    /// @brief Writes both messages.
    /// @param on whether the device is on
    /// @param moduleID the module that writes them
    /// @param currentSimNanos the time in ns
    void set(bool on, std::int64_t moduleID, std::uint64_t currentSimNanos)
    {
        DeviceCmdMsgPayload command{};
        DeviceStatusMsgPayload off{};
        command.deviceCmd = on ? 1 : 0;
        off.deviceStatus = on ? deviceState::Off : deviceState::On;
        cmdOutMsg.write(&command, moduleID, currentSimNanos);
        offOutMsg.write(&off, moduleID, currentSimNanos);
    }
};
