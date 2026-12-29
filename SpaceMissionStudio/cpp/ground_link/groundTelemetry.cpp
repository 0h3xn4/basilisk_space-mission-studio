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

void GroundTelemetry::addPacket(int apid, std::uint64_t intervalNs)
{
    if (apid < 0 || apid > 0x7FF) {
        throw BasiliskError("ground link: an APID has 11 bits");
    }
    packets_.emplace_back(static_cast<std::uint16_t>(apid), intervalNs);
}

void GroundTelemetry::addValue(std::uint64_t address, int octets, std::uint64_t header)
{
    if (packets_.empty() || octets < 1 || octets > 8) {
        throw BasiliskError("ground link: a value needs a packet and has 1 to 8 bytes");
    }
    packets_.back().add_value(reinterpret_cast<const void*>(static_cast<std::uintptr_t>(address)),
                              static_cast<std::uint32_t>(octets));
    packets_.back().needs(&reinterpret_cast<const MsgHeader*>(static_cast<std::uintptr_t>(header))->isWritten);
}

void GroundTelemetry::UpdateState(std::uint64_t currentSimNanos)
{
    buffer_.clear();
    for (auto& packet : packets_) {
        if (packet.due(currentSimNanos)) {
            packet.append(buffer_, {currentSimNanos, taiStartNs_ + currentSimNanos}, counts_[packet.apid()]++);
        }
    }
}
