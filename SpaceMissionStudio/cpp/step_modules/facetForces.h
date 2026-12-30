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
/// The pressures on a spacecraft's facets that its other parts shade, and the
/// pressure of the Earth's radiation: `engine/facet_shadowing.py` and
/// `engine/earth_radiation_pressure.py` say how they work.

#pragma once

#include "loggedModule.h"
#include "rotations.hpp"

#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AtmoPropsMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdForceBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/EarthRadiationMsgPayload.h"
#include "architecture/msgPayloadDefC/EclipseMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"
#include "architecture/msgPayloadDefC/WindMsgPayload.h"

#include <cstdint>
#include <vector>

/// @brief A force on the body, for Basilisk's `ExtForceTorque` in two messages.
class BodyForce : public LoggedModule {
  public:
    BodyForce() = default;
    ~BodyForce() override = default;

    /// @brief Takes all facets away.
    void clearFacets() { facets_.clear(); }
    /// @brief Adds a facet.
    /// @param area [m^2]
    /// @param normal a unit vector in the body frame
    /// @param location [m] the center of pressure from the point B
    /// @param coefficients [-] of drag, specular and diffuse reflection
    void addFacet(double area, const std::vector<double>& normal, const std::vector<double>& location,
                  const std::vector<double>& coefficients);
    /// @brief The part of each facet that light or a flow reaches from each direction.
    /// @param directions unit vectors, three numbers each
    /// @param lit for each facet a number for each direction
    /// @param nearest how many directions are mixed for one
    void setTable(const std::vector<double>& directions, const std::vector<double>& lit, int nearest);

    std::vector<double> force() const { return { force_.begin(), force_.end() }; }   //!< [N] of this step
    std::vector<double> torque() const { return { torque_.begin(), torque_.end() }; } //!< [N*m] about the point B

    Message<CmdForceBodyMsgPayload> forceOutMsg;   //!< the force
    Message<CmdTorqueBodyMsgPayload> torqueOutMsg; //!< the torque
    double speedOfLight = 1.0;                     //!< [m/s]

#ifndef SWIG
  protected:
    using Vector = sms::steps::Vector;

    struct Push {
        Vector force{}, torque{};
    };

    bool faceted() const { return !facets_.empty(); }
    std::vector<double> allLit() const { return std::vector<double>(facets_.size(), 1.0); }
    /// The part of each facet that is reached from a direction of any length.
    std::vector<double> lit(const Vector& direction) const;
    /// The push of light of a pressure [N/m^2] from a unit direction.
    Push radiation(const std::vector<double>& lit, const Vector& toward, double pressure) const;
    /// The push of a flow with a speed [m/s] through a density [kg/m^3].
    Push drag(const std::vector<double>& lit, const Vector& speed, double density) const;
    /// The part of the area toward a direction that is shaded.
    double shaded(const std::vector<double>& lit, const Vector& direction) const;
    void apply(const Push& push, uint64_t now);

  private:
    struct Facet {
        double area, drag, specular, diffuse;
        Vector normal, location;
    };

    std::vector<Facet> facets_;
    std::vector<Vector> directions_;
    std::vector<double> table_;
    std::size_t nearest_ = 0;
    Vector force_{}, torque_{};
#endif
};

/// @brief `engine/facet_shadowing.ShadowedFacetForce`.
class ShadowedFacets : public BodyForce {
  public:
    ShadowedFacets() = default;
    ~ShadowedFacets() override = default;

    /// @brief No force.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The force of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;        //!< the spacecraft
    ReadFunctor<SpicePlanetStateMsgPayload> sunInMsg;    //!< the Sun
    ReadFunctor<EclipseMsgPayload> sunEclipseInMsg;      //!< its light, if linked
    ReadFunctor<AtmoPropsMsgPayload> atmoDensInMsg;      //!< the air
    ReadFunctor<WindMsgPayload> windVelInMsg;            //!< its motion, if linked
    bool solar = false;                                  //!< the Sun's pressure; otherwise the drag
    double solarFlux = 0.0;                              //!< [W/m^2] at one astronomical unit
    double astronomicalUnit = 1.0;                       //!< [m]
};

/// @brief `engine/earth_radiation_pressure.EarthRadiationForce`. Python hears of the start only, to read the area.
class EarthRadiationPush : public BodyForce {
  public:
    EarthRadiationPush() = default;
    ~EarthRadiationPush() override = default;

    /// @brief No force.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The force of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    /// @brief Called at the reset, for the area and its coefficient.
    virtual void starting();

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;              //!< the spacecraft
    ReadFunctor<SpicePlanetStateMsgPayload> planetInMsg;       //!< the Earth
    ReadFunctor<EarthRadiationMsgPayload> earthRadiationInMsg; //!< its light and its heat
    double radiusM = 0.0;                                      //!< [m] the Earth's
    double area = 0.0;                                         //!< [m^2] of a spacecraft without facets
    double coefficientReflection = 0.0;                        //!< [-] its
    bool shading = false;                                      //!< whether the table counts

#ifndef SWIG
  private:
    Push push(double flux, const Vector& direction) const;
#endif
};
