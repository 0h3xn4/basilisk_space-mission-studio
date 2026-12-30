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
#include "firmwareBenches.h"

#include "architecture/utilities/bskLogging.h"
#include "simulation/dynamics/_GeneralModuleFiles/dynamicObject.h"

#include <cmath>
#include <cstring>
#include <limits>
#include <numbers>

using namespace sms::firmware;

namespace {

[[noreturn]] void refuse(const char* why) { throw BasiliskError(std::string("firmware: ") + why); }

Motor motor_of(const std::vector<double>& numbers)
{
    if (numbers.size() != 10) {
        refuse("a motor has ten numbers");
    }
    Motor motor;
    std::size_t next = 0;
    for (double* const to : {&motor.kt, &motor.ke, &motor.resistance, &motor.inductance, &motor.current_max, &motor.duty_max, &motor.lag,
                             &motor.noise, &motor.current_step, &motor.counts}) {
        *to = numbers[next++];
    }
    return motor;
}

/// The numbers of a motor's step for the record.
std::vector<double> record_of(const Motor::Step& done, double speed)
{
    return {speed, done.current, done.mean_current, done.torque, done.voltage, done.power, done.bus_current, static_cast<double>(done.limits)};
}

void need(const std::vector<int>& inputs, std::size_t most_inputs, const std::vector<int>& outputs, std::size_t most_outputs)
{
    if (inputs.size() != most_inputs || outputs.size() != most_outputs) {
        refuse("a place is missing");
    }
}

std::size_t place(int number) { return static_cast<std::size_t>(number); }

double seconds(std::uint64_t ns) { return static_cast<double>(ns) * 1e-9; }

}  // namespace

void Table::take(std::uint64_t from, std::uint64_t steps, std::size_t width)
{
    const auto* numbers = reinterpret_cast<const double*>(from);
    width_ = width;
    numbers_.assign(numbers, numbers + steps * width);
}

const double* Table::row(std::uint64_t step) const
{
    if (!has(step)) {
        refuse("the run is longer than its table");
    }
    return numbers_.data() + step * width_;
}

// -- one wheel -----------------------------------------------------------------------------------------------------

void WheelBench::setMotor(const std::vector<double>& numbers) { motor_ = motor_of(numbers); }

void WheelBench::setWheel(double inertia, double speed)
{
    inertia_ = inertia;
    last_speed_ = speed;
}

void WheelBench::setInputs(std::uint64_t from, std::uint64_t steps, std::uint64_t periodNs)
{
    period_ = seconds(periodNs);
    table_.take(from, steps, link_->inputs());
}

void WheelBench::setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs)
{
    need(inputs, 4, outputs, 3);
    inputs_ = inputs;
    outputs_ = outputs;
}

void WheelBench::setHub(DynamicObject* hub, const std::string& speeds)
{
    hub_ = hub;
    speeds_ = speeds;
}

void WheelBench::Reset(std::uint64_t CurrentSimNanos)
{
    ArrayMotorTorqueMsgPayload none{};
    torqueOutMsg.write(&none, moduleID, CurrentSimNanos);
}

/// With the faults: a wheel that stands still is held (a torque could not do it: Basilisk limits a wheel's torque), and a
/// friction never does more than stop the wheel in this step.
double WheelBench::torque_on_wheel(double torque, double speed)
{
    for (const PlantFault& fault : seizures_) {
        if (fault.acts(step_)) {
            hub_->dynManager.getStateObject(speeds_)->setState(Eigen::MatrixXd::Zero(1, 1));
            return 0.0;
        }
    }
    const double stopping = -inertia_ * speed / period_;
    for (const PlantFault& fault : frictions_) {
        if (fault.acts(step_)) {
            const double drag = speed != 0.0 ? -std::copysign(fault.value, speed) : 0.0;
            torque += drag < 0.0 ? std::max(drag, stopping) : std::min(drag, stopping);
        }
    }
    return torque;
}

