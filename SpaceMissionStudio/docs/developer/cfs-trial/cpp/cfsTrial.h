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

// Two Basilisk modules around the link to cFS. Python builds and configures
// them; in a step only this C++ runs.
#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
#include "architecture/msgPayloadDefC/RWAvailabilityMsgPayload.h"

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace sms::cfs {
class Link;
}

/// Last in the step: holds real time, sends the ports and the monitor message, and asks LC to look at it.
class CfsTelemetry : public SysModel {
  public:
    CfsTelemetry();
    ~CfsTelemetry() override;

    /// Opens the sockets on 127.0.0.1; throws when the telemetry port is in use. `copyPort` 0: no second program.
    void open(int commandPort, int telemetryPort, int copyPort);
    /// Subscribes to the messages at TO_LAB, sets the cFS time to `seconds` at the first step, enables the relative
    /// sequence 1 and makes LC active. False: cFS did not answer within `limitS`.
    bool setUpCfs(std::uint32_t seconds, double limitS);
    void close();

    /// A message with the octets at `payload` as they are in memory; `isWritten` is the flag of its header.
    void addPort(int id, std::uint64_t payload, std::uint32_t size, std::uint64_t isWritten);
    /// Subscribes to `id` at TO_LAB (before the run).
    void subscribe(int id);
    /// Waits in each step for the message `id` that cFS sends back, up to `limitS`.
    void waitForAnswer(int id, double limitS);

    void Reset(std::uint64_t currentSimNanos) override;
    void UpdateState(std::uint64_t currentSimNanos) override;

    ReadFunctor<AttGuidMsgPayload> guidInMsg;  ///< for the monitor message

    bool pace = false;         ///< hold real time here, with Python's lock free
    bool sampleLimits = false;  ///< the monitor message, and the sample command of LC after it

    std::uint64_t sent = 0, notSent = 0, answers = 0, late = 0, different = 0;
    std::vector<double> sendLate() const { return sendLate_; }    ///< [ms] of each step after its time on the clock
    std::vector<double> stepTimes() const { return stepTimes_; }  ///< [ms] in this module, without the waits
    std::vector<double> trips() const { return trips_; }          ///< [ms] from a message to its answer
    std::vector<double> monitored() const { return monitored_; }  ///< [deg] the pointing error in each monitor message
    std::string linkState() const;                                ///< "not connected", "connected" or "no answer"
    std::uint64_t wrongLayout() const;                          ///< datagrams that were no cFS message
    std::string lastProblem() const;                            ///< what was wrong with the last of them

  private:
    friend class CfsCommands;
    struct Port {
        std::uint16_t id;
        const std::uint8_t* payload;
        std::uint32_t size;
        const std::int64_t* written;
        std::uint16_t sequence = 0;
    };
    std::unique_ptr<sms::cfs::Link> link_;
    std::vector<Port> ports_;
    std::uint32_t startSeconds_ = 0;
    std::int64_t origin_ = 0;  // [ns] monotonic, at simulation time 0
    std::uint16_t answerId_ = 0, monitorSequence_ = 0;
    double answerLimitS_ = 0;
    std::vector<double> sendLate_, stepTimes_, trips_, monitored_;
};

/// First in the step: the flight software side of the commands from the Software Bus.
class CfsCommands : public SysModel {
  public:
    void connect(CfsTelemetry* telemetry) { telemetry_ = telemetry; }
    void Reset(std::uint64_t currentSimNanos) override;
    void UpdateState(std::uint64_t currentSimNanos) override;

    /// Each command: "<simulation time [s]> <function code> <value>", or why it was refused.
    std::string taken() const { return taken_; }

    /// Which wheels the flight software may use: function code 2 switches the wheel `value` off.
    Message<RWAvailabilityMsgPayload> rwAvailOutMsg;

  private:
    CfsTelemetry* telemetry_ = nullptr;
    std::string taken_;
    RWAvailabilityMsgPayload wheels_{};
};
