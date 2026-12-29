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

#include <Python.h>  // before each other header: its own rule

#include "groundLink.h"

#include "transport.hpp"

#include "architecture/utilities/bskLogging.h"

#include <cstddef>
#include <functional>
#include <stdexcept>

namespace {

/// A step runs with Python's lock, because Basilisk was called from Python. While it waits for a ground tool, the other
/// threads of Python go on: the window stays quick.
void withoutPython(const std::function<void()>& wait)
{
    if (PyGILState_Check() == 0) {
        wait();
        return;
    }
    PyThreadState* const state = PyEval_SaveThread();
    wait();
    PyEval_RestoreThread(state);
}

}  // namespace

GroundLink::GroundLink() : counters_(CounterCount)
{
    written_.isWritten = 1;
}

GroundLink::~GroundLink() = default;

void GroundLink::open(bool tcp, int port, int commandPort, double sendLimitS)
{
    close();
    try {
        auto opened = std::make_unique<sms::link::Transport>(
            sms::link::TransportSettings{.tcp = tcp, .port = port, .command_port = commandPort, .send_limit_s = sendLimitS, .around_wait = withoutPython});
        const std::lock_guard held(shown_);
        transport_ = std::move(opened);
    } catch (const std::runtime_error& error) {
        throw BasiliskError(error.what());  // the only kind of error that Python gets with its text
    }
}

bool GroundLink::waitForGroundTool(double limitS)
{
    return transport_ && transport_->wait_for_ground_tool(limitS);
}

bool GroundLink::connected() const
{
    const std::lock_guard held(shown_);
    return transport_ && transport_->connected();
}

void GroundLink::close()
{
    if (transport_) {
        std::unique_ptr<sms::link::Transport> last;
        const std::lock_guard held(shown_);
        closedSlow_ += transport_->closed_slow();
        closedInvalid_ += transport_->closed_invalid();
        commandsLate_ += transport_->take().size();
        last = std::move(transport_);
    }  // the last packets go out after shown_ is free
}

std::uint64_t GroundLink::counter(int which) const
{
    const std::lock_guard held(shown_);
    return counters_.at(static_cast<std::size_t>(which));
}

void GroundLink::count(Counter which)
{
    const std::lock_guard held(shown_);
    ++counters_[which];
}

std::uint64_t GroundLink::packetsOf(int apid) const
{
    const std::lock_guard held(shown_);
    const auto found = seen_.find(static_cast<std::uint16_t>(apid));
    return found == seen_.end() ? 0 : found->second.sent;
}

std::string GroundLink::lastPacketOf(int apid) const
{
    static constexpr char kDigits[] = "0123456789abcdef";
    const std::lock_guard held(shown_);
    std::string text;
    if (const auto found = seen_.find(static_cast<std::uint16_t>(apid)); found != seen_.end()) {
        for (const std::uint8_t octet : found->second.last) {
            text.push_back(kDigits[octet >> 4]);
            text.push_back(kDigits[octet & 0xF]);
        }
    }
    return text;
}

std::uint64_t GroundLink::commandsSeen() const
{
    const std::lock_guard held(shown_);
    return commandsSeen_;
}

std::string GroundLink::lastCommands() const
{
    const std::lock_guard held(shown_);
    std::string text;
    for (const std::string& line : lastCommands_) {
        text.append(line);
    }
    return text;
}

void GroundLink::noteCommand(std::string line)
{
    const std::lock_guard held(shown_);
    ++commandsSeen_;
    lastCommands_.push_back(std::move(line));
    if (lastCommands_.size() > CommandsKept) {
        lastCommands_.pop_front();
    }
}

std::uint64_t GroundLink::closedSlow() const
{
    const std::lock_guard held(shown_);
    return closedSlow_ + (transport_ ? transport_->closed_slow() : 0);
}

std::uint64_t GroundLink::closedInvalid() const
{
    const std::lock_guard held(shown_);
    return closedInvalid_ + (transport_ ? transport_->closed_invalid() : 0);
}

std::deque<std::vector<std::uint8_t>> GroundLink::take()
{
    return transport_ ? transport_->take() : std::deque<std::vector<std::uint8_t>>();
}

void GroundLink::send(const std::vector<std::uint8_t>& data, const std::vector<std::size_t>& ends)
{
    if (ends.empty()) {
        return;
    }
    const std::size_t sent = transport_ ? transport_->send(data, ends) : 0;
    const std::lock_guard held(shown_);
    counters_[PacketsSent] += sent;
    counters_[PacketsNotSent] += ends.size() - sent;
    std::size_t start = 0;
    for (std::size_t i = 0; i < ends.size(); ++i) {
        const auto apid = static_cast<std::uint16_t>((data[start] & 0x07u) << 8 | data[start + 1]);
        Seen& seen = seen_[apid];
        seen.sent += i < sent ? 1 : 0;
        seen.last.assign(data.begin() + static_cast<std::ptrdiff_t>(start), data.begin() + static_cast<std::ptrdiff_t>(ends[i]));
        start = ends[i];
    }
}
