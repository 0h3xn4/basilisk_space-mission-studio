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
/// Navigation about a small body from the landmarks that a camera sees.

#pragma once

#include "rotations.hpp"
#include "sensors.h"

#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/EphemerisMsgPayload.h"
#include "architecture/msgPayloadDefC/LandmarkMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <cstdint>
#include <optional>
#include <vector>

#ifndef SWIG
#include <Eigen/Dense>
#endif

/// @brief The body's and the spacecraft's states from the Sun, as Basilisk's camera takes them.
class CameraStates : public LoggedModule {
  public:
    CameraStates() = default;
    ~CameraStates() override = default;

    /// @brief How the camera is mounted.
    /// @param dcm the nine numbers of the matrix from the body to the camera
    void setMount(const std::vector<double>& dcm) { mount_ = sms::steps::matrixFromPython(dcm); }

    /// @brief The states of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;           //!< the spacecraft from the body's centre
    ReadFunctor<SpicePlanetStateMsgPayload> sunStateInMsg;  //!< the Sun from the body's centre
    ReadFunctor<SpicePlanetStateMsgPayload> bodyStateInMsg; //!< the body's attitude
    Message<EphemerisMsgPayload> ephemerisOutMsg;           //!< the body from the Sun
    Message<SCStatesMsgPayload> scStateOutMsg;              //!< the spacecraft from the Sun
    bool idealPointing = false;                             //!< the camera looks to the body's centre

#ifndef SWIG
  private:
    sms::steps::Matrix mount_{};
#endif
};

/// @brief An extended Kalman filter of the position and the velocity about a body with the gravity of a polyhedron
/// (R. A. Werner and D. J. Scheeres, "Exterior gravitation of a polyhedron", Celestial Mechanics and Dynamical
/// Astronomy 65, 1997).
class LandmarkKalman : public NoisyModule {
  public:
    LandmarkKalman() = default;
    ~LandmarkKalman() override = default;

    /// @brief How the camera is mounted.
    /// @param dcm the nine numbers of the matrix from the body to the camera
    void setMount(const std::vector<double>& dcm) { mount_ = sms::steps::matrixFromPython(dcm); }

    /// @brief The edges of the body's shape.
    /// @param starts three numbers in m for each edge
    /// @param ends three numbers in m for each edge
    /// @param dyads nine numbers for each edge: equation 11 of the paper
    void setEdges(const std::vector<double>& starts, const std::vector<double>& ends, const std::vector<double>& dyads);

    /// @brief The triangles of the body's shape.
    /// @param corners nine numbers in m for each one
    /// @param normals three numbers for each one
    void setFacets(const std::vector<double>& corners, const std::vector<double>& normals);

    /// @brief The landmarks, each with a reader in landmarkInMsgs.
    /// @param positions three numbers in m for each one, in the body's axes
    void setLandmarks(const std::vector<double>& positions);

    /// @brief What the filter starts with.
    /// @param state position in m and velocity in m/s
    /// @param covariance 36 numbers
    void setState(const std::vector<double>& state, const std::vector<double>& covariance);

    /// @brief The next image starts a new propagation.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The propagation to the time of an image, and its update.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> attitudeInMsg;               //!< the spacecraft's attitude
    ReadFunctor<SpicePlanetStateMsgPayload> bodyStateInMsg;      //!< the body's attitude
    std::vector<ReadFunctor<LandmarkMsgPayload>> landmarkInMsgs; //!< what the camera sees of each landmark
    double density = 0.0;                                        //!< [1/s^2] of the body times the constant of gravity
    double spin = 0.0;                                           //!< [rad/s] of the body about its z axis
    double pixelNoise = 0.0;                                     //!< [px] added to the pixels, 1 sigma
    double pixelVariance = 0.0;                                  //!< [px^2] that the filter assumes
    double processNoise = 0.0;                                   //!< [m^2/s^3] of the acceleration
    double focalLength = 0.0;                                    //!< [px]
    double longestStep = 0.0;                                    //!< [s] of the propagation

#ifndef SWIG
  private:
    using State = Eigen::Matrix<double, 6, 1>;
    using Square = Eigen::Matrix<double, 6, 6, Eigen::RowMajor>;
    using Square3 = Eigen::Matrix<double, 3, 3, Eigen::RowMajor>;

    struct Edge {
        Eigen::Vector3d start, end; // [m]
        Square3 dyad;
        double length; // [m]
    };
    struct Facet {
        Eigen::Vector3d a, b, c; // [m]
        Eigen::Vector3d normal;
    };
    struct Rates {
        State state;
        Square transition;
    };

    void gravity(const Eigen::Vector3d& point, Eigen::Vector3d& acceleration, Square3& gradient) const;
    Rates rates(const State& state, const Square& transition, const Square3& attitude) const;
    void propagate(double duration, const Square3& attitude);
    void update(const Square3& body, const Square3& camera);

    std::vector<Edge> edges_;
    std::vector<Facet> facets_;
    std::vector<Eigen::Vector3d> landmarks_;
    sms::steps::Matrix mount_{};
    State state_ = State::Zero();
    Square covariance_ = Square::Zero();
    std::optional<uint64_t> last_; // [ns] the last image
    Square3 lastAttitude_ = Square3::Identity();
#endif
};
