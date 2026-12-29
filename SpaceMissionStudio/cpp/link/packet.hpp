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

#include <bit>
#include <cstddef>
#include <cstdint>
#include <cstring>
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

/// One telemetry packet: values copied from where the simulation keeps them.
template <class Header>
class TelemetryPacket {
  public:
    /// `interval_ns`: from one packet to the next; 0 sends one each step.
    TelemetryPacket(std::uint16_t apid, std::uint64_t interval_ns) : apid_(apid), interval_ns_(interval_ns) {}

    /// The next value of the packet: a number of `octets` bytes.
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
    /// The whole packet with its headers.
    std::size_t octets() const { return kPrimaryHeaderOctets + Header::kOctets + value_octets_; }

    /// Whether the step at `time_ns` makes it. The first step always does.
    bool due(std::uint64_t time_ns)
    {
        if (started_ && time_ns < due_ns_) {
            return false;
        }
        started_ = true;
        due_ns_ = time_ns + interval_ns_;
        return true;
    }

    /// Appends the packet to `out`; `count` packets of this APID were made before it.
    void append(std::vector<std::uint8_t>& out, const Time& time, std::uint32_t count) const
    {
        const std::size_t start = out.size();
        out.resize(start + octets());
        Writer to(out.data() + start);
        to.number(0x0800u | apid_, 2);           // version 0, telemetry, with a secondary header
        to.number(0xC000u | (count & 0x3FFFu), 2);  // not segmented
        to.number(octets() - kPrimaryHeaderOctets - 1, 2);
        const bool written = all_written();
        Header::write(to, time, written);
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
    std::uint64_t interval_ns_, due_ns_ = 0;
    bool started_ = false;
    std::size_t value_octets_ = 0;
    std::vector<Value> values_;
    std::vector<const std::int64_t*> written_;
};

}  // namespace sms::link
