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
/// The attitude reference of a list of pointings that change with the time and
/// with events: `engine/attitude_timeline.py` says how it works.

#pragma once

#include "loggedModule.h"
#include "rotations.hpp"

#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AccessMsgPayload.h"
#include "architecture/msgPayloadDefC/AttRefMsgPayload.h"
#include "architecture/msgPayloadDefC/EclipseMsgPayload.h"
#include "architecture/msgPayloadDefC/NavAttMsgPayload.h"
#include "architecture/msgPayloadDefC/NavTransMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

/// @brief `engine/attitude_timeline.AttitudeTimelineReference`.
class AttitudeTimeline : public LoggedModule {
  public:
    AttitudeTimeline() = default;
    ~AttitudeTimeline() override = default;

    /// @brief Room for the inputs, whose readers the module's vectors have.
    void setInputs(int bodies, int spacecraft, int stations, int passes);
    /// @brief The position [m] of a station in the central body's frame.
    void setStation(int station, const std::vector<double>& position);
    /// @brief Takes all entries away.
    void clearEntries() { entries_.clear(); }
    /// @brief Adds an entry of the list. Its first target and then its second one must follow.
    /// @param start what puts it in force: `time`, or an event
    /// @param time [s] of the start `time`
    /// @param pass the pass whose start or end counts
    /// @param primary the body axis for the first target
    /// @param secondary the body axis for the second one
    void addEntry(const std::string& start, double time, int pass, const std::vector<double>& primary,
                  const std::vector<double>& secondary);
    /// @brief Adds a target to the last entry.
    /// @param kind what it is
    /// @param index of a body, a spacecraft or a station
    /// @param direction in the inertial frame, for the kind `inertial`
    void addTarget(const std::string& kind, int index, const std::vector<double>& direction);

    /// @brief No entry is in force.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The reference of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<NavTransMsgPayload> transInMsg;                         //!< the spacecraft's navigated orbit
    ReadFunctor<NavAttMsgPayload> attInMsg;                             //!< its attitude, for the errors in the log
    ReadFunctor<SpicePlanetStateMsgPayload> centralInMsg;               //!< the central body, if linked
    ReadFunctor<SpicePlanetStateMsgPayload> sunInMsg;                   //!< the Sun, if it counts
    ReadFunctor<EclipseMsgPayload> eclipseInMsg;                        //!< the light, if it counts
    std::vector<ReadFunctor<SpicePlanetStateMsgPayload>> bodyLinks;     //!< the bodies that are targets
    std::vector<ReadFunctor<SCStatesMsgPayload>> spacecraftLinks;       //!< the spacecraft that are targets
    std::vector<ReadFunctor<AccessMsgPayload>> accessLinks;             //!< the stations whose passes count
    Message<AttRefMsgPayload> attRefOutMsg;                             //!< the reference
    int active = -1;                                                    //!< the entry in force
    double mu = 0.0;                                                    //!< [m^3/s^2] of the central body
    double rateStep = 0.0;       //!< [s] half the span of the difference that gives the rate
    double parallelLimit = 0.0;  //!< [rad] targets closer than this do not fix the second direction
    double eclipseBelow = 0.0;   //!< [-] of the light

#ifndef SWIG
  private:
    using Vector = sms::steps::Vector;
    using Matrix = sms::steps::Matrix;

    struct Target {
        std::string kind;
        std::size_t index;
        Vector direction;
    };
    struct Entry {
        std::string start;
        double time;
        std::size_t pass;
        Vector primary, secondary;
        std::vector<Target> targets;
        bool started = false;
    };
    struct State {
        Vector r, v, central, centralSpeed;
    };
    struct Events {
        bool shadeBegins = false, shadeEnds = false, periapsis = false, apoapsis = false;
        std::vector<bool> passBegins, passEnds;
    };

    State state();
    Events events(const State& now);
    static bool begins(Entry& entry, const Events& events, double t);
    Vector position(const Target& target, double dt, const State& now);
    Vector direction(const Target& target, double dt, const State& now);
    /// The reference's matrix dt from now, and whether its two targets fix it.
    Matrix frame(const Entry& entry, double dt, const State& now, bool& degenerate);
    void keep(double t, const std::optional<Matrix>& reference, bool degenerate);

    std::vector<Entry> entries_;
    std::vector<Vector> stations_;
    std::optional<bool> shaded_;
    std::vector<std::optional<bool>> visible_;
    std::optional<double> radial_;   // [m^2/s] r.v at the last step
    std::optional<Vector> last_;     // the last second direction that counted
#endif
};
