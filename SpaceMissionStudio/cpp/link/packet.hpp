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

// Space packets (CCSDS 133.0-B) of a run's telemetry: the part that knows
// neither Basilisk nor a socket. A link gives its own header after the
// primary header; the ground link's is GroundHeader (docs/models/ground-link.md).
#pragma once

#include <algorithm>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string_view>
#include <vector>

namespace sms::link {

static_assert(std::endian::native == std::endian::little, "the values are copied from little-endian memory");

constexpr std::uint64_t kNanosecondsPerSecond = 1'000'000'000u;
constexpr std::size_t kPrimaryHeaderOctets = 6;

/// Writes big-endian numbers into a buffer that is large enough.
class Writer {
  public:
    explicit Writer(std::uint8_t* out) : at_(out) {}

    void number(std::uint64_t value, int octets)
    {
        for (int i = octets - 1; i >= 0; --i) {
            *at_++ = static_cast<std::uint8_t>(value >> (8 * i));
        }
    }

    /// `text` in a field of `octets`, cut to them and filled up with zeros.
    void text(std::string_view text, std::size_t octets)
    {
        const std::size_t length = std::min(text.size(), octets);
        std::memcpy(at_, text.data(), length);
        at_ += length;
        zeros(octets - length);
    }

    void zeros(std::size_t octets)
    {
        std::memset(at_, 0, octets);
        at_ += octets;
    }

  private:
    std::uint8_t* at_;
};

/// The time of a packet: from the start of the run, and TAI since 1958-01-01.
struct Time {
    std::uint64_t simulation_ns = 0, tai_ns = 0;
};

/// The ground link's header: an unsegmented time code (CCSDS 301.0-B) with
/// its preamble, the simulation time, and whether the values are written.
struct GroundHeader {
    static constexpr std::size_t kOctets = 17;

    static void write(Writer& out, const Time& time, bool written)
    {
        const std::uint64_t seconds = time.tai_ns / kNanosecondsPerSecond;
        const std::uint64_t rest = time.tai_ns % kNanosecondsPerSecond;
        // To the nearest 2^-24 s; a fraction that rounds up to 1 s carries into the seconds.
        const std::uint64_t fraction = ((rest << 24) + kNanosecondsPerSecond / 2) / kNanosecondsPerSecond;
        out.number(0x1F, 1);  // epoch 1958 TAI, 4 octets of seconds, 3 of their fraction
        out.number((seconds << 24) + fraction, 7);
        out.number(time.simulation_ns, 8);
        out.number(written ? 1 : 0, 1);
    }
};

/// The packets of one APID over a whole run: how many there were, and when the next is due.
class Stream {
  public:
    /// The next packet's count (its lowest 14 bits go into the header).
    std::uint32_t next() { return count_++; }

    /// Whether the step at `time_ns` makes a packet, the next one after
    /// `interval_ns` (0: in each step). The first step does. A step at the
    /// time of the last one does not: a long run's segments share one step.
    bool due(std::uint64_t time_ns, std::uint64_t interval_ns)
    {
        if (time_ns < due_ns_) {
            return false;
        }
        due_ns_ = time_ns + (interval_ns > 0 ? interval_ns : 1);
        return true;
    }

  private:
    std::uint32_t count_ = 0;
    std::uint64_t due_ns_ = 0;
};

/// Appends the headers of a telemetry packet with `octets` of data after them; returns where the data goes.
template <class Header>
Writer start_packet(std::vector<std::uint8_t>& out, std::uint16_t apid, std::uint32_t count, const Time& time,
                    bool written, std::size_t octets)
{
    const std::size_t start = out.size(), after_primary = Header::kOctets + octets;
    out.resize(start + kPrimaryHeaderOctets + after_primary);
    Writer to(out.data() + start);
    to.number(0x0800u | apid, 2);              // version 0, telemetry, with a secondary header
    to.number(0xC000u | (count & 0x3FFFu), 2);  // not segmented
    to.number(after_primary - 1, 2);
    Header::write(to, time, written);
    return to;
}

/// One telemetry packet: numbers copied from where the simulation keeps them.
template <class Header>
class TelemetryPacket {
  public:
    explicit TelemetryPacket(std::uint16_t apid) : apid_(apid) {}

    /// The next value of the packet: a number of `octets` bytes, 1 to 8.
    void add_value(const void* from, std::uint32_t octets)
    {
        values_.push_back({static_cast<const std::uint8_t*>(from), octets});
        value_octets_ += octets;
    }

    /// The values are there once each of these flags is not 0.
    void needs(const std::int64_t* written)
    {
        for (const std::int64_t* flag : written_) {
            if (flag == written) {
                return;
            }
        }
        written_.push_back(written);
    }

    std::uint16_t apid() const { return apid_; }

    /// Appends the packet to `out`; all values are 0 while one of them is not written.
    void append(std::vector<std::uint8_t>& out, const Time& time, std::uint32_t count) const
    {
        const bool written = all_written();
        Writer to = start_packet<Header>(out, apid_, count, time, written, value_octets_);
        if (!written) {
            to.zeros(value_octets_);
            return;
        }
        for (const Value& value : values_) {
            std::uint64_t number = 0;
            std::memcpy(&number, value.from, value.octets);
            to.number(number, static_cast<int>(value.octets));
        }
    }

  private:
    struct Value {
        const std::uint8_t* from;
        std::uint32_t octets;
    };

    bool all_written() const
    {
        for (const std::int64_t* flag : written_) {
            if (*flag == 0) {
                return false;
            }
        }
        return true;
    }

    std::uint16_t apid_;
    std::size_t value_octets_ = 0;
    std::vector<Value> values_;
    std::vector<const std::int64_t*> written_;
};

}  // namespace sms::link
