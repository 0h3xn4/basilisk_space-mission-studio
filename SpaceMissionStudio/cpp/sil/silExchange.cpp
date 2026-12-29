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

#include "without_python.hpp"  // first: Python's own rule

#include "silExchange.h"

#include "faults.hpp"
#include "fine_timer.hpp"
#include "frames.hpp"
#include "residuals.hpp"
#include "stream.hpp"

#include "architecture/messaging/msgHeader.h"
#include "architecture/utilities/bskLogging.h"

#include <atomic>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string_view>
#include <thread>
#include <utility>

using namespace sms::sil;

namespace {

using Clock = std::chrono::steady_clock;

constexpr double kLook = 0.25;               // [s] a wait without a time limit asks this often whether to stop
constexpr std::size_t kMostEvents = 10'000;  // of one run; later ones are counted
constexpr std::size_t kFirstDropped = 20;    // times kept
constexpr double kLate = 1e-3;               // [s] a paced step that starts later than this is late
constexpr std::size_t kMostText = 4000;      // octets of an ERROR frame

/// The run cannot go on.
struct Failure {
    std::string text;
    bool closed = false, contract = false;
};

struct Frame {
    Type type;
    std::uint32_t sequence;
    std::uint64_t time_ns;
    Bytes payload;
};

struct Input : Port {
    const std::uint8_t* payload;
    const std::uint8_t* at_reset = nullptr;  // where the first RESET gets it from
    const MsgHeader* reset_header = nullptr;
};

struct Compared : Port {
    std::uint8_t* payload;
};

struct Written {
    MsgHeader* header;
    std::int64_t writer;
};

struct Command {
    std::uint64_t time_ns;
    std::string name;
    std::vector<double> numbers;
    bool taken = false;
    std::string text{};
};

struct Event {
    std::uint64_t time_ns;
    int severity;
    std::string name, text;
};

double seconds(Clock::duration time) { return std::chrono::duration<double>(time).count(); }

std::string hex(const std::uint8_t* data, std::size_t octets)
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

Bytes octets_of_hex(const std::string& text)
{
    const auto digit = [](char c) { return static_cast<std::uint8_t>(c <= '9' ? c - '0' : c - 'a' + 10); };
    Bytes found(text.size() / 2);
    for (std::size_t i = 0; i < found.size(); ++i) {
        found[i] = static_cast<std::uint8_t>(digit(text[2 * i]) << 4 | digit(text[2 * i + 1]));
    }
    return found;
}

/// The `index` of a call from Python, which must be in the list.
template <class List>
decltype(auto) at(List& list, int index)
{
    if (index < 0 || static_cast<std::size_t>(index) >= list.size()) {
        throw BasiliskError("SIL: there is no such port, fault, command or event");
    }
    return list[static_cast<std::size_t>(index)];
}

std::vector<double> tail(const std::vector<double>& all, std::uint64_t from)
{
    return {all.begin() + static_cast<std::ptrdiff_t>(std::min<std::uint64_t>(from, all.size())), all.end()};
}

/// The records of a trace file (sil/trace.py, fsw_trace.h).
class Trace {
  public:
    void open(const std::string& path)
    {
        file_.open(std::filesystem::path(std::u8string(path.begin(), path.end())), std::ios::binary | std::ios::app);
    }
    bool is_open() const { return file_.is_open(); }
    void close() { file_.close(); }

    template <class List>
    void write(std::uint64_t time_ns, const std::vector<Port>& ports, const List& payloads)
    {
        record_.clear();
        put(record_, time_ns);
        for (std::size_t i = 0; i < ports.size(); ++i) {
            record_.push_back(there(payloads, i) != nullptr ? 1 : 0);
        }
        for (std::size_t i = 0; i < ports.size(); ++i) {
            if (const Bytes* payload = there(payloads, i)) {
                record_.insert(record_.end(), payload->begin(), payload->end());
            } else {
                record_.resize(record_.size() + ports[i].octets);
            }
        }
        file_.write(reinterpret_cast<const char*>(record_.data()), static_cast<std::streamsize>(record_.size()));
        if (!file_) {
            throw Failure{"the trace of the run cannot be written: is the disk full?"};
        }
    }

  private:
    static const Bytes* there(const std::vector<Payload>& all, std::size_t i) { return i < all.size() && all[i] ? &*all[i] : nullptr; }
    static const Bytes* there(const std::vector<Bytes>& all, std::size_t i) { return &all[i]; }

