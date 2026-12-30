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
/// The controllers of a formation with a law that commands a force, and with
/// relative orbital elements: `engine/formation_control.py` and
/// `engine/roe_formation.py` say how they work and why.

#pragma once

#include "stationKeeping.h"

#include "architecture/msgPayloadDefC/VehicleConfigMsgPayload.h"

/// @brief Gives the force that a formation law of Basilisk asks for to the follower's thruster.
class FormationBridge : public FollowerController {
  public:
    FormationBridge() = default;
    ~FormationBridge() override = default;

    /// @brief The angles [rad] to hold, one after the other.
    /// @param targets [rad]
    /// @param interval [s] of each
    void setSchedule(const std::vector<double>& targets, double interval);
    /// @brief Called when the law gets another target.
    /// @param angle [rad]
    virtual void retarget(double angle);

    /// @brief No thrust and no history.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<CmdForceInertialMsgPayload> forceInMsg; //!< what the law asks for
    Message<VehicleConfigMsgPayload> vehicleOutMsg;     //!< the follower's mass, for the law
    double aNom = 0.0;                                  //!< [m]
    double smoothingWindowS = 0.0;                      //!< [s] one orbit
    double lastRelativeSmaM = 0.0;                      //!< [m] the mean over an orbit

#ifndef SWIG
  private:
    void aim(double angle);
    void keep(double t, double error, double relative);

    sms::steps::Schedule schedule_;
    std::optional<double> target_; // [rad] that the law has
    sms::steps::Vector direction_{};
    sms::steps::Window errors_, relatives_;
    bool fired_ = false;          // since the last record
    double peakCommand_ = 0.0;    // [N] since the last record
    double peakApplied_ = 0.0;    // [N] since the last record
#endif
};

/// @brief Holds the follower's six relative orbital elements, by burns that
/// Python plans now and then, or by Basilisk's law of the mean elements.
///
/// Its states: 0 holding, 1 planned, 2 and 3 a burn in and out of the plane,
/// 4 drifting, 5 the continuous law fires.
class RoeFormation : public FollowerController {
  public:
    RoeFormation() = default;
    ~RoeFormation() override = default;

    /// @brief The targets, one after the other.
    /// @param starts [s] of each
    /// @param targets [m] six for each
    void setTargets(const std::vector<double>& starts, const std::vector<double>& targets);
    /// @brief The burns that `plan` has made, instead of the ones that wait.
    /// @param centres [s] the time of the middle of each
    /// @param deltaVs [m/s] three for each: radial, along the track, across it
    /// @param inPlane whether it is one in the orbit's plane
    void setBurns(const std::vector<double>& centres, const std::vector<double>& deltaVs, const std::vector<int>& inPlane);

    /// @brief Called when the next burns are to be planned.
    /// @param t [s] the time
    /// @param latitude [rad] the follower's argument of latitude
    /// @param meanMotion [rad/s] the chief's
    /// @param whole [kg] the follower's mass
    virtual void plan(double t, double latitude, double meanMotion, double whole);
    /// @brief Called when the continuous law gets its target again.
    virtual void retarget();

    std::vector<double> chiefElements() const { return chief_; }   //!< mean a, e, i, node, periapsis, anomaly
    std::vector<double> relativeElements() const { return now_; }  //!< [-] measured in this step
    std::vector<double> target() const { return target_; }         //!< [-] in this step
    std::vector<int> sunlit() const { return sunlit_; }            //!< each 5 degrees of the last orbit
    std::vector<double> dragTimes() const { return dragTimes_; }   //!< [s] of the samples
    std::vector<double> dragValues() const { return dragValues_; } //!< [-] relative semi-major axis
    std::vector<int> dragSegments() const { return dragParts_; }   //!< the stretch without a burn of each

    /// @brief No thrust and no plan.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<CmdForceInertialMsgPayload> forceInMsg; //!< what the continuous law asks for
    double req = 0.0;                                   //!< [m]
    double j2 = 0.0;                                    //!< [-]
    bool impulsive = true;                              //!< burns, not the continuous law
    bool estimateDrag = false;                          //!< keeps the samples of the drag's estimate
    double dragWindowS = 0.0;                           //!< [s] of the samples
    double dragJumpM = 0.0;                             //!< [m] a larger one between two samples is a burn
    double targetRefreshS = 0.0;                        //!< [s] between two targets of the continuous law
    double holdingCheckFraction = 1.0;                  //!< [-] of an orbit, while drifting
    int eclipseRetries = 1;                             //!< orbits that a burn waits for light
    double nextDecisionS = 0.0;                         //!< [s]
    bool drifting = false;                              //!< a drift to the target's longitude is on
    double dragEstimate = 0.0;                          //!< [1/s] of the relative semi-major axis; NaN: none
    double dragRate = 0.0;                              //!< [1/s] that the plan counts with
    double firstSemiMajorAxis = 0.0;                    //!< [m] of the chief at the first sample
    double firstMeanMotion = 0.0;                       //!< [rad/s] at the first sample

#ifndef SWIG
  private:
    struct Burn {
        double centre; // [s]
        sms::steps::Vector deltaV; // [m/s]
        bool inPlane;
        double left; // [m/s]
        int tries;
    };
    void keep(double t, double separation);
    void note(int what);
    void sample(double t, double value, double semiMajorAxis, double meanMotion);
    double fire(const sms::steps::Vector& direction, double wanted, double deltaV, double whole, double step, bool inSun,
                double latitude, double speed, double meanMotion);
    double burns(double t, double step, const sms::steps::Vector& r, const sms::steps::Vector& v, double latitude,
                 double meanMotion, double whole, bool inSun);
    double follow(double t, double step, double speed, double latitude, double meanMotion, double whole, bool inSun,
                  bool changed);

    std::vector<double> starts_;           // [s]
    std::vector<double> targets_;          // [m]
    std::optional<std::size_t> index_;     // of the target in use
    std::vector<double> chief_, now_, target_;
    std::vector<double> scaled_, error_;   // [m] now_, and its distance from the target
    std::vector<int> sunlit_ = std::vector<int>(72, 1);
    std::vector<double> dragTimes_, dragValues_;
    std::vector<int> dragParts_;
    double dragJump_ = 0.0; // [-]
    std::vector<Burn> waiting_;
    std::optional<Burn> firing_;
    std::optional<double> refreshed_; // [s]
    sms::steps::Vector direction_{};
    bool thrustBefore_ = false;
    int logged_ = 0;           // the most telling state since the last record
    double peakCommand_ = 0.0; // [N] since the last record
    double peakApplied_ = 0.0; // [N] since the last record
#endif
};
