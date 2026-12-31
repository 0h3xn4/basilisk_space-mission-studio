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
/// What the orbit controllers share: `engine/orbit_maintenance.py` says how
/// they work and why.

#pragma once

#include "logs.hpp"
#include "numbers.hpp"
#include "rotations.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/CmdForceInertialMsgPayload.h"
#include "architecture/msgPayloadDefC/EclipseMsgPayload.h"
#include "architecture/msgPayloadDefC/SCMassPropsMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "simulation/dynamics/_GeneralModuleFiles/hubEffector.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

/// @brief The on-time of the one thruster that a spacecraft's controllers
/// share: `engine/orbit_maintenance.ThrusterOnTimeModel`.
class OnTimeThruster {
  public:
    /// @brief The start of a new maneuver.
    void reset();
    /// @brief Whether a firing that `owner` started still has time left.
    bool ownedBy(const SysModel* owner) const { return pulseLeftS > 0.0 && owner_ == owner; }
    /// @brief The delta-V [m/s] of one shortest firing.
    double shortestDeltaV(double thrust, double mass) const { return thrust * minOnTimeS / mass; }

    double minOnTimeS = 0.0;          //!< [s] of one firing; 0: an ideal thruster
    bool eccentricityNeutral = false; //!< firings keep the eccentricity
    double gateFactor = 0.0;          //!< [-] of one firing's change of the eccentricity
    double skipFraction = 0.0;        //!< [-] of one shortest firing; a smaller one is left out
    double pulseLeftS = 0.0;          //!< [s] still to fire

#ifndef SWIG
    /// What a controller asks of the thruster in a step.
    struct Order {
        const SysModel* owner;
        bool wanted;
        std::optional<double> deltaV; // [m/s] still needed; none: as long as wanted
        double sign;
        double thrust; // [N]
        double mass;   // [kg]
        double step;   // [s]
        bool inSun;
        double latitude;   // [rad] argument of latitude
        double speed;      // [m/s]
        double meanMotion; // [rad/s]
    };
    /// What it gives.
    struct Firing {
        double thrust = 0.0; // [N] the step's mean
        double extra = 0.0;  // [m/s] more than was asked for, from the shortest firing
        bool tooSmall = false;
    };
    Firing fire(const Order& order);

  private:
    bool startAllowed(const Order& order, double onTime) const;

    const SysModel* owner_ = nullptr;     // of the firing
    const SysModel* maneuver_ = nullptr;  // whose burns eccentricity_ counts
    std::array<double, 2> eccentricity_{}; // [-] its change in this maneuver
#endif
};

/// @brief A controller that pushes the spacecraft with a force and burns its
/// propellant. The force goes to Basilisk's `ExtForceTorque` in a message.
///
/// Python hears of rare events only (a SWIG director): the propellant is used
/// up, or the spacecraft enters or leaves a shadow.
class OrbitController : public SysModel {
  public:
    OrbitController() = default;
    ~OrbitController() override = default;

    /// @brief The hub that loses the propellant.
    void setHub(HubEffector* hub) { hub_ = hub; }
    /// @brief One of the logs, by its name in Python.
    std::vector<double> log(const std::string& name) const;
    /// @brief Where `propellant` is, for the live view.
    /// @return the address, as `LiveProbe::addNumber` takes it
    std::uint64_t propellantAddress() const { return reinterpret_cast<std::uint64_t>(&propellant); }
    /// @brief Where `cumulativeDeltaV` is, for the live view.
    /// @return the address, as `LiveProbe::addNumber` takes it
    std::uint64_t deltaVAddress() const { return reinterpret_cast<std::uint64_t>(&cumulativeDeltaV); }

    /// @brief Called when the light changes, and in the first step.
    /// @param t [s] the time
    /// @param illumination [-] 0: in the umbra, 1: in full light
    /// @param inSun whether the light is enough to fire
    virtual void lightChanged(double t, double illumination, bool inSun);
    /// @brief Called once, when a burn finds no propellant.
    /// @param t [s] the time
    virtual void depleted(double t);

    ReadFunctor<EclipseMsgPayload> eclipseInMsg;       //!< the light, if it counts
    ReadFunctor<SCMassPropsMsgPayload> massInMsg;      //!< the whole spacecraft's mass
    Message<CmdForceInertialMsgPayload> forceOutMsg;   //!< the force on the spacecraft
    double thrustN = 0.0;                              //!< [N]
    double ispS = 1.0;                                 //!< [s]
    double g0 = 9.80665;                               //!< [m/s^2]
    double dryMass = 0.0;                              //!< [kg]
    double propellant = 0.0;                           //!< [kg]
    double sunlitThreshold = 0.99;                     //!< [-] more light than this is enough to fire
    double cumulativeDeltaV = 0.0;                     //!< [m/s]
    double logInterval = 0.0;                          //!< [s] between two records
    bool debugRun = false;                             //!< the reasons of the decisions are kept

#ifndef SWIG
  protected:
    /// The step since the last call [s].
    double stepTo(double t);
    /// Whether there is enough light at time t.
    bool lit(double t);
    double mass() { return massInMsg().massSC; }
    /// Takes the propellant of a step's thrust from the tank and the hub.
    void burn(double& tank, double thrust, double step);
    void push(const sms::steps::Vector& force, uint64_t now);
    bool due(double t) { return thinner_.due(t, logInterval); }
    void record(const char* name, double value) { logs_[name].push_back(value); }
    /// "The propellant is used up", once.
    void runDry(double t);

    std::optional<double> last_;     // [s] of the last step
    std::optional<double> light_;    // [-]
    std::optional<bool> wasLit_;

  private:
    HubEffector* hub_ = nullptr;
    bool dry_ = false;
    sms::steps::LogThinner thinner_;
    std::map<std::string, std::vector<double>, std::less<>> logs_;
#endif
};

#ifndef SWIG
namespace sms::steps {

/// @brief Python's `//`.
double floorDivided(double a, double b);
/// @brief An angle [rad] between -pi and pi.
double wrapped(double angle);

bool finite(const Vector& v);
/// @brief `PhasingKeepingController._argument_of_latitude` [rad].
double argumentOfLatitude(const Vector& r, const Vector& v);
/// @brief The osculating semi-major axis [m].
double semiMajorAxis(const Vector& r, const Vector& v, double mu);

/// @brief The values of the last so many seconds.
class Window {
  public:
    void clear() { *this = {}; }
    bool empty() const { return first_ == times_.size(); }
    std::size_t size() const { return times_.size() - first_; }
    const double* times() const { return times_.data() + first_; }
    const double* values() const { return values_.data() + first_; }
    double newest() const { return values_.back(); }
    /// Adds a value and drops those that are older than `length` [s].
    void add(double t, double value, double length);
    double mean() const { return pairwiseSum(values(), size()) / static_cast<double>(size()); }
    /// The mean of angles, right at +-180 degrees too.
    double circularMean() const;

  private:
    std::vector<double> times_, values_;
    std::size_t first_ = 0;
};

} // namespace sms::steps
#endif
