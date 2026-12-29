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

#include "groundLink.h"

#include "architecture/utilities/bskLogging.h"

#include "space_packet.hpp"
#include "transport.hpp"

#include <chrono>
#include <cstdio>
#include <fstream>
#include <sstream>

using namespace sms::link;

GroundTelemetry::GroundTelemetry() = default;
GroundTelemetry::~GroundTelemetry() = default;

void GroundTelemetry::open(bool tcp, int port, int commandPort, std::uint64_t taiStartNs)
{
    try {
        transport_ = std::make_unique<Transport>(tcp, port, commandPort);
    } catch (const std::runtime_error& error) {
        throw BasiliskError(error.what());  // the only kind that Basilisk's wrapper gives to Python
    }
    taiStartNs_ = taiStartNs;
}

bool GroundTelemetry::waitForGroundTool(double timeoutS) { return transport_->wait_for_ground_tool(timeoutS); }

void GroundTelemetry::close() { transport_.reset(); }

void GroundTelemetry::addPacket(int apid, std::uint64_t payload, std::uint64_t isWritten, std::uint64_t intervalNs)
{
    table_.emplace_back(static_cast<std::uint16_t>(apid), reinterpret_cast<const void*>(payload),
                        reinterpret_cast<const std::int64_t*>(isWritten), intervalNs);
}

void GroundTelemetry::addField(int offset, int count, int octets)
{
    table_.back().add_field({static_cast<std::uint32_t>(offset), static_cast<std::uint32_t>(count),
                             static_cast<std::uint32_t>(octets)});
}

void GroundTelemetry::UpdateState(std::uint64_t currentSimNanos)
{
    using Clock = std::chrono::steady_clock;
    using Nanoseconds = std::chrono::duration<double, std::nano>;
    const auto start = Clock::now();
    buffer_.clear();
    ends_.clear();
    for (TelemetryPacket& packet : table_) {
        if (packet.due(currentSimNanos)) {
            packet.append(buffer_, {currentSimNanos, taiStartNs_ + currentSimNanos});
            ends_.push_back(buffer_.size());
        }
    }
    if (!ends_.empty()) {
        encodeTimes_.push_back(Nanoseconds(Clock::now() - start).count());
        send(buffer_, ends_);
        stepTimes_.push_back(Nanoseconds(Clock::now() - start).count());
    }
}

void GroundTelemetry::send(const std::vector<std::uint8_t>& data, const std::vector<std::size_t>& ends)
{
    const std::size_t sent = transport_ ? transport_->send(data, ends) : 0;
    packets_ += sent;
    notSent_ += ends.size() - sent;
}

GroundCommands::GroundCommands() = default;
GroundCommands::~GroundCommands() = default;

void GroundCommands::configure(GroundTelemetry* link, int commandApid, int answerApid, std::uint32_t description)
{
    link_ = link;
    answerApid_ = answerApid;
    decoder_ = std::make_unique<CommandDecoder>(static_cast<std::uint16_t>(commandApid), description);
}

void GroundCommands::addCommand(int code, std::string name, std::vector<double> lowest, std::vector<double> highest)
{
    CommandSpec spec{static_cast<std::uint16_t>(code), std::move(name), {}};
    for (std::size_t i = 0; i < lowest.size(); ++i) {
        spec.arguments.push_back({"", lowest[i], highest.at(i)});
    }
    decoder_->add(std::move(spec));
}

void GroundCommands::recordTo(std::string path)
{
    recordPath_ = std::move(path);
    std::ofstream(recordPath_, std::ios::trunc);
}

void GroundCommands::replay(std::string path)
{
    std::ifstream file(path);
    if (!file) {
        throw BasiliskError("ground link: cannot read the record " + path);
    }
    for (std::string line; std::getline(file, line);) {
        std::istringstream in(line);
        std::uint64_t time = 0;
        std::size_t count = 0;
        Command command;
        in >> time >> command.name >> count;
        for (std::string text; count > 0 && in >> text; --count) {
            command.arguments.push_back(std::stod(text));  // 17 digits give the same 64-bit float
        }
        waiting_.emplace_back(time, std::move(command));
    }
    replaying_ = true;
}

void GroundCommands::Reset(std::uint64_t currentSimNanos)
{
    wheels_ = rwAvailOutMsg.zeroMsgPayload;  // 0: available
    rwAvailOutMsg.write(&wheels_, moduleID, currentSimNanos);
    next_ = 0;
}

void GroundCommands::UpdateState(std::uint64_t currentSimNanos)
{
    taken_.clear();
    if (replaying_) {
        while (next_ < waiting_.size() && waiting_[next_].first <= currentSimNanos) {
            act(currentSimNanos, waiting_[next_++].second);
            ++accepted_;
        }
        return;
    }
    if (link_ == nullptr || !link_->transport_) {
        return;
    }
    // Everything that has arrived by now belongs to this step, and this step's time is its time.
    for (const Bytes& packet : link_->transport_->take()) {
        const Command command = decoder_->decode(packet.data(), packet.size());
        if (command.refusal == Refusal::None) {
            ++accepted_;
            taken_ += line(currentSimNanos, command);
            if (!recordPath_.empty()) {  // before the effect: a run that stops here has it in the record
                std::ofstream(recordPath_, std::ios::app) << line(currentSimNanos, command);
            }
            act(currentSimNanos, command);
        } else {
            ++refused_;
        }
        answer(currentSimNanos, command);
    }
}

void GroundCommands::act(std::uint64_t timeNs, const Command& command)
{
    if (command.name == "SET_WHEEL_AVAILABLE") {
        const auto wheel = static_cast<std::size_t>(command.arguments[0]) - 1;
        wheels_.wheelAvailability[wheel] = command.arguments[1] != 0.0 ? AVAILABLE : UNAVAILABLE;
        rwAvailOutMsg.write(&wheels_, moduleID, timeNs);
    }
}

std::string GroundCommands::line(std::uint64_t timeNs, const Command& command) const
{
    std::string text = std::to_string(timeNs) + ' ' + command.name + ' ' + std::to_string(command.arguments.size());
    for (double argument : command.arguments) {
        char number[40];
        std::snprintf(number, sizeof number, " %.17g", argument);
        text += number;
    }
    return text + '\n';
}

void GroundCommands::answer(std::uint64_t timeNs, const Command& command)
{
    std::vector<std::uint8_t> data(6 + GroundHeader::kOctets + 14);
    Writer to(data.data());
    to.number(0x0800u | static_cast<unsigned>(answerApid_), 2);
    to.number(0xC000u | (answers_++ & 0x3FFFu), 2);
    to.number(data.size() - 7, 2);
    GroundHeader::write(to, {timeNs, link_->taiStartNs_ + timeNs}, true);
    to.number(command.code, 2);
    to.number(command.sequence_count, 2);
    to.number(static_cast<std::uint8_t>(command.refusal), 1);
    to.number(command.bad_argument, 1);
    to.number(static_cast<std::uint32_t>(accepted_), 4);
    to.number(static_cast<std::uint32_t>(refused_), 4);
    link_->send(data, {data.size()});
}