void WheelBench::UpdateState(std::uint64_t CurrentSimNanos)
{
    const double speed = speedInMsg().wheelSpeeds[0];
    angle_ += step_ > 0 ? 0.5 * (last_speed_ + speed) * period_ : 0.0;
    last_speed_ = speed;
    const double* const planned = table_.row(step_);
    std::vector<double> inputs(planned, planned + link_->inputs());
    inputs[place(inputs_[0])] = measuredInMsg().wheelSpeeds[0];
    inputs[place(inputs_[1])] = motor_.count(angle_);
    inputs[place(inputs_[2])] = measured_current_;
    if (step_ == 0) {
        link_->reset(CurrentSimNanos, inputs);
    }
    link_->step(CurrentSimNanos, inputs);
    const Motor::Step done = motor_.step(static_cast<int>(link_->value(place(outputs_[0]))), link_->value(place(outputs_[1])),
                                         link_->value(place(outputs_[2])), speed, period_, link_->seen(place(inputs_[3])));
    measured_current_ = motor_.measured(*noise_.row(step_));
    link_->add(record_of(done, speed));
    ArrayMotorTorqueMsgPayload torque{};
    torque.motorTorque[0] = torque_on_wheel(done.torque, speed);
    torqueOutMsg.write(&torque, moduleID, CurrentSimNanos);
    ++step_;
}

// -- the torque rods -----------------------------------------------------------------------------------------------

void RodBench::addRod(const std::vector<double>& numbers)
{
    if (numbers.size() != 10) {
        refuse("a coil has ten numbers");
    }
    Coil coil;
    std::size_t next = 0;
    for (double* const to : {&coil.resistance_20, &coil.inductance, &coil.tempco, &coil.current_max, &coil.duty_max, &coil.lag, &coil.noise,
                             &coil.current_step, &coil.dipole_max, &coil.dipole_per_amp}) {
        *to = numbers[next++];
    }
    coils_.push_back(coil);
    measured_currents_.push_back(0.0);
}

void RodBench::setInputs(std::uint64_t from, std::uint64_t steps, std::uint64_t periodNs)
{
    period_ = seconds(periodNs);
    table_.take(from, steps, link_->inputs());
}

void RodBench::setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs)
{
    need(inputs, 4, outputs, 4);
    inputs_ = inputs;
    outputs_ = outputs;
}

void RodBench::UpdateState(std::uint64_t CurrentSimNanos)
{
    if (step_ > 0) {  // of the step before, with its dipoles
        const MTBMsgPayload torque = torqueInMsg();
        link_->add({torque.mtbNetTorque_B[0], torque.mtbNetTorque_B[1], torque.mtbNetTorque_B[2]});
    }
    if (!table_.has(step_)) {
        return;
    }
    const double* const planned = table_.row(step_);
    std::vector<double> inputs(planned, planned + link_->inputs());
    std::copy(measured_currents_.begin(), measured_currents_.end(), inputs.begin() + inputs_[0]);
    if (step_ == 0) {
        link_->reset(CurrentSimNanos, inputs);
    }
    link_->step(CurrentSimNanos, inputs);

    MTBCmdMsgPayload dipoles{};
    std::vector<double> record;
    const auto mode = static_cast<int>(link_->value(place(outputs_[0])));
    for (std::size_t i = 0; i < coils_.size(); ++i) {
        const bool broken = std::any_of(open_.begin(), open_.end(), [&](const PlantFault& fault) {
            return place(fault.unit) == i && fault.acts(step_);
        });
        Coil& coil = coils_[i];
        const Coil::Step done = broken ? coil.open_step()
                                       : coil.step(mode, link_->value(place(outputs_[1]) + i), link_->value(place(outputs_[2]) + i),
                                                   link_->value(place(outputs_[3]) + i), period_, planned[inputs_[2]], planned[inputs_[3]]);
        measured_currents_[i] = coil.measured(noise_.row(step_)[i]);
        dipoles.mtbDipoleCmds[i] = done.dipole;
        record.insert(record.end(), {done.current, done.mean_current, done.dipole, done.voltage, done.power, static_cast<double>(done.limits)});
    }
    link_->add(record);
    dipoleOutMsg.write(&dipoles, moduleID, CurrentSimNanos);
    MagneticFieldMsgPayload field{};
    std::copy_n(planned + inputs_[1], 3, field.magField_N);
    fieldOutMsg.write(&field, moduleID, CurrentSimNanos);
    ++step_;
}

