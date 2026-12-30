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

#include "session.hpp"

#include "architecture/utilities/bskLogging.h"

#include <algorithm>
#include <cmath>

namespace sms::sil {

namespace {

constexpr double kLook = 0.25;               // [s] a wait without a time limit asks this often whether to stop
constexpr std::size_t kMostEvents = 10'000;  // of one run; later ones are counted
constexpr std::size_t kMostText = 4000;      // octets of an ERROR frame

}  // namespace

void Session::start(SilStream* stream, int speaks, std::uint32_t next, double silent_s, double late_s)
{
    link = stream;
    version = static_cast<std::uint16_t>(speaks);
    frame = FrameWriter(version);
    sequence = next;
    step_s = silent_s;
    deadline_s = late_s;
    heard = Clock::now();
}

void Session::run(const std::function<void()>& act)
{
    try {
        try {
            act();
        } catch (const ContractError& error) {
            broken(error.what());
        } catch (const std::runtime_error& error) {
            throw Failure{error.what()};
        }
    } catch (const Failure& failure) {
        failed = failure;
        throw BasiliskError("SIL: " + failure.text);
    }
}

Stream& Session::stream() const
{
    Stream* const found = link != nullptr ? link->stream() : nullptr;
    if (found == nullptr) {
        throw Failure{"the link to the flight software is closed", true};
    }
    return *found;
}

std::uint32_t Session::send(Type type)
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

void Session::broken(const std::string& why)
{
    Bytes& to = frame.start(Type::Error, sequence, 0);
    to.insert(to.end(), why.begin(), why.begin() + static_cast<std::ptrdiff_t>(std::min(why.size(), kMostText)));
    if (stream().send(frame.finish(), step_s) == Stream::Result::Done) {
        ++sequence;
    }
    throw Failure{why, false, true};
}

std::optional<Session::Frame> Session::receive(double limit_s)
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

std::optional<Session::Frame> Session::receive_answer(double limit_s, Clock::time_point since)
{
    while (true) {
        std::optional<Frame> found = receive(limit_s < 0.0 ? limit_s : std::max(0.0, limit_s - seconds(Clock::now() - since)));
        if (!found || found->type != Type::Event) {
            return found;
        }
        keep_event(*found);
    }
}

void Session::keep_event(const Frame& from)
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

std::optional<Session::Frame> Session::await(Type type, std::uint32_t number, std::uint64_t time_ns, double limit_s, bool working)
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

void Session::reset(std::uint64_t time_ns, const std::vector<Payload>& with)
{
    last_sent = 1;
    last_time_ns = time_ns;
    last_inputs = with;
    put_payloads(frame.start(Type::Reset, sequence, time_ns), input_ports, last_inputs);
    const std::uint32_t number = send(Type::Reset);
    if (!await(Type::ResetAck, number, time_ns, step_s, false)) {
        throw Failure{text("the flight software did not answer RESET within %.3g s", step_s)};
    }
}

bool Session::step(std::uint64_t time_ns)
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
    read_payloads(found->payload.data() + sizeof execution_ns, found->payload.size() - sizeof execution_ns, reply_ports, answer);
    trip_ns = static_cast<double>(std::llround(trip_s * 1e9));
    return true;
}

}  // namespace sms::sil
