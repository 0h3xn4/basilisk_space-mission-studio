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
/// The 3D View of a run that goes on: its samples and its pace (engine/live_view.py, decision NP-1).

#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"

#include <cstdint>
#include <memory>
#include <vector>

/// @brief The samples of a run until the view takes them, and the pace of the run. For any thread.
class LiveSamples {
  public:
    LiveSamples();
    ~LiveSamples();
    LiveSamples(const LiveSamples&) = delete;
    LiveSamples& operator=(const LiveSamples&) = delete;

    /// @brief Changes the pace, which counts from the next sample on.
    /// @param factor simulated seconds in a real one; 0: as fast as possible
    void setPacing(double factor);
    /// @brief The run was cancelled: no sample waits any more.
    void hurry();

    /// @brief The oldest samples, which are then gone.
    /// @param limit how many at most
    /// @return for each its time in s and then its numbers, one sample after the other
    std::vector<double> take(std::uint64_t limit);
    /// @brief The samples that nobody has taken.
    /// @return how many
    std::uint64_t pending() const;
    /// @brief The samples of the run so far.
    /// @return how many
    std::uint64_t count() const;
    /// @brief How long the run waited for its pace.
    /// @return the time in s
    double waitedS() const;

  private:
    friend class LiveProbe;
    struct Parts;
    std::unique_ptr<Parts> parts_;
};

/// @brief Where the stored data is in the message of a data storage. Basilisk's Python knows no layout of this payload.
/// @param payload the address of a `DataStorageStatusMsgPayload`
/// @return the address of its `storageLevel`, as `LiveProbe::addNumber` takes it
std::uint64_t storageLevelAddress(std::uint64_t payload);

/// @brief Last in the task of a run: copies numbers of its messages into the samples, then keeps the pace.
///
/// It only reads, so no number of the run changes.
class LiveProbe : public SysModel {
  public:
    LiveProbe() = default;
    ~LiveProbe() override = default;

    /// @brief Where the samples go.
    /// @param samples it must live longer than this module
    void setSamples(LiveSamples* samples) { samples_ = samples; }
    /// @brief The next number of a sample.
    /// @param address where it is in the payload of a message or in a module, a double; 0: the run has none, and the sample has `instead`
    /// @param instead the number without a message
    void addNumber(std::uint64_t address, double instead);
    /// @brief When to take a sample.
    /// @param firstNs the first one, in ns
    /// @param everyNs the time from one to the next, in ns; 0: none is taken
    /// @param offsetS the time of the run at the start of this simulation, in s
    void setTimes(std::uint64_t firstNs, std::uint64_t everyNs, double offsetS);

    /// @brief A sample, when it is time for one.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(std::uint64_t CurrentSimNanos) override;

#ifndef SWIG
  private:
    struct Number {
        const double* at;
        double instead;
    };

    LiveSamples* samples_ = nullptr;
    std::vector<Number> numbers_;
    std::uint64_t next_ns_ = 0, every_ns_ = 0;
    double offset_s_ = 0.0;
#endif
};
