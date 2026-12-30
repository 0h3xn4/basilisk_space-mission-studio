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
/// The models that a firmware program drives in Basilisk: a wheel's motor, the torque rods' coils and the thrusters'
/// valves on their benches, and the wheels of a spacecraft in the closed loop (decision NP-1). Each one is a module of the
/// task: it makes the inputs, has the step of the firmware, and works out what the outputs do.
#pragma once

#include "firmwareLink.h"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/ArrayMotorTorqueMsgPayload.h"
#include "architecture/msgPayloadDefC/MTBCmdMsgPayload.h"
#include "architecture/msgPayloadDefC/MTBMsgPayload.h"
#include "architecture/msgPayloadDefC/MagneticFieldMsgPayload.h"
#include "architecture/msgPayloadDefC/RWSpeedMsgPayload.h"
#include "architecture/msgPayloadDefC/THRArrayOnTimeCmdMsgPayload.h"

#include <array>
#include <cstdint>
#include <string>
#include <vector>

#ifndef SWIG
#include "plants.hpp"
#endif

class DynamicObject;

#ifndef SWIG
namespace sms::firmware {

/// Numbers of each step that Python has worked out before the run.
class Table {
  public:
    /// Copies `steps` rows of `width` numbers from `from`.
    void take(std::uint64_t from, std::uint64_t steps, std::size_t width);
    bool has(std::uint64_t step) const { return (step + 1) * width_ <= numbers_.size(); }
    /// The row of a step, which must be there.
    const double* row(std::uint64_t step) const;

  private:
    std::vector<double> numbers_;
    std::size_t width_ = 1;
};

/// A fault of the plant, in the steps from `first`, before `end`.
struct PlantFault {
    double value;  // [N*m] of a friction
    int unit;
    std::uint64_t first, end;

    bool acts(std::uint64_t step) const { return step >= first && step < end; }
};

}  // namespace sms::firmware
#endif

/// @brief One wheel on its bench (`fil/bench.py`), after Basilisk's wheel and its encoder in the task.
class WheelBench : public SysModel {
  public:
    WheelBench() = default;
    ~WheelBench() override = default;

    /// @brief The firmware.
    /// @param link it must live longer than this module
    void setLink(FirmwareLink* link) { link_ = link; }
    /// @brief The motor and its driver.
    /// @param numbers the torque constant [N*m/A], the back-EMF constant [V*s/rad], the winding's resistance [ohm] and
    /// inductance [H], the current limit [A], the largest duty [-], the lag of the current loop [s], the noise [A] and the
    /// step [A] of the current sensor, and the counts of the encoder in a turn [-]
    void setMotor(const std::vector<double>& numbers);
    /// @brief The wheel.
    /// @param inertia about its axis [kg*m^2]
    /// @param speed at the start [rad/s]
    void setWheel(double inertia, double speed);
    /// @brief The inputs of each step, complete but for what this module measures.
    /// @param from where they are, one step after the other
    /// @param steps how many steps
    /// @param periodNs the device period in ns
    void setInputs(std::uint64_t from, std::uint64_t steps, std::uint64_t periodNs);
    /// @brief The noise of the current sensor in each step.
    /// @param from where the samples of the standard normal distribution are
    /// @param steps how many
    void setNoise(std::uint64_t from, std::uint64_t steps) { noise_.take(from, steps, 1); }
    /// @brief Where the numbers are that this module needs.
    /// @param inputs the measured speed, the encoder's count, the measured current and the bus voltage
    /// @param outputs the mode of the driver, its current and its voltage
    void setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs);
    /// @brief A torque against the motion of the wheel.
    /// @param torque in N*m
    /// @param first the first step with it
    /// @param end the step after the last one
    void addFriction(double torque, std::uint64_t first, std::uint64_t end) { frictions_.push_back({torque, 0, first, end}); }
    /// @brief The wheel stands still.
    /// @param first the first step with it
    /// @param end the step after the last one
    void addSeizure(std::uint64_t first, std::uint64_t end) { seizures_.push_back({0.0, 0, first, end}); }
    /// @brief What a seizure needs.
    /// @param hub the spacecraft with the wheel; it must live longer than this module
    /// @param speeds the name of the state with the wheel's speed
    void setHub(DynamicObject* hub, const std::string& speeds);

    /// @brief No torque until the first step.
    /// @param CurrentSimNanos the time in ns
    void Reset(std::uint64_t CurrentSimNanos) override;
    /// @brief One device period.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(std::uint64_t CurrentSimNanos) override;

    ReadFunctor<RWSpeedMsgPayload> speedInMsg;        ///< the wheel's speed
    ReadFunctor<RWSpeedMsgPayload> measuredInMsg;     ///< the encoder's speed
    Message<ArrayMotorTorqueMsgPayload> torqueOutMsg;  ///< the torque on the wheel

