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

#include "without_python.hpp"  // Python.h goes before each other header

#include "cfsBus.h"

#include "cfs_ids.h"

#include "architecture/utilities/bskLogging.h"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <utility>

using sms::link::Arrival;
using sms::link::monotonic_ns;

namespace {

constexpr std::int64_t kSecond = 1'000'000'000;
constexpr std::int64_t kWindow = 10 * kSecond;  // one line of clock() for each

std::string hexadecimal(const sms::link::Bytes& octets)
{
    static constexpr char kDigits[] = "0123456789abcdef";
    std::string text;
    for (const std::uint8_t octet : octets) {
        text.push_back(kDigits[octet >> 4]);
        text.push_back(kDigits[octet & 0xF]);
    }
    return text;
}

int digit(char one)
{
    if (one >= '0' && one <= '9') {
        return one - '0';
    }
    return one >= 'a' && one <= 'f' ? one - 'a' + 10 : -1;
}

sms::link::Bytes octets_of(const std::string& text)
{
    sms::link::Bytes octets;
    for (std::size_t i = 0; i + 1 < text.size(); i += 2) {
        const int high = digit(text[i]), low = digit(text[i + 1]);
        if (high < 0 || low < 0) {
            break;
        }
        octets.push_back(static_cast<std::uint8_t>(high << 4 | low));
    }
    if (octets.size() * 2 != text.size() || octets.size() > SMS_CFS_LARGEST - SMS_CFS_COMMAND_HEADER) {
        throw BasiliskError("cFS link: these are no arguments of a command");
    }
    return octets;
}

void keep(std::deque<std::string>& lines, std::string line)
{
    lines.push_back(std::move(line));
    if (lines.size() > CfsBus::LinesKept) {
        lines.pop_front();
    }
}

std::string all(const std::deque<std::string>& lines)
{
    std::string text;
    for (const std::string& line : lines) {
        text.append(line);
    }
    return text;
}

/// The text in a field of `size` octets, on one line and in ASCII.
std::string text_in(const std::uint8_t* at, std::size_t size)
{
    std::string text(reinterpret_cast<const char*>(at), size);
    text.resize(std::min(text.find('\0'), text.size()));
    std::replace_if(text.begin(), text.end(), [](char one) { return one < ' ' || one > '~'; }, ' ');
    return text;
}

}  // namespace

CfsBus::CfsBus() = default;
CfsBus::~CfsBus() = default;

void CfsBus::open(int commandPort, int telemetryPort, int copyPort)
{
    close();
    try {
        transport_ = std::make_unique<sms::link::Transport>(
            sms::link::TransportSettings{.tcp = false, .port = commandPort, .command_port = telemetryPort,
                                         .copy_port = copyPort, .name = "cFS link", .around_wait = sms::link::without_python});
    } catch (const std::runtime_error& error) {
        throw BasiliskError(error.what());  // the only kind of error that Python gets with its text
    }
}

void CfsBus::close() { transport_.reset(); }

bool CfsBus::command(int id, int function, const std::string& arguments)
{
    const Bytes octets = octets_of(arguments);
    return command(static_cast<std::uint16_t>(id), static_cast<std::uint8_t>(function), octets.data(), octets.size());
}

bool CfsBus::command(std::uint16_t id, std::uint8_t function, const void* arguments, std::size_t octets)
{
    Bytes message(SMS_CFS_COMMAND_HEADER + octets);
    if (octets > 0) {
        std::memcpy(message.data() + SMS_CFS_COMMAND_HEADER, arguments, octets);
    }
    sms_cfs_command_header(message.data(), id, next_count(id), function, message.size());
    return send(message);
}

bool CfsBus::send(const Bytes& message)
{
    const bool done = transport_ && transport_->send(message, {message.size()}) == 1;
    const std::lock_guard held(shown_);
    if (done) {
        Seen& seen = sent_[sms_cfs_id(message.data())];
        ++seen.count;
        seen.last = message;
        last_sent_ns_ = monotonic_ns();
    } else {
        ++not_sent_;
    }
    return done;
}

std::string CfsBus::waitFor(int id, double limitS)
{
    return hexadecimal(wait_for(static_cast<std::uint16_t>(id), monotonic_ns() + static_cast<std::int64_t>(limitS * 1e9), 0).data);
}