    std::ofstream file_;
    Bytes record_;
};

}  // namespace

// -- the link ------------------------------------------------------------------------------------------------------

struct SilStream::Parts {
    std::unique_ptr<Stream> stream;
};

SilStream::SilStream() : parts_(std::make_unique<Parts>()) {}
SilStream::~SilStream() = default;

void SilStream::openSocket(std::int64_t handle)
{
    parts_->stream = Stream::socket(static_cast<std::intptr_t>(handle), sms::link::without_python);
}

void SilStream::openPipes(std::int64_t from, std::int64_t to)
{
    parts_->stream = Stream::pipes(static_cast<std::intptr_t>(from), static_cast<std::intptr_t>(to), sms::link::without_python);
}

void SilStream::close() { parts_->stream.reset(); }

int SilStream::send(const std::string& octets, double limitS)
{
    return parts_->stream ? static_cast<int>(parts_->stream->send(octets_of_hex(octets), limitS)) : Closed;
}

int SilStream::waitFor(std::uint32_t octets, double limitS)
{
    return parts_->stream ? static_cast<int>(parts_->stream->wait_for(octets, limitS)) : Closed;
}

std::string SilStream::take(std::uint32_t octets)
{
    if (!parts_->stream || parts_->stream->size() < octets) {
        throw BasiliskError("SIL: so many octets have not arrived");
    }
    std::string found = hex(parts_->stream->data(), octets);
    parts_->stream->drop(octets);
    return found;
}

std::string SilStream::problem() const
{
    return parts_->stream ? parts_->stream->problem() : "the link to the flight software is closed";
}

// -- the exchange --------------------------------------------------------------------------------------------------

struct SilExchange::Parts {
    SilStream* link = nullptr;
    std::uint16_t version = 1;
    std::uint32_t sequence = 0;
    double step_s = -1.0, deadline_s = -1.0;
    FrameWriter frame{1};

    std::uint64_t hold = 1, device_steps = 0;
    std::vector<Input> inputs;
    std::vector<Compared> compared;  // the outputs, then the telemetry
    std::vector<Port> input_ports, compared_ports;
    std::vector<Written> written;  // for each output
    std::vector<Bytes> held;       // the program's last outputs
    Residuals residuals;
    std::optional<double> stop_above;

    double pace = 0.0;
    std::optional<sms::link::FineTimer> timer;  // while there is a pace
    std::optional<std::pair<std::uint64_t, Clock::time_point>> origin;  // of the pace: the first step
    std::uint64_t pace_steps = 0, pace_late = 0;
    double pace_lag_s = 0.0;

    std::vector<Command> waiting, sent;
    std::size_t next_command = 0;
    std::vector<Fault> faults;
    Trace input_trace, output_trace, reference_trace;
    bool keeps = false, keeps_input = false;
    std::size_t kept_port = 0;
    std::vector<std::pair<std::size_t, Kind>> kept_places;
    PortTelemetry* packets = nullptr;
    std::vector<int> packet_places;
    ProgramLink* outside = nullptr;

    std::size_t reset_sources = 0;
    std::vector<Payload> reset_inputs;
    std::uint64_t reset_time_ns = 0;
    bool reset_sent = false;

    int last_sent = 0;
    std::uint64_t last_time_ns = 0, steps_sent = 0, dropped = 0, late = 0, events_left_out = 0;
    std::vector<Payload> last_inputs, answer, used;  // used: the answer, with the faults of the commands
    std::vector<Bytes> reference;
    std::uint64_t execution_ns = 0;
    std::vector<double> dropped_times_s, round_trips_ns, executions_ns, kept_times_ns, kept;
    std::vector<Event> events;
    std::size_t events_told = 0;
    Clock::time_point heard;
    std::optional<Failure> failed;
    std::atomic<bool> stopped{false};

    // -- frames

    Stream& stream() const
    {
        if (!link->parts_->stream) {
            throw Failure{"the link to the flight software is closed", true};
        }
        return *link->parts_->stream;
    }

    std::uint32_t send(Type type)
    {
        Stream& to = stream();
        const Stream::Result result = to.send(frame.finish(), step_s);
        if (result == Stream::Result::Closed) {
            throw Failure{to.problem(), true};
        }
        if (result == Stream::Result::TimedOut) {
            throw Failure{text("the flight software took no %s for %.3g s", name_of(type), step_s)};
        }
        return sequence++;
    }

