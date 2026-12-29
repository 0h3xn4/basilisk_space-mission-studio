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

// Two Basilisk modules around the ground link. Python builds and
// configures them; in a step only this C++ runs.
#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/RWAvailabilityMsgPayload.h"

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace sms::link {
class Transport;
class TelemetryPacket;
class CommandDecoder;
struct Command;
}  // namespace sms::link

/// Last in the step: sends the packets that are due.
class GroundTelemetry : public SysModel {
  public:
    GroundTelemetry();
    ~GroundTelemetry() override;

    /// Opens the sockets on 127.0.0.1; throws when a port is in use.
    /// `tai_start_ns`: TAI since 1958 at the start of the scenario.
    void open(bool tcp, int port, int commandPort, std::uint64_t taiStartNs);
    bool waitForGroundTool(double timeoutS);
    void close();

    /// A packet of the message at `payload`; `isWritten` is the flag of its header (addresses).
    void addPacket(int apid, std::uint64_t payload, std::uint64_t isWritten, std::uint64_t intervalNs);
    /// A field of the packet added last.
    void addField(int offset, int count, int octets);

    void UpdateState(std::uint64_t currentSimNanos) override;

    std::uint64_t packets() const { return packets_; }
    std::uint64_t notSent() const { return notSent_; }
    /// [ns] of each step that sent something.
    std::vector<double> stepTimes() const { return stepTimes_; }
    /// [ns] of the same steps, only to make the packets.
    std::vector<double> encodeTimes() const { return encodeTimes_; }

  private:
    friend class GroundCommands;
    void send(const std::vector<std::uint8_t>& data, const std::vector<std::size_t>& ends);

    std::unique_ptr<sms::link::Transport> transport_;
    std::vector<sms::link::TelemetryPacket> table_;
    std::vector<std::uint8_t> buffer_;
    std::vector<std::size_t> ends_;
    std::uint64_t taiStartNs_ = 0, packets_ = 0, notSent_ = 0;
    std::vector<double> stepTimes_, encodeTimes_;
};

/// First in the step: takes the commands that have arrived, checks and
/// records them, acts on them and answers each one.
class GroundCommands : public SysModel {
  public:
    GroundCommands();
    ~GroundCommands() override;

    void configure(GroundTelemetry* link, int commandApid, int answerApid, std::uint32_t description);
    void addCommand(int code, std::string name, std::vector<double> lowest, std::vector<double> highest);
    /// Where each accepted command is recorded: "<time [ns]> <name> <count> <arguments>".
    void recordTo(std::string path);
    /// Repeats a record instead of listening to the ground tool.
    void replay(std::string path);

    void Reset(std::uint64_t currentSimNanos) override;
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// The accepted commands of this step as lines of the record, for a
    /// flight software program in the loop: the app's bridge gives them on.
    std::string taken() const { return taken_; }

    int accepted() const { return accepted_; }
    int refused() const { return refused_; }

    /// Which wheels the flight software may use: the effect of
    /// SET_WHEEL_AVAILABLE. Every wheel is available at the start.
    Message<RWAvailabilityMsgPayload> rwAvailOutMsg;

  private:
    void act(std::uint64_t timeNs, const sms::link::Command& command);
    std::string line(std::uint64_t timeNs, const sms::link::Command& command) const;
    void answer(std::uint64_t timeNs, const sms::link::Command& command);

    GroundTelemetry* link_ = nullptr;
    int answerApid_ = 0, accepted_ = 0, refused_ = 0;
    std::uint32_t answers_ = 0;
    bool replaying_ = false;
    std::string recordPath_, taken_;
    std::unique_ptr<sms::link::CommandDecoder> decoder_;
    std::vector<std::pair<std::uint64_t, sms::link::Command>> waiting_;  // of a record, in its order
    std::size_t next_ = 0;
    RWAvailabilityMsgPayload wheels_{};
};
