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

/// The ground link's telemetry (docs/models/ground-link.md): a Basilisk module
/// that runs last in a step. Python describes the packets before the run; in a
/// step only this C++ runs (decision NP-1).
#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"

#include "packet.hpp"

#include <cstdint>
#include <map>
#include <vector>

/// @brief Makes the packets that are due from the messages of the simulation.
///
/// It reads the messages and writes none, so it changes no result.
class GroundTelemetry : public SysModel {
  public:
    /// @brief The start of the run as TAI since 1958-01-01.
    /// @param taiStartNs the time in ns
    void setStart(std::uint64_t taiStartNs) { taiStartNs_ = taiStartNs; }

    /// @brief Adds a packet; the values that follow belong to it.
    /// @param apid its application process identifier
    /// @param intervalNs from one packet to the next in ns; 0 makes one each step
    void addPacket(int apid, std::uint64_t intervalNs);

    /// @brief Adds a value to the packet added last.
    /// @param address where the value is
    /// @param octets the size of the number
    /// @param header the address of the header of its message
    void addValue(std::uint64_t address, int octets, std::uint64_t header);

    /// @brief Makes the packets that are due.
    /// @param currentSimNanos the time of the step in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// @brief The packets of the last step, one after the other.
    /// @return the address of the first byte
    std::uint64_t lastAddress() const { return reinterpret_cast<std::uintptr_t>(buffer_.data()); }
    /// @brief The size of the packets of the last step.
    /// @return the number of bytes
    std::uint64_t lastOctets() const { return buffer_.size(); }

  private:
    std::vector<sms::link::TelemetryPacket<sms::link::GroundHeader>> packets_;
    std::map<std::uint16_t, std::uint32_t> counts_;  // the packets made so far, by APID
    std::vector<std::uint8_t> buffer_;
    std::uint64_t taiStartNs_ = 0;
};
