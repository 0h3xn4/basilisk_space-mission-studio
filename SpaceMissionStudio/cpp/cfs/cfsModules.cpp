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

#include "cfsModules.h"

#include "cfs_ids.h"

#include "architecture/utilities/bskLogging.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <iterator>
#include <limits>
#include <thread>

using sms::link::monotonic_ns;

namespace {

constexpr std::int64_t kSecond = 1'000'000'000;

void sleep_until(std::int64_t ns)
{
    sms::link::without_python([ns] {
        std::this_thread::sleep_until(std::chrono::steady_clock::time_point(
            std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::nanoseconds(ns))));
    });
}

std::vector<double> shown(const sms::cfs::Spread& spread)
{
    return {static_cast<double>(spread.count()), spread.quantile_ms(0.5), spread.quantile_ms(0.95), spread.quantile_ms(0.99),
            spread.largest_ms()};
}

template <class Made>
void send(CfsBus& bus, Made make)
{
    CfsBus::Bytes message(SMS_ADAPTER_LARGEST);
    message.resize(make(message.data()));
    bus.send(message);
}

/// Whether the housekeeping of cFE TIME says that its clock has no 1 Hz signal.
bool flywheel(const sms::link::Arrival& answer)
{
    std::uint16_t flags = 0;
    if (answer.data.size() >= SMS_CFE_TIME_FLAGS + sizeof flags) {
        std::memcpy(&flags, answer.data.data() + SMS_CFE_TIME_FLAGS, sizeof flags);
    }
    return (flags & SMS_CFE_TIME_FLYWHEEL) != 0;
}

}  // namespace

// -- the time of cFS ---------------------------------------------------------------------------------------------

void CfsStart::configure(CfsBus* bus, std::uint32_t seconds, double limitS, bool paced)
{
    bus_ = bus;
    seconds_ = seconds;
    limit_s_ = limitS;
    paced_ = paced;
}

void CfsStart::UpdateState(std::uint64_t)
{
    if (started_ || bus_ == nullptr) {
        return;
    }
    started_ = true;
    if (bus_->repeats()) {
        set_ = bus_->time_was_set();
        bus_->start_clock(seconds_, 0);
        return;
    }
    set_ = set_time();
    if (!paced_) {
        bus_->start_clock(seconds_, 0, set_);
    } else if (!set_) {
        bus_->start_clock(seconds_, monotonic_ns());
    }
}

sms::link::Arrival CfsStart::time_answer(int counter, std::int64_t until)
{
    bus_->ask_time();
    while (true) {
        sms::link::Arrival answer = bus_->wait_for(SMS_CFE_TIME_HOUSEKEEPING, until, 0);
        if (answer.data.empty()) {
            return answer;
        }
        if (answer.data.size() > SMS_CFE_TIME_COMMAND_COUNTER && answer.data[SMS_CFE_TIME_COMMAND_COUNTER] != counter) {
            return answer;
        }
        bus_->ask_time();
    }
}

/// When the run starts: half a second from now, or up to a second later, just before a beat of cFS.
std::int64_t CfsStart::start_time()
{
    const std::int64_t beat = beat_id_ == 0 ? 0 : bus_->wait_for(beat_id_, monotonic_ns() + 3 * kSecond / 2, 0).at_ns;
    const std::int64_t soonest = monotonic_ns() + kSecond / 2;
    if (beat == 0) {
        return soonest;
    }
    const std::int64_t before = beat - kSecond / 20;
    return before + (std::max<std::int64_t>(soonest - before, 0) + kSecond - 1) / kSecond * kSecond;
}

