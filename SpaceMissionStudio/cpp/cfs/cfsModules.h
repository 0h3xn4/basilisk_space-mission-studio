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

/// The modules of a run with cFS, in the order in which a step has them
/// (docs/cfs/CFS_PLAN.md, section 3.2): CfsStart, Basilisk's simSynch,
/// CfsCommands, the flight software and the models, CfsTelemetry.
#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/RWAvailabilityMsgPayload.h"

#include "cfsBus.h"
#include "device_switch.h"
#include "modeSwitch.h"
#include "program_link.hpp"
#include "silExchange.h"

#include <cstddef>
#include <cstdint>
#include <deque>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#ifndef SWIG
#include "adapter.h"
#include "fine_timer.hpp"
#include "spread.hpp"
#endif

/// @brief In the first step: sets the time of cFS, and starts the clock of the run when cFS shows it.
class CfsStart : public SysModel {
  public:
    /// @brief What the module works on; it must live longer than this module.
    /// @param bus the connection to cFS
    /// @param seconds the time of cFS at the start of the run [s]
    /// @param limitS how long cFS may take to answer; without an answer the run starts then [s]
    /// @param paced whether the run goes at real time; else nothing compares the two clocks
    void configure(CfsBus* bus, std::uint32_t seconds, double limitS, bool paced);
    /// @brief With the time of the run, the app SC starts a sequence of stored commands that it has loaded.
    /// @param number the number of the sequence, from 1; 0: none
    void startSequence(int number) { sequence_ = static_cast<std::uint16_t>(number); }
    /// @brief The run starts just before cFS sends the message `id`, which it sends once a second: the wake-up of the app
    /// SC then comes 0.05 s after each whole second of the run, and its commands are not late by up to a second.
    /// @param id its message ID; TO_LAB must send it
    void startBefore(int id) { beat_id_ = static_cast<std::uint16_t>(id); }
    /// @brief Acts in the first step only.
    /// @param currentSimNanos the time in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// @brief Whether cFS answered, so that its time is that of the run.
    /// @return the answer
    bool timeIsSet() const { return set_; }

  private:
#ifndef SWIG
    bool set_time();
    std::int64_t start_time();
    /// The next answer of cFE TIME that has another counter of commands than `counter`; none came until the deadline: empty.
    sms::link::Arrival time_answer(int counter, std::int64_t until);

    sms::link::FineTimer timer_;  // of the whole run, also for simSynch
#endif

    CfsBus* bus_ = nullptr;
    std::uint32_t seconds_ = 0;
    double limit_s_ = 0.0;
    std::uint16_t sequence_ = 0, beat_id_ = 0;
    bool paced_ = true, started_ = false, set_ = false;
};

/// @brief What the commands from cFS act on in the run, and the adapter that checks them (cpp/cfs/adapter.c).
class CfsFlightSoftware {
  public:
    /// @brief Makes one for a run.
    /// @param commandId the message ID of the commands
    /// @param telemetryId the first message ID of the adapter's own messages
    CfsFlightSoftware(int commandId, int telemetryId);
    CfsFlightSoftware(const CfsFlightSoftware&) = delete;
    CfsFlightSoftware& operator=(const CfsFlightSoftware&) = delete;

