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
/// Sensors with noise: a GNSS receiver, a fine Sun sensor, star trackers that
/// are blinded, and a camera that sees a planet's disk.

#pragma once

#include "loggedModule.h"
#include "products.hpp"

#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/CameraConfigMsgPayload.h"
#include "architecture/msgPayloadDefC/EclipseMsgPayload.h"
#include "architecture/msgPayloadDefC/NavAttMsgPayload.h"
#include "architecture/msgPayloadDefC/OpNavCirclesMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

/// @brief A module that draws random numbers. They come from NumPy's generator in Python (a SWIG director), some
/// thousand at a time, so a seed gives the numbers that it always gave.
class NoisyModule : public LoggedModule {
  public:
    NoisyModule() = default;
    ~NoisyModule() override = default;

    /// @brief The next numbers with the standard normal distribution.
    /// @param restart whether the generator starts again from its seed
    virtual std::vector<double> normals(bool restart);

#ifndef SWIG
  protected:
    double normal(); // the next number
    template <std::size_t count> std::array<double, count> normalArray()
    {
        std::array<double, count> out;
        for (double& one : out) {
            one = normal();
        }
        return out;
    }
    void restartNoise();

  private:
    std::vector<double> numbers_;
    std::size_t next_ = 0;
    bool restart_ = true;
#endif
};

/// @brief A GNSS receiver: position and velocity with noise while it has a fix.
class GnssReceiver : public NoisyModule {
  public:
    GnssReceiver() = default;
    ~GnssReceiver() override = default;

    /// @brief The antenna's direction in the body's axes; without a call the antenna points up.
    /// @param direction a unit vector
    void setAntenna(const std::vector<double>& direction);

    /// @brief Starts without a fix.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The fix of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg; //!< the spacecraft from the Earth's centre
    double positionNoise = 0.0;                   //!< [m] on each axis, 1 sigma
    double velocityNoise = 0.0;                   //!< [m/s] on each axis, 1 sigma
    double interval = 1.0;                        //!< [s] between two fixes
    double maxAltitude = -1.0;                    //!< [m] of a fix; below 0: any
    double maxZenithAngle = 0.0;                  //!< [rad] of the antenna from the zenith
    double earthRadius = 0.0;                     //!< [m] of the altitude

#ifndef SWIG
  private:
    bool hasFix(const SCStatesMsgPayload& state) const;

    std::optional<sms::steps::Vector> antenna_;
    std::optional<double> next_; // [s]
    sms::steps::Vector position_{}, velocity_{};
    double valid_ = 0.0;
#endif
};

/// @brief A fine Sun sensor: two angles with noise and steps while the Sun is in its field of view.
class FineSunSensor : public NoisyModule {
  public:
    FineSunSensor() = default;
    ~FineSunSensor() override = default;

    /// @brief The sensor's axes in the body's axes.
    /// @param axes the nine numbers of x, y and the direction that it looks to
    void setAxes(const std::vector<double>& axes);

    /// @brief Empties the logs.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The reading of a step, when a record is due.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;     //!< the spacecraft
    ReadFunctor<SpicePlanetStateMsgPayload> sunInMsg; //!< the Sun
    ReadFunctor<EclipseMsgPayload> sunEclipseInMsg;   //!< the sunlight, or not linked
    double halfFieldOfView = 0.0;                     //!< [rad]
    double noise = 0.0;                               //!< [rad] of each angle, 1 sigma
    double step = 0.0;                                //!< [rad] of the reading; 0: none
    double umbra = 0.0;                               //!< [-] of sunlight below which the Sun is hidden

#ifndef SWIG
  private:
    sms::steps::Matrix axes_{};
#endif
};

/// @brief The navigation's attitude, which drifts while every star tracker is blinded.
class BlindedNavigation : public NoisyModule {
  public:
    BlindedNavigation() = default;
    ~BlindedNavigation() override = default;