/// Sets the time of cFS, measures how late cFS did it, and corrects it once. The run starts when cFS shows `seconds_`.
bool CfsStart::set_time()
{
    const std::int64_t until = monotonic_ns() + static_cast<std::int64_t>(limit_s_ * 1e9);
    // Its counter of commands tells later whether an answer has the old or the new time: cFS may have that of another run.
    sms::link::Arrival before = time_answer(-1, until);
    // The clock of a cFS that has just started has no 1 Hz signal yet and jumps with the first one. A cFS without this
    // signal keeps its clock, so the wait has an end.
    const std::int64_t settled = monotonic_ns() + 3 * kSecond;
    while (flywheel(before) && monotonic_ns() < settled) {
        sleep_until(monotonic_ns() + kSecond / 20);
        before = time_answer(-1, until);
    }
    if (before.data.empty()) {
        return false;
    }
    const int counter = before.data[SMS_CFE_TIME_COMMAND_COUNTER];
    const std::int64_t sent = monotonic_ns();
    const std::uint32_t time[2] = {seconds_, 0};  // seconds, microseconds
    bus_->command(SMS_CFE_TIME_COMMANDS, SMS_CFE_TIME_SET, time, sizeof time);
    // An answer comes a little after cFS read its clock. The quickest one tells best what the clock shows.
    double late_s = std::numeric_limits<double>::infinity();
    for (int i = 0; i < 8; ++i) {
        const sms::link::Arrival answer = time_answer(counter, until);
        if (answer.data.empty()) {
            break;
        }
        const sms_cfs_time shown = sms_cfs_time_of(answer.data.data());
        const double since_s = static_cast<double>(shown.seconds) - seconds_ + shown.subseconds / 65536.0;
        late_s = std::min(late_s, static_cast<double>(answer.at_ns - sent) / 1e9 - since_s);
    }
    if (!std::isfinite(late_s)) {
        return false;
    }
    const std::int64_t origin = start_time();
    const double back_s = static_cast<double>(origin - sent) / 1e9 - late_s;
    const auto back_us = static_cast<std::uint64_t>(std::llround(std::fabs(back_s) * 1e6));
    const std::uint32_t adjust[2] = {static_cast<std::uint32_t>(back_us / 1'000'000), static_cast<std::uint32_t>(back_us % 1'000'000)};
    bus_->command(SMS_CFE_TIME_COMMANDS, back_s > 0 ? SMS_CFE_TIME_SUB_ADJUST : SMS_CFE_TIME_ADD_ADJUST, adjust, sizeof adjust);
    bus_->start_clock(seconds_, origin, true);
    if (sequence_ != 0) {
        sleep_until(origin - kSecond / 4);  // cFE TIME has the new time by then, and SC leaves out what is past
        const std::uint16_t start[2] = {sequence_, 0};
        bus_->command(SMS_SC_COMMANDS, SMS_SC_START_SEQUENCE, start, sizeof start);
    }
    sleep_until(origin);
    return true;
}

// -- what the commands act on ------------------------------------------------------------------------------------

CfsFlightSoftware::CfsFlightSoftware(int commandId, int telemetryId)
{
    sms_adapter_table table{};
    table.command_id = static_cast<std::uint16_t>(commandId);
    table.housekeeping_id = static_cast<std::uint16_t>(telemetryId);
    table.monitor_id = static_cast<std::uint16_t>(telemetryId + 1);
    table.event_id = static_cast<std::uint16_t>(telemetryId + 2);
    table.parameter_id = static_cast<std::uint16_t>(telemetryId + 3);
    sms_adapter_start(&adapter_, &table);
}

void CfsFlightSoftware::addOutput(std::uint64_t payload, std::uint32_t octets)
{
    outputs_.push_back({reinterpret_cast<void*>(payload), octets});
}

void CfsFlightSoftware::addParameter(std::uint64_t address)
{
    parameters_.push_back(reinterpret_cast<double*>(address));
    adapter_.table.parameters = static_cast<std::uint32_t>(parameters_.size());
}

void CfsFlightSoftware::setModes(ModeSwitch* modes, int count)
{
    modes_ = modes;
    adapter_.table.modes = static_cast<std::uint16_t>(count);
}

void CfsFlightSoftware::addDevice(DeviceSwitch* device)
{
    devices_.push_back(device);
    device_on_.push_back(true);
    adapter_.table.devices = static_cast<std::uint16_t>(devices_.size());
}

void CfsFlightSoftware::addProgramCommand(const std::string& name, int arguments)
{
    program_commands_.push_back(name);
    program_arguments_.push_back(static_cast<std::uint8_t>(arguments));
    adapter_.table.program_arguments = program_arguments_.data();
    adapter_.table.program_commands = static_cast<std::uint16_t>(program_arguments_.size());
}

/// While the flight software is off, the actuators read 0.
void CfsFlightSoftware::hold_outputs() const
{
    if (adapter_.enabled == 0) {
        for (const Output& output : outputs_) {
            std::memset(output.payload, 0, output.octets);
        }
    }
}

// -- the commands ------------------------------------------------------------------------------------------------

void CfsCommands::configure(CfsBus* bus, CfsFlightSoftware* flight)
{
    bus_ = bus;
    flight_ = flight;
}