    /// @brief The next module of the flight software: RESET calls its reset function. It must live longer than this.
    /// @param module the module
    void addModule(SysModel* module) { modules_.push_back(module); }
    /// @brief The next message that an actuator reads: DISABLE makes it 0.
    /// @param payload where it is
    /// @param octets its size
    void addOutput(std::uint64_t payload, std::uint32_t octets);
    /// @brief Whether DISABLE reaches all actuators; else it is refused.
    /// @param can the answer
    void setCanDisable(bool can) { adapter_.table.can_disable = can ? 1 : 0; }
    /// @brief The next parameter, a 64-bit float.
    /// @param address where it is
    void addParameter(std::uint64_t address);
    /// @brief The switch between the modes of the run; it must live longer than this.
    /// @param modes the switch
    /// @param count how many modes it has
    void setModes(ModeSwitch* modes, int count);
    /// @brief The wheels that SET_WHEEL_AVAILABLE is for.
    /// @param count their number
    void setWheels(int count) { adapter_.table.wheels = static_cast<std::uint16_t>(count); }
    /// @brief The next device of SET_DEVICE_POWER; it must live longer than this.
    /// @param device its messages
    void addDevice(DeviceSwitch* device);
    /// @brief The user's own program that is the flight software: RESET starts it again. It must live longer than this.
    /// @param exchange the exchange with it
    void setProgram(SilExchange* exchange) { program_ = exchange; }
    /// @brief The next command that the program takes; its function code is the next one from 32 on.
    /// @param name its name
    /// @param arguments how many numbers it has
    void addProgramCommand(const std::string& name, int arguments);

    /// @brief The value of a parameter now.
    /// @param number its number
    /// @return the value
    double parameter(int number) const { return *parameters_.at(static_cast<std::size_t>(number)); }
    /// @brief Commands that acted.
    /// @return their number
    std::uint32_t accepted() const { return accepted_; }
    /// @brief Commands that did not act.
    /// @return their number
    std::uint32_t refused() const { return refused_; }

  private:
    friend class CfsCommands;
    friend class CfsTelemetry;
    struct Output {
        void* payload;
        std::uint32_t octets;
    };

    void hold_outputs() const;

    sms_adapter adapter_{};
    std::vector<SysModel*> modules_;
    std::vector<Output> outputs_;
    std::vector<double*> parameters_;
    ModeSwitch* modes_ = nullptr;
    std::vector<DeviceSwitch*> devices_;
    std::vector<bool> device_on_;
    SilExchange* program_ = nullptr;
    std::vector<std::string> program_commands_;
    std::vector<std::uint8_t> program_arguments_;
    std::uint32_t accepted_ = 0, refused_ = 0;  // over the whole run: RESET_COUNTERS leaves them
};

/// @brief Takes the commands that have arrived, before the models of the step.
class CfsCommands : public SysModel, public ProgramLink {
  public:
    /// @brief What the module works on; both must live longer than it.
    /// @param bus the connection to cFS
    /// @param flight what the commands act on
    void configure(CfsBus* bus, CfsFlightSoftware* flight);
    /// @brief Writes the messages as they are without a command.
    /// @param currentSimNanos the time in ns
    void Reset(std::uint64_t currentSimNanos) override;
    /// @brief Takes the commands of this step.
    /// @param currentSimNanos the time in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// @brief The next command for the user's own program.
    /// @param name its name
    /// @param numbers its arguments
    /// @return whether there is one
    bool nextForProgram(std::string& name, std::vector<double>& numbers) override;
    /// @brief The answer of the program goes to cFS.
    /// @param accepted whether it takes the command
    void answerProgram(bool accepted) override;
    /// @brief An event of the program goes to cFS.
    /// @param severity from 0, debug, to 3, error
    /// @param text what it said
    void programEvent(int severity, const std::string& text) override;

    /// @brief How long after their time the steps started, from any thread.
    /// @return how many there are, then in ms: median, 95 %, 99 %, the largest
    std::vector<double> spread() const;
    /// @brief Steps that started more than LateMs after their time.
    /// @return their number
    std::uint64_t lateSteps() const;
    /// @brief Steps that started more than LateMs before their time: the clock of the computer was moved.
    /// @return their number
    std::uint64_t earlySteps() const;
    /// @brief The bound of lateSteps() and earlySteps() [ms].
    static constexpr double LateMs = 1.0;

    Message<RWAvailabilityMsgPayload> rwAvailOutMsg;  //!< which wheels the flight software may use

  private:
#ifndef SWIG
    struct ForProgram {
        std::size_t command;  // its place in program_commands_
        std::vector<double> numbers;
        std::string text;
    };