    /// The program gets the reason too, when it still listens.
    [[noreturn]] void broken(const std::string& why)
    {
        Bytes& to = frame.start(Type::Error, sequence, 0);
        to.insert(to.end(), why.begin(), why.begin() + static_cast<std::ptrdiff_t>(std::min(why.size(), kMostText)));
        if (stream().send(frame.finish(), step_s) == Stream::Result::Done) {
            ++sequence;
        }
        throw Failure{why, false, true};
    }

    /// The next frame, or nothing at the end of the limit.
    std::optional<Frame> receive(double limit_s)
    {
        if (limit_s < 0.0) {
            while (true) {
                if (std::optional<Frame> found = receive(kLook)) {
                    return found;
                }
                if (stopped) {
                    throw Failure{"stopped while waiting for the flight software"};
                }
            }
        }
        const auto start = Clock::now();
        Stream& from = stream();
        const auto arrived = [&](std::size_t octets) {
            const Stream::Result result = from.wait_for(octets, std::max(0.0, limit_s - seconds(Clock::now() - start)));
            if (result == Stream::Result::Closed) {
                throw Failure{from.problem(), true};
            }
            return result == Stream::Result::Done;
        };
        if (!arrived(kHeader)) {
            return std::nullopt;
        }
        const Header header = read_header(from.data(), version);
        if (!arrived(kHeader + header.octets)) {  // the header stays for the next call
            return std::nullopt;
        }
        const std::uint8_t* payload = from.data() + kHeader;
        if (crc32(payload, header.octets) != header.crc) {
            throw ContractError("frame payload fails its CRC-32");
        }
        Frame found{header.type, header.sequence, header.time_ns, Bytes(payload, payload + header.octets)};
        from.drop(kHeader + header.octets);
        heard = Clock::now();
        if (found.type == Type::Error) {
            throw Failure{"the flight software reported an error: " + std::string(found.payload.begin(), found.payload.end())};
        }
        return found;
    }

    /// The next frame that is no EVENT. The limit is an end here: events do not make it later.
    std::optional<Frame> receive_answer(double limit_s, Clock::time_point since)
    {
        while (true) {
            std::optional<Frame> found = receive(limit_s < 0.0 ? limit_s : std::max(0.0, limit_s - seconds(Clock::now() - since)));
            if (!found || found->type != Type::Event) {
                return found;
            }
            keep_event(*found);
        }
    }

    void keep_event(const Frame& from)
    {
        const std::string all(from.payload.begin(), from.payload.end());
        const std::size_t octets = all.size() > 1 ? static_cast<std::uint8_t>(all[1]) : 0;
        if (all.size() < 2 + octets) {
            throw ContractError("EVENT is truncated");
        }
        const auto severity = static_cast<std::uint8_t>(all[0]);
        if (severity > 3) {
            throw ContractError(text("EVENT has severity %u, the largest is 3", severity));
        }
        std::string name = all.substr(2, octets);
        if (!is_utf8(name)) {
            throw ContractError("EVENT holds a name that is not UTF-8");
        }
        if (events.size() < kMostEvents) {
            events.push_back({from.time_ns, severity, std::move(name), all.substr(2 + octets)});
        } else {
            ++events_left_out;
        }
    }

    /// The answer to the frame `number`, or nothing at the end of the limit. `working`: the limit counts from the last
    /// late answer to an earlier step, because a program that sends those is at work.
    std::optional<Frame> await(Type type, std::uint32_t number, std::uint64_t time_ns, double limit_s, bool working)
    {
        auto since = Clock::now();
        while (true) {
            std::optional<Frame> found = receive_answer(limit_s, since);
            if (!found) {
                return found;
            }
            if (found->type == Type::Output && found->sequence < number) {  // counted as dropped at its deadline
                if (working) {
                    since = Clock::now();
                }
                continue;
            }
            if (found->type != type || found->sequence != number) {
                throw ContractError(text("expected %s for frame %u, received %s for frame %u", name_of(type), number,
                                         name_of(found->type), found->sequence));
            }
            if (found->time_ns != time_ns) {
                throw ContractError(text("%s for frame %u carries time %llu ns, expected %llu ns", name_of(type), number,
                                         static_cast<unsigned long long>(found->time_ns), static_cast<unsigned long long>(time_ns)));
            }
            return found;
        }
    }