void CfsCommands::Reset(std::uint64_t currentSimNanos)
{
    if (bus_ == nullptr || flight_ == nullptr) {
        throw BasiliskError("cFS link: the commands have no link");
    }
    rwAvailOutMsg.write(&wheels_, moduleID, currentSimNanos);
    for (std::size_t i = 0; i < flight_->devices_.size(); ++i) {
        flight_->devices_[i]->set(flight_->device_on_[i], moduleID, currentSimNanos);
    }
}

void CfsCommands::UpdateState(std::uint64_t currentSimNanos)
{
    if (bus_->is_to_stop()) {
        throw BasiliskError("cFS link: the run was stopped");
    }
    if (bus_->origin_ns() != 0) {
        time_step(monotonic_ns(), currentSimNanos);
    }
    now_ns_ = currentSimNanos;
    bus_->receive(currentSimNanos);
    sms_adapter& adapter = flight_->adapter_;
    if (flight_->modes_ != nullptr) {
        adapter.mode = static_cast<std::uint16_t>(flight_->modes_->active);
    }
    for (CfsBus::Bytes message; !(message = bus_->next(adapter.table.command_id)).empty();) {
        sms_command command;
        const sms_result result = sms_adapter_take(&adapter, message.data(), message.size(), &command);
        char what[80];
        if (command.arguments != nullptr) {
            const std::size_t number = command.code - SMS_FIRST_PROGRAM_COMMAND;
            ForProgram each{number, std::vector<double>(flight_->program_arguments_[number]), "program "};
            if (!each.numbers.empty()) {
                std::memcpy(each.numbers.data(), command.arguments, each.numbers.size() * sizeof(double));
            }
            each.text += flight_->program_commands_[number];
            for (const double value : each.numbers) {
                std::snprintf(what, sizeof what, " %.15g", value);
                each.text += what;
            }
            for_program_.push_back(std::move(each));
            continue;  // its result comes from the program, in this step
        }
        if (command.code == SMS_SET_PARAMETER) {
            std::snprintf(what, sizeof what, "%s %u %.15g", sms_function_name(command.code), command.number, command.value);
        } else if (result == SMS_UNKNOWN_CODE) {
            std::snprintf(what, sizeof what, "function code %u", command.code);
        } else if (command.code == SMS_SET_MODE) {
            std::snprintf(what, sizeof what, "%s %u", sms_function_name(command.code), command.number);
        } else if (command.code > SMS_SET_MODE && command.code <= SMS_SET_DEVICE_POWER) {
            std::snprintf(what, sizeof what, "%s %u %.0f", sms_function_name(command.code), command.number, command.value);
        } else {
            std::snprintf(what, sizeof what, "%s", sms_function_name(command.code));
        }
        if (result == SMS_ACCEPTED) {
            ++flight_->accepted_;
            act(command, currentSimNanos);
        } else {
            ++flight_->refused_;
        }
        answer(what, result, result != SMS_ACCEPTED || command.code != SMS_DUMP_PARAMETERS);
    }
}

void CfsCommands::answer(const std::string& what, sms_result result, bool with_event)
{
    const std::string text = what + ": " + sms_result_text(result);
    if (with_event) {
        send(*bus_, [&](std::uint8_t* out) {
            return sms_adapter_event(&flight_->adapter_, result == SMS_ACCEPTED ? SMS_INFORMATION : SMS_ERROR, text.c_str(),
                                     bus_->time_at(now_ns_), out);
        });
    }
    std::string line = std::to_string(now_ns_);
    bus_->note_command(line.append(" ").append(text).append("\n"));
}

bool CfsCommands::nextForProgram(std::string& name, std::vector<double>& numbers)
{
    if (for_program_.empty()) {
        return false;
    }
    name = flight_->program_commands_[for_program_.front().command];
    numbers = for_program_.front().numbers;
    return true;
}

void CfsCommands::answerProgram(bool accepted)
{
    if (for_program_.empty()) {
        return;
    }
    const std::string text = std::move(for_program_.front().text);
    const auto code = static_cast<std::uint8_t>(SMS_FIRST_PROGRAM_COMMAND + for_program_.front().command);
    for_program_.pop_front();
    if (accepted) {
        ++flight_->accepted_;
    } else {
        ++flight_->refused_;
        sms_adapter_refuse(&flight_->adapter_, code, SMS_PROGRAM_REFUSED);
    }
    answer(text, accepted ? SMS_ACCEPTED : SMS_PROGRAM_REFUSED, true);
}

