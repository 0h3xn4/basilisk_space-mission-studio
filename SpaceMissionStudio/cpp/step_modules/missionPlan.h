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
/// What flies an operations plan: the pointing and the devices of each activity.

#pragma once

#include "busLoad.h"
#include "loggedModule.h"
#include "products.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
#include "architecture/msgPayloadDefC/DeviceCmdMsgPayload.h"
#include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/GroundStateMsgPayload.h"
#include "architecture/msgPayloadDefC/PowerStorageStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/SpicePlanetStateMsgPayload.h"
#include "architecture/msgPayloadDefCpp/DataStorageStatusMsgPayload.h"

#include <cstdint>
#include <optional>
#include <set>
#include <vector>

/// @brief A device that a plan switches.
class PlanDevice {
  public:
    PlanDevice();

    /// @brief One more time when it is on.
    /// @param from the start in s
    /// @param to the end in s
    /// @param activity the number of the activity
    void addInterval(double from, double to, int activity);

    Message<DeviceCmdMsgPayload> commandOutMsg;   //!< for its data node
    Message<DeviceStatusMsgPayload> statusOutMsg; //!< for its power sink

#ifndef SWIG
    int activity(double t) const; // that has it on at the time, or -1
    void write(bool on, int64_t module, uint64_t now);

  private:
    struct Interval {
        double from, to; // [s]
        int activity;
    };
    std::vector<Interval> intervals_;
#endif
};

/// @brief Writes what a plan asks for in each step.
class PlanTimeline : public SysModel, public ModeSource {
  public:
    PlanTimeline();
    ~PlanTimeline() override = default;

    /// @brief What `state` can be: no contingency, a low battery, a full memory.
    enum Contingency { None, Safe, Memory };

    /// @brief One more pointing, in the order of the starts.
    /// @param from the start in s
    /// @param to the end in s
    /// @param mode the number of the attitude mode
    /// @param activity the number of the activity
    /// @param site the point on the planet in the planet's axes in m, or empty
    /// @param sigma the attitude of an inertial pointing, or empty
    void addSegment(double from, double to, int mode, int activity, const std::vector<double>& site,
                    const std::vector<double>& sigma);

    /// @brief One more activity.
    /// @param dropped whether a full memory drops it
    void addActivity(bool dropped) { dropped_.push_back(dropped); }

    /// @brief Takes all activities away.
    void clearActivities() { dropped_.clear(); }

    /// @brief One more power that an activity needs.
    /// @param from the start in s
    /// @param to the end in s
    /// @param watts the power in W
    void addLoad(double from, double to, double watts);

    /// @brief One more device.
    /// @param device it must live longer than this module
    void addDevice(PlanDevice* device) { devices_.push_back(device); }

    /// @brief The modes with a point on the planet and with an inertial attitude.
    /// @param target the number of the mode of a target
    /// @param station the one of a ground station
    /// @param inertial the one of an inertial attitude
    /// @param safe the one of a contingency
    void setModes(int target, int station, int inertial, int safe);

    /// @brief Sets the power of the activities, called when it changes.
    /// @param watts the power in W
    virtual void power(double watts);

    /// @brief Sets the inertial attitude, called when it changes.
    /// @param sigma the modified Rodrigues parameters
    virtual void attitude(const std::vector<double>& sigma);

    /// @brief No power for activities.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief The plan of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<double> firingLog() const { return firings_; } //!< [s], state: at each change of the contingency
    std::vector<int> dropped() const { return { skipped_.begin(), skipped_.end() }; } //!< activities left out

    ReadFunctor<SpicePlanetStateMsgPayload> planetInMsg;     //!< the planet of the points
    ReadFunctor<PowerStorageStatusMsgPayload> batteryInMsg;  //!< for the safe mode
    ReadFunctor<DataStorageStatusMsgPayload> storageInMsg;   //!< for a full memory
    Message<GroundStateMsgPayload> targetStateOutMsg;        //!< the target now
    Message<GroundStateMsgPayload> stationStateOutMsg;       //!< the station now
    int defaultMode = 0;                                     //!< between the activities
    int modeNumber = 0;                                      //!< the mode now
    int activity = -1;                                       //!< the activity now, or -1
    int state = None;                                        //!< the contingency now
    bool usesBattery = false;                                //!< a low battery starts the safe mode
    bool usesMemory = false;                                 //!< a full memory drops activities
    double safeModeSoc = 0.0;                                //!< [-] charge below which the safe mode starts
    double recoverSoc = 0.0;                                 //!< [-] charge from which on it ends
    double memoryFraction = 0.0;                             //!< [-] from which on the memory is full
    double batteryCapacityWs = 0.0;                          //!< [W*s] 0: not known
    double storageCapacityBits = 0.0;                        //!< [bit] 0: not known

#ifndef SWIG
    int mode() const override { return modeNumber; }

  private:
    struct Segment {
        double from, to; // [s]
        int mode, activity;
        std::optional<sms::steps::Vector> site; // [m]
        std::vector<double> sigma;
    };
    struct Load {
        double from, to, watts; // [s], [W]
    };

    const Segment* segment(double t) const;
    double load(double t) const;
    void contingency(double t);
    bool drops(int activity) const;
    GroundStateMsgPayload siteState(const sms::steps::Vector& site, const SpicePlanetStateMsgPayload& planet) const;
    void setPower(double watts);

    std::vector<Segment> segments_;
    std::vector<Load> loads_;
    std::vector<PlanDevice*> devices_;
    std::vector<bool> dropped_;
    std::set<int> skipped_;
    std::vector<double> firings_, sigma_;
    std::optional<double> watts_;
    int target_ = -1, station_ = -1, inertial_ = -1, safe_ = -1;
#endif
};

/// @brief Passes on the guidance of the mode that the plan has now.
class PlanGuidance : public LoggedModule {
  public:
    PlanGuidance() = default;
    ~PlanGuidance() override = default;

    /// @brief The module that has the plan.
    /// @param plan it must live longer than this module
    /// @param modes how many attitude modes there are
    void setPlan(PlanTimeline* plan, int modes);

    /// @brief The guidance of a step.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<ReadFunctor<AttGuidMsgPayload>> guidLinks; //!< of each mode
    Message<AttGuidMsgPayload> attGuidOutMsg;              //!< the one of the mode now

#ifndef SWIG
  private:
    PlanTimeline* plan_ = nullptr;
#endif
};
