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

// Packets and commands of the ground link: the part that knows neither
// Basilisk nor a socket. The cFS link can use it with another header.
#pragma once

#include <bit>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

namespace sms::link {

constexpr std::uint64_t kNanosecondsPerSecond = 1'000'000'000u;

/// Writes big-endian values into a buffer that is large enough.
class Writer {
  public:
    explicit Writer(std::uint8_t* out) : at_(out) {}

    void number(std::uint64_t value, int octets)
    {
        for (int i = octets - 1; i >= 0; --i) {
            *at_++ = static_cast<std::uint8_t>(value >> (8 * i));
        }
    }

    void zeros(std::size_t octets)
    {
        std::memset(at_, 0, octets);
        at_ += octets;
    }

  private:
    std::uint8_t* at_;
};

inline std::uint64_t big_endian(const std::uint8_t* data, int octets)
{
    std::uint64_t value = 0;
    for (int i = 0; i < octets; ++i) {
        value = value << 8 | data[i];
    }
    return value;
}

/// `count` numbers of `octets` bytes each, `offset` bytes into the message.
struct Field {
    std::uint32_t offset, count, octets;
};

/// The time of a packet: the simulation time, and TAI since 1958 [ns].
struct Time {
    std::uint64_t simulation_ns, tai_ns;
};

/// The header after the primary header. Another link gives its own.
struct GroundHeader {
    static constexpr std::size_t kOctets = 17;

    /// CUC with its P-field: 1 octet, 4 of seconds, 3 of the fraction, to
    /// the nearest 2^-24 s. Then the simulation time and the written flag.
    static void write(Writer& out, const Time& time, bool written)
    {
        const std::uint64_t seconds = time.tai_ns / kNanosecondsPerSecond;
        const std::uint64_t rest = time.tai_ns % kNanosecondsPerSecond;
        const std::uint64_t fraction = ((rest << 24) + kNanosecondsPerSecond / 2) / kNanosecondsPerSecond;
        out.number(0x1F, 1);
        out.number((seconds << 24) + fraction, 7);
        out.number(time.simulation_ns, 8);
        out.number(written ? 1 : 0, 1);
    }
};

/// One telemetry packet: a message of the simulation, field by field.
class TelemetryPacket {
  public:
    TelemetryPacket(std::uint16_t apid, const void* payload, const std::int64_t* written, std::uint64_t interval_ns)
        : apid_(apid), payload_(static_cast<const std::uint8_t*>(payload)), written_(written), interval_ns_(interval_ns)
    {
    }

    void add_field(Field field)
    {
        fields_.push_back(field);
        data_octets_ += static_cast<std::size_t>(field.count) * field.octets;
    }

    /// The whole packet with the headers.
    std::size_t octets() const { return 6 + GroundHeader::kOctets + data_octets_; }

    /// Whether this step sends it; the first step always does.
    bool due(std::uint64_t time_ns)
    {
        if (count_ != 0 && time_ns < due_ns_) {
            return false;
        }
        due_ns_ = time_ns + interval_ns_;
        return true;
    }

    /// Appends the packet to `out`.
    void append(std::vector<std::uint8_t>& out, const Time& time)
    {
        const std::size_t start = out.size();
        out.resize(start + octets());
        Writer to(out.data() + start);
        to.number(0x0800u | apid_, 2);
        to.number(0xC000u | (count_++ & 0x3FFFu), 2);
        to.number(octets() - 7, 2);
        const bool written = written_ == nullptr || *written_ != 0;
        GroundHeader::write(to, time, written);
        if (!written) {
            to.zeros(data_octets_);
            return;
        }
        for (const Field& field : fields_) {
            const std::uint8_t* from = payload_ + field.offset;
            for (std::uint32_t i = 0; i < field.count; ++i, from += field.octets) {
                number(to, from, field.octets);
            }
        }
    }

  private:
    static void number(Writer& to, const std::uint8_t* from, std::uint32_t octets)
    {
        std::uint64_t value = 0;
        std::memcpy(&value, from, octets);  // the computer is little-endian (the assertion below)
        to.number(value, static_cast<int>(octets));
    }

    std::uint16_t apid_;
    const std::uint8_t* payload_;
    const std::int64_t* written_;
    std::uint64_t interval_ns_, due_ns_ = 0;
    std::uint32_t count_ = 0;
    std::size_t data_octets_ = 0;
    std::vector<Field> fields_;
};

static_assert(std::endian::native == std::endian::little);

/// Why a command is refused; the numbers are in the XTCE file.
enum class Refusal : std::uint8_t {
    None = 0,
    UnknownCommand = 1,
    WrongLength = 2,
    OutOfRange = 3,
    OtherDescription = 4,
};

struct Argument {
    std::string name;
    double lowest, highest;
};

/// One command of the description; every argument is a 64-bit float.
struct CommandSpec {
    std::uint16_t code;
    std::string name;
    std::vector<Argument> arguments;
};

struct Command {
    std::uint16_t code = 0, sequence_count = 0;
    std::string name;
    std::vector<double> arguments;
    Refusal refusal = Refusal::None;
    std::uint8_t bad_argument = 0;  // from 1
};

/// Reads command packets with the commands of one description.
class CommandDecoder {
  public:
    CommandDecoder(std::uint16_t apid, std::uint32_t description) : apid_(apid), description_(description) {}

    void add(CommandSpec spec) { specs_.push_back(std::move(spec)); }

    /// The command in the packet `data`, which has its full length. A
    /// packet that is no command of this run comes back with the reason.
    Command decode(const std::uint8_t* data, std::size_t octets) const
    {
        Command found;
        if (octets < kSmallest) {
            found.refusal = Refusal::WrongLength;
            return found;
        }
        found.sequence_count = static_cast<std::uint16_t>(big_endian(data + 2, 2) & 0x3FFF);
        found.code = static_cast<std::uint16_t>(big_endian(data + 10, 2));
        if (big_endian(data, 2) != (0x1000u | apid_)) {
            found.refusal = Refusal::UnknownCommand;
            return found;
        }
        if (big_endian(data + 6, 4) != description_) {
            found.refusal = Refusal::OtherDescription;
            return found;
        }
        for (const CommandSpec& spec : specs_) {
            if (spec.code == found.code) {
                return read(spec, data, octets, found);
            }
        }
        found.refusal = Refusal::UnknownCommand;
        return found;
    }

  private:
    static constexpr std::size_t kSmallest = 12;  // primary header, description, code

    static Command read(const CommandSpec& spec, const std::uint8_t* data, std::size_t octets, Command found)
    {
        found.name = spec.name;
        if (octets != kSmallest + 8 * spec.arguments.size()) {
            found.refusal = Refusal::WrongLength;
            return found;
        }
        for (std::size_t i = 0; i < spec.arguments.size(); ++i) {
            const double value = std::bit_cast<double>(big_endian(data + kSmallest + 8 * i, 8));
            found.arguments.push_back(value);
            if (!(value >= spec.arguments[i].lowest && value <= spec.arguments[i].highest)) {  // also not a number
                found.refusal = Refusal::OutOfRange;
                found.bad_argument = static_cast<std::uint8_t>(i + 1);
                return found;
            }
        }
        return found;
    }

    std::uint16_t apid_;
    std::uint32_t description_;
    std::vector<CommandSpec> specs_;
};

}  // namespace sms::link