    // -- one step

    void reset(std::uint64_t time_ns)
    {
        last_sent = 1;
        last_time_ns = time_ns;
        last_inputs = reset_inputs;
        put_payloads(frame.start(Type::Reset, sequence, time_ns), input_ports, reset_inputs);
        const std::uint32_t number = send(Type::Reset);
        if (!await(Type::ResetAck, number, time_ns, step_s, false)) {
            throw Failure{text("the flight software did not answer RESET within %.3g s", step_s)};
        }
    }

    void command(Command each)
    {
        Bytes& to = frame.start(Type::Command, sequence, each.time_ns);
        to.push_back(static_cast<std::uint8_t>(each.name.size()));
        to.insert(to.end(), each.name.begin(), each.name.end());
        to.push_back(static_cast<std::uint8_t>(each.numbers.size()));
        for (const double number : each.numbers) {
            put(to, number);
        }
        const std::uint32_t number = send(Type::Command);
        const std::optional<Frame> found = await(Type::CommandAck, number, each.time_ns, step_s, true);
        if (!found) {
            throw Failure{"the flight software did not answer the command " + each.name + text(" within %.3g s", step_s)};
        }
        if (found->payload.empty() || found->payload[0] > 1) {
            throw ContractError("COMMAND_ACK has no status of 0 (taken) or 1 (refused)");
        }
        each.taken = found->payload[0] == 0;
        each.text.assign(found->payload.begin() + 1, found->payload.end());
        sent.push_back(std::move(each));
    }

    void commands(std::uint64_t time_ns)
    {
        while (next_command < waiting.size() && waiting[next_command].time_ns <= time_ns) {
            Command each = waiting[next_command++];
            each.time_ns = time_ns;
            command(std::move(each));
        }
        if (outside != nullptr) {
            Command each{time_ns, {}, {}};
            while (outside->nextForProgram(each.name, each.numbers)) {
                command(each);
                outside->answerProgram(sent.back().taken);
            }
        }
    }

    /// Whether the program answered in time; its answer is then in `answer`.
    bool step(std::uint64_t time_ns)
    {
        const auto start = Clock::now();
        put_payloads(frame.start(Type::Step, sequence, time_ns), input_ports, last_inputs);
        const std::uint32_t number = send(Type::Step);
        const bool dated = deadline_s >= 0.0;
        const std::optional<Frame> found = await(Type::Output, number, time_ns, dated ? deadline_s : step_s, !dated);
        if (!found) {
            const double silent = seconds(Clock::now() - heard);
            if (!dated || (step_s >= 0.0 && silent >= step_s)) {
                throw Failure{text("the flight software did not answer for %.3g s (step at t = %.9g s)", silent,
                                   static_cast<double>(time_ns) * 1e-9)};
            }
            ++late;
            return false;
        }
        const double trip_s = seconds(Clock::now() - start);
        if (dated && trip_s > deadline_s) {  // a wait is only as fine as the timer of the computer
            ++late;
            return false;
        }
        if (found->payload.size() < sizeof execution_ns) {
            throw ContractError("OUTPUT is shorter than its execution-time field");
        }
        execution_ns = get<std::uint64_t>(found->payload.data());
        read_payloads(found->payload.data() + sizeof execution_ns, found->payload.size() - sizeof execution_ns, compared_ports, answer);
        trip_ns = static_cast<double>(std::llround(trip_s * 1e9));
        return true;
    }
    double trip_ns = 0.0;
    std::uint64_t resets_again = 0;

    void keep_pace(std::uint64_t time_ns)
    {
        if (pace <= 0.0) {
            return;
        }
        const auto now = Clock::now();
        ++pace_steps;
        if (!origin) {
            origin.emplace(time_ns, now);
            return;
        }
        const auto after = std::chrono::nanoseconds(std::llround(static_cast<double>(time_ns - origin->first) / pace));
        const auto due = origin->second + after;
        if (now < due) {
            sms::link::without_python([due] { std::this_thread::sleep_until(due); });
            return;
        }
        const double lag_s = seconds(now - due);
        pace_lag_s = std::max(pace_lag_s, lag_s);
        pace_late += lag_s > kLate ? 1 : 0;
    }