Arrival CfsBus::wait_for(std::uint16_t id, std::int64_t deadline_ns, std::uint64_t run_ns)
{
    while (transport_) {
        receive(run_ns);
        for (auto one = waiting_.begin(); one != waiting_.end(); ++one) {
            if (sms_cfs_id(one->data.data()) == id) {
                Arrival found = std::move(*one);
                waiting_.erase(one);
                return found;
            }
        }
        if (!transport_->wait_for_packet(deadline_ns)) {
            break;
        }
    }
    return {};
}

void CfsBus::keep_only(std::vector<std::uint16_t> ids)
{
    kept_ids_ = std::move(ids);
    std::erase_if(waiting_, [this](const Arrival& one) {
        return std::find(kept_ids_.begin(), kept_ids_.end(), sms_cfs_id(one.data.data())) == kept_ids_.end();
    });
}

CfsBus::Bytes CfsBus::next(std::uint16_t id)
{
    for (auto one = waiting_.begin(); one != waiting_.end(); ++one) {
        if (sms_cfs_id(one->data.data()) == id) {
            Bytes found = std::move(one->data);
            waiting_.erase(one);
            return found;
        }
    }
    return {};
}

void CfsBus::receive(std::uint64_t run_ns)
{
    if (!transport_) {
        return;
    }
    for (Arrival& arrival : transport_->take()) {
        if (!good(arrival)) {
            continue;
        }
        const std::uint16_t id = sms_cfs_id(arrival.data.data());
        if (id == SMS_CFE_TIME_HOUSEKEEPING) {
            read_time(arrival, run_ns);
        } else if (id == SMS_CFE_EVENT) {
            read_event(arrival.data, run_ns);
        }
        if (kept_ids_.empty() || std::find(kept_ids_.begin(), kept_ids_.end(), id) != kept_ids_.end()) {
            waiting_.push_back(std::move(arrival));
            if (waiting_.size() > 10 * LinesKept) {  // before a run, nobody may ask for them
                waiting_.pop_front();
            }
        }
    }
}

/// Counts the message. False when its layout is wrong.
bool CfsBus::good(const Arrival& arrival)
{
    const std::vector<std::uint8_t>& data = arrival.data;
    const sms_cfs_problem problem = sms_cfs_check(data.data(), data.size());
    const std::lock_guard held(shown_);
    last_ns_ = arrival.at_ns;
    if (problem == SMS_CFS_GOOD) {
        Seen& seen = received_[sms_cfs_id(data.data())];
        ++seen.count;
        seen.at_ns = arrival.at_ns;
        seen.last = data;
        return true;
    }
    if (problem == SMS_CFS_WRONG_CHECKSUM) {
        // The adapter answers it: whoever sent this command waits for a result.
        return true;
    }
    ++wrong_;
    char text[120];
    if (problem == SMS_CFS_WRONG_LENGTH) {
        std::snprintf(text, sizeof text, "message 0x%04X has %zu octets, and its header says %u", sms_cfs_id(data.data()),
                      data.size(), sms_cfs_get16(data.data() + 4) + 7u);
    } else {
        std::snprintf(text, sizeof text, "%zu octets are no message of cFS", data.size());
    }
    problem_ = std::string(text);  // an assignment of characters needs the libstdc++ of GCC 13
    return false;
}

void CfsBus::start_clock(std::uint32_t seconds, std::int64_t origin_ns)
{
    start_seconds_ = seconds;
    origin_ns_ = origin_ns;
    window_open_ = false;
}

sms_cfs_time CfsBus::time_at(std::uint64_t run_ns) const
{
    const std::uint64_t rest = run_ns % kSecond;
    return {start_seconds_ + static_cast<std::uint32_t>(run_ns / kSecond), static_cast<std::uint16_t>((rest << 16) / kSecond)};
}

void CfsBus::ask_time() { command(SMS_CFE_TIME_SEND_HOUSEKEEPING, 0, nullptr, 0); }