// -- the thrusters' valves -----------------------------------------------------------------------------------------

void ValveBench::addThruster(double thrust, std::uint64_t factor)
{
    thrusters_.push_back({thrust, reinterpret_cast<const double*>(factor)});
}

void ValveBench::setValves(int openDelay, int closeDelay, double pullIn)
{
    pull_in_ = pullIn;
    for (Thruster& each : thrusters_) {
        each.valve.open_delay = openDelay;
        each.valve.close_delay = closeDelay;
    }
}

void ValveBench::setInputs(std::uint64_t from, std::uint64_t steps, std::uint64_t tickNs, int ticks)
{
    tick_ns_ = tickNs;
    ticks_ = ticks;
    table_.take(from, steps, link_->inputs());
}

void ValveBench::setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs)
{
    need(inputs, 2, outputs, 2);
    inputs_ = inputs;
    outputs_ = outputs;
}

void ValveBench::start_step(std::uint64_t time_ns)
{
    const double* const planned = table_.row(step_);
    std::vector<double> inputs(planned, planned + link_->inputs());
    for (std::size_t i = 0; i < thrusters_.size(); ++i) {
        inputs[place(inputs_[0]) + i] = thrusters_[i].valve.open ? 1.0 : 0.0;
    }
    if (step_ == 0) {
        link_->reset(time_ns, inputs);
    }
    link_->step(time_ns, inputs);
    pulls_in_ = planned[inputs_[1]] >= pull_in_;
    const double period = static_cast<double>(ticks_) * static_cast<double>(tick_ns_);  // [ns]
    for (std::size_t i = 0; i < thrusters_.size(); ++i) {
        Thruster& each = thrusters_[i];
        each.driven = OpenTicks(link_->value(place(outputs_[0]) + i), link_->value(place(outputs_[1]) + i), period,
                                static_cast<double>(tick_ns_), ticks_);
        each.impulse = 0.0;
        each.open_ticks = 0;
        each.stuck = Valve::Stuck::No;
        for (const PlantFault& fault : stuck_) {
            if (place(fault.unit) == i && fault.acts(step_)) {
                each.stuck = fault.value > 0.0 ? Valve::Stuck::Open : Valve::Stuck::Closed;
            }
        }
    }
}

void ValveBench::UpdateState(std::uint64_t CurrentSimNanos)
{
    const std::int64_t in_step = tick_ % ticks_;
    if (in_step == 0) {
        start_step(CurrentSimNanos);
    }
    bool changed = in_step == 0;
    for (Thruster& each : thrusters_) {
        changed |= each.valve.tick(tick_, each.driven.first <= in_step && in_step < each.driven.end, pulls_in_, each.stuck);
    }
    if (!changed) {
        return;
    }
    const std::int64_t horizon = tick_ - in_step + ticks_ + thrusters_.front().valve.close_delay + 1;
    THRArrayOnTimeCmdMsgPayload on_times{};
    for (std::size_t i = 0; i < thrusters_.size(); ++i) {
        on_times.OnTimeRequest[i] = static_cast<double>(thrusters_[i].valve.on_ticks(tick_, horizon)) * seconds(tick_ns_);
    }
    onTimeOutMsg.write(&on_times, moduleID, CurrentSimNanos);
}

void ValveBench::endTick()
{
    for (Thruster& each : thrusters_) {
        each.impulse += *each.factor * each.thrust * seconds(tick_ns_);
        each.open_ticks += each.valve.open ? 1 : 0;
    }
    if (++tick_ % ticks_ != 0) {
        return;
    }
    std::vector<double> record;
    for (const Thruster& each : thrusters_) {
        record.insert(record.end(), {each.impulse, static_cast<double>(each.open_ticks), static_cast<double>(each.valve.cycles)});
    }
    link_->add(record);
    ++step_;
}

void ValveBenchEnd::UpdateState(std::uint64_t) { bench_->endTick(); }

// -- the closed loop -----------------------------------------------------------------------------------------------

void WheelFirmware::setRun(int wheels, std::uint64_t periodNs, int holdSteps)
{
    held_.assign(place(wheels), 0.0);
    period_ = seconds(periodNs);
    hold_ = static_cast<std::uint64_t>(std::max(holdSteps, 1));
}

