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
/// A firmware program in a run: each device period its inputs go to it and its outputs come back (the SIL contract, as in
/// cpp/sil). It also has the faults on the inputs and the record of each step.
#pragma once

#include "silStream.h"

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

/// @brief One run with one firmware program, after the handshake that Python makes (`fil/device_bridge.py`).
///
/// The groups of the interface are lists of numbers: an array has one number for each of its elements. A step of the
/// record has the inputs as the firmware read them, its last outputs, its telemetry, its own time [us], the round trip
/// [us], whether the step was dropped, whether an output was missing, and the numbers of the plant.
class FirmwareLink {
  public:
    FirmwareLink();
    ~FirmwareLink();
    FirmwareLink(const FirmwareLink&) = delete;
    FirmwareLink& operator=(const FirmwareLink&) = delete;

    /// @brief The groups of numbers of an interface.
    enum Group { Config, Inputs, Outputs, Telemetry };
    /// @brief What a fault does to a number of the inputs.
    enum Fault { Off, Stuck, Bias, FlipFloat, FlipUnsigned, FlipSigned };

    /// @brief The session after its handshake.
    /// @param stream the link; it must live longer than this object
    /// @param version the version of the contract that the program speaks
    /// @param sequence the number of the next frame
    /// @param stepS how long the program may say nothing [s]; below 0: no limit
    /// @param deadlineS an answer later than this is a dropped step [s]; below 0: none
    void setSession(SilStream* stream, int version, std::uint32_t sequence, double stepS, double deadlineS);
    /// @brief The next numbers of a group, which must be one after the other in its memory.
    /// @param group the number of a Group
    /// @param type NumPy's short name of their type, such as "f4"
    /// @param count how many
    void addNumbers(int group, const std::string& type, std::uint32_t count);
    /// @brief The inputs go in frames of a bus.
    /// @param kind "can", "uart" or "space_packet"
    /// @param canId the identifier of the CAN frames, with bit 31 for one of 29 bits
    /// @param apid the APID of the space packets
    /// @param sequence the count of the next packet
    void setBus(const std::string& kind, std::uint32_t canId, std::uint32_t apid, std::uint32_t sequence);
    /// @brief The count of the next space packet.
    /// @return the count
    std::uint32_t busSequence() const;
    /// @brief The configuration, which goes with RESET only.
    /// @param values one for each of its numbers
    void setConfig(const std::vector<double>& values);
    /// @brief The outputs until the program gives the first ones.
    /// @param values one for each output
    void setOutputs(const std::vector<double>& values);
    /// @brief A fault on one number of the inputs; several act in their order.
    /// @param what the number of a Fault
    /// @param number which input
    /// @param value the bias, or the bit that flips
    /// @param first the first step with it
    /// @param end the step after the last one
    void addFault(int what, std::uint32_t number, double value, std::uint64_t first, std::uint64_t end);
    /// @brief Records only these numbers of a step. Without this, all.
    /// @param numbers their places in the step
    void keep(const std::vector<int>& numbers);

    /// @brief RESET with the configuration and the inputs of the first step.
    /// @param timeNs the time in ns
    /// @param inputs the values without the faults
    void reset(std::uint64_t timeNs, const std::vector<double>& inputs);
    /// @brief One STEP, and its record.
    /// @param timeNs the time in ns
    /// @param inputs the values without the faults
    void step(std::uint64_t timeNs, const std::vector<double>& inputs);
    /// @brief RESET and all steps of a run in which no output acts on an input.
    /// @param inputs where the values are, one step after the other
    /// @param steps how many steps
    /// @param periodNs the time from one to the next in ns
    void fly(std::uint64_t inputs, std::uint64_t steps, std::uint64_t periodNs);

    /// @brief The outputs of the last step.
    /// @return their octets as hexadecimal digits; "" when it had none
    std::string output() const;
    /// @brief The telemetry of the last step.
    /// @return its octets as hexadecimal digits; "" when it had none
    std::string telemetry() const;
    /// @brief The program's own time in the last step.
    /// @return in ns
    std::uint64_t executionNs() const;
    /// @brief From the STEP to its answer, in the last step.
    /// @return in ns
    double roundTripNs() const;

    /// @brief Counters of the run.
    enum Counter { Begun, Recorded, Dropped, Unwritten, WithOutput, WithTelemetry };
    /// @brief One of them.
    /// @param which the number of a Counter
    /// @return its value
    std::uint64_t counter(int which) const;
    /// @brief The numbers of one step in the record.
    /// @return how many
    std::uint32_t width() const;
    /// @brief Copies the record.
    /// @param to where to: counter(Recorded) times width() numbers of 64 bits
    void copyRecord(std::uint64_t to) const;
    /// @brief The number of the next frame.
    /// @return the number
    std::uint32_t sequence() const;
    /// @brief Why the run failed.
    /// @return a text for a person; "" while it has not
    std::string failure() const;
    /// @brief Whether it failed because the link closed.
    /// @return the answer
    bool linkClosed() const;
    /// @brief Whether the program broke the contract.
    /// @return the answer
    bool contractBroken() const;

#ifndef SWIG
    /// @brief An output, for the plant.
    /// @param number which
    /// @return its last value
    double value(std::size_t number) const;
    /// @brief An input of the last step, for the plant.
    /// @param number which
    /// @return the value as the firmware read it
    double seen(std::size_t number) const;
    /// @brief How many inputs there are.
    /// @return their number
    std::size_t inputs() const;
    /// @brief Adds numbers of the plant to the step recorded last. Each step must have as many.
    /// @param numbers they
    void add(const std::vector<double>& numbers);
#endif

  private:
    struct Parts;
    std::unique_ptr<Parts> parts_;
};
