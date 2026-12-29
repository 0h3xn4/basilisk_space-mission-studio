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

// Measures a running cFS from outside, without Basilisk (README.md, "Repeat it"):
//
//     cfs_probe echo <messages> <period, ms> <payload, octets>
//     cfs_probe lockstep <messages>
//     cfs_probe load <messages in each step> <steps> <payload, octets>
//     cfs_probe time <seconds from the epoch of cFS> <seconds to watch>
//     cfs_probe sequence <seconds from the epoch of cFS>
//     cfs_probe watch <seconds> [<message ID> ...]
//     cfs_probe send <message ID> <function code> [<16-bit number> ...]
#include "cfs_link.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>

using namespace sms::cfs;

namespace {

constexpr int kCommandPort = 1234, kTelemetryPort = 2234;
constexpr std::uint16_t kToLab = 0x1880, kTimeCommand = 0x1805, kTimeSendHk = 0x180D, kTimeHk = 0x0805, kEvent = 0x0808,
                        kTest = 0x0A7F, kMonitor = 0x0A01, kAdapter = 0x1A00, kTables = 0x1804, kStored = 0x18A9, kLimits = 0x18A4,
                        kLimitSample = 0x18A6;
constexpr std::int64_t kMs = 1'000'000;

void sleep_until(std::int64_t ns) { std::this_thread::sleep_until(std::chrono::steady_clock::time_point(std::chrono::nanoseconds(ns))); }

void subscribe(Link& link, std::uint16_t id, std::uint8_t depth)
{
    std::uint8_t data[8] = {};  // message ID, quality of service, depth, padding
    const std::uint32_t value = id;
    std::memcpy(data, &value, 4);
    data[6] = depth;
    link.send(command(kToLab, 0, 2, data, sizeof data));
}

void connect(Link& link)
{
    char address[16] = "127.0.0.1";
    link.send(command(kToLab, 0, 6, address, sizeof address));
}

void show(const char* what, std::vector<double> values, const char* unit)
{
    if (values.empty()) {
        std::printf("%s: none\n", what);
        return;
    }
    std::sort(values.begin(), values.end());
    const auto part = [&](double p) { return values[static_cast<std::size_t>(p * static_cast<double>(values.size() - 1))]; };
    std::printf("%s [%s]: n %zu, min %.3f, median %.3f, 95 %% %.3f, 99 %% %.3f, max %.3f\n", what, unit, values.size(), values[0],
                part(0.5), part(0.95), part(0.99), values.back());
}

/// Sends numbered messages and matches what comes back with them, octet for octet.
struct Echo {
    Link& link;
    std::map<std::uint32_t, std::pair<std::int64_t, Bytes>> sent;
    std::vector<double> trips_ms;
    int different = 0;

    void send(std::uint32_t number, std::size_t octets)
    {
        Bytes data(std::max<std::size_t>(octets, 4));
        std::memcpy(data.data(), &number, 4);
        for (std::size_t i = 4; i < data.size(); ++i) {
            data[i] = static_cast<std::uint8_t>(number * 31u + i);
        }
        Bytes message = telemetry(kTest, static_cast<std::uint16_t>(number), Time{number, 0x8000}, data.data(), data.size());
        const std::int64_t now = monotonic_ns();
        link.send(message);
        sent[number] = {now, std::move(message)};
    }

    void check(const Arrival& arrival)
    {
        if (id_of(arrival.message) != kTest) {
            return;
        }
        std::uint32_t number = 0;
        std::memcpy(&number, arrival.message.data() + kTelemetryHeader, 4);
        const auto found = sent.find(number);
        if (found == sent.end()) {
            return;  // of a run before this one
        }
        trips_ms.push_back(static_cast<double>(arrival.at_ns - found->second.first) / kMs);
        different += arrival.message != found->second.second;
        sent.erase(found);
    }

    void take()
    {
        for (const Arrival& one : link.take()) {
            check(one);
        }
    }

