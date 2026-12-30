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
/// The downlink of a spacecraft: whether the link to each ground station
/// closes, and what the memory loses and sends. `engine/data_handling.py` says
/// how the modules work together.

#pragma once

#include "logs.hpp"
#include "rotations.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AccessMsgPayload.h"
#include "architecture/msgPayloadDefC/DataNodeUsageMsgPayload.h"
#include "architecture/msgPayloadDefC/GroundStateMsgPayload.h"
#include "architecture/msgPayloadDefC/SCStatesMsgPayload.h"
#include "architecture/msgPayloadDefCpp/DataStorageStatusMsgPayload.h"

#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

/// @brief Repeats each station's access message, with access only while the
/// link closes. A plugin's model of the atmosphere and the decisions of a
/// debug run are calls to Python (a SWIG director).
class LinkGate : public SysModel {
  public:
    LinkGate() = default;
    ~LinkGate() override;

    /// @brief Adds a station.
    /// @param marginAtOneMetre of its link, in dB
    void addStation(double marginAtOneMetre);

    /// @brief The latitudes of a station, for the elevation above the geodetic horizon.
    /// @param station which one
    /// @param geocentric in rad
    /// @param geodetic in rad
    void setLatitudes(int station, double geocentric, double geodetic);

    /// @brief The antenna's direction. Without it, the antenna points at the station.
    /// @param boresight a unit vector in the body frame
    void setBoresight(const double boresight[3]);

    /// @brief The pattern cos^n of a patch antenna.
    /// @param peak gain in dBi
    /// @param exponent n
    /// @param floor the lowest gain, in dBi
    void setCosinePattern(double peak, double exponent, double floor);

    /// @brief The pattern of a data sheet.
    /// @param angles from the boresight, in deg, rising
    /// @param gains in dBi
    void setTablePattern(const std::vector<double>& angles, const std::vector<double>& gains);

    /// @brief The loss of a narrow beam: `coefficient (angle / width)^2`.
    /// @param width in deg
    /// @param coefficient in dB
    /// @param most the largest loss, in dB
    void setBeam(double width, double coefficient, double most);

    /// @brief The loss in the gases of the atmosphere: `zenith / sin(elevation)`.
    /// @param zenith in dB
    /// @param lowest elevation of the method, in deg
    void setGases(double zenith, double lowest);

    /// @brief The loss of an attenuation table; below its first row the loss grows as 1 / sin(elevation).
    /// @param elevations in deg, rising
    /// @param losses in dB
    /// @param lowest elevation used, in deg
    void setPathTable(const std::vector<double>& elevations, const std::vector<double>& losses, double lowest);

    /// @brief The loss in the atmosphere by a plugin's model, called in access when `lossByPlugin` is set.
    /// @param elevation in deg
    /// @return the loss in dB
    virtual double pluginLoss(double elevation);

    /// @brief A link that closes or opens, called when `tellsDecisions` is set.
    /// @param t the time in s
    /// @param station which one
    /// @param closed whether it closes
    /// @param access whether the station sees the spacecraft
    /// @param margin in dB
    /// @param angle from the boresight, in deg
    virtual void decided(double t, int station, bool closed, bool access, double margin, double angle);

    /// @brief The angle between the boresight and the line to a station.
    /// @param position of the spacecraft in m, inertial
    /// @param attitude of the spacecraft, MRP
    /// @param stationPosition in m, inertial
    /// @return the angle in deg
    double offBoresight(const double position[3], const double attitude[3], const double stationPosition[3]) const;

    /// @brief The links of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> recordTimes() const { return times_; }                          //!< [s] of the records
    std::vector<double> margins(int station) const { return stations_.at(station).margins; }  //!< [dB] NaN: no access
    std::vector<double> angles(int station) const { return stations_.at(station).angles; }    //!< [deg] the same
    std::vector<double> closings(int station) const { return stations_.at(station).closings; } //!< 1: the link closes