    /// @brief One more star tracker.
    /// @param boresight the direction that it looks to, in the body's axes
    /// @param exclusions half-angles in rad for the Sun, the central body and the Moon; below 0: not checked
    /// @param atmosphere what the central body's air adds to its radius in m
    void addTracker(const std::vector<double>& boresight, const std::vector<double>& exclusions, double atmosphere);

    /// @brief Takes the star trackers away.
    void clearTrackers() { trackers_.clear(); }

    /// @brief Starts without a drift.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The attitude of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<NavAttMsgPayload> navAttInMsg;         //!< the navigation's attitude
    ReadFunctor<SCStatesMsgPayload> scStateInMsg;      //!< the spacecraft from the central body
    ReadFunctor<SpicePlanetStateMsgPayload> sunInMsg;  //!< the Sun, or not linked
    ReadFunctor<SpicePlanetStateMsgPayload> moonInMsg; //!< the Moon, or not linked
    ReadFunctor<EclipseMsgPayload> sunEclipseInMsg;    //!< the sunlight, or not linked
    Message<NavAttMsgPayload> attOutMsg;               //!< the attitude for the flight software
    double driftRadS = 0.0;                            //!< [rad/s]
    double sunRadius = 0.0;                            //!< [m]
    double centralRadiusM = 0.0;                       //!< [m]
    double moonRadius = 0.0;                           //!< [m]
    double umbra = 0.0;                                //!< [-] of sunlight below which the Sun is hidden

#ifndef SWIG
  private:
    struct Tracker {
        sms::steps::Vector boresight;
        double sun, central, moon; // [rad]
        double atmosphere;         // [m]
    };

    bool allBlinded(const SCStatesMsgPayload& state);

    std::vector<Tracker> trackers_;
    std::optional<double> since_;               // [s] every tracker is blinded
    sms::steps::Vector axis_{ 1.0, 0.0, 0.0 }; // of the drift
#endif
};

/// @brief A camera that measures where a planet's disk is in its image.
class DiskCamera : public NoisyModule {
  public:
    DiskCamera() = default;
    ~DiskCamera() override = default;

    /// @brief What the measurement's state can be.
    enum State { Valid, Behind, OffImage, TooSmall, NightSide, Inside };

    /// @brief How the camera is mounted.
    /// @param sigma the modified Rodrigues parameters from the body to the camera
    void setMount(const std::vector<double>& sigma);

    /// @brief The camera's settings for the modules that read them.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The image of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;          //!< the spacecraft from the planet's centre
    ReadFunctor<SpicePlanetStateMsgPayload> sunStateInMsg; //!< the Sun, or not linked
    Message<OpNavCirclesMsgPayload> circlesOutMsg;         //!< the disk
    Message<CameraConfigMsgPayload> cameraConfigOutMsg;    //!< the camera
    Message<NavAttMsgPayload> attOutMsg;                   //!< the attitude of the image
    bool idealPointing = false;                            //!< the camera looks to the planet's centre
    int bodyId = 0;                                        //!< Basilisk's number of the planet
    int width = 0;                                         //!< [px]
    int height = 0;                                        //!< [px]
    double bodyRadiusM = 0.0;                              //!< [m]
    double fovRad = 0.0;                                   //!< [rad] along the height
    double maxPhaseRad = 0.0;                              //!< [rad] between the Sun and the camera
    double minRadius = 0.0;                                //!< [px] of the disk
    double centreNoise = 0.0;                              //!< [px] 1 sigma
    double radiusNoise = 0.0;                              //!< [px] 1 sigma
    double leastSigma = 0.0;                               //!< [px] that the message has at least
    int64_t imageNanos = 0;                                //!< [ns] between two images

#ifndef SWIG
  private:
    struct Disk {
        State state = Valid;
        double pixel, line, radius; // [px]
    };

    Disk project(const sms::steps::Vector& r, const sms::steps::Matrix& attitude) const;
    void writeCamera(uint64_t now);

    sms::steps::Vector sigma_{};
    sms::steps::Matrix mount_{};
#endif
};
