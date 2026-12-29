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

/// The packets of version 1, which `sil --telemetry-port` sends: one for each
/// port of a flight software program, as `icd.xtce.xml` of its export has them.

#pragma once

#include "groundLink.h"
#include "packet.hpp"

#include <cstddef>
#include <cstdint>
#include <vector>

/// @brief Makes the packets of a program's ports in a step and sends them.
///
/// The caller copies the payloads of the step into the buffer and calls step().
class PortTelemetry {
  public:
    /// @brief Makes one without ports.
    /// @param link the link, which must live longer than this
    /// @param intervalNs from one set of packets to the next in ns; 0 makes one each step
    /// @param bufferOctets the size of the payloads of all ports with their flags, in bytes
    PortTelemetry(GroundLink* link, std::uint64_t intervalNs, std::uint64_t bufferOctets);

    /// @brief Adds a port. Its payload has 8 bytes in front: not 0 once the port is written.
    /// @param apid its application process identifier
    /// @param flagOffset where these 8 bytes are in the buffer; divisible by 8
    void addPort(int apid, std::uint64_t flagOffset);

    /// @brief Adds a number of the port added last.
    /// @param offset where it is in the buffer
    /// @param octets its size in bytes
    void addValue(std::uint64_t offset, int octets);

    /// @brief Where the payloads of a step go.
    /// @return the address of the buffer
    std::uint64_t bufferAddress() const { return reinterpret_cast<std::uintptr_t>(buffer_.data()); }

    /// @brief Whether a step makes packets, so that the caller has to fill the buffer.
    /// @param timeNs the time of the step in ns
    /// @return the answer
    bool due(std::uint64_t timeNs) const { return timeNs >= dueNs_; }

    /// @brief Makes the packets of the first `ports` ports and sends them.
    /// @param timeNs the time of the step in ns
    /// @param ports how many; a step without an answer has only the inputs
    void step(std::uint64_t timeNs, int ports);

  private:
    /// Only the simulation time and whether the port is written.
    struct Header {
        static constexpr std::size_t kOctets = 9;
        static void write(sms::link::Writer& out, const sms::link::Time& time, bool written)
        {
            out.number(time.simulation_ns, 8);
            out.number(written ? 1 : 0, 1);
        }
    };

    GroundLink* link_;
    std::uint64_t intervalNs_, dueNs_ = 0;
    std::vector<std::int64_t> buffer_;  // of 8 bytes, so that the flags are aligned
    std::vector<sms::link::TelemetryPacket<Header>> ports_;
    std::vector<std::uint8_t> data_;
    std::vector<std::size_t> ends_;
};
