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
/// The controllers that plan single burns: a geostationary spacecraft's place,
/// an orbit about a libration point, and the finite burns of a mission's
/// sequence. `engine/geo_station_keeping.py`,
/// `engine/libration_station_keeping.py` and `engine/finite_burn_controller.py`
/// say how they work and why.

#pragma once

#include "orbitControl.h"

#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"
#include "simulation/dynamics/_GeneralModuleFiles/dynamicObject.h"

/// @brief Keeps a geostationary spacecraft at its longitude and near the equator.
class GeoStationKeeping : public OrbitController {
  public:
    GeoStationKeeping() = default;
    ~GeoStationKeeping() override = default;

    /// @brief The Earth's numbers for the drift.
    /// @param rotation [rad/s]
    /// @param j22 [-] the harmonic of its triaxiality
    /// @param lambda22 [rad] the longitude of its long axis
    void setEarth(double rotation, double j22, double lambda22);

    /// @brief Called in a debug run, when a burn along the orbit is planned or not needed.
    /// @param t [s] the time
    /// @param error [rad] the fitted longitude error
    /// @param rate [rad/s] its drift
    /// @param deltaV [m/s] planned; 0: none
    virtual void eastWestPlanned(double t, double error, double rate, double deltaV);
    /// @brief Called in a debug run, when a burn along the orbit ends.
    /// @param t [s] the time
    /// @param deltaV [m/s] of the last step
    virtual void eastWestEnded(double t, double deltaV);
    /// @brief Called in a debug run, when a maneuver across the orbit starts or ends.
    /// @param t [s] the time
    /// @param starts whether it starts
    /// @param inclination [rad]
    virtual void northSouth(double t, bool starts, double inclination);

    /// @brief No thrust and no history.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;             //!< the spacecraft's state
    ReadFunctor<SpicePlanetStateMsgPayload> planetStateInMsg; //!< the Earth's turn
    double mu = 0.0;                                          //!< [m^3/s^2]
    double rEquator = 0.0;                                    //!< [m]
    double targetLon = 0.0;                                   //!< [rad]
    double deadband = 0.0;                                    //!< [rad]
    double inclinationMax = 0.0;                              //!< [rad]
    double maxHalfArc = 0.0;                                  //!< [rad] of a burn at a node
    double inclinationResetFraction = 0.0;                    //!< [-] of the largest inclination
    double fitIntervalS = 0.0;                                //!< [s] between two fits
    double driftStopFraction = 0.0;                           //!< [-] of the deadband
    double nsCompletionFraction = 0.0;                        //!< [-] of a burn that ends a maneuver
    int ewManeuvers = 0;                                      //!< along the orbit
    int nsManeuvers = 0;                                      //!< across it

#ifndef SWIG
  private:
    struct Fit {
        double t;     // [s]
        double error; // [rad]
        double rate;  // [rad/s]
    };
    struct NodeBurn {
        sms::steps::Vector node;
        double halfArc; // [rad]
        sms::steps::Vector direction;
        double needed; // [m/s]
        double done;   // [m/s]
    };
    std::optional<Fit> fit(double t) const;
    double planned(const Fit& fit, double semiMajorAxis, double longitude) const;
    sms::steps::Vector acrossOrbit(const sms::steps::Vector& r, const sms::steps::Vector& v,
                                   const sms::steps::Vector& normal, const sms::steps::Vector& pole, double inclination,
                                   double whole, double step);
    void keep(double t, double longitude, double smooth, double inclination, double along, double across);

    double rotation_ = 7.292115e-5; // [rad/s]
    double j22_ = 0.0;
    double lambda22_ = 0.0; // [rad]
    double day_ = 86164.0;  // [s] one turn
    sms::steps::Window errors_;
    std::optional<double> start_; // [s] of the history
    std::optional<Fit> lastFit_;
    double left_ = 0.0; // [m/s] along the orbit
    bool saidNone_ = false;
    bool across_ = false;
    std::optional<NodeBurn> nodeBurn_;
    double alongDv_ = 0.0;  // [m/s] of all burns
    double acrossDv_ = 0.0; // [m/s] of all burns
    bool alongFired_ = false, acrossFired_ = false; // since the last record
#endif
};