    /// Whether the step goes to the program: the inputs as it gets them are then in `last_inputs`.
    bool take_inputs(std::uint64_t time_ns, std::vector<Payload>& to)
    {
        const double time_s = static_cast<double>(time_ns) * 1e-9;
        bool goes = true;
        for (Fault& fault : faults) {
            if (fault.kind == FaultKind::DroppedStep && fault.active(time_s)) {
                ++fault.steps;
                goes = false;
            }
        }
        if (!goes) {
            return false;
        }
        to.resize(inputs.size());
        for (std::size_t i = 0; i < inputs.size(); ++i) {
            to[i].emplace(inputs[i].payload, inputs[i].payload + inputs[i].octets);
        }
        for (Fault& fault : faults) {
            if (fault.kind != FaultKind::StuckCommand && fault.kind != FaultKind::DroppedStep) {
                fault.apply(to[fault.port], time_s);
            }
        }
        return true;
    }

    void write_held(std::uint64_t time_ns)
    {
        for (std::size_t i = 0; i < written.size(); ++i) {  // as a message writes itself (messaging.h)
            std::memcpy(compared[i].payload, held[i].data(), held[i].size());
            written[i].header->isWritten = 1;
            written[i].header->timeWritten = time_ns;
            written[i].header->moduleID = written[i].writer;
        }
    }

    void record(std::uint64_t time_ns, bool answered)
    {
        if (input_trace.is_open()) {
            input_trace.write(time_ns, input_ports, last_inputs);
            reference_trace.write(time_ns, compared_ports, reference);
            output_trace.write(time_ns, compared_ports, answered ? answer : std::vector<Payload>(compared_ports.size()));
        }
        const Bytes* source = !keeps ? nullptr : keeps_input ? (last_inputs[kept_port] ? &*last_inputs[kept_port] : nullptr)
                                                             : &reference[kept_port];
        if (source != nullptr) {
            kept_times_ns.push_back(static_cast<double>(time_ns));
            for (const auto& [offset, kind] : kept_places) {
                kept.push_back(read(kind, source->data() + offset));
            }
        }
        if (packets != nullptr && packets->due(time_ns)) {
            const std::size_t ports = last_inputs.size() + (answered ? answer.size() : 0);
            for (std::size_t i = 0; i < ports; ++i) {
                const Payload& payload = i < last_inputs.size() ? last_inputs[i] : answer[i - last_inputs.size()];
                auto* place = reinterpret_cast<std::uint8_t*>(packets->bufferAddress()) + packet_places[i];
                place[-8] = payload ? 1 : 0;  // the flag in front of it
                if (payload) {
                    std::memcpy(place, payload->data(), payload->size());
                }
            }
            packets->step(time_ns, static_cast<int>(ports));
        }
    }

    void exchange(std::uint64_t time_ns, bool again)
    {
        if (!reset_sent) {
            reset(reset_time_ns);
            if (input_trace.is_open()) {
                input_trace.write(reset_time_ns, input_ports, reset_inputs);
            }
            reset_sent = true;
        }
        std::vector<Payload> now;
        if (!take_inputs(time_ns, now)) {
            write_held(time_ns);
            return;
        }
        if (again) {
            reset_inputs = now;
            reset(time_ns);
            ++resets_again;
        }
        keep_pace(time_ns);
        commands(time_ns);
        ++steps_sent;
        last_sent = 2;
        last_time_ns = time_ns;
        last_inputs = std::move(now);
        const bool answered = step(time_ns);
        if (outside != nullptr) {
            for (; events_told < events.size(); ++events_told) {
                const Event& event = events[events_told];
                outside->programEvent(event.severity, event.text.empty() ? event.name : event.name + ": " + event.text);
            }
        }
        for (std::size_t i = 0; i < compared.size(); ++i) {
            reference[i].assign(compared[i].payload, compared[i].payload + compared[i].octets);
        }
        record(time_ns, answered);
        const double time_s = static_cast<double>(time_ns) * 1e-9;
        if (!answered) {
            ++dropped;
            if (dropped_times_s.size() < kFirstDropped) {
                dropped_times_s.push_back(time_s);
            }
        } else {
            residuals.add(time_s, answer, reference);
            if (stop_above && residuals.last().value > *stop_above) {
                throw Failure{"over"};  // Python has the names of the numbers
            }
            round_trips_ns.push_back(trip_ns);
            executions_ns.push_back(static_cast<double>(execution_ns));
            used.assign(answer.begin(), answer.begin() + static_cast<std::ptrdiff_t>(held.size()));
            for (Fault& fault : faults) {
                if (fault.kind == FaultKind::StuckCommand && (used[fault.port] || fault.holds())) {
                    fault.apply(used[fault.port], time_s);
                }
            }
            for (std::size_t i = 0; i < held.size(); ++i) {
                if (used[i]) {
                    held[i] = *used[i];
                }
            }
        }
        write_held(time_ns);
    }
};

