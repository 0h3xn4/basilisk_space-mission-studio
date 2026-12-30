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
#include "firmwareLink.h"

#include "busFrames.hpp"
#include "numbers.hpp"
#include "session.hpp"

#include "architecture/utilities/bskLogging.h"

#include <array>
#include <cstring>
#include <limits>
#include <optional>

using namespace sms::sil;

namespace {

constexpr double kNone = std::numeric_limits<double>::quiet_NaN();

struct Place {
    std::size_t offset;
    Kind kind;
};

/// The numbers of one struct of the interface.
struct Numbers {
    std::vector<Place> places;
    std::size_t octets = 0;

    std::size_t size() const { return places.size(); }

    Bytes pack(const std::vector<double>& values) const
    {
        Bytes found(octets);
        for (std::size_t i = 0; i < places.size(); ++i) {
            write(places[i].kind, found.data() + places[i].offset, values[i]);
        }
        return found;
    }

    void unpack(const Bytes& payload, std::vector<double>& to) const
    {
        to.clear();
        for (const Place& place : places) {
            to.push_back(read(place.kind, payload.data() + place.offset));
        }
    }
};

struct InputFault {
    FirmwareLink::Fault what;
    std::size_t number;
    double value;
    std::uint64_t first, end;
    std::optional<double> held{};
};

/// `value` with one bit of its 32-bit form flipped.
template <class Number>
double flipped(double value, unsigned bit)
{
    const auto word = std::bit_cast<std::uint32_t>(static_cast<Number>(value)) ^ (std::uint32_t{1} << bit);
    return static_cast<double>(std::bit_cast<Number>(word));
}

double with(InputFault& fault, double value)
{
    switch (fault.what) {
    case FirmwareLink::Off:
        return 0.0;
    case FirmwareLink::Stuck:
        if (!fault.held) {
            fault.held = value;
        }
        return *fault.held;
    case FirmwareLink::Bias:
        return value + fault.value;
    case FirmwareLink::FlipFloat:
        return flipped<float>(value, static_cast<unsigned>(fault.value));
    case FirmwareLink::FlipUnsigned:
        return flipped<std::uint32_t>(value, static_cast<unsigned>(fault.value));
    case FirmwareLink::FlipSigned:
        return flipped<std::int32_t>(value, static_cast<unsigned>(fault.value));
    }
    return value;
}

}  // namespace

struct FirmwareLink::Parts : Session {
    std::array<Numbers, 4> groups;
    std::vector<double> config, seen, outputs, telemetry;
    std::vector<InputFault> faults;
    std::vector<int> kept;
    sms::firmware::Bus bus;

    std::uint64_t next = 0, begun = 0, recorded = 0, dropped = 0, unwritten = 0, with_output = 0, with_telemetry = 0;
    bool answered = false;
    std::vector<double> row, rows;
    std::size_t width = 0;

    /// The inputs of the step `next` as the firmware reads them.
    void take(const double* values)
    {
        begun = next + 1;
        seen.assign(values, values + groups[Inputs].size());
        for (InputFault& fault : faults) {
            if (next >= fault.first && next < fault.end) {
                seen[fault.number] = with(fault, seen[fault.number]);
            } else {
                fault.held.reset();
            }
        }
    }

    std::vector<Payload> payloads(bool with_config)
    {
        std::vector<Payload> found;
        if (groups[Config].size() > 0) {
            found.push_back(with_config ? Payload(groups[Config].pack(config)) : std::nullopt);
        }
        if (groups[Inputs].size() > 0) {
            const Bytes packed = groups[Inputs].pack(seen);
            found.emplace_back(bus.kind == sms::firmware::Bus::Kind::None ? packed : bus.frame(packed));
        }
        return found;
    }

    void reset_with(std::uint64_t time_ns, const double* values)
    {
        make_ports();
        take(values);
        run([&] { reset(time_ns, payloads(true)); });
    }

