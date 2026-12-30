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
/// The inputs of a firmware program in a frame of its bus, as `fil/frames.py` makes them.
#pragma once

#include "frames.hpp"

#include <algorithm>
#include <cstdint>

namespace sms::firmware {

/// CRC-16/CCITT-FALSE: polynomial 0x1021, start 0xFFFF, not reflected.
inline std::uint16_t crc16(const std::uint8_t* data, std::size_t octets)
{
    std::uint16_t crc = 0xFFFF;
    for (std::size_t i = 0; i < octets; ++i) {
        crc = static_cast<std::uint16_t>(crc ^ data[i] << 8);
        for (int bit = 0; bit < 8; ++bit) {
            crc = static_cast<std::uint16_t>(crc << 1 ^ ((crc & 0x8000) != 0 ? 0x1021 : 0));
        }
    }
    return crc;
}

struct Bus {
    enum class Kind { None, Can, Uart, SpacePacket };

    Kind kind = Kind::None;
    std::uint32_t can_id = 0;    // with bit 31 for an identifier of 29 bits
    std::uint16_t apid = 0;
    std::uint32_t sequence = 0;  // the next frame's; a space packet has 14 bits of it

    /// The frame with `payload`, after its length as the port of the bus needs it.
    sms::sil::Bytes frame(const sms::sil::Bytes& payload)
    {
        sms::sil::Bytes to(4);
        if (kind == Kind::Uart) {
            uart(to, payload);
        } else if (kind == Kind::SpacePacket) {
            space_packet(to, payload);
        } else {
            can(to, payload);
        }
        const auto octets = static_cast<std::uint32_t>(to.size() - 4);
        std::memcpy(to.data(), &octets, sizeof octets);
        sequence = (sequence + 1) % 16384;
        return to;
    }

  private:
    static void big(sms::sil::Bytes& to, std::uint32_t number)
    {
        to.push_back(static_cast<std::uint8_t>(number >> 8));
        to.push_back(static_cast<std::uint8_t>(number));
    }

    static void uart(sms::sil::Bytes& to, const sms::sil::Bytes& payload)
    {
        to.insert(to.end(), {0xEB, 0x90});
        const std::size_t body = to.size();
        sms::sil::put(to, static_cast<std::uint16_t>(payload.size()));
        to.insert(to.end(), payload.begin(), payload.end());
        sms::sil::put(to, crc16(to.data() + body, to.size() - body));
    }

    /// CCSDS 133.0-B-2, a telecommand with no secondary header.
    void space_packet(sms::sil::Bytes& to, const sms::sil::Bytes& payload) const
    {
        const std::size_t start = to.size();
        big(to, 0x1000U | apid);
        big(to, 0xC000U | sequence);
        big(to, static_cast<std::uint32_t>(payload.size() + 1));
        to.insert(to.end(), payload.begin(), payload.end());
        big(to, crc16(to.data() + start, to.size() - start));
    }

    /// ISO 15765-2 over classic CAN, each frame as a SocketCAN `struct can_frame`.
    void can(sms::sil::Bytes& to, const sms::sil::Bytes& payload) const
    {
        constexpr std::size_t single = 7, first = 6, next = 7;  // octets of the payload in a frame
        const std::size_t all = payload.size();
        std::size_t at = 0;
        for (std::uint32_t number = 0; number == 0 || at < all; ++number) {
            sms::sil::Bytes data;
            std::size_t count = 0;
            if (all <= single) {
                data = {static_cast<std::uint8_t>(all)};
                count = all;
            } else if (number == 0) {
                data = {static_cast<std::uint8_t>(0x10U | all >> 8), static_cast<std::uint8_t>(all)};
                count = first;
            } else {
                data = {static_cast<std::uint8_t>(0x20U | number % 16)};
                count = std::min(next, all - at);
            }
            data.insert(data.end(), payload.data() + at, payload.data() + at + count);
            at += count;
            sms::sil::put(to, can_id);
            to.push_back(static_cast<std::uint8_t>(data.size()));
            to.resize(to.size() + 3);
            data.resize(8);
            to.insert(to.end(), data.begin(), data.end());
        }
    }
};

}  // namespace sms::firmware