#ifndef SWIG
  private:
    double torque_on_wheel(double torque, double speed);

    FirmwareLink* link_ = nullptr;
    sms::firmware::Motor motor_;
    double inertia_ = 0.0, period_ = 0.0;                          // [kg*m^2, s]
    double last_speed_ = 0.0, angle_ = 0.0, measured_current_ = 0.0;  // [rad/s, rad, A]
    std::uint64_t step_ = 0;
    std::vector<int> inputs_, outputs_;
    sms::firmware::Table table_, noise_;
    std::vector<sms::firmware::PlantFault> frictions_, seizures_;
    DynamicObject* hub_ = nullptr;
    std::string speeds_;
#endif
};

/// @brief The torque rods on their bench (`fil/mtb_bench.py`), after Basilisk's effector in the task.
class RodBench : public SysModel {
  public:
    RodBench() = default;
    ~RodBench() override = default;

    /// @brief The firmware.
    /// @param link it must live longer than this module
    void setLink(FirmwareLink* link) { link_ = link; }
    /// @brief The next rod.
    /// @param numbers the coil's resistance at 20 degC [ohm] and its inductance [H], the resistance's change [1/K], the
    /// current limit [A], the largest duty [-], the lag of the current loop [s], the noise [A] and the step [A] of the
    /// current sensor, the largest dipole [A*m^2] and the dipole for each ampere [m^2]
    void addRod(const std::vector<double>& numbers);
    /// @brief The inputs of each step, complete but for the measured currents.
    /// @param from where they are, one step after the other
    /// @param steps how many steps
    /// @param periodNs the device period in ns
    void setInputs(std::uint64_t from, std::uint64_t steps, std::uint64_t periodNs);
    /// @brief The noise of the current sensors in each step, after all rods.
    /// @param from where the samples are, one for each rod and step
    /// @param steps how many steps
    void setNoise(std::uint64_t from, std::uint64_t steps) { noise_.take(from, steps, coils_.size()); }
    /// @brief Where the numbers are that this module needs.
    /// @param inputs the first of the measured currents and of the field, the bus voltage and the temperature
    /// @param outputs the mode of the driver, and the first of the duties, of the polarities and of the currents
    void setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs);
    /// @brief The coil of a rod is broken.
    /// @param rod its number
    /// @param first the first step with it
    /// @param end the step after the last one
    void addOpenCoil(int rod, std::uint64_t first, std::uint64_t end) { open_.push_back({0.0, rod, first, end}); }

    /// @brief One device period. The last call only reads the torque of the step before.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(std::uint64_t CurrentSimNanos) override;

    ReadFunctor<MTBMsgPayload> torqueInMsg;       ///< the torque of the rods
    Message<MTBCmdMsgPayload> dipoleOutMsg;       ///< the dipoles
    Message<MagneticFieldMsgPayload> fieldOutMsg;  ///< the field that acts on them

#ifndef SWIG
  private:
    FirmwareLink* link_ = nullptr;
    std::vector<sms::firmware::Coil> coils_;
    std::vector<double> measured_currents_;  // [A]
    double period_ = 0.0;                    // [s]
    std::uint64_t step_ = 0;
    std::vector<int> inputs_, outputs_;
    sms::firmware::Table table_, noise_;
    std::vector<sms::firmware::PlantFault> open_;
#endif
};

/// @brief The valves of the thrusters on their bench (`fil/thr_bench.py`), before the spacecraft in the task, which has the
/// tick of the valves' driver as its step.
class ValveBench : public SysModel {
  public:
    ValveBench() = default;
    ~ValveBench() override = default;

    /// @brief The firmware.
    /// @param link it must live longer than this module
    void setLink(FirmwareLink* link) { link_ = link; }
    /// @brief The next thruster.
    /// @param thrust its full thrust [N]
    /// @param factor where Basilisk's module writes the part of the thrust that it has [-]
    void addThruster(double thrust, std::uint64_t factor);
    /// @brief The valves, after all thrusters.
    /// @param openDelay ticks from the driver's open edge to the valve open
    /// @param closeDelay ticks from its close edge to the valve shut
    /// @param pullIn the lowest bus voltage at which a valve opens [V]
    void setValves(int openDelay, int closeDelay, double pullIn);
    /// @brief The inputs of each step, complete but for the switches of the valves.
    /// @param from where they are, one step after the other
    /// @param steps how many steps
    /// @param tickNs the tick in ns
    /// @param ticks how many a device period has
    void setInputs(std::uint64_t from, std::uint64_t steps, std::uint64_t tickNs, int ticks);
    /// @brief Where the numbers are that this module needs.
    /// @param inputs the first of the switches, and the bus voltage
    /// @param outputs the first of the times to open and of the times to close
    void setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs);
    /// @brief A valve is stuck. Of several such faults, the last one counts.
    /// @param valve its number
    /// @param open whether it is open
    /// @param first the first step with it
    /// @param end the step after the last one
    void addStuckValve(int valve, bool open, std::uint64_t first, std::uint64_t end) { stuck_.push_back({open ? 1.0 : 0.0, valve, first, end}); }

    /// @brief One tick: the firmware has its step in the first tick of a period.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(std::uint64_t CurrentSimNanos) override;
    /// @brief After Basilisk's thrusters in the same tick (ValveBenchEnd).
    void endTick();

    Message<THRArrayOnTimeCmdMsgPayload> onTimeOutMsg;  ///< how long each thruster stays on