    ReadFunctor<SCStatesMsgPayload> scStateInMsg;                    //!< the spacecraft
    std::vector<ReadFunctor<AccessMsgPayload>> accessInMsgs;         //!< each station's access
    std::vector<ReadFunctor<GroundStateMsgPayload>> groundStateInMsgs; //!< each station's position
    std::vector<Message<AccessMsgPayload>*> accessOutMsgs;           //!< the access while the link closes
    double requiredMargin = 0.0;                                     //!< [dB]
    double logInterval = 0.0;                                        //!< [s] between two records
    bool lossByPlugin = false;                                       //!< a plugin's model gives the loss
    bool tellsDecisions = false;                                     //!< a debug run

#ifndef SWIG
  private:
    struct Station {
        double marginAtOneMetre;
        std::optional<std::pair<double, double>> turn; // cosine and sine of the geocentric less the geodetic latitude
        bool closed = false;
        std::vector<double> margins, angles, closings;
    };
    enum class Pattern { none, cosine, table, beam };

    double pointingLoss(double angle) const;
    double pathLoss(const Station& station, const AccessMsgPayload& access);
    bool attenuates() const { return lossByPlugin || gases_ || !pathElevations_.empty(); }

    std::vector<Station> stations_;
    std::optional<sms::steps::Vector> boresight_;
    Pattern pattern_ = Pattern::none;
    double peak_ = 0.0, exponent_ = 0.0, floor_ = 0.0;
    double width_ = 0.0, coefficient_ = 0.0, most_ = 0.0;
    std::vector<double> gainAngles_, gains_;
    std::optional<std::pair<double, double>> gases_; // [dB] at the zenith, [deg] the lowest elevation
    std::vector<double> pathElevations_, pathLosses_;
    double pathLowest_ = 0.0;
    sms::steps::LogThinner thinner_;
    std::vector<double> times_;
#endif
};

/// @brief Counts what the instruments made, what the full memory refused and
/// what the transmitter sent. The transmitter's power and the decisions of a
/// debug run are calls to Python (a SWIG director), when they change.
class DataLedger : public SysModel {
  public:
    DataLedger() = default;
    ~DataLedger() override = default;

    /// @brief Adds an instrument, in the order in which the storage has them.
    /// @param rate in bit/s
    void addInstrument(double rate);

    /// @brief Switches the transmitter's power, called when it changes.
    /// @param on whether it transmits
    virtual void transmit(bool on);

    /// @brief The memory that is full or has room again, called when `tellsDecisions` is set.
    /// @param t the time in s
    /// @param losing whether it refuses data
    /// @param level in bit
    virtual void filled(double t, bool losing, double level);

    /// @brief A transmitter that starts or stops, called when `tellsDecisions` is set.
    /// @param t the time in s
    /// @param on whether it transmits
    /// @param level in bit
    virtual void transmitted(double t, bool on, double level);

    /// @brief The transmitter without power.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The count of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> recordTimes() const { return times_; }          //!< [s] of the records
    std::vector<double> downlinkRates() const { return downlinkRates_; } //!< [bit/s] over the last step
    std::vector<double> downlinkedBits() const { return downlinkedBits_; } //!< [bit] so far
    std::vector<double> lostBits() const { return lostBits_; }          //!< [bit] so far
    std::vector<double> generatedBits() const { return generatedBits_; } //!< [bit] so far

    ReadFunctor<DataStorageStatusMsgPayload> storageInMsg;             //!< the memory
    ReadFunctor<DataNodeUsageMsgPayload> transmitterInMsg;             //!< linked with a transmitter whose power counts
    std::vector<ReadFunctor<DataNodeUsageMsgPayload>> switchedInMsgs;  //!< linked for an instrument that is switched
    double capacity = 0.0;                                             //!< [bit]
    double level = 0.0;                                                //!< [bit] at the last step
    bool drivesPower = false;                                          //!< the transmitter's power counts
    double logInterval = 0.0;                                          //!< [s] between two records
    bool tellsDecisions = false;                                       //!< a debug run

#ifndef SWIG
  private:
    std::vector<double> rates_;
    std::optional<double> previous_; // [s]
    double generated_ = 0.0, lost_ = 0.0, downlinked_ = 0.0;
    bool losing_ = false, transmitting_ = false;
    std::optional<bool> powered_;
    sms::steps::LogThinner thinner_;
    std::vector<double> times_, downlinkRates_, downlinkedBits_, lostBits_, generatedBits_;
#endif
};