void CfsCommands::programEvent(int severity, const std::string& text)
{
    // cFE has no kind for a warning.
    const sms_event_kind kind = severity == 0 ? SMS_DEBUG : severity == 3 ? SMS_ERROR : SMS_INFORMATION;
    const std::string shown = severity == 2 ? "warning: " + text : text;
    send(*bus_, [&](std::uint8_t* out) {
        return sms_adapter_event(&flight_->adapter_, kind, shown.c_str(), bus_->time_at(now_ns_), out);
    });
}

/// How far the step is from its time on the monotonic clock. The run waits with the clock of the computer.
void CfsCommands::time_step(std::int64_t now_ns, std::uint64_t currentSimNanos)
{
    const std::int64_t late = now_ns - bus_->origin_ns() - static_cast<std::int64_t>(currentSimNanos);
    constexpr auto kBound = static_cast<std::int64_t>(LateMs * 1e6);
    const std::lock_guard held(shown_);
    step_late_.add(late);
    late_steps_ += late > kBound ? 1 : 0;
    early_steps_ += late < -kBound ? 1 : 0;
}

std::vector<double> CfsCommands::spread() const
{
    const std::lock_guard held(shown_);
    return shown(step_late_);
}

std::uint64_t CfsCommands::lateSteps() const
{
    const std::lock_guard held(shown_);
    return late_steps_;
}

std::uint64_t CfsCommands::earlySteps() const
{
    const std::lock_guard held(shown_);
    return early_steps_;
}

void CfsCommands::act(const sms_command& command, std::uint64_t currentSimNanos)
{
    CfsFlightSoftware& flight = *flight_;
    switch (command.code) {
    case SMS_RESET:
        for (SysModel* module : flight.modules_) {
            module->Reset(currentSimNanos);
        }
        if (flight.program_ != nullptr) {
            flight.program_->resetProgram();
        }
        break;
    case SMS_DISABLE:
        flight.hold_outputs();
        break;
    case SMS_SET_PARAMETER:
        *flight.parameters_[command.number] = command.value;
        break;
    case SMS_DUMP_PARAMETERS:
        for (std::uint32_t i = 0; i < flight.parameters_.size(); ++i) {
            send(*bus_, [&](std::uint8_t* out) {
                return sms_adapter_parameter(&flight.adapter_, i, *flight.parameters_[i], bus_->time_at(currentSimNanos), out);
            });
        }
        break;
    case SMS_SET_MODE:
        flight.modes_->command(static_cast<int>(command.number), currentSimNanos);
        flight.adapter_.mode = static_cast<std::uint16_t>(command.number);
        break;
    case SMS_SET_WHEEL_AVAILABLE:
        wheels_.wheelAvailability[command.number] = command.value != 0.0 ? AVAILABLE : UNAVAILABLE;
        rwAvailOutMsg.write(&wheels_, moduleID, currentSimNanos);
        break;
    case SMS_SET_DEVICE_POWER:
        flight.device_on_[command.number] = command.value != 0.0;
        flight.devices_[command.number]->set(command.value != 0.0, moduleID, currentSimNanos);
        break;
    default:
        break;  // the adapter did it
    }
}

// -- the messages to cFS -----------------------------------------------------------------------------------------

void CfsTelemetry::configure(CfsBus* bus, CfsFlightSoftware* flight)
{
    bus_ = bus;
    flight_ = flight;
}

void CfsTelemetry::addMessage(int id, std::uint64_t payload, std::uint32_t octets, std::uint64_t written, std::uint64_t intervalNs)
{
    if (octets + SMS_CFS_TELEMETRY_HEADER > SMS_CFS_LARGEST) {
        throw BasiliskError("cFS link: a message is larger than CI_LAB takes");
    }
    messages_.push_back({static_cast<std::uint16_t>(id), reinterpret_cast<const std::uint8_t*>(payload), octets,
                         reinterpret_cast<const std::int64_t*>(written), intervalNs});
}

void CfsTelemetry::setMonitor(std::uint64_t intervalNs, int actionpoints)
{
    if (intervalNs == 0 || actionpoints < 0 || flight_ == nullptr || flight_->modes_ == nullptr) {
        throw BasiliskError("cFS link: the monitor needs an interval and a run with modes");
    }
    monitor_ns_ = intervalNs;
    actionpoints_ = actionpoints;
}

