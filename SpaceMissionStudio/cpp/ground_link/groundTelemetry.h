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

#include "groundLink.h"
#include "packet.hpp"

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

/// @brief Makes the packets that are due from the messages of the simulation, and sends them.
///
/// It reads the messages and writes none, so it changes no result.
class GroundTelemetry : public SysModel {
  public:
    /// @brief The size of an event's text in its packet, in bytes.
    static constexpr int EventTextOctets = 120;

    /// @brief The link of the run, which must live longer than this module.
    /// @param link the link
    /// @param offsetNs the time from the start of the run to the start of this simulation, in ns
    void setLink(GroundLink* link, std::uint64_t offsetNs);

    /// @brief Adds a packet; the values that follow belong to it.
    /// @param apid its application process identifier
    /// @param intervalNs from one packet to the next in ns; 0 makes one each step
    void addPacket(int apid, std::uint64_t intervalNs);

    /// @brief Adds a value to the packet added last.
    /// @param address where the value is
    /// @param octets the size of the number
    /// @param header the address of the header of its message
    void addValue(std::uint64_t address, int octets, std::uint64_t header);

    /// @brief The APID of the packets of events. Without it none is sent.
    /// @param apid the identifier
    /// @param programKind the kind of the events that a flight software program reports
    void setEventApid(int apid, int programKind);

    /// @brief Watches a value for an event, which begins when the value gets into its range and ends when it leaves it.
    ///
    /// The state in the first step gives no event.
    /// @param address where the value is: a double, or an integer of 8 bytes
    /// @param isInteger whether it is the integer
    /// @param header the address of the header of its message
    /// @param lowest the range starts here, itself included
    /// @param highest the range ends here, itself included
    /// @param kind the number of the kind of event
    /// @param severity the number of its severity
    /// @param part the number of the part it is about
    /// @param begins the text when it begins
    /// @param ends the text when it ends
    void addWatch(std::uint64_t address, bool isInteger, std::uint64_t header, double lowest, double highest, int kind,
                  int severity, int part, const std::string& begins, const std::string& ends);

    /// @brief Makes the packets that are due and sends them.
    /// @param currentSimNanos the time of the step in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// @brief The packets of the last step, one after the other.
    /// @return the address of the first byte
    std::uint64_t lastAddress() const { return reinterpret_cast<std::uintptr_t>(buffer_.data()); }
    /// @brief The size of the packets of the last step.
    /// @return the number of bytes
    std::uint64_t lastOctets() const { return buffer_.size(); }

  private:
    struct Entry {
        sms::link::TelemetryPacket<sms::link::GroundHeader> packet;
        std::uint64_t interval_ns;
    };
    struct Watch {
        const void* value;
        bool is_integer;
        const std::int64_t* written;
        double lowest, highest;
        std::uint8_t kind, severity;
        std::uint16_t part;
        std::string begins, ends;
        bool known = false, inside = false;

        bool now() const;
    };

    void look(const sms::link::Time& time);
    void event(const sms::link::Time& time, int kind, int severity, bool begins, int part, const std::string& text);

    GroundLink* link_ = nullptr;
    std::uint64_t offsetNs_ = 0;
    std::vector<Entry> packets_;
    std::vector<Watch> watches_;
    int eventApid_ = -1, programKind_ = 0;
    std::vector<std::uint8_t> buffer_;
    std::vector<std::size_t> ends_;  // of each packet in buffer_
};
