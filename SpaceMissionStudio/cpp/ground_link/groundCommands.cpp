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

#include "groundCommands.h"

#include "packet.hpp"

#include "architecture/utilities/bskLogging.h"

#include <algorithm>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

using sms::link::Command;
using sms::link::Refusal;

CommandState::CommandState(int commandApid, int answerApid, std::uint32_t description)
    : table_(static_cast<std::uint16_t>(commandApid), description), answerApid_(static_cast<std::uint16_t>(answerApid))
{
    if (commandApid < 0 || commandApid > 0x7FF || answerApid < 0 || answerApid > 0x7FF) {
        throw BasiliskError("ground link: an APID has 11 bits");
    }
}

void CommandState::addCommand(int code, const std::string& name, int effect)
{
    if (code < 1 || code > 0xFFFF || effect < Nothing || effect > Program) {
        throw BasiliskError("ground link: a command has a code of 16 bits and an effect");
    }
    table_.add({static_cast<std::uint16_t>(code), name, effect, {}});
}

void CommandState::addArgument(int octets, double lowest, double highest)
{
    if (table_.specs().empty() || (octets != 1 && octets != 8)) {
        throw BasiliskError("ground link: an argument needs a command and has 1 or 8 bytes");
    }
    table_.specs().back().arguments.push_back({static_cast<std::uint32_t>(octets), lowest, highest});
}

namespace {

void write(const std::string& path, const std::string& text, std::ios::openmode mode)
{
    std::ofstream file(std::filesystem::path(std::u8string(path.begin(), path.end())), std::ios::binary | mode);
    file << text;
    file.close();
    if (file.fail()) {
        throw BasiliskError("ground link: cannot write the record of the commands");
    }
}

}  // namespace

void CommandState::recordTo(const std::string& path)
{
    path_ = path;
    write(path_, record_, std::ios::trunc);
}

std::string CommandState::record() const
{
    const std::lock_guard held(shown_);
    return record_;
}

int CommandState::notReached() const
{
    const std::lock_guard held(shown_);
    return static_cast<int>(waiting_.size() - next_);
}

void CommandState::repeat(const std::string& record)
{
    waiting_.clear();
    next_ = 0;
    std::uint64_t lastNs = 0;
    int number = 0;
    for (std::size_t at = 0; at < record.size();) {
        const std::size_t end = std::min(record.find('\n', at), record.size());
        std::string line = record.substr(at, end - at);
        at = end + 1;
        ++number;
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        if (line.empty()) {
            continue;
        }
        auto found = table_.parse(line);
        if (!found || found->first < lastNs) {
            char where[96];
            std::snprintf(where, sizeof where, "ground link: line %d of the record is no command of this run", number);
            throw BasiliskError(where);
        }
        lastNs = found->first;
        waiting_.push_back(std::move(*found));
    }
    repeats_ = true;
}

void GroundCommands::setLink(GroundLink* link, CommandState* state, std::uint64_t offsetNs)
{
    link_ = link;
    state_ = state;
    offsetNs_ = offsetNs;
}

void GroundCommands::Reset(std::uint64_t currentSimNanos)
{
    if (link_ == nullptr || state_ == nullptr) {
        throw BasiliskError("ground link: the commands have no link");
    }
    forProgram_.clear();
    state_->off_.resize(devices_.size());
    rwAvailOutMsg.write(&state_->wheels_, moduleID, currentSimNanos);
    for (std::size_t i = 0; i < devices_.size(); ++i) {
        writeDevice(i, currentSimNanos);
    }
}

void GroundCommands::UpdateState(std::uint64_t currentSimNanos)
{
    CommandState& state = *state_;
    nowNs_ = offsetNs_ + currentSimNanos;
    // The first step of a segment is the last one of the segment before it. A command that comes now acts in
    // the next step: a repeated run has it in the same step then.
    if (state.started_ && nowNs_ <= state.lastNs_) {
        return;
    }
    state.started_ = true;
    state.lastNs_ = nowNs_;
    while (state.next_ < state.waiting_.size() && state.waiting_[state.next_].first <= nowNs_) {
        const Command& command = state.waiting_[state.next_].second;
        {
            const std::lock_guard held(state.shown_);
            ++state.next_;
        }
        take(command, false, currentSimNanos);
    }
    // Everything that has arrived by now belongs to this step, and this step's time is its time.
    for (const std::vector<std::uint8_t>& packet : link_->take()) {
        Command command = state.table_.read(packet);
        if (command.refusal == Refusal::None && (!state.live_ || state.repeats_)) {
            command.refusal = Refusal::CommandsOff;
        }
        if (command.refusal == Refusal::None) {
            take(command, true, currentSimNanos);
        } else {
            link_->count(GroundLink::CommandsRefused);
            done(command, true);
        }
    }
}