    void report(std::size_t total)
    {
        std::printf("sent %zu, came back %zu, lost %zu, with different octets %d\n", total, trips_ms.size(), sent.size(), different);
        show("round trip", trips_ms, "ms");
    }
};

void echo(Link& link, int count, double period_ms, std::size_t octets)
{
    Echo test{link, {}, {}};
    std::int64_t due = monotonic_ns();
    for (int i = 0; i < count; ++i) {
        // A period that is no part of the tick of cFS, so that the messages meet every phase of it.
        due += static_cast<std::int64_t>(period_ms * 1.0137 * kMs);
        sleep_until(due);
        test.send(static_cast<std::uint32_t>(i + 1), octets);
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(1200));
    test.take();
    test.report(static_cast<std::size_t>(count));
}

void lockstep(Link& link, int count)
{
    Echo test{link, {}, {}};
    const std::int64_t start = monotonic_ns();
    int late = 0;
    for (int i = 0; i < count; ++i) {
        test.send(static_cast<std::uint32_t>(i + 1), 64);
        if (const auto answer = link.wait_for(kTest, monotonic_ns() + 1000 * kMs)) {
            test.check(*answer);
        } else {
            ++late;
        }
    }
    const double seconds = static_cast<double>(monotonic_ns() - start) / 1e9;
    std::printf("no answer in 1 s: %d; %.1f steps each second\n", late, count / seconds);
    test.report(static_cast<std::size_t>(count));
}

void load(Link& link, int each, int steps, std::size_t octets)
{
    Echo test{link, {}, {}};
    std::int64_t due = monotonic_ns();
    std::uint32_t number = 0;
    for (int step = 0; step < steps; ++step) {
        due += 100 * kMs;  // 10 steps each second
        sleep_until(due);
        for (int i = 0; i < each; ++i) {
            test.send(++number, octets);
        }
        test.take();
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(1000));
    test.take();
    test.report(number);
}

/// cFS time minus the monotonic clock [s]. A request waits in CI_LAB for its tick, and the answer
/// leaves at once, so the time in the answer belongs to its arrival: the largest value is the best.
double offset(Link& link)
{
    double best = -1e18;
    for (int i = 0; i < 12; ++i) {
        std::this_thread::sleep_for(std::chrono::microseconds(10137));
        link.take();  // the housekeeping that cFS sends by itself is older than the question
        link.send(command(kTimeSendHk, 0, 0));
        if (const auto answer = link.wait_for(kTimeHk, monotonic_ns() + 1000 * kMs)) {
            best = std::max(best, time_of(answer->message).value() - static_cast<double>(answer->at_ns) / 1e9);
        }
    }
    return best;
}

/// Sets the cFS time to `seconds` at the monotonic time that it returns, and corrects the wait in CI_LAB.
template <class Report>
std::int64_t synchronise(Link& link, std::uint32_t seconds, Report report)
{
    const std::uint32_t data[2] = {seconds, 0};
    const std::int64_t at = monotonic_ns();
    link.send(command(kTimeCommand, 0, 7, data, sizeof data));
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    const auto difference_ms = [&, at] { return (offset(link) - (seconds - static_cast<double>(at) / 1e9)) * 1e3; };
    const double late_ms = -difference_ms();
    std::printf("SET_TIME: the cFS time is %.3f ms late\n", late_ms);
    const std::uint32_t adjust[2] = {0, static_cast<std::uint32_t>(std::lround(std::abs(late_ms) * 1e3))};
    link.send(command(kTimeCommand, 0, late_ms > 0 ? 11 : 12, adjust, sizeof adjust));  // ADD_ADJUST, SUB_ADJUST
    report(at, difference_ms);
    return at;
}

void set_time(Link& link, std::uint32_t seconds, int watch_s)
{
    synchronise(link, seconds, [&](std::int64_t at, const auto& difference_ms) {
        for (int second = 0; second <= watch_s; second += std::max(1, watch_s / 6)) {
            sleep_until(at + 500 * kMs + second * 1000 * kMs);
            std::printf("%3d s after ADD_ADJUST: the difference is %+.3f ms\n", second, difference_ms());
        }
    });
}

/// The tables of cfs_tables.py: a limit that starts a relative sequence, and an absolute sequence.
void sequence(Link& link, std::uint32_t seconds)
{
    subscribe(link, kAdapter, 16);
    const std::int64_t start = synchronise(link, seconds, [](auto&&...) {});
    // SC does not load an absolute sequence by itself. The commands of cFE Table Services do it.
    char file[64] = "/cf/sc_ats1.tbl", table[40] = "SC.ATS_TBL1";
    std::uint8_t check[42] = {};  // 0: the inactive copy, then the name
    std::memcpy(check + 2, table, sizeof table);
    link.send(command(kTables, 0, 2, file, sizeof file));  // LOAD
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    link.send(command(kTables, 0, 4, check, sizeof check));  // VALIDATE
    std::this_thread::sleep_for(std::chrono::milliseconds(1100));  // SC looks at its tables once each second or less
    link.send(command(kTables, 0, 5, table, sizeof table));  // ACTIVATE
    std::this_thread::sleep_for(std::chrono::milliseconds(1100));
    const std::uint16_t one[2] = {1, 0};
    link.send(command(kStored, 0, 7, one, sizeof one));  // ENABLE_RTS 1
    link.send(command(kStored, 0, 2, one, sizeof one));  // START_ATS 1
    link.send(command(kLimits, 0, 2, one, sizeof one));  // SET_LC_STATE active
    std::int64_t reached = 0;
    int below = 0;
    for (int step = 30; step <= 160; ++step) {  // steps of 0.1 s from 3 s, the error passes 60 deg at 5 s
        const std::int64_t time_ns = step * 100 * kMs;
        sleep_until(start + time_ns);
        const float error_deg = step < 50 ? 90.0f : 2.0f;
        link.send(telemetry(kMonitor, static_cast<std::uint16_t>(step), Time::from_ns(static_cast<std::uint64_t>(time_ns)), &error_deg, 4));
        const std::uint16_t sample[4] = {0xFFFF, 0xFFFF, 1, 0};  // all actionpoints, and the age of the results
        link.send(command(kLimitSample, 0, 0, sample, sizeof sample));
        if (error_deg < 60.0f && ++below == 3) {
            reached = monotonic_ns();
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(60));
        for (const Arrival& one_arrival : link.take()) {
            const double at_s = static_cast<double>(one_arrival.at_ns - start) / 1e9;
            const Bytes& message = one_arrival.message;
            if (id_of(message) == kAdapter) {
                std::uint32_t value = 0;
                std::memcpy(&value, message.data() + kCommandHeader, 4);
                std::printf("%8.4f s: command 0x%04X, function code %u, value %u", at_s, kAdapter, message[6], value);
                if (value == 1 && message[6] == 2) {
                    std::printf(", %.3f ms after the message with the third sample under the limit",
                                static_cast<double>(one_arrival.at_ns - reached) / kMs);
                }
                std::printf("\n");
            } else if (id_of(message) == kEvent) {
                const char* text = reinterpret_cast<const char*>(message.data()) + kTelemetryHeader;
                std::printf("%8.4f s: event of %.20s: %.122s\n", at_s, text, text + 32);
            }
        }
    }
}

void watch(Link& link, double seconds)
{
    const std::int64_t start = monotonic_ns();
    const double clock = offset(link);
    while (monotonic_ns() - start < static_cast<std::int64_t>(seconds * 1e9)) {
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
        for (const Arrival& one : link.take()) {
            const double at = static_cast<double>(one.at_ns) / 1e9 + clock;
            if (id_of(one.message) == kEvent) {
                const char* text = reinterpret_cast<const char*>(one.message.data()) + kTelemetryHeader;
                std::uint16_t number = 0;
                std::memcpy(&number, text + 20, 2);
                std::printf("%.3f event %.20s %u: %.122s\n", at, text, number, text + 32);
            } else if (id_of(one.message) >= 0x0A00 && (id_of(one.message) < 0x1800 || id_of(one.message) >= 0x1A00)) {
                std::printf("%.3f message 0x%04X, %zu octets, function code %u\n", at, id_of(one.message), one.message.size(),
                            is_command(one.message) ? one.message[6] : 0u);
            }
        }
        std::fflush(stdout);
    }
}

}  // namespace