SilExchange::SilExchange() : parts_(std::make_unique<Parts>()) {}
SilExchange::~SilExchange() = default;

void SilExchange::UpdateState(std::uint64_t currentSimNanos)
{
    Parts& parts = *parts_;
    if (parts.link == nullptr || parts.failed) {
        return;
    }
    if (parts.device_steps++ % parts.hold != 0) {
        parts.write_held(currentSimNanos);
        return;
    }
    try {
        try {
            parts.exchange(currentSimNanos, std::exchange(reset_wanted_, false) && parts.reset_sent);
        } catch (const ContractError& error) {
            parts.broken(error.what());
        } catch (const std::runtime_error& error) {
            throw Failure{error.what()};
        }
    } catch (const Failure& failure) {
        parts.failed = failure;
        throw BasiliskError("SIL: " + failure.text);
    }
}

void SilExchange::stop() { parts_->stopped = true; }

// -- its set-up ----------------------------------------------------------------------------------------------------

void SilExchange::setSession(SilStream* stream, int version, std::uint32_t sequence, double stepS, double deadlineS)
{
    parts_->link = stream;
    parts_->version = static_cast<std::uint16_t>(version);
    parts_->frame = FrameWriter(parts_->version);
    parts_->sequence = sequence;
    parts_->step_s = stepS;
    parts_->deadline_s = deadlineS;
    parts_->heard = Clock::now();
}

void SilExchange::setHoldSteps(int steps) { parts_->hold = static_cast<std::uint64_t>(std::max(steps, 1)); }

void SilExchange::addInput(const std::string& name, std::uint64_t payload, std::uint32_t octets)
{
    parts_->inputs.push_back({{name, octets}, reinterpret_cast<const std::uint8_t*>(payload)});
    parts_->input_ports.push_back(parts_->inputs.back());
}

void SilExchange::addOutput(const std::string& name, std::uint64_t payload, std::uint32_t octets, std::uint64_t header, std::int64_t writer)
{
    addTelemetry(name, payload, octets);
    parts_->residuals.is_output();
    parts_->written.push_back({reinterpret_cast<MsgHeader*>(header), writer});
    parts_->held.emplace_back(octets);
}

void SilExchange::addTelemetry(const std::string& name, std::uint64_t payload, std::uint32_t octets)
{
    parts_->compared.push_back({{name, octets}, reinterpret_cast<std::uint8_t*>(payload)});
    parts_->compared_ports.push_back(parts_->compared.back());
    parts_->reference.emplace_back(octets);
    parts_->residuals.add_port();
}

void SilExchange::addNumbers(std::uint32_t offset, std::uint32_t count, const std::string& type)
{
    const Kind kind = kind_of(type);
    if (parts_->compared.empty() || kind == Kind::None || offset + std::uint64_t{count} * octets_of(kind) > parts_->compared.back().octets) {
        throw BasiliskError("SIL: numbers need a port, a type and a place in its payload");
    }
    parts_->residuals.add_run(offset, count, kind);
}

void SilExchange::setSamples(std::uint64_t every, std::uint64_t most) { parts_->residuals.sample(std::max<std::uint64_t>(every, 1), most); }
void SilExchange::setStopAbove(double limit) { parts_->stop_above = limit; }
void SilExchange::setPace(double factor)
{
    parts_->pace = factor;
    parts_->timer.reset();
    if (factor > 0.0) {
        parts_->timer.emplace();
    }
}

void SilExchange::addCommand(std::uint64_t dueNs, const std::string& name, const std::vector<double>& numbers)
{
    if (name.size() > 255 || numbers.size() > 255) {
        throw BasiliskError("SIL: a command has a name and arguments of at most 255 each");
    }
    parts_->waiting.push_back({dueNs, name, numbers});
}