/// An answer is always a little late, never early. Thus the least late one of a window tells the difference best.
void CfsBus::read_time(const Arrival& arrival, std::uint64_t run_ns)
{
    if (origin_ns_ == 0) {
        return;
    }
    const sms_cfs_time time = sms_cfs_time_of(arrival.data.data());
    const std::int64_t of_cfs = (static_cast<std::int64_t>(time.seconds) - start_seconds_) * kSecond +
                                (static_cast<std::int64_t>(time.subseconds) * kSecond >> 16);
    const std::int64_t difference = of_cfs - (arrival.at_ns - origin_ns_);
    if (!window_open_) {
        window_open_ = true;
        window_until_ns_ = arrival.at_ns + kWindow;
        best_ns_ = difference;
    }
    best_ns_ = std::max(best_ns_, difference);
    if (arrival.at_ns < window_until_ns_) {
        return;
    }
    window_open_ = false;
    char line[64];
    std::snprintf(line, sizeof line, "%lld %lld\n", static_cast<long long>(run_ns), static_cast<long long>(best_ns_));
    const std::lock_guard held(shown_);
    clock_.append(line);
}

void CfsBus::read_event(const Bytes& message, std::uint64_t run_ns)
{
    // CFE_EVS_LongEventTlm: 20 octets of the app's name, number, kind, spacecraft, processor, then the text.
    constexpr std::size_t kName = SMS_CFS_TELEMETRY_HEADER, kNumber = kName + 20, kText = kNumber + 12;
    if (message.size() <= kText) {
        return;
    }
    std::uint16_t number_and_kind[2];
    std::memcpy(number_and_kind, message.data() + kNumber, sizeof number_and_kind);
    std::string line = std::to_string(run_ns);
    std::string name = text_in(message.data() + kName, 20);
    std::replace(name.begin(), name.end(), ' ', '_');
    line.append(" ").append(name.empty() ? "_" : name);
    line.append(" ").append(std::to_string(number_and_kind[0]));
    line.append(" ").append(std::to_string(number_and_kind[1]));
    line.append(" ").append(text_in(message.data() + kText, message.size() - kText)).append("\n");
    const std::lock_guard held(shown_);
    keep(events_, std::move(line));
}

void CfsBus::note_command(std::string line)
{
    const std::lock_guard held(shown_);
    keep(commands_, std::move(line));
}

double CfsBus::silenceS() const
{
    const std::lock_guard held(shown_);
    return last_ns_ == 0 ? -1.0 : static_cast<double>(std::max(last_sent_ns_ - last_ns_, std::int64_t{0})) / 1e9;
}

std::string CfsBus::received() const
{
    const std::int64_t now = monotonic_ns();
    const std::lock_guard held(shown_);
    std::string text;
    char line[96];
    for (const auto& [id, seen] : received_) {
        std::snprintf(line, sizeof line, "%u %llu %zu %.3f\n", id, static_cast<unsigned long long>(seen.count),
                      seen.last.size(), static_cast<double>(now - seen.at_ns) / 1e9);
        text.append(line);
    }
    return text;
}

std::string CfsBus::sent() const
{
    const std::lock_guard held(shown_);
    std::string text;
    char line[96];
    for (const auto& [id, seen] : sent_) {
        std::snprintf(line, sizeof line, "%u %llu %zu\n", id, static_cast<unsigned long long>(seen.count), seen.last.size());
        text.append(line);
    }
    return text;
}

std::string CfsBus::lastMessage(int id) const
{
    const std::lock_guard held(shown_);
    for (const auto* messages : {&received_, &sent_}) {
        if (const auto found = messages->find(static_cast<std::uint16_t>(id)); found != messages->end()) {
            return hexadecimal(found->second.last);
        }
    }
    return {};
}

std::string CfsBus::events() const
{
    const std::lock_guard held(shown_);
    return all(events_);
}

std::string CfsBus::commands() const
{
    const std::lock_guard held(shown_);
    return all(commands_);
}

std::string CfsBus::clock() const
{
    const std::lock_guard held(shown_);
    return clock_;
}

std::uint64_t CfsBus::wrongMessages() const
{
    const std::lock_guard held(shown_);
    return wrong_;
}

std::string CfsBus::lastProblem() const
{
    const std::lock_guard held(shown_);
    return problem_;
}

std::uint64_t CfsBus::notSent() const
{
    const std::lock_guard held(shown_);
    return not_sent_;
}
