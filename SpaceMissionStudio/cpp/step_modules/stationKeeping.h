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
/// The controllers that hold an orbit's altitude and the distance between two
/// spacecraft, and a thrust that never ends: `engine/orbit_maintenance.py`
/// says how they work and why.

#pragma once

#include "orbitControl.h"

/// @brief Fires along the velocity when the altitude's mean over an orbit is too low.
class StationKeeping : public OrbitController {
  public:
    StationKeeping() = default;
    ~StationKeeping() override = default;

    /// @brief The chief's station keeping, which a follower mirrors.
    void setReference(StationKeeping* reference) { reference_ = reference; }

    /// @brief Called in a debug run, when a reboost starts or ends.
    /// @param t [s] the time
    /// @param altitude [m] the mean over an orbit
    virtual void decided(double t, double altitude);
    /// @brief Called in a debug run, when a reboost stops in the shadow or goes on.
    /// @param t [s] the time
    /// @param illumination [-] the light
    /// @param inSun whether it is enough to fire
    virtual void held(double t, double illumination, bool inSun);

    /// @brief No thrust and no history.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg; //!< the spacecraft's state
    OnTimeThruster thruster;                      //!< the spacecraft's one thruster
    double mu = 0.0;                              //!< [m^3/s^2]
    double nominalAlt = 0.0;                      //!< [m]
    double deadband = 0.0;                        //!< [m]
    double rPlanet = 0.0;                         //!< [m]
    double smoothingWindowS = 0.0;                //!< [s] one orbit
    bool formationFollower = false;               //!< mirrors its chief
    bool burnOn = false;                          //!< a reboost is on

#ifndef SWIG
  private:
    bool followerBurns(double altitude, bool full);
    void keep(double t, double altitude, double smooth);

    StationKeeping* reference_ = nullptr;
    bool floorBurn_ = false; // to a follower's lowest altitude, not a mirrored one
    bool burnWasOn_ = false;
    bool burned_ = false; // since the last record
    std::optional<bool> sunBefore_;
    std::optional<double> smooth_; // [m]
    std::optional<double> start_;  // [s] of the history
    sms::steps::Window altitudes_;
#endif
};

#ifndef SWIG
namespace sms::steps {

/// @brief `engine/constellation.SeparationSchedule`: one angle after the other, then the last one.
struct Schedule {
    std::vector<double> targets; // [rad]
    double interval = 0.0;       // [s] of each

    double at(double t) const;
};

} // namespace sms::steps
#endif

/// @brief A controller of a spacecraft that follows another one, through the
/// thruster and the propellant of the follower's own station keeping.
class FollowerController : public OrbitController {
  public:
    FollowerController() = default;
    ~FollowerController() override = default;

    /// @brief The follower's station keeping.
    void setStation(StationKeeping* station) { station_ = station; }

    ReadFunctor<SCStatesMsgPayload> scStateInMsgA; //!< the chief's state
    ReadFunctor<SCStatesMsgPayload> scStateInMsgB; //!< the follower's state
    double mu = 0.0;                               //!< [m^3/s^2]
    int state = 0;                                 //!< what it does, as its log says

#ifndef SWIG
  protected:
    /// Whether the station keeping has the thruster.
    bool heldByStation() const { return station_->burnOn || station_->thruster.ownedBy(station_); }
    void pushFollower(const sms::steps::Vector& force, uint64_t now);

    StationKeeping* station_ = nullptr;
#endif
};

/// @brief Holds the angle between two spacecraft in one plane: a burn, a drift, a burn back.
/// Its states: 0 idle, 1 burn, 2 drift, 3 burn back.
class PhasingKeeping : public FollowerController {
  public:
    PhasingKeeping() = default;
    ~PhasingKeeping() override = default;

    /// @brief The angles [rad] to hold, one after the other.
    /// @param targets [rad]
    /// @param interval [s] of each
    void setSchedule(const std::vector<double>& targets, double interval);

    /// @brief Called in a debug run, when the state changes.
    virtual void decided(double t, int before, bool suspendedBefore, double error, double relative, bool settled);
    /// @brief Called when the corrections have not helped and stop.
    /// @param cycles how many in a row
    /// @param first [rad] the error at the start of the last one
    /// @param last [rad] the error now
    virtual void suspended(int cycles, double first, double last);

    /// @brief No thrust and no history.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    double aNom = 0.0;                             //!< [m]
    double toleranceFraction = 0.0;                //!< [-] of the target
    double restoreToleranceFraction = 0.0;         //!< [-] of the target
    double correctionWindowS = 0.0;                //!< [s]
    double maxDriftS = 0.0;                        //!< [s]
    double maxDeltaA = 0.0;                        //!< [m]
    double relativeSmaTrimM = 0.0;                 //!< [m]
    double smoothingWindowS = 0.0;                 //!< [s] one orbit
    int maxNonConvergentCycles = 0;                //!< corrections that do not help, in a row
    bool suspendedDueToNonConvergence = false;     //!< the corrections have stopped
    double activeTarget = 0.0;                     //!< [rad] of the correction in progress
    double plannedDeltaA = 0.0;                    //!< [m] of the correction in progress
    double lastRelativeSmaM = 0.0;                 //!< [m] the mean over an orbit

#ifndef SWIG
  private:
    double shortestDeltaA();
    void startBurn(double deltaA);
    bool burnComplete();
    void keep(double t, double error, double relative);

    sms::steps::Schedule schedule_;
    double targetDv_ = 0.0;       // [m/s]
    double doneDv_ = 0.0;         // [m/s]
    double secondDv_ = 0.0;       // [m/s] of a trim in two firings
    double sign_ = 1.0;
    double driftSign_ = 1.0;
    double driftStart_ = 0.0; // [s]
    double firstError_ = 0.0; // [rad]
    double lastTarget_ = 0.0; // [rad]
    int cycles_ = 0;
    bool trimOnly_ = false;
    std::optional<double> start_; // [s] of the history
    std::optional<double> quiet_; // [s] since the last thrust
    sms::steps::Window errors_, relatives_;
#endif
};

/// @brief A constant thrust in a direction of the orbit's frame.
class ConstantThrust : public OrbitController {
  public:
    ConstantThrust() = default;
    ~ConstantThrust() override = default;

    /// @brief The direction, a unit vector in the frame.
    void setDirection(const std::vector<double>& direction);

    /// @brief No thrust.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg; //!< the spacecraft's state
    bool alongVelocity = true;                    //!< the frame is VNB, not RTN

#ifndef SWIG
  private:
    void keep(double t);
    sms::steps::Vector direction_{};
#endif
};