/// @brief Holds an orbit about a libration point by burns that Python plans now and then.
class LibrationStationKeeping : public OrbitController {
  public:
    LibrationStationKeeping() = default;
    ~LibrationStationKeeping() override = default;

    /// @brief Called when a burn is to be planned; it may call `startBurn`.
    /// @param t [s] the time
    /// @param position [m] of the spacecraft
    /// @param velocity [m/s] of the spacecraft
    virtual void plan(double t, const std::vector<double>& position, const std::vector<double>& velocity);
    /// @brief Starts a burn.
    /// @param size [m/s]
    /// @param direction a unit vector, inertial
    void startBurn(double size, const std::vector<double>& direction);

    /// @brief No thrust, and the first plan after an interval.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg; //!< the spacecraft's state
    double intervalS = 0.0;                       //!< [s] between two plans

#ifndef SWIG
  private:
    double next_ = 0.0; // [s]
    double left_ = 0.0; // [m/s]
    sms::steps::Vector direction_{};
    bool burned_ = false; // since the last record
#endif
};

/// @brief Flies the finite burns of a mission's sequence, one after the other.
class FiniteBurn : public OrbitController {
  public:
    FiniteBurn() = default;
    ~FiniteBurn() override = default;

    /// @brief The spacecraft, for its state in the integrator.
    void setSpacecraft(DynamicObject* spacecraft, HubEffector* hub);
    /// @brief Ignition, now.
    /// @param t [s] the time
    /// @param deltaV [m/s] of the whole burn
    /// @param frame 0: inertial, 1: VNB, 2: RTN
    /// @param direction a unit vector in the frame
    /// @param step [s] of the dynamics
    /// @param loss [m/s] to gravity
    void ignite(double t, double deltaV, int frame, const std::vector<double>& direction, double step, double loss);
    /// @brief Called in each step of a burn, once the hub has lost the step's
    /// propellant: only the spacecraft itself can take the new mass over.
    /// @param t [s] the time
    virtual void lighter(double t);

    std::vector<double> position() const; //!< [m] in the integrator
    std::vector<double> velocity() const; //!< [m/s] in the integrator
    /// @brief The whole spacecraft's mass [kg] now.
    double massNow();
    /// @brief Where the delta-V of all burns is: it has a number of its own here.
    /// @return the address, as `LiveProbe::addNumber` takes it
    std::uint64_t deltaVAddress() const { return reinterpret_cast<std::uint64_t>(&delta_v_m_s); }

    /// @brief No burn.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;
    /// @brief The thrust of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    double mu = 0.0;               //!< [m^3/s^2]
    bool burning = false;          //!< a burn is on
    double delta_v_m_s = 0.0;      //!< [m/s] of all burns
    double propellant_used_kg = 0.0; //!< [kg] of all burns
    double gravity_loss_m_s = 0.0; //!< [m/s] of all burns

#ifndef SWIG
  private:
    void setStep(double t);
    void stop();
    void keep(double t, bool on, double thrust);

    DynamicObject* spacecraft_ = nullptr;
    HubEffector* hub_ = nullptr;
    double left_ = 0.0; // [m/s]
    int frame_ = 0;
    sms::steps::Vector direction_{};
    double loss_ = 0.0;      // [m/s]
    double step_ = 0.0;      // [s]
    double begun_ = 0.0;     // [s] when the force now set began
    double stepDv_ = 0.0;    // [m/s] of the step being flown
    double stepKg_ = 0.0;    // [kg] of the step being flown
    double booked_ = 0.0;    // [kg] taken from the hub since the spacecraft's last step
    bool wasBurning_ = false;
    std::optional<double> recorded_; // [s]
#endif
};
