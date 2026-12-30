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

/// The frames of SIL_CONTRACT.md (fsw_export/templates), versions 1 to 3, as
/// the simulation makes and reads them. The handshake is in Python
/// (sil/contract.py), because it comes before the first step.
#pragma once

#include "stream.hpp"

#include <array>
#include <bit>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>

namespace sms::sil {

static_assert(std::endian::native == std::endian::little, "the frames are little-endian, as the memory");

enum class Type : std::uint16_t { Hello = 1, HelloAck, Reset, ResetAck, Step, Output, Error, Bye, Command, CommandAck, Event };

constexpr const char* name_of(Type type)
{
    constexpr std::array names{"?",     "HELLO", "HELLO_ACK", "RESET",       "RESET_ACK", "STEP", "OUTPUT",
                               "ERROR", "BYE",   "COMMAND",   "COMMAND_ACK", "EVENT"};
    return names[static_cast<std::size_t>(type)];
}

constexpr std::size_t kHeader = 28, kLargestPayload = std::size_t{16} << 20;

/// The program broke the contract: it gets an ERROR with this text.
struct ContractError : std::runtime_error {
    using std::runtime_error::runtime_error;
};

/// As std::printf, into a string.
template <class... Value>
std::string text(const char* format, Value... value)
{
    char found[400];
    std::snprintf(found, sizeof found, format, value...);
    return found;
}

inline std::uint32_t crc32(const std::uint8_t* data, std::size_t octets)
{
    static constexpr auto table = [] {
        std::array<std::uint32_t, 256> made{};
        for (std::uint32_t i = 0; i < made.size(); ++i) {
            std::uint32_t value = i;
            for (int bit = 0; bit < 8; ++bit) {
                value = value >> 1 ^ (0xEDB88320U & (0U - (value & 1U)));
            }
            made[i] = value;
        }
        return made;
    }();
    std::uint32_t crc = 0xFFFFFFFFU;
    for (std::size_t i = 0; i < octets; ++i) {
        crc = crc >> 8 ^ table[(crc ^ data[i]) & 0xFFU];
    }
    return ~crc;
}

template <class Number>
void put(Bytes& to, Number number)
{
    const auto octets = std::bit_cast<std::array<std::uint8_t, sizeof number>>(number);
    to.insert(to.end(), octets.begin(), octets.end());
}

template <class Number>
Number get(const std::uint8_t* from)
{
    Number number;
    std::memcpy(&number, from, sizeof number);
    return number;
}

inline std::string hex(const std::uint8_t* data, std::size_t octets)
{
    constexpr char digits[] = "0123456789abcdef";
    std::string found;
    found.reserve(2 * octets);
    for (std::size_t i = 0; i < octets; ++i) {
        found.push_back(digits[data[i] >> 4]);
        found.push_back(digits[data[i] & 15]);
    }
    return found;
}

inline Bytes octets_of_hex(const std::string& text)
{
    const auto digit = [](char c) { return static_cast<std::uint8_t>(c <= '9' ? c - '0' : c - 'a' + 10); };
    Bytes found(text.size() / 2);
    for (std::size_t i = 0; i < found.size(); ++i) {
        found[i] = static_cast<std::uint8_t>(digit(text[2 * i]) << 4 | digit(text[2 * i + 1]));
    }
    return found;
}

struct Header {
    Type type;
    std::uint32_t sequence, octets;  // of the payload
    std::uint64_t time_ns;
    std::uint32_t crc;
};

/// A frame whose payload gets its place first: start(), then the payload with put(), then finish().
class FrameWriter {
  public:
    explicit FrameWriter(std::uint16_t version) : version_(version) {}

    Bytes& start(Type type, std::uint32_t sequence, std::uint64_t time_ns)
    {
        frame_.clear();
        for (const char c : {'S', 'M', 'S', 'L'}) {
            frame_.push_back(static_cast<std::uint8_t>(c));
        }
        put(frame_, version_);
        put(frame_, type);
        put(frame_, sequence);
        put(frame_, std::uint32_t{0});
        put(frame_, time_ns);
        put(frame_, std::uint32_t{0});
        return frame_;
    }