#ifndef SWIG
  private:
    struct Thruster {
        double thrust;  // [N]
        const double* factor;
        sms::firmware::Valve valve{};
        sms::firmware::Valve::Stuck stuck{};
        sms::firmware::OpenTicks driven{0.0, 0.0, 0.0, 1.0, 0};
        double impulse = 0.0;  // [N*s] in this step
        std::int64_t open_ticks = 0;
    };

    void start_step(std::uint64_t time_ns);

    FirmwareLink* link_ = nullptr;
    std::vector<Thruster> thrusters_;
    double pull_in_ = 0.0;  // [V]
    bool pulls_in_ = false;
    std::uint64_t tick_ns_ = 1, step_ = 0;
    std::int64_t ticks_ = 1, tick_ = 0;
    std::vector<int> inputs_, outputs_;
    sms::firmware::Table table_;
    std::vector<sms::firmware::PlantFault> stuck_;
#endif
};

/// @brief Last in the task of the valves' bench.
class ValveBenchEnd : public SysModel {
  public:
    /// @brief The bench.
    /// @param bench it must live longer than this module
    void setBench(ValveBench* bench) { bench_ = bench; }
    /// @brief The thrust of this tick.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(std::uint64_t CurrentSimNanos) override;

#ifndef SWIG
  private:
    ValveBench* bench_ = nullptr;
#endif
};

/// @brief The firmware of wheels of a spacecraft, between the torque command and the wheels (`fil/closed_loop.py`).
class WheelFirmware : public SysModel {
  public:
    WheelFirmware() = default;
    ~WheelFirmware() override = default;

    /// @brief The run.
    /// @param wheels how many wheels the spacecraft has
    /// @param periodNs the device period in ns, the step of the simulation
    /// @param holdSteps device steps in one step of the flight software
    void setRun(int wheels, std::uint64_t periodNs, int holdSteps);
    /// @brief The next wheel that runs firmware.
    /// @param wheel its number in the spacecraft
    /// @param link its firmware; it must live longer than this module
    /// @param motor the numbers of WheelBench::setMotor
    /// @param inputs the values of the inputs that do not change
    /// @param noise where the noise of the current sensor in each step is
    /// @param steps how many steps
    void addFirmware(int wheel, FirmwareLink* link, const std::vector<double>& motor, const std::vector<double>& inputs,
                     std::uint64_t noise, std::uint64_t steps);
    /// @brief Where the numbers are that this module needs.
    /// @param inputs the time, the count of the commands, the torque command, the measured speed, the encoder's count, the
    /// measured current and the bus voltage
    /// @param outputs the mode of the driver, its current and its voltage
    void setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs);
    /// @brief The attitude error, which is only recorded.
    /// @param sigma where the three numbers of the error are
    void setAttitudeError(std::uint64_t sigma) { attitude_error_ = reinterpret_cast<const double*>(sigma); }
    /// @brief The steps so far.
    /// @return how many
    std::uint64_t steps() const { return step_; }
    /// @brief Copies the attitude error of each step.
    /// @param to where to: steps() numbers of 64 bits, in degrees
    void copyPointingError(std::uint64_t to) const;

    /// @brief The start of a run.
    /// @param CurrentSimNanos the time in ns
    void Reset(std::uint64_t CurrentSimNanos) override;
    /// @brief One device period.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(std::uint64_t CurrentSimNanos) override;

    ReadFunctor<ArrayMotorTorqueMsgPayload> cmdInMsg;  ///< the torque command of the flight software
    ReadFunctor<RWSpeedMsgPayload> speedInMsg;         ///< the wheels' speeds
    ReadFunctor<RWSpeedMsgPayload> measInMsg;          ///< the encoder's speeds
    Message<ArrayMotorTorqueMsgPayload> cmdOutMsg;     ///< the torque on each wheel

#ifndef SWIG
  private:
    struct Wheel {
        std::size_t number;
        FirmwareLink* link;
        sms::firmware::Motor motor;
        std::vector<double> inputs;
        sms::firmware::Table noise;
        double angle = 0.0, last_speed = 0.0, measured_current = 0.0;  // [rad, rad/s, A]
    };

    double step_wheel(Wheel& wheel, std::uint64_t time_ns, double speed, double measured);

    std::vector<Wheel> wheels_;
    std::vector<double> held_;  // [N*m] the last command of the flight software
    double period_ = 0.0;       // [s]
    std::uint64_t hold_ = 1, step_ = 0;
    std::uint32_t sequence_ = 0;
    std::vector<int> inputs_, outputs_;
    const double* attitude_error_ = nullptr;
    std::vector<double> pointing_error_;  // [deg]
#endif
};