/// LC takes in the message, then looks at its actionpoints: they come one after the other, on one pipe.
void CfsTelemetry::send_monitor(const sms_cfs_time& time)
{
    static_assert(ModeSwitch::Signals == SMS_SIGNALS);
    sms_monitor monitor{};
    std::copy(flight_->modes_->signals().begin(), flight_->modes_->signals().end(), monitor.signals);
    monitor.mode = static_cast<std::uint32_t>(flight_->modes_->active);
    send(*bus_, [&](std::uint8_t* out) { return sms_adapter_monitor(&flight_->adapter_, &monitor, time, out); });
    if (actionpoints_ > 0) {
        const std::uint16_t sample[4] = {0, static_cast<std::uint16_t>(actionpoints_ - 1), 1, 0};
        bus_->command(SMS_LC_SAMPLE, 0, sample, sizeof sample);
    }
}

void CfsTelemetry::waitForAnswer(int id, double limitS)
{
    answer_id_ = static_cast<std::uint16_t>(id);
    answer_limit_s_ = limitS;
}

void CfsTelemetry::Reset(std::uint64_t)
{
    if (bus_ == nullptr || flight_ == nullptr) {
        throw BasiliskError("cFS link: the messages have no link");
    }
}

void CfsTelemetry::add(Timing which, std::int64_t ns)
{
    const std::lock_guard held(shown_);
    spreads_[which].add(ns);
}

void CfsTelemetry::UpdateState(std::uint64_t currentSimNanos)
{
    CfsBus& bus = *bus_;
    if (!bus.is_open()) {
        return;
    }
    if (!started_) {  // CfsStart has its answers
        started_ = true;
        bus.keep_only({flight_->adapter_.table.command_id, answer_id_});
    }
    flight_->hold_outputs();
    const std::int64_t start = monotonic_ns();
    if (bus.origin_ns() != 0) {
        add(SendLate, start - bus.origin_ns() - static_cast<std::int64_t>(currentSimNanos));
    }
    const sms_cfs_time time = bus.time_at(currentSimNanos);
    CfsBus::Bytes message;
    for (Data& data : messages_) {
        if (currentSimNanos < data.due_ns || *data.written == 0) {
            continue;
        }
        data.due_ns = currentSimNanos + data.interval_ns;
        message.resize(SMS_CFS_TELEMETRY_HEADER + data.octets);
        std::memcpy(message.data() + SMS_CFS_TELEMETRY_HEADER, data.payload, data.octets);
        sms_cfs_telemetry_header(message.data(), data.id, bus.next_count(data.id), time, message.size());
        bus.send(message);
    }
    sms_adapter& adapter = flight_->adapter_;
    if (flight_->modes_ != nullptr && flight_->modes_->active != last_mode_) {
        last_mode_ = flight_->modes_->active;
        adapter.mode = static_cast<std::uint16_t>(last_mode_);
        char text[40];
        std::snprintf(text, sizeof text, "mode %d is in force", last_mode_);
        send(bus, [&](std::uint8_t* out) { return sms_adapter_event(&adapter, SMS_INFORMATION, text, time, out); });
    }
    if (monitor_ns_ != 0 && currentSimNanos >= monitor_due_ns_) {
        monitor_due_ns_ = currentSimNanos + monitor_ns_;
        send_monitor(time);
    }
    if (currentSimNanos >= housekeeping_due_ns_) {
        housekeeping_due_ns_ = currentSimNanos + housekeeping_ns_;
        send(bus, [&](std::uint8_t* out) { return sms_adapter_housekeeping(&adapter, heartbeat_++, time, out); });
    }
    if (start - asked_ns_ >= kSecond) {  // each second of real time: is cFS there, and what does its clock show
        asked_ns_ = start;
        bus.ask_time();
    }
    const std::int64_t sent = monotonic_ns();
    add(TimeInModule, sent - start);
    if (answer_id_ != 0) {
        const auto limit = static_cast<std::int64_t>(answer_limit_s_ * 1e9);
        const sms::link::Arrival answer = bus.wait_for(answer_id_, sent + limit, currentSimNanos, true);
        if (answer.data.empty()) {
            const std::lock_guard held(shown_);
            ++late_answers_;
        } else {
            add(RoundTrip, answer.at_ns - start);
        }
    }
}

std::vector<double> CfsTelemetry::spread(int which) const
{
    const std::lock_guard held(shown_);
    return shown(spreads_.at(static_cast<std::size_t>(which)));
}

std::uint64_t CfsTelemetry::lateAnswers() const
{
    const std::lock_guard held(shown_);
    return late_answers_;
}
