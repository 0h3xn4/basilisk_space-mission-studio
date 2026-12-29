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

/// A flight software program in a run: each step the inputs go to it and its
/// answer to the actuators (docs/developer/sil.md, SIL_CONTRACT.md).
#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"

#include "portTelemetry.h"
#include "program_link.hpp"

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

/// @brief The octets between the run and the program. Python makes the handshake with it, then the exchange has it.
///
/// Each limit is in seconds; one below 0 is none.
class SilStream {
  public:
    /// @brief What a call has done.
    enum Result { Done, TimedOut, Closed };

    SilStream();
    ~SilStream();
    SilStream(const SilStream&) = delete;
    SilStream& operator=(const SilStream&) = delete;

    /// @brief Takes over a connected socket.
    /// @param handle its descriptor, on Windows its SOCKET
    void openSocket(std::int64_t handle);
    /// @brief Takes over two pipes.
    /// @param from the descriptor to read from, on Windows a HANDLE
    /// @param to the one to write to
    void openPipes(std::int64_t from, std::int64_t to);
    /// @brief Ends the link; twice is harmless.
    void close();

    /// @brief Sends octets.
    /// @param octets as hexadecimal digits
    /// @param limitS how long the program may neither take nor send anything [s]
    /// @return the number of a Result
    int send(const std::string& octets, double limitS);
    /// @brief Waits until so many octets are there for take().
    /// @param octets how many
    /// @param limitS how long at most [s]
    /// @return the number of a Result
    int waitFor(std::uint32_t octets, double limitS);
    /// @brief The first octets that have arrived, which are then gone.
    /// @param octets how many; they must be there
    /// @return them, as hexadecimal digits
    std::string take(std::uint32_t octets);
    /// @brief Why the link is closed.
    /// @return a text for a person
    std::string problem() const;

  private:
    friend class SilExchange;
    struct Parts;
    std::unique_ptr<Parts> parts_;
};

/// @brief After the last flight software module: one step of the program for each of its periods.
///
/// Everything that depends on the moment when it runs is here: the pace, the
/// exchange, its time limits and what it took (decision NP-1). What it does is
/// that of `sil/bridge.py`, which runs where this extension is missing.
/// Set it up before the first step, and read it between two steps.
class SilExchange : public SysModel {
  public:
    SilExchange();
    ~SilExchange() override;

    /// @brief The session after its handshake.
    /// @param stream the link; it must live longer than this module
    /// @param version the version of the contract that the program speaks
    /// @param sequence the number of the next frame
    /// @param stepS how long the program may say nothing [s]; below 0: no limit
    /// @param deadlineS an answer later than this is a dropped step [s]; below 0: none
    void setSession(SilStream* stream, int version, std::uint32_t sequence, double stepS, double deadlineS);
    /// @brief Steps of the simulation in one step of the program.
    /// @param steps 1 or more
    void setHoldSteps(int steps);
    /// @brief The next input port.
    /// @param name its name
    /// @param payload where its data are
    /// @param octets their size
    void addInput(const std::string& name, std::uint64_t payload, std::uint32_t octets);
    /// @brief The next output port, after all input ports and before the telemetry. The module of the simulation has just written it.
    /// @param name its name
    /// @param payload where its data are
    /// @param octets their size
    /// @param header where the header of the message is
    /// @param writer the number of the module that writes it
    void addOutput(const std::string& name, std::uint64_t payload, std::uint32_t octets, std::uint64_t header, std::int64_t writer);
    /// @brief The next telemetry port, after all output ports: compared, and not used in the run.
    /// @param name its name
    /// @param payload where its data are
    /// @param octets their size
    void addTelemetry(const std::string& name, std::uint64_t payload, std::uint32_t octets);
    /// @brief Numbers of the output or telemetry port added last, for the comparison.
    /// @param offset where the first one is
    /// @param count how many there are
    /// @param type NumPy's short name of their type, such as "f8"
    void addNumbers(std::uint32_t offset, std::uint32_t count, const std::string& type);
    /// @brief Which steps keep a sample of their residuals.
    /// @param every one of so many
    /// @param most how many samples at most
    void setSamples(std::uint64_t every, std::uint64_t most);
    /// @brief The run fails at the first residual over a limit.
    /// @param limit in the unit of the number
    void setStopAbove(double limit);
    /// @brief The pace of the run on the clock of the computer.
    /// @param factor 1: real time
    void setPace(double factor);
    /// @brief The next command of the scenario, in the order of their times.
    /// @param dueNs it goes before the first step at or after this time [ns]
    /// @param name its name
    /// @param numbers its arguments
    void addCommand(std::uint64_t dueNs, const std::string& name, const std::vector<double>& numbers);
    /// @brief The next fault at the boundary (sil/faults.py).
    /// @param kind its kind there
    /// @param startS its start [s]
    /// @param endS its end [s]; infinite: none
    /// @param value a bias in the unit of the number
    /// @param delaySteps steps of a delay
    void addFault(const std::string& kind, double startS, double endS, double value, int delaySteps);
    /// @brief What the fault added last acts on.
    /// @param port the number of the input port, or of the output port for a stuck command
    /// @param offsets where the numbers are; none: the whole port
    /// @param type NumPy's short name of their type
    void setFaultTarget(int port, const std::vector<int>& offsets, const std::string& type);
    /// @brief The noise of the fault added last.
    /// @param values one for each number and step, in their order
    void setFaultNoise(const std::vector<double>& values);
    /// @brief Adds the records of the run to its trace files, whose headers are written.
    /// @param inputs the file of the inputs, in UTF-8
    /// @param outputs the file of the answers
    /// @param reference the file of the modules' values
    void setTraces(const std::string& inputs, const std::string& outputs, const std::string& reference);
    /// @brief Writes what is left into the trace files and closes them.
    void closeTraces();
    /// @brief Keeps numbers of one port at each step.
    /// @param ofInputs whether it is an input port, else one of the modules' output and telemetry ports
    /// @param port its number
    /// @param offsets where the numbers are
    /// @param types NumPy's short names of their types, one after the other with a space between
    void setKept(bool ofInputs, int port, const std::vector<int>& offsets, const std::string& types);
    /// @brief Packets of the ports for ground software.
    /// @param packets makes and sends them; it must live longer than this module
    /// @param offsets where the payload of each port goes in its buffer
    void setPackets(PortTelemetry* packets, const std::vector<int>& offsets);
    /// @brief Commands from outside the run; it must live longer than this module.
    /// @param link gives the commands and gets the events
    void setProgramLink(ProgramLink* link);