    void act(const sms_command& command, std::uint64_t currentSimNanos);
    /// The event with the result, and the line for the report.
    void answer(const std::string& what, sms_result result, bool with_event);
    void time_step(std::int64_t now_ns, std::uint64_t currentSimNanos);

    mutable std::mutex shown_;
    sms::cfs::Spread step_late_;
    std::deque<ForProgram> for_program_;
#endif
    std::uint64_t late_steps_ = 0, early_steps_ = 0, now_ns_ = 0;

    CfsBus* bus_ = nullptr;
    CfsFlightSoftware* flight_ = nullptr;
    RWAvailabilityMsgPayload wheels_{};  // all 0: available
};

/// @brief Last in the step: sends what is due to cFS, and waits for an answer where the run asks for one.
class CfsTelemetry : public SysModel {
  public:
    /// @brief How long each of these took, for spread().
    enum Timing { SendLate, TimeInModule, RoundTrip, TimingCount };

    /// @brief What the module works on; both must live longer than it.
    /// @param bus the connection to cFS
    /// @param flight what the commands act on
    void configure(CfsBus* bus, CfsFlightSoftware* flight);
    /// @brief A message with the data at `payload` as they are in memory.
    /// @param id its message ID
    /// @param payload where the data are
    /// @param octets their size
    /// @param written where the flag is that says whether they are written
    /// @param intervalNs simulated time between two of them; 0: one in each step
    void addMessage(int id, std::uint64_t payload, std::uint32_t octets, std::uint64_t written, std::uint64_t intervalNs);
    /// @brief The adapter's housekeeping.
    /// @param intervalNs simulated time between two of them
    void setHousekeeping(std::uint64_t intervalNs) { housekeeping_ns_ = intervalNs; }
    /// @brief What the mode changes look at, for the app LC. The run must have modes.
    /// @param intervalNs simulated time between two of them
    /// @param actionpoints how many actionpoints LC checks after each one, from its first; 0: it is not told to
    void setMonitor(std::uint64_t intervalNs, int actionpoints);
    /// @brief After the messages of a step, waits until cFS sends the message `id`.
    /// @param id its message ID
    /// @param limitS how long at most; then the run goes on and the answer counts as late [s]
    void waitForAnswer(int id, double limitS);

    /// @brief Fails without a connection.
    /// @param currentSimNanos the time in ns
    void Reset(std::uint64_t currentSimNanos) override;
    /// @brief Sends the messages of this step.
    /// @param currentSimNanos the time in ns
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// @brief One of the timings so far, from any thread.
    /// @param which the number of a Timing
    /// @return how many there are, then in ms: median, 95 %, 99 %, the largest
    std::vector<double> spread(int which) const;
    /// @brief Answers that did not come in time.
    /// @return their number
    std::uint64_t lateAnswers() const;

  private:
#ifndef SWIG
    struct Data {
        std::uint16_t id;
        const std::uint8_t* payload;
        std::uint32_t octets;
        const std::int64_t* written;
        std::uint64_t interval_ns, due_ns = 0;
    };

    void add(Timing which, std::int64_t ns);
    void send_monitor(const sms_cfs_time& time);

    std::vector<Data> messages_;
    mutable std::mutex shown_;
    std::array<sms::cfs::Spread, TimingCount> spreads_;
#endif
    CfsBus* bus_ = nullptr;
    CfsFlightSoftware* flight_ = nullptr;
    std::uint64_t housekeeping_ns_ = 1000000000, housekeeping_due_ns_ = 0;
    std::uint64_t monitor_ns_ = 0, monitor_due_ns_ = 0;  // 0: no monitor
    int actionpoints_ = 0;
    std::uint32_t heartbeat_ = 0;
    int last_mode_ = 0;
    std::uint16_t answer_id_ = 0;
    bool started_ = false;
    double answer_limit_s_ = 0.0;
    std::int64_t asked_ns_ = 0;
    std::uint64_t late_answers_ = 0;
};