void GroundCommands::take(const Command& command, bool answers, std::uint64_t currentSimNanos)
{
    const std::string line = sms::link::CommandTable::line(nowNs_, command);
    if (!state_->path_.empty()) {  // before the effect: a run that stops here has it in the record
        write(state_->path_, line, std::ios::app);
    }
    {
        const std::lock_guard held(state_->shown_);
        state_->record_.append(line);
    }
    if (command.spec->effect == CommandState::Program) {
        forProgram_.push_back({line, command, answers});
        return;
    }
    if (command.spec->effect == CommandState::WheelAvailable) {
        const auto wheel = static_cast<std::size_t>(command.arguments[0]);
        if (wheel < std::size(state_->wheels_.wheelAvailability)) {
            state_->wheels_.wheelAvailability[wheel] = command.arguments[1] != 0.0 ? AVAILABLE : UNAVAILABLE;
            rwAvailOutMsg.write(&state_->wheels_, moduleID, currentSimNanos);
        }
    } else if (command.spec->effect == CommandState::DevicePower) {
        const auto device = static_cast<std::size_t>(command.arguments[0]);
        if (device < devices_.size()) {
            state_->off_[device] = command.arguments[1] == 0.0;
            writeDevice(device, currentSimNanos);
        }
    }
    link_->count(GroundLink::CommandsAccepted);
    done(command, answers);
}

void GroundCommands::writeDevice(std::size_t index, std::uint64_t currentSimNanos)
{
    DeviceCmdMsgPayload on{};
    DeviceStatusMsgPayload off{};
    on.deviceCmd = state_->off_[index] ? 0 : 1;
    off.deviceStatus = state_->off_[index] ? deviceState::On : deviceState::Off;
    devices_[index]->cmdOutMsg.write(&on, moduleID, currentSimNanos);
    devices_[index]->offOutMsg.write(&off, moduleID, currentSimNanos);
}

std::string GroundCommands::nextForProgram() const
{
    return forProgram_.empty() ? std::string() : forProgram_.front().line;
}

void GroundCommands::answerProgram(bool accepted)
{
    if (forProgram_.empty()) {
        return;
    }
    ForProgram first = std::move(forProgram_.front());
    forProgram_.erase(forProgram_.begin());
    if (!accepted) {
        first.command.refusal = Refusal::RefusedByTheProgram;
    }
    link_->count(accepted ? GroundLink::CommandsAccepted : GroundLink::CommandsRefused);
    done(first.command, first.answer);
}

/// Keeps the command for a person to see, and answers it when it came from the ground tool.
void GroundCommands::done(const Command& command, bool answers)
{
    std::string line = std::to_string(static_cast<int>(command.refusal)) + ' ' + std::to_string(command.bad_argument) + ' ' +
                       std::to_string(command.code) + ' ';
    link_->noteCommand(line + (command.spec != nullptr ? sms::link::CommandTable::line(nowNs_, command)
                                                       : std::to_string(nowNs_) + " ? 0\n"));
    if (!answers) {
        return;
    }
    std::vector<std::uint8_t> data;
    const std::uint16_t apid = state_->answerApid_;
    sms::link::Writer to = sms::link::start_packet<sms::link::GroundHeader>(data, apid, link_->stream(apid).next(),
                                                                            link_->timeAt(nowNs_), true, 14);
    to.number(command.code, 2);
    to.number(command.sequence_count, 2);
    to.number(static_cast<std::uint8_t>(command.refusal), 1);
    to.number(command.bad_argument, 1);
    to.number(link_->counter(GroundLink::CommandsAccepted), 4);
    to.number(link_->counter(GroundLink::CommandsRefused), 4);
    link_->send(data, {data.size()});
}
