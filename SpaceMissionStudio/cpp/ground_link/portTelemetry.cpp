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

#include "portTelemetry.h"

#include "architecture/utilities/bskLogging.h"

#include <algorithm>

PortTelemetry::PortTelemetry(GroundLink* link, std::uint64_t intervalNs, std::uint64_t bufferOctets)
    : link_(link), intervalNs_(intervalNs), buffer_((bufferOctets + 7) / 8)
{
    if (link == nullptr) {
        throw BasiliskError("ground link: the packets of a program's ports need a link");
    }
}

void PortTelemetry::addPort(int apid, std::uint64_t flagOffset)
{
    if (apid < 0 || apid > 0x7FF) {
        throw BasiliskError("ground link: an APID has 11 bits");
    }
    if (flagOffset % 8 != 0 || flagOffset / 8 >= buffer_.size()) {
        throw BasiliskError("ground link: the flag of a port is not in the buffer");
    }
    ports_.emplace_back(static_cast<std::uint16_t>(apid));
    ports_.back().needs(&buffer_[flagOffset / 8]);
}

void PortTelemetry::addValue(std::uint64_t offset, int octets)
{
    const std::uint64_t size = buffer_.size() * 8;
    if (ports_.empty() || octets < 1 || octets > 8 || offset > size || static_cast<std::uint64_t>(octets) > size - offset) {
        throw BasiliskError("ground link: a value needs a port, 1 to 8 bytes and a place in the buffer");
    }
    ports_.back().add_value(reinterpret_cast<const std::uint8_t*>(buffer_.data()) + offset,
                            static_cast<std::uint32_t>(octets));
}

void PortTelemetry::step(std::uint64_t timeNs, int ports)
{
    if (!due(timeNs)) {
        return;
    }
    dueNs_ = timeNs + intervalNs_;
    data_.clear();
    ends_.clear();
    const std::size_t count = std::min(ports_.size(), static_cast<std::size_t>(std::max(ports, 0)));
    for (std::size_t i = 0; i < count; ++i) {
        ports_[i].append(data_, {timeNs, 0}, link_->stream(ports_[i].apid()).next());
        ends_.push_back(data_.size());
    }
    link_->send(data_, ends_);
}