void SilExchange::addFault(const std::string& kind, double startS, double endS, double value, int delaySteps)
{
    constexpr std::array names{"frozen", "dropped", "bias", "noise", "delay", "dropped_step", "stuck_command"};
    for (std::size_t i = 0; i < names.size(); ++i) {
        if (kind == names[i]) {
            parts_->faults.emplace_back(static_cast<FaultKind>(i), startS, endS, value, static_cast<std::size_t>(std::max(delaySteps, 0)));
            return;
        }
    }
    throw BasiliskError("SIL: there is no fault of this kind");
}

void SilExchange::setFaultTarget(int port, const std::vector<int>& offsets, const std::string& type)
{
    if (parts_->faults.empty()) {
        throw BasiliskError("SIL: a target needs a fault");
    }
    Fault& fault = parts_->faults.back();
    const bool out = fault.kind == FaultKind::StuckCommand;
    const std::size_t octets = out && static_cast<std::size_t>(port) < parts_->held.size() ? parts_->held[static_cast<std::size_t>(port)].size()
                               : out ? 0
                                     : at(parts_->inputs, port).octets;
    fault.port = static_cast<std::size_t>(port);
    fault.type = kind_of(type);
    for (const int offset : offsets) {
        if (fault.type == Kind::None || offset < 0 || static_cast<std::size_t>(offset) + octets_of(fault.type) > octets) {
            throw BasiliskError("SIL: a fault acts on a number in a port");
        }
        fault.offsets.push_back(static_cast<std::size_t>(offset));
    }
}

void SilExchange::setFaultNoise(const std::vector<double>& values)
{
    if (!parts_->faults.empty()) {
        parts_->faults.back().noise = values;
    }
}

void SilExchange::setTraces(const std::string& inputs, const std::string& outputs, const std::string& reference)
{
    parts_->input_trace.open(inputs);
    parts_->output_trace.open(outputs);
    parts_->reference_trace.open(reference);
    if (!parts_->input_trace.is_open() || !parts_->output_trace.is_open() || !parts_->reference_trace.is_open()) {
        throw BasiliskError("SIL: the trace of the run cannot be opened");
    }
}

void SilExchange::closeTraces()
{
    parts_->input_trace.close();
    parts_->output_trace.close();
    parts_->reference_trace.close();
}

void SilExchange::setKept(bool ofInputs, int port, const std::vector<int>& offsets, const std::string& types)
{
    const std::size_t octets = ofInputs ? at(parts_->inputs, port).octets : at(parts_->compared, port).octets;
    std::istringstream names(types);
    std::string name;
    for (const int offset : offsets) {
        names >> name;
        const Kind kind = kind_of(name);
        if (kind == Kind::None || offset < 0 || static_cast<std::size_t>(offset) + octets_of(kind) > octets) {
            throw BasiliskError("SIL: a number to keep is not in its port");
        }
        parts_->kept_places.emplace_back(static_cast<std::size_t>(offset), kind);
    }
    parts_->keeps = true;
    parts_->keeps_input = ofInputs;
    parts_->kept_port = static_cast<std::size_t>(port);
}

void SilExchange::setPackets(PortTelemetry* packets, const std::vector<int>& offsets)
{
    if (offsets.size() != parts_->inputs.size() + parts_->compared.size()) {
        throw BasiliskError("SIL: each port needs its place in the packets");
    }
    parts_->packets = packets;
    parts_->packet_places = offsets;
}

void SilExchange::setProgramLink(ProgramLink* link) { parts_->outside = link; }

void SilExchange::addResetInput(std::uint64_t payload, std::uint64_t header)
{
    Input& input = at(parts_->inputs, static_cast<int>(parts_->reset_sources++));
    input.at_reset = reinterpret_cast<const std::uint8_t*>(payload);
    input.reset_header = reinterpret_cast<const MsgHeader*>(header);
}

void SilExchange::tapReset(std::uint64_t timeNs)
{
    Parts& parts = *parts_;
    if (parts.link == nullptr || !parts.reset_inputs.empty()) {
        return;
    }
    parts.reset_time_ns = timeNs;
    for (const Input& input : parts.inputs) {
        const bool written = input.at_reset != nullptr && input.reset_header->isWritten != 0;
        parts.reset_inputs.push_back(written ? Payload(std::in_place, input.at_reset, input.at_reset + input.octets) : std::nullopt);
    }
}