    void step_with(std::uint64_t time_ns, const double* values)
    {
        settle();
        take(values);
        run([&] {
            last_sent = 2;
            last_time_ns = time_ns;
            last_inputs = payloads(false);
            answered = step(time_ns);
        });
        ++next;
        note();
    }

    void note()
    {
        const Payload none;
        const Payload& output = answered ? answer[0] : none;
        const Payload& told = answered && groups[Telemetry].size() > 0 ? answer[1] : none;
        dropped += answered ? 0 : 1;
        unwritten += answered && !output ? 1 : 0;
        with_output += output ? 1 : 0;
        with_telemetry += told ? 1 : 0;
        if (output) {
            groups[Outputs].unpack(*output, outputs);
        }
        telemetry.assign(groups[Telemetry].size(), kNone);
        if (told) {
            groups[Telemetry].unpack(*told, telemetry);
        }
        row = seen;
        row.insert(row.end(), outputs.begin(), outputs.end());
        row.insert(row.end(), telemetry.begin(), telemetry.end());
        row.push_back(answered ? static_cast<double>(execution_ns) * 1e-3 : kNone);
        row.push_back(answered ? trip_ns * 1e-3 : kNone);
        row.push_back(answered ? 0.0 : 1.0);
        row.push_back(answered && !output ? 1.0 : 0.0);
    }

    /// The last step goes into the record: the plant has added its numbers.
    void settle()
    {
        if (row.empty()) {
            return;
        }
        if (kept.empty()) {
            rows.insert(rows.end(), row.begin(), row.end());
            width = row.size();
        } else {
            for (const int number : kept) {
                rows.push_back(row.at(static_cast<std::size_t>(number)));
            }
            width = kept.size();
        }
        row.clear();
        ++recorded;
    }

    void make_ports()
    {
        if (link == nullptr || !input_ports.empty() || !reply_ports.empty()) {
            return;
        }
        constexpr std::array names{"config", "inputs", "outputs", "telemetry"};
        for (std::size_t group = 0; group < groups.size(); ++group) {
            if (groups[group].size() > 0) {
                (group <= Inputs ? input_ports : reply_ports).push_back({names[group], groups[group].octets});
            }
        }
        config.resize(groups[Config].size());
        outputs.resize(groups[Outputs].size(), kNone);
    }

    void check(std::size_t values) const
    {
        if (link == nullptr || values != groups[Inputs].size()) {
            throw BasiliskError("firmware: a step needs the session and each number of the inputs");
        }
    }
};

FirmwareLink::FirmwareLink() : parts_(std::make_unique<Parts>()) {}
FirmwareLink::~FirmwareLink() = default;

void FirmwareLink::setSession(SilStream* stream, int version, std::uint32_t sequence, double stepS, double deadlineS)
{
    parts_->start(stream, version, sequence, stepS, deadlineS);
}

void FirmwareLink::addNumbers(int group, const std::string& type, std::uint32_t count)
{
    const Kind kind = kind_of(type);
    if (group < Config || group > Telemetry || kind == Kind::None) {
        throw BasiliskError("firmware: numbers need a group and a type");
    }
    Numbers& numbers = parts_->groups[static_cast<std::size_t>(group)];
    for (std::uint32_t i = 0; i < count; ++i) {
        numbers.places.push_back({numbers.octets, kind});
        numbers.octets += octets_of(kind);
    }
}

void FirmwareLink::setBus(const std::string& kind, std::uint32_t canId, std::uint32_t apid, std::uint32_t sequence)
{
    using Kind = sms::firmware::Bus::Kind;
    parts_->bus = {kind == "can" ? Kind::Can : kind == "uart" ? Kind::Uart : Kind::SpacePacket, canId,
                   static_cast<std::uint16_t>(apid), sequence};
}

std::uint32_t FirmwareLink::busSequence() const { return parts_->bus.sequence; }

