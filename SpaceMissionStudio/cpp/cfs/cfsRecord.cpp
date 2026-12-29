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

#include "cfsRecord.hpp"

#include <charconv>
#include <chrono>
#include <filesystem>
#include <stdexcept>
#include <system_error>
#include <utility>

namespace sms::cfs {

namespace {

constexpr auto kEach = std::chrono::milliseconds(200);  // a run that is killed loses no more than this

std::filesystem::path path_of(const std::string& path) { return std::u8string(path.begin(), path.end()); }

int digit(char one)
{
    if (one >= '0' && one <= '9') {
        return one - '0';
    }
    return one >= 'a' && one <= 'f' ? one - 'a' + 10 : -1;
}

/// The number at `at`, and `at` behind the space after it. Not with strtoll: GCC then asks for glibc 2.38.
bool number(const std::string& line, std::size_t& at, long long& value)
{
    const char* const last = line.data() + line.size();
    const auto [end, error] = std::from_chars(line.data() + at, last, value);
    if (error != std::errc() || (end != last && *end != ' ')) {
        return false;
    }
    at = static_cast<std::size_t>(end - line.data()) + (end != last ? 1 : 0);
    return true;
}

/// "RUN_NS WAY CLOCK_NS REST"
bool read_line(const std::string& line, Record::Line& found)
{
    std::size_t at = 0;
    long long run_ns = 0, clock_ns = 0;
    if (!number(line, at, run_ns) || run_ns < 0 || at + 2 > line.size() || line[at + 1] != ' ') {
        return false;
    }
    found.run_ns = static_cast<std::uint64_t>(run_ns);
    found.way = static_cast<Way>(line[at]);
    at += 2;
    if (!number(line, at, clock_ns)) {
        return false;
    }
    found.arrival.at_ns = clock_ns;
    switch (found.way) {
    case Way::Sent:
        return true;
    case Way::Before:
    case Way::After:
        return from_hexadecimal(line.substr(at), found.arrival.data);
    case Way::ClockStart: {
        long long seconds = 0, set = 0;
        const bool good = number(line, at, seconds) && number(line, at, set) && seconds >= 0;
        found.seconds = static_cast<std::uint32_t>(seconds);
        found.set = set != 0;
        return good;
    }
    }
    return false;
}

}  // namespace

std::string hexadecimal(const sms::link::Bytes& octets)
{
    static constexpr char kDigits[] = "0123456789abcdef";
    std::string text;
    text.reserve(2 * octets.size());
    for (const std::uint8_t octet : octets) {
        text.push_back(kDigits[octet >> 4]);
        text.push_back(kDigits[octet & 0xF]);
    }
    return text;
}

bool from_hexadecimal(const std::string& text, sms::link::Bytes& octets)
{
    octets.clear();
    for (std::size_t i = 0; i + 1 < text.size(); i += 2) {
        const int high = digit(text[i]), low = digit(text[i + 1]);
        if (high < 0 || low < 0) {
            return false;
        }
        octets.push_back(static_cast<std::uint8_t>(high << 4 | low));
    }
    return text.size() % 2 == 0;
}

RecordWriter::RecordWriter(const std::string& path) : file_(path_of(path), std::ios::binary | std::ios::app)
{
    if (!file_) {
        throw std::runtime_error("cFS link: cannot write the record of the messages");
    }
    thread_ = std::thread([this] { work(); });
}

RecordWriter::~RecordWriter()
{
    {
        const std::lock_guard held(shown_);
        stop_ = true;
    }
    changed_.notify_one();
    thread_.join();
}

void RecordWriter::add(std::uint64_t run_ns, Way way, std::int64_t clock_ns, const std::string& rest)
{
    std::string line = std::to_string(run_ns);
    line.append({' ', static_cast<char>(way), ' '});
    line.append(std::to_string(clock_ns)).append(" ").append(rest).append("\n");
    const std::lock_guard held(shown_);
    waiting_.append(line);
}

bool RecordWriter::failed() const
{
    const std::lock_guard held(shown_);
    return failed_;
}

void RecordWriter::work()
{
    std::unique_lock held(shown_);
    for (bool last = false; !last;) {
        changed_.wait_for(held, kEach, [this] { return stop_; });
        last = stop_;
        std::string text;
        text.swap(waiting_);
        held.unlock();
        file_ << text;
        file_.flush();
        held.lock();
        failed_ = failed_ || !file_;
    }
}

Record read_record(const std::string& path)
{
    std::ifstream file(path_of(path), std::ios::binary);
    if (!file) {
        throw std::runtime_error("cFS link: cannot read the record");
    }
    Record record;
    std::string line;
    for (int count = 1; std::getline(file, line) && !file.eof(); ++count) {  // a last line without its end was cut off
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        if (line.empty() || line.front() == '#') {
            continue;
        }
        Record::Line found;
        if (!read_line(line, found) || found.run_ns < record.end_ns) {
            throw std::runtime_error("cFS link: line " + std::to_string(count) + " of the record is no message");
        }
        record.end_ns = found.run_ns;
        if (found.way != Way::Sent) {
            record.lines.push_back(std::move(found));
        }
    }
    return record;
}

}  // namespace sms::cfs
