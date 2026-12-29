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

// The messages of a cFS mission as octets: the header of a telemetry message
// and of a command (version 1 of the message ID, no extended header), as the
// public cFS documentation gives them. It has no socket and no Basilisk.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

namespace sms::cfs {

using Bytes = std::vector<std::uint8_t>;

constexpr std::size_t kTelemetryHeader = 16;  // 6 primary, 4 seconds, 2 subseconds, 4 spare
constexpr std::size_t kCommandHeader = 8;     // 6 primary, function code, checksum

/// A time of cFS: whole seconds from its epoch, and parts of 2^-16 s.
struct Time {
    std::uint32_t seconds = 0;
    std::uint16_t subseconds = 0;

    double value() const { return seconds + subseconds / 65536.0; }

    static Time from_ns(std::uint64_t ns)
    {
        const std::uint64_t rest = ns % 1'000'000'000u;
        return {static_cast<std::uint32_t>(ns / 1'000'000'000u), static_cast<std::uint16_t>((rest << 16) / 1'000'000'000u)};
    }
};

inline void put16(std::uint8_t* at, unsigned value)
{
    at[0] = static_cast<std::uint8_t>(value >> 8);
    at[1] = static_cast<std::uint8_t>(value);
}

inline unsigned get16(const std::uint8_t* at) { return static_cast<unsigned>(at[0]) << 8 | at[1]; }

inline Bytes with_primary_header(std::uint16_t id, std::uint16_t sequence, std::size_t header, const void* data, std::size_t size)
{
    Bytes out(header + size);
    put16(out.data(), id);
    put16(out.data() + 2, 0xC000u | (sequence & 0x3FFFu));
    put16(out.data() + 4, static_cast<unsigned>(out.size() - 7));
    if (size > 0) {
        std::memcpy(out.data() + header, data, size);  // in the byte order of the computer, as cFS keeps it
    }
    return out;
}

inline Bytes telemetry(std::uint16_t id, std::uint16_t sequence, Time time, const void* data, std::size_t size)
{
    Bytes out = with_primary_header(id, sequence, kTelemetryHeader, data, size);
    put16(out.data() + 6, time.seconds >> 16);
    put16(out.data() + 8, time.seconds & 0xFFFFu);
    put16(out.data() + 10, time.subseconds);
    return out;
}

/// The exclusive or of all octets of a correct command, from 0xFF, is 0.
inline std::uint8_t checksum(const Bytes& message)
{
    std::uint8_t sum = 0xFF;
    for (std::uint8_t octet : message) {
        sum = static_cast<std::uint8_t>(sum ^ octet);
    }
    return sum;
}

inline Bytes command(std::uint16_t id, std::uint16_t sequence, std::uint8_t function, const void* data = nullptr,
                     std::size_t size = 0)
{
    Bytes out = with_primary_header(id, sequence, kCommandHeader, data, size);
    out[6] = function;
    out[7] = 0;
    out[7] = checksum(out);
    return out;
}

/// What is wrong with the layout of a message; empty: nothing.
inline std::string problem(const Bytes& message)
{
    if (message.size() < kCommandHeader) {
        return "shorter than a header (" + std::to_string(message.size()) + " octets)";
    }
    if (get16(message.data() + 4) + 7u != message.size()) {
        return "the header says " + std::to_string(get16(message.data() + 4) + 7u) + " octets, " +
               std::to_string(message.size()) + " arrived";
    }
    if ((message[0] & 0xE8u) != 0x08u) {
        return "not a space packet with a secondary header";
    }
    if ((message[0] & 0x10u) != 0 && checksum(message) != 0) {
        return "wrong checksum";
    }
    return {};
}

inline std::uint16_t id_of(const Bytes& message) { return static_cast<std::uint16_t>(get16(message.data())); }
inline bool is_command(const Bytes& message) { return (message[0] & 0x10u) != 0; }

inline Time time_of(const Bytes& telemetry)
{
    return {static_cast<std::uint32_t>(get16(telemetry.data() + 6)) << 16 | get16(telemetry.data() + 8),
            static_cast<std::uint16_t>(get16(telemetry.data() + 10))};
}

}  // namespace sms::cfs
