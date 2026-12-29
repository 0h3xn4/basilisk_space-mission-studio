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

/// Commands of a ground tool: how a packet becomes a checked command, and the
/// line that records it. No Basilisk and no socket in here.
///
/// A command packet is the primary header, the 32-bit identifier of the
/// description, the 16-bit code and the arguments, big-endian. An argument is
/// a 64-bit float, or one byte for a choice.

#pragma once

#include <algorithm>
#include <bit>
#include <charconv>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

namespace sms::link {

/// Why a command is refused; the numbers are in the XTCE file (ground_link/commands.py, REASONS).
enum class Refusal : std::uint8_t {
    None,
    NotACommand,
    UnknownCommand,
    WrongLength,
    OutOfRange,
    OtherDescription,
    RefusedByTheProgram,
    CommandsOff,
};

struct Argument {
    std::uint32_t octets;    // 8: a float, 1: a choice
    double lowest, highest;  // both allowed
};

struct CommandSpec {
    std::uint16_t code;
    std::string name;
    int effect;  // what it does, for the caller
    std::vector<Argument> arguments;
};

struct Command {
    const CommandSpec* spec = nullptr;  // null when the packet has no known code
    std::uint16_t code = 0, sequence_count = 0;
    std::vector<double> arguments;
    Refusal refusal = Refusal::None;
    std::uint8_t bad_argument = 0;  // from 1; 0: none
};

/// The commands of one description. Add all of them before the first command is read.
class CommandTable {
  public:
    CommandTable(std::uint16_t apid, std::uint32_t description) : apid_(apid), description_(description) {}

    void add(CommandSpec spec) { specs_.push_back(std::move(spec)); }
    std::vector<CommandSpec>& specs() { return specs_; }

    /// The command in the packet `data`, or the reason why it is none.
    Command read(const std::vector<std::uint8_t>& data) const
    {
        Command found;
        if (data.size() < kSmallest) {
            found.refusal = Refusal::NotACommand;
            return found;
        }
        found.sequence_count = static_cast<std::uint16_t>(number(data, 2, 2) & 0x3FFFu);
        if (number(data, 0, 2) != (0x1000u | apid_)) {  // version 0, a command, no secondary header
            found.refusal = Refusal::NotACommand;
            return found;
        }
        found.code = static_cast<std::uint16_t>(number(data, 10, 2));
        if (number(data, 6, 4) != description_) {
            found.refusal = Refusal::OtherDescription;
            return found;
        }
        for (const CommandSpec& spec : specs_) {
            if (spec.code == found.code) {
                found.spec = &spec;
                read_arguments(data, found);
                return found;
            }
        }
        found.refusal = Refusal::UnknownCommand;
        return found;
    }

    /// The command of the line `text` of a record and its time, or nothing when the line is not one of this table.
    std::optional<std::pair<std::uint64_t, Command>> parse(std::string_view text) const
    {
        std::uint64_t time_ns = 0;
        std::size_t count = 0;
        if (!read_number(word(text), time_ns)) {
            return std::nullopt;
        }
        const std::string_view name = word(text);
        if (!read_number(word(text), count)) {
            return std::nullopt;
        }
        for (const CommandSpec& spec : specs_) {
            if (spec.name != name || spec.arguments.size() != count) {
                continue;
            }
            Command found;
            found.spec = &spec;
            found.code = spec.code;
            for (const Argument& argument : spec.arguments) {
                double value = 0.0;
                if (!read_number(word(text), value) || !inside(argument, value)) {
                    return std::nullopt;
                }
                found.arguments.push_back(value);
            }
            return word(text).empty() ? std::optional(std::pair(time_ns, std::move(found))) : std::nullopt;
        }
        return std::nullopt;
    }

    /// The line of a record: "<time [ns]> <name> <count> <arguments>", as
    /// `commands.txt` of a SIL run has it. 17 digits give back the same 64-bit float.
    static std::string line(std::uint64_t time_ns, const Command& command)
    {
        std::string text;
        append(text, time_ns);
        text.push_back(' ');
        text.append(command.spec->name);
        text.push_back(' ');
        append(text, command.arguments.size());
        for (const double argument : command.arguments) {
            text.push_back(' ');
            append(text, argument, std::chars_format::general, 17);
        }
        text.push_back('\n');
        return text;
    }

  private:
    static constexpr std::size_t kSmallest = 12;

    static std::uint64_t number(const std::vector<std::uint8_t>& data, std::size_t at, std::size_t octets)
    {
        std::uint64_t value = 0;
        for (std::size_t i = 0; i < octets; ++i) {
            value = value << 8 | data[at + i];
        }
        return value;
    }

    /// The next word of `text`, which then starts after it.
    static std::string_view word(std::string_view& text)
    {
        text.remove_prefix(std::min(text.find_first_not_of(' '), text.size()));
        const std::string_view found = text.substr(0, text.find(' '));
        text.remove_prefix(found.size());
        return found;
    }

    // std::from_chars and std::to_chars: they do not depend on the language of the computer.
    template <class Number>
    static bool read_number(std::string_view text, Number& value)
    {
        const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), value);
        return error == std::errc() && !text.empty() && end == text.data() + text.size();
    }

    template <class... Value>
    static void append(std::string& text, Value... value)
    {
        char digits[32];
        const char* end = std::to_chars(digits, digits + sizeof digits, value...).ptr;
        text.append(digits, static_cast<std::size_t>(end - digits));  // with two pointers it needs a newer libstdc++
    }

    static bool inside(const Argument& argument, double value)
    {
        return value >= argument.lowest && value <= argument.highest;  // false for what is not a number
    }

    static void read_arguments(const std::vector<std::uint8_t>& data, Command& found)
    {
        std::size_t octets = kSmallest;
        for (const Argument& argument : found.spec->arguments) {
            octets += argument.octets;
        }
        if (data.size() != octets) {
            found.refusal = Refusal::WrongLength;
            return;
        }
        std::size_t at = kSmallest;
        for (const Argument& argument : found.spec->arguments) {
            const std::uint64_t bits = number(data, at, argument.octets);
            at += argument.octets;
            const double value = argument.octets == 8 ? std::bit_cast<double>(bits) : static_cast<double>(bits);
            found.arguments.push_back(value);
            if (!inside(argument, value)) {
                found.refusal = Refusal::OutOfRange;
                found.bad_argument = static_cast<std::uint8_t>(found.arguments.size());
                return;
            }
        }
    }

    std::uint16_t apid_;
    std::uint32_t description_;
    std::vector<CommandSpec> specs_;
};

}  // namespace sms::link