void FirmwareLink::setConfig(const std::vector<double>& values) { parts_->config = values; }
void FirmwareLink::setOutputs(const std::vector<double>& values) { parts_->outputs = values; }

void FirmwareLink::addFault(int what, std::uint32_t number, double value, std::uint64_t first, std::uint64_t end)
{
    const bool flips = what >= FlipFloat;
    if (what < Off || what > FlipSigned || number >= parts_->groups[Inputs].size() || (flips && !(value >= 0.0 && value < 32.0))) {
        throw BasiliskError("firmware: there is no such fault, input or bit");
    }
    parts_->faults.push_back({static_cast<Fault>(what), number, value, first, end});
}

void FirmwareLink::keep(const std::vector<int>& numbers) { parts_->kept = numbers; }

void FirmwareLink::reset(std::uint64_t timeNs, const std::vector<double>& inputs)
{
    parts_->check(inputs.size());
    parts_->reset_with(timeNs, inputs.data());
}

void FirmwareLink::step(std::uint64_t timeNs, const std::vector<double>& inputs)
{
    parts_->check(inputs.size());
    parts_->step_with(timeNs, inputs.data());
}

void FirmwareLink::fly(std::uint64_t inputs, std::uint64_t steps, std::uint64_t periodNs)
{
    const std::size_t count = parts_->groups[Inputs].size();
    parts_->check(count);
    const auto* values = reinterpret_cast<const double*>(inputs);
    for (std::uint64_t k = 0; k < steps; ++k) {
        if (k == 0) {
            parts_->reset_with(0, values);
        }
        parts_->step_with(k * periodNs, values + k * count);
    }
}

std::string FirmwareLink::output() const
{
    const Parts& parts = *parts_;
    return parts.answered && parts.answer[0] ? hex(parts.answer[0]->data(), parts.answer[0]->size()) : "";
}

std::string FirmwareLink::telemetry() const
{
    const Parts& parts = *parts_;
    return parts.answered && parts.answer.size() > 1 && parts.answer[1] ? hex(parts.answer[1]->data(), parts.answer[1]->size()) : "";
}

std::uint64_t FirmwareLink::executionNs() const { return parts_->execution_ns; }
double FirmwareLink::roundTripNs() const { return parts_->trip_ns; }

std::uint64_t FirmwareLink::counter(int which) const
{
    Parts& parts = *parts_;
    parts.settle();
    switch (which) {
    case Begun:
        return parts.begun;
    case Recorded:
        return parts.recorded;
    case Dropped:
        return parts.dropped;
    case Unwritten:
        return parts.unwritten;
    case WithOutput:
        return parts.with_output;
    case WithTelemetry:
        return parts.with_telemetry;
    default:
        throw BasiliskError("firmware: there is no such counter");
    }
}

std::uint32_t FirmwareLink::width() const
{
    parts_->settle();
    return static_cast<std::uint32_t>(parts_->width);
}

void FirmwareLink::copyRecord(std::uint64_t to) const
{
    parts_->settle();
    if (!parts_->rows.empty()) {
        std::memcpy(reinterpret_cast<void*>(to), parts_->rows.data(), parts_->rows.size() * sizeof(double));
    }
}

std::uint32_t FirmwareLink::sequence() const { return parts_->sequence; }
std::string FirmwareLink::failure() const { return parts_->failed ? parts_->failed->text : std::string(); }
bool FirmwareLink::linkClosed() const { return parts_->failed && parts_->failed->closed; }
bool FirmwareLink::contractBroken() const { return parts_->failed && parts_->failed->contract; }

double FirmwareLink::value(std::size_t number) const { return parts_->outputs.at(number); }
double FirmwareLink::seen(std::size_t number) const { return parts_->seen.at(number); }
std::size_t FirmwareLink::inputs() const { return parts_->groups[Inputs].size(); }
void FirmwareLink::add(const std::vector<double>& numbers) { parts_->row.insert(parts_->row.end(), numbers.begin(), numbers.end()); }