void WheelFirmware::addFirmware(int wheel, FirmwareLink* link, const std::vector<double>& motor, const std::vector<double>& inputs,
                                std::uint64_t noise, std::uint64_t steps)
{
    if (wheel < 0 || place(wheel) >= held_.size() || inputs.size() != link->inputs()) {
        refuse("there is no such wheel or input");
    }
    wheels_.push_back({place(wheel), link, motor_of(motor), inputs, {}});
    wheels_.back().noise.take(noise, steps, 1);
}

void WheelFirmware::setPlaces(const std::vector<int>& inputs, const std::vector<int>& outputs)
{
    need(inputs, 7, outputs, 3);
    inputs_ = inputs;
    outputs_ = outputs;
}

void WheelFirmware::copyPointingError(std::uint64_t to) const
{
    if (!pointing_error_.empty()) {
        std::memcpy(reinterpret_cast<void*>(to), pointing_error_.data(), pointing_error_.size() * sizeof(double));
    }
}

void WheelFirmware::Reset(std::uint64_t CurrentSimNanos)
{
    ArrayMotorTorqueMsgPayload none{};
    cmdOutMsg.write(&none, moduleID, CurrentSimNanos);
}

double WheelFirmware::step_wheel(Wheel& wheel, std::uint64_t time_ns, double speed, double measured)
{
    wheel.angle += step_ > 0 ? 0.5 * (wheel.last_speed + speed) * period_ : 0.0;
    wheel.last_speed = speed;
    std::vector<double>& inputs = wheel.inputs;
    inputs[place(inputs_[0])] = static_cast<double>(time_ns);
    inputs[place(inputs_[1])] = static_cast<double>(sequence_);
    inputs[place(inputs_[2])] = held_[wheel.number];
    inputs[place(inputs_[3])] = measured;
    inputs[place(inputs_[4])] = wheel.motor.count(wheel.angle);
    inputs[place(inputs_[5])] = wheel.measured_current;
    FirmwareLink& link = *wheel.link;
    if (step_ == 0) {
        link.reset(time_ns, inputs);
    }
    link.step(time_ns, inputs);
    const Motor::Step done = wheel.motor.step(static_cast<int>(link.value(place(outputs_[0]))), link.value(place(outputs_[1])),
                                              link.value(place(outputs_[2])), speed, period_, inputs[place(inputs_[6])]);
    wheel.measured_current = wheel.motor.measured(*wheel.noise.row(step_));
    link.add(record_of(done, speed));
    return done.torque;
}

/// The modules of the flight software run after the wheels, so the command of its step comes one step later here, as it
/// comes to the wheels of a normal run.
void WheelFirmware::UpdateState(std::uint64_t CurrentSimNanos)
{
    if (step_ > 0 && (step_ - 1) % hold_ == 0) {
        const ArrayMotorTorqueMsgPayload command = cmdInMsg.isWritten() ? cmdInMsg() : ArrayMotorTorqueMsgPayload{};
        std::copy_n(command.motorTorque, held_.size(), held_.begin());
        ++sequence_;
    }
    const RWSpeedMsgPayload speeds = speedInMsg(), measured = measInMsg();
    ArrayMotorTorqueMsgPayload torque{};
    std::copy(held_.begin(), held_.end(), torque.motorTorque);
    for (Wheel& wheel : wheels_) {
        torque.motorTorque[wheel.number] =
            step_wheel(wheel, CurrentSimNanos, speeds.wheelSpeeds[wheel.number], measured.wheelSpeeds[wheel.number]);
    }
    double error = std::numeric_limits<double>::quiet_NaN();
    if (attitude_error_ != nullptr && step_ > 0) {  // the flight software gives the first one after this model
        const double* const sigma = attitude_error_;
        error = 4.0 * std::atan(std::sqrt(sigma[0] * sigma[0] + sigma[1] * sigma[1] + sigma[2] * sigma[2])) * (180.0 / std::numbers::pi);
    }
    pointing_error_.push_back(error);
    cmdOutMsg.write(&torque, moduleID, CurrentSimNanos);
    ++step_;
}
