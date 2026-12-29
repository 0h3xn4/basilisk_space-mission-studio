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

#include "groundTelemetry.h"

#include "architecture/messaging/msgHeader.h"
#include "architecture/utilities/bskLogging.h"

#include <cstring>

namespace {

const void* at(std::uint64_t address)
{
    return reinterpret_cast<const void*>(static_cast<std::uintptr_t>(address));
}

const std::int64_t* writtenFlag(std::uint64_t header)
{
    return &static_cast<const MsgHeader*>(at(header))->isWritten;
}

std::uint16_t checked(int apid)
{
    if (apid < 0 || apid > 0x7FF) {
        throw BasiliskError("ground link: an APID has 11 bits");
    }
    return static_cast<std::uint16_t>(apid);
}

}  // namespace

void GroundTelemetry::setLink(GroundLink* link, std::uint64_t offsetNs)
{
    link_ = link;
    offsetNs_ = offsetNs;
}

void GroundTelemetry::addPacket(int apid, std::uint64_t intervalNs)
{
    packets_.push_back({sms::link::TelemetryPacket<sms::link::GroundHeader>(checked(apid)), intervalNs});
}

void GroundTelemetry::addValue(std::uint64_t address, int octets, std::uint64_t header)
{
    if (packets_.empty() || octets < 1 || octets > 8) {
        throw BasiliskError("ground link: a value needs a packet and has 1 to 8 bytes");
    }
    packets_.back().packet.add_value(at(address), static_cast<std::uint32_t>(octets));
    packets_.back().packet.needs(writtenFlag(header));
}

void GroundTelemetry::setEventApid(int apid, int programKind)
{
    eventApid_ = checked(apid);
    programKind_ = programKind;
}

void GroundTelemetry::addWatch(std::uint64_t address, bool isInteger, std::uint64_t header, double lowest, double highest,
                               int kind, int severity, int part, const std::string& begins, const std::string& ends)
{
    watches_.push_back({at(address), isInteger, writtenFlag(header), lowest, highest, static_cast<std::uint8_t>(kind),
                        static_cast<std::uint8_t>(severity), static_cast<std::uint16_t>(part), begins, ends});
}

bool GroundTelemetry::Watch::now() const
{
    double number = 0.0;
    if (is_integer) {
        std::uint64_t whole = 0;
        std::memcpy(&whole, value, sizeof whole);
        number = static_cast<double>(whole);
    } else {
        std::memcpy(&number, value, sizeof number);
    }
    return number >= lowest && number <= highest;
}

void GroundTelemetry::event(const sms::link::Time& time, int kind, int severity, bool begins, int part,
                            const std::string& text)
{
    const auto apid = static_cast<std::uint16_t>(eventApid_);
    sms::link::Writer to = sms::link::start_packet<sms::link::GroundHeader>(
        buffer_, apid, link_->stream(apid).next(), time, true, 5 + EventTextOctets);
    to.number(static_cast<std::uint64_t>(kind), 1);
    to.number(static_cast<std::uint64_t>(severity), 1);
    to.number(begins ? 1 : 0, 1);
    to.number(static_cast<std::uint64_t>(part), 2);
    to.text(text, EventTextOctets);
    ends_.push_back(buffer_.size());
}

void GroundTelemetry::look(const sms::link::Time& time)
{
    for (Watch& watch : watches_) {
        if (*watch.written == 0) {
            continue;
        }
        const bool inside = watch.now();
        if (watch.known && inside != watch.inside) {
            event(time, watch.kind, watch.severity, inside, watch.part, inside ? watch.begins : watch.ends);
        }
        watch.known = true;
        watch.inside = inside;
    }
}

void GroundTelemetry::UpdateState(std::uint64_t currentSimNanos)
{
    if (link_ == nullptr) {
        throw BasiliskError("ground link: the telemetry has no link");
    }
    buffer_.clear();
    ends_.clear();
    const std::uint64_t now = offsetNs_ + currentSimNanos;
    const sms::link::Time time = link_->timeAt(now);
    for (const Entry& entry : packets_) {
        sms::link::Stream& stream = link_->stream(entry.packet.apid());
        if (stream.due(now, entry.interval_ns)) {
            entry.packet.append(buffer_, time, stream.next());
            ends_.push_back(buffer_.size());
        }
    }
    if (eventApid_ >= 0) {
        look(time);
        for (const auto& [severity, text] : link_->takeEvents()) {
            event(time, programKind_, severity, true, 0, text);
        }
    }
    link_->send(buffer_, ends_);
}