int main(int count, char** words)
{
    const std::string what = count > 1 ? words[1] : "";
    const auto number = [&](int i, double other) { return count > i ? std::strtod(words[i], nullptr) : other; };
    try {
        if (what == "send") {
            std::vector<std::uint16_t> data;
            for (int i = 4; i < count; ++i) {
                data.push_back(static_cast<std::uint16_t>(std::strtoul(words[i], nullptr, 0)));
            }
            Link link(kCommandPort, 0);
            link.send(command(static_cast<std::uint16_t>(std::strtoul(words[2], nullptr, 0)), 0,
                              static_cast<std::uint8_t>(number(3, 0)), data.data(), data.size() * 2));
            return 0;
        }
        Link link(kCommandPort, kTelemetryPort);
        connect(link);
        subscribe(link, kTest, 40);
        for (int i = 3; what == "watch" && i < count; ++i) {
            subscribe(link, static_cast<std::uint16_t>(std::strtoul(words[i], nullptr, 0)), 16);
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(1200));
        link.take();
        if (what == "echo") {
            echo(link, static_cast<int>(number(2, 150)), number(3, 100), static_cast<std::size_t>(number(4, 64)));
        } else if (what == "lockstep") {
            lockstep(link, static_cast<int>(number(2, 200)));
        } else if (what == "load") {
            load(link, static_cast<int>(number(2, 10)), static_cast<int>(number(3, 100)), static_cast<std::size_t>(number(4, 64)));
        } else if (what == "time") {
            set_time(link, static_cast<std::uint32_t>(number(2, 1'000'000)), static_cast<int>(number(3, 21)));
        } else if (what == "sequence") {
            sequence(link, static_cast<std::uint32_t>(number(2, 1577923237)));
        } else if (what == "watch") {
            watch(link, number(2, 10));
        } else {
            std::fprintf(stderr, "echo, lockstep, load, time, sequence, watch or send\n");
            return 2;
        }
        if (link.wrong_layout() > 0) {
            std::printf("messages with a wrong layout: %llu (%s)\n", static_cast<unsigned long long>(link.wrong_layout()),
                        link.last_problem().c_str());
        }
    } catch (const std::exception& error) {
        std::fprintf(stderr, "%s\n", error.what());
        return 1;
    }
    return 0;
}
