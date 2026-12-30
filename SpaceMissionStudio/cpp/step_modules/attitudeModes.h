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
/// The controllers of the attitude modes that Basilisk has no module for:
/// `engine/attitude_modes.py` and `engine/detumble.py` say how they work.

#pragma once

#include "loggedModule.h"
#include "rotations.hpp"

#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/ArrayMotorTorqueMsgPayload.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
#include "architecture/msgPayloadDefC/CmdTorqueBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/MTBCmdMsgPayload.h"
#include "architecture/msgPayloadDefC/MagneticFieldMsgPayload.h"
#include "architecture/msgPayloadDefC/NavAttMsgPayload.h"
#include "architecture/msgPayloadDefC/NavTransMsgPayload.h"
#include "architecture/msgPayloadDefC/RWSpeedMsgPayload.h"
#include "architecture/msgPayloadDefC/TAMSensorBodyMsgPayload.h"

#include <cstdint>
#include <optional>
#include <vector>

/// @brief The magnetic torque rods of a spacecraft.
class TorqueRods {
  public:
    /// @param axes the rods' directions in the body frame, three numbers for each rod
    /// @param split the pseudo-inverse of the matrix with the axes as its columns, three numbers for each rod
    /// @param largest each rod's largest dipole [A*m^2]
    void set(const std::vector<double>& axes, const std::vector<double>& split, const std::vector<double>& largest);

#ifndef SWIG
    using Vector = sms::steps::Vector;

    bool empty() const { return axes_.empty(); }
    /// Each rod's dipole for the body's, scaled down together so that none passes its largest one.
    std::vector<double> dipoles(const Vector& body) const;
    /// The body's dipole of the rods'.
    Vector body(const std::vector<double>& dipoles) const;
    std::size_t size() const { return axes_.size(); }

  private:
    std::vector<Vector> axes_, split_;
    std::vector<double> largest_;
#endif
};

/// @brief `engine/attitude_modes.SpinController`.
class SpinStabilised : public LoggedModule {
  public:
    SpinStabilised() = default;
    ~SpinStabilised() override = default;

    /// @param inertia [kg*m^2] row by row
    /// @param axis the spin axis in the body frame
    /// @param target its direction in the inertial frame
    void setBody(const std::vector<double>& inertia, const std::vector<double>& axis,
                 const std::vector<double>& target);

    /// @brief No torque and no error, and empty logs.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The torque of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<NavAttMsgPayload> navAttInMsg;       //!< the attitude
    Message<AttGuidMsgPayload> attGuidOutMsg;        //!< the error
    Message<CmdTorqueBodyMsgPayload> cmdTorqueOutMsg; //!< the torque
    double spinRateRadS = 0.0;                       //!< [rad/s]
    bool useSun = false;                             //!< whether the spin axis points at the Sun
    double spinTimeS = 1.0;                          //!< [s] time constant of the spin rate
    double nutationTimeS = 1.0;                      //!< [s] of the nutation
    double precessionTimeS = 1.0;                    //!< [s] of the precession
    double maxTorque = 0.0;                          //!< [N*m] 0: no limit

#ifndef SWIG
  private:
    using Vector = sms::steps::Vector;

    Vector torque(const Vector& omega, const std::optional<Vector>& target) const;

    sms::steps::Matrix inertia_{};
    Vector axis_{}, target_{};
#endif
};

/// @brief `engine/attitude_modes.MomentumBiasController`.
class MomentumBias : public LoggedModule {
  public:
    MomentumBias() = default;
    ~MomentumBias() override = default;

    /// @param inertia [kg*m^2] row by row
    /// @param wheel the wheel's axis in the body frame
    /// @param pitch the axis of the wheel's momentum
    /// @param nadir the axis that points down
    void setBody(const std::vector<double>& inertia, const std::vector<double>& wheel,
                 const std::vector<double>& pitch, const std::vector<double>& nadir);

    /// @brief No torque and no error, and empty logs.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The wheel's torque and the rods' dipoles of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<NavAttMsgPayload> navAttInMsg;              //!< the attitude
    ReadFunctor<NavTransMsgPayload> navTransInMsg;          //!< the orbit
    ReadFunctor<RWSpeedMsgPayload> rwSpeedsInMsg;           //!< the wheel's speed, if linked
    ReadFunctor<MagneticFieldMsgPayload> magInMsg;          //!< the field, if there are rods
    Message<AttGuidMsgPayload> attGuidOutMsg;               //!< the error
    Message<CmdTorqueBodyMsgPayload> cmdTorqueOutMsg;       //!< the torque on the body
    double wheelSign = 1.0;                                 //!< of the wheel's momentum along its axis
    Message<ArrayMotorTorqueMsgPayload> rwMotorTorqueOutMsg; //!< the wheel's
    Message<MTBCmdMsgPayload> mtbCmdOutMsg;                 //!< the rods' dipoles
    TorqueRods rods;                                        //!< none unless set
    double wheelInertia = 0.0;                              //!< [kg*m^2]
    double biasSpeed = 0.0;                                 //!< [rad/s]
    double pitchTimeS = 1.0;                                //!< [s] time constant of the pitch loop
    double rollYawTimeS = 1.0;                              //!< [s]
    double nutationTimeS = 1.0;                             //!< [s]
    double wheelTimeS = 1.0;                                //!< [s] of the wheel's speed
    double damping = 0.0;                                   //!< [-] of the pitch loop

#ifndef SWIG
  private:
    using Vector = sms::steps::Vector;

    Vector rollYawTorque(const Vector& theta, const Vector& rate, double excess) const;

    sms::steps::Matrix inertia_{};
    Vector wheel_{}, pitch_{}, nadir_{};
#endif
};

/// @brief `engine/detumble.DetumbleController`.
class DetumbleLaw : public LoggedModule {
  public:
    DetumbleLaw() = default;
    ~DetumbleLaw() override = default;

    /// @brief The start of a detumble. The logs stay.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The rods' dipoles of a step, and after the end the other commands.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    ReadFunctor<TAMSensorBodyMsgPayload> tamInMsg;            //!< the field in the body frame
    ReadFunctor<NavAttMsgPayload> navAttInMsg;                //!< the body's rate
    ReadFunctor<MTBCmdMsgPayload> mtbPassInMsg;               //!< the rods' command after the end, if linked
    ReadFunctor<ArrayMotorTorqueMsgPayload> rwMotorTorqueInMsg; //!< the wheels' command after the end
    Message<MTBCmdMsgPayload> mtbCmdOutMsg;                   //!< the rods' dipoles
    Message<ArrayMotorTorqueMsgPayload> rwMotorTorqueOutMsg;  //!< the wheels' torques
    TorqueRods rods;                                          //!< the rods
    double gain = 0.0;                                        //!< [N*m*s]
    double untilRate = 0.0;                                   //!< [rad/s] the end's rate
    double holdS = 0.0;                                       //!< [s] that the rate stays below it
    bool active = true;                                       //!< whether the detumble still runs
    double endedAt = -1.0;                                    //!< [s] when it ended; negative while it runs

#ifndef SWIG
  private:
    using Vector = sms::steps::Vector;

    Vector dipole(double t, const Vector& field, double rate);

    std::optional<double> last_;      // [s] of the last field
    Vector field_{};                  // [T] it
    std::optional<double> calmSince_; // [s]
#endif
};