    const Bytes& finish()
    {
        const auto octets = static_cast<std::uint32_t>(frame_.size() - kHeader);
        const std::uint32_t crc = crc32(frame_.data() + kHeader, octets);
        std::memcpy(frame_.data() + 12, &octets, sizeof octets);
        std::memcpy(frame_.data() + 24, &crc, sizeof crc);
        return frame_;
    }

  private:
    std::uint16_t version_;
    Bytes frame_;
};

inline Header read_header(const std::uint8_t* data, std::uint16_t version)
{
    if (std::memcmp(data, "SMSL", 4) != 0) {
        throw ContractError("not a SIL frame (its first four bytes are not SMSL)");
    }
    const auto theirs = get<std::uint16_t>(data + 4);
    if (theirs != version) {
        throw ContractError(text("the flight software speaks SIL contract version %u; this session speaks version %u", theirs, version));
    }
    const auto type = get<std::uint16_t>(data + 6);
    if (type < 1 || type > static_cast<std::uint16_t>(Type::Event)) {
        throw ContractError(text("unknown frame type %u", type));
    }
    const Header found{static_cast<Type>(type), get<std::uint32_t>(data + 8), get<std::uint32_t>(data + 12),
                       get<std::uint64_t>(data + 16), get<std::uint32_t>(data + 24)};
    if (found.type >= Type::Command && version < 3) {
        throw ContractError(text("%s needs SIL contract version 3, the session speaks version %u", name_of(found.type), version));
    }
    if (found.octets > kLargestPayload) {
        throw ContractError(text("frame payload of %u bytes is over the %zu-byte limit", found.octets, kLargestPayload));
    }
    return found;
}

/// A port with a payload of a fixed size. `payload` is empty while the port is not written.
struct Port {
    std::string name;
    std::size_t octets;
};
using Payload = std::optional<Bytes>;

inline void put_payloads(Bytes& to, const std::vector<Port>& ports, const std::vector<Payload>& payloads)
{
    for (std::size_t i = 0; i < ports.size(); ++i) {
        to.push_back(payloads[i] ? 1 : 0);
        if (payloads[i]) {
            to.insert(to.end(), payloads[i]->begin(), payloads[i]->end());
        } else {
            to.resize(to.size() + ports[i].octets);
        }
    }
}

/// The payloads of `ports` in the block at `data`.
inline void read_payloads(const std::uint8_t* data, std::size_t octets, const std::vector<Port>& ports, std::vector<Payload>& payloads)
{
    std::size_t needed = 0;
    for (const Port& port : ports) {
        needed += 1 + port.octets;
    }
    if (octets != needed) {
        throw ContractError(text("OUTPUT carries %zu bytes of payloads, the ports need %zu", octets, needed));
    }
    payloads.resize(ports.size());
    for (std::size_t i = 0; i < ports.size(); ++i) {
        const std::uint8_t flag = *data++;
        if (flag > 1) {
            throw ContractError("OUTPUT: " + ports[i].name + text(" has written flag %u", flag));
        }
        if (flag == 0) {
            payloads[i].reset();
        } else if (payloads[i]) {
            payloads[i]->assign(data, data + ports[i].octets);
        } else {
            payloads[i].emplace(data, data + ports[i].octets);
        }
        data += ports[i].octets;
    }
}

/// Whether `text` is UTF-8, which a name has to be.
inline bool is_utf8(std::string_view text)
{
    for (std::size_t i = 0; i < text.size();) {
        const auto first = static_cast<std::uint8_t>(text[i]);
        const std::size_t more = first < 0x80 ? 0 : first >= 0xC2 && first < 0xE0 ? 1 : (first & 0xF0) == 0xE0 ? 2
                                 : first >= 0xF0 && first < 0xF5              ? 3
                                                                              : text.size();
        if (i + more >= text.size()) {
            return false;
        }
        std::uint32_t point = more == 0 ? first : first & (0x3FU >> more);
        for (std::size_t k = 1; k <= more; ++k) {
            const auto next = static_cast<std::uint8_t>(text[i + k]);
            if ((next & 0xC0) != 0x80) {
                return false;
            }
            point = point << 6 | (next & 0x3FU);
        }
        if ((more == 2 && (point < 0x800 || (point >= 0xD800 && point < 0xE000))) || (more == 3 && (point < 0x10000 || point > 0x10FFFF))) {
            return false;
        }
        i += more + 1;
    }
    return true;
}

}  // namespace sms::sil