void SilResetTap::Reset(std::uint64_t currentSimNanos)
{
    if (exchange_ != nullptr) {
        exchange_->tapReset(currentSimNanos);
    }
}

// -- what it did ---------------------------------------------------------------------------------------------------

std::string SilExchange::failure() const { return parts_->failed ? parts_->failed->text : std::string(); }
bool SilExchange::linkClosed() const { return parts_->failed && parts_->failed->closed; }
bool SilExchange::contractBroken() const { return parts_->failed && parts_->failed->contract; }
std::uint32_t SilExchange::sequence() const { return parts_->sequence; }
int SilExchange::lastSent() const { return parts_->last_sent; }
std::uint64_t SilExchange::lastTime() const { return parts_->last_time_ns; }

std::string SilExchange::lastInput(int port) const
{
    const Payload& found = at(parts_->last_inputs, port);
    return found ? hex(found->data(), found->size()) : "-";
}

std::uint64_t SilExchange::counter(int which) const
{
    const Parts& parts = *parts_;
    switch (which) {
    case StepsSent:
        return parts.steps_sent;
    case StepsCompared:
        return parts.residuals.steps();
    case StepsDropped:
        return parts.dropped;
    case LateReplies:
        return parts.late;
    case PaceSteps:
        return parts.pace_steps;
    case PaceLate:
        return parts.pace_late;
    case EventsLeftOut:
        return parts.events_left_out;
    case ResetsAgain:
        return parts.resets_again;
    case CommandCount:
        return parts.sent.size();
    case EventCount:
        return parts.events.size();
    default:
        throw BasiliskError("SIL: there is no such counter");
    }
}

double SilExchange::paceLag() const { return parts_->pace_lag_s; }
std::uint64_t SilExchange::faultSteps(int fault) const { return at(parts_->faults, fault).steps; }

std::vector<double> SilExchange::series(int which, std::uint64_t from) const
{
    const Parts& parts = *parts_;
    switch (which) {
    case DroppedTimes:
        return tail(parts.dropped_times_s, from);
    case RoundTrips:
        return tail(parts.round_trips_ns, from);
    case Executions:
        return tail(parts.executions_ns, from);
    case SampleTimes:
        return tail(parts.residuals.sample_times_s(), from);
    case KeptTimes:
        return tail(parts.kept_times_ns, from);
    case Kept:
        return tail(parts.kept, from);
    case Worst: {
        const Residuals::Worst& worst = parts.residuals.worst();
        const Residuals::Worst& last = parts.residuals.last();
        return {worst.value, static_cast<double>(worst.port), static_cast<double>(worst.number), worst.time_s,
                parts.residuals.last_time_s(), last.value, static_cast<double>(last.port), static_cast<double>(last.number)};
    }
    default:
        throw BasiliskError("SIL: there is no such list");
    }
}

std::vector<double> SilExchange::compared(int port, int which, std::uint64_t from) const
{
    const Residuals::PortSums& sums = at(parts_->residuals.ports(), port);
    switch (which) {
    case Largest:
        return sums.largest;
    case TimeOfLargest:
        return sums.time_of_largest_s;
    case LargestReference:
        return sums.largest_reference;
    case SumOfSquares:
        return sums.sum_of_squares;
    case Steps:
        return {static_cast<double>(sums.steps)};
    case Missing:
        return {static_cast<double>(sums.missing)};
    case Samples:
        return tail(sums.samples, from);
    case Values:
        return tail(sums.values, from);
    default:
        throw BasiliskError("SIL: the comparison keeps no such numbers");
    }
}

std::uint64_t SilExchange::commandTime(int index) const { return at(parts_->sent, index).time_ns; }
std::string SilExchange::commandName(int index) const { return at(parts_->sent, index).name; }
std::vector<double> SilExchange::commandNumbers(int index) const { return at(parts_->sent, index).numbers; }
bool SilExchange::commandTaken(int index) const { return at(parts_->sent, index).taken; }
std::string SilExchange::commandText(int index) const { return at(parts_->sent, index).text; }
std::uint64_t SilExchange::eventTime(int index) const { return at(parts_->events, index).time_ns; }
int SilExchange::eventSeverity(int index) const { return at(parts_->events, index).severity; }
std::string SilExchange::eventName(int index) const { return at(parts_->events, index).name; }
std::string SilExchange::eventText(int index) const { return at(parts_->events, index).text; }
