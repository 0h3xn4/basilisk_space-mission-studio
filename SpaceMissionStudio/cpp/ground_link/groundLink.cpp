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

#include "transport.hpp"

#include "architecture/utilities/bskLogging.h"

#include <stdexcept>

GroundLink::GroundLink() : counters_(CounterCount)
{
    written_.isWritten = 1;
}

GroundLink::~GroundLink() = default;

void GroundLink::open(bool tcp, int port, int commandPort, double sendLimitS)
{
    close();
    try {
        transport_ = std::make_unique<sms::link::Transport>(
            sms::link::TransportSettings{.tcp = tcp, .port = port, .command_port = commandPort, .send_limit_s = sendLimitS});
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
    return transport_ && transport_->connected();
}

void GroundLink::close()
{
    if (transport_) {
        closedSlow_ += transport_->closed_slow();
        closedInvalid_ += transport_->closed_invalid();
        commandsLate_ += transport_->take().size();
        transport_.reset();
    }
}

std::uint64_t GroundLink::closedSlow() const
{
    return closedSlow_ + (transport_ ? transport_->closed_slow() : 0);
}

std::uint64_t GroundLink::closedInvalid() const
{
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
    counters_[PacketsSent] += sent;
    counters_[PacketsNotSent] += ends.size() - sent;
}