    /// @brief Where the program's first RESET gets the next input port from.
    /// @param payload where its data are
    /// @param header where the header of the message is
    void addResetInput(std::uint64_t payload, std::uint64_t header);
    /// @brief Keeps the inputs for the first RESET, once all modules have reset (SilResetTap).
    /// @param timeNs the time of the reset in ns
    void tapReset(std::uint64_t timeNs);
    /// @brief The program starts again at the next step.
    void resetProgram() { reset_wanted_ = true; }

    /// @brief One step, or between two of them the last answer again.
    /// @param currentSimNanos the time in ns
    void UpdateState(std::uint64_t currentSimNanos) override;
    /// @brief Ends a wait that has no time limit, from any thread.
    void stop();

    /// @brief Why the run failed.
    /// @return a text for a person; "" while it has not
    std::string failure() const;
    /// @brief Whether it failed because the link closed.
    /// @return the answer
    bool linkClosed() const;
    /// @brief Whether the run failed because the program or the simulation broke the contract.
    /// @return the answer
    bool contractBroken() const;
    /// @brief The number of the next frame.
    /// @return the number
    std::uint32_t sequence() const;
    /// @brief The kind of the frame sent last.
    /// @return 0: none, 1: RESET, 2: STEP
    int lastSent() const;
    /// @brief The time of the frame sent last.
    /// @return in ns
    std::uint64_t lastTime() const;
    /// @brief An input of the frame sent last.
    /// @param port its number
    /// @return its octets as hexadecimal digits; "-" when it was not written
    std::string lastInput(int port) const;

    /// @brief Counters of the run.
    enum Counter { StepsSent, StepsCompared, StepsDropped, LateReplies, PaceSteps, PaceLate, EventsLeftOut, CommandCount, EventCount, ResetsAgain };
    /// @brief One of the counters.
    /// @param which the number of a Counter
    /// @return its value
    std::uint64_t counter(int which) const;
    /// @brief The largest delay after the pace.
    /// @return in s
    double paceLag() const;
    /// @brief The steps in which a fault acted.
    /// @param fault its number
    /// @return how many
    std::uint64_t faultSteps(int fault) const;

    /// @brief Lists of the run, for series().
    enum Series { DroppedTimes, RoundTrips, Executions, SampleTimes, KeptTimes, Kept, Worst };
    /// @brief One of the lists: times in s, round trips, execution times and kept times in ns.
    ///
    /// Worst has the largest residual, its port, its number, its time [s], the time of the last step [s], and the largest
    /// residual of that step with its port and number.
    /// @param which the number of a Series
    /// @param from where to start
    /// @return the values from there on
    std::vector<double> series(int which, std::uint64_t from) const;

    /// @brief What the comparison keeps of each number of a port.
    enum Sum { Largest, TimeOfLargest, LargestReference, SumOfSquares, Steps, Missing, Samples, Values };
    /// @brief One of these.
    /// @param port the number of the output or telemetry port
    /// @param which the number of a Sum
    /// @param from where to start
    /// @return one for each number of the port; for samples one row after the other
    std::vector<double> compared(int port, int which, std::uint64_t from) const;

    /// @brief The time of a command that was sent.
    /// @param index its place
    /// @return in ns
    std::uint64_t commandTime(int index) const;
    /// @brief Its name.
    /// @param index its place
    /// @return the name
    std::string commandName(int index) const;
    /// @brief Its arguments.
    /// @param index its place
    /// @return the numbers
    std::vector<double> commandNumbers(int index) const;
    /// @brief Whether the program took it.
    /// @param index its place
    /// @return the answer
    bool commandTaken(int index) const;
    /// @brief What the program said to it.
    /// @param index its place
    /// @return the text as it came
    std::string commandText(int index) const;

    /// @brief The time of an event.
    /// @param index its place
    /// @return in ns
    std::uint64_t eventTime(int index) const;
    /// @brief How serious it is.
    /// @param index its place
    /// @return from 0, debug, to 3, error
    int eventSeverity(int index) const;
    /// @brief Its name.
    /// @param index its place
    /// @return the name
    std::string eventName(int index) const;
    /// @brief Its text.
    /// @param index its place
    /// @return the text as it came
    std::string eventText(int index) const;

  private:
    struct Parts;
    std::unique_ptr<Parts> parts_;
    bool reset_wanted_ = false;
};

/// @brief Last in the task: keeps the inputs of the exchange as they are when each module has reset.
class SilResetTap : public SysModel {
  public:
    /// @brief The exchange that needs them; it must live longer than this module.
    /// @param exchange the module
    void setExchange(SilExchange* exchange) { exchange_ = exchange; }
    /// @brief Acts at the first reset only.
    /// @param currentSimNanos the time in ns
    void Reset(std::uint64_t currentSimNanos) override;

  private:
    SilExchange* exchange_ = nullptr;
};
