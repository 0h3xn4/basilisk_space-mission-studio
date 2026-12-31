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
/// What the firmware drives, for one device period: a wheel's motor, a torque rod's coil and a thruster's valve. The
/// equations are those of fil/plants, which has their explanation and their sources.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numbers>
#include <optional>

namespace sms::firmware {

/// The bits of the series "drive_limits".
enum Limit { Duty = 1, Current = 2, BusHeadroom = 4, Saturation = 8, Open = 16 };

/// A current and its mean over a step [A].
struct Currents {
    double end = 0.0, mean = 0.0;
};

/// Of di/dt = rate (target - i) over `period` [s], from `start` [A]. An infinite rate [1/s]: the target at once.
inline Currents exponential_step(double start, double target, double rate, double period)
{
    if (std::isinf(rate)) {
        return {target, target};
    }
    if (rate * period > 700.0) {
        return {target, target + (start - target) / (rate * period)};
    }
    const double end = target + (start - target) * std::exp(-rate * period);
    const double mean = rate > 0.0 ? target + (start - target) * (-std::expm1(-rate * period)) / (rate * period) : start;
    return {end, mean};
}

/// As Python: a number that is not one stays.
inline double held_between(double value, double low, double high) { return std::min(std::max(value, low), high); }

inline Currents held_between(const Currents& all, double low, double high, Limit name, int& limits)
{
    const Currents found{held_between(all.end, low, high), held_between(all.mean, low, high)};
    const auto changed = [](double from, double to) { return from != to && !std::isnan(to); };
    if (changed(all.end, found.end) || changed(all.mean, found.mean)) {
        limits |= name;
    }
    return found;
}

/// The current sensor: `normal` is a sample of the standard normal distribution, `step` [A] the sensor's step (0: none).
inline double measured_current(double current, double noise, double step, double normal)
{
    const double value = current + noise * normal;
    return step > 0.0 ? std::nearbyint(value / step) * step : value;
}

constexpr double kNoLag = std::numeric_limits<double>::infinity();  // [1/s]

struct Motor {
    double kt = 0.0;          // [N*m/A]
    double ke = 0.0;          // [V*s/rad]
    double resistance = 0.0;  // [ohm]
    double inductance = 0.0;  // [H]
    double current_max = 0.0; // [A]
    double duty_max = 0.0;    // [-]
    double lag = 0.0;         // [s]
    double noise = 0.0;       // [A]
    double current_step = 0.0;  // [A]
    double counts = 0.0;      // [-] of the encoder, in one turn

    struct Step {
        double current = 0.0, mean_current = 0.0, torque = 0.0, voltage = 0.0, power = 0.0, bus_current = 0.0;  // [A, A, N*m, V, W, A]
        int limits = 0;
    };

    double current = 0.0;  // [A] in the winding

    /// `mode` 1: the driver follows a current, 2: a voltage, else the bridge is open.
    Step step(int mode, double current_command, double voltage_command, double speed, double period, double bus_voltage)
    {
        const double bus = std::max(0.0, bus_voltage);
        const double voltage_max = duty_max * bus;
        const double back = ke * speed;  // [V]
        int limits = 0;
        Currents found;
        double applied = 0.0;
        if (mode == 2) {
            applied = held_between(voltage_command, -voltage_max, voltage_max);
            if (applied != voltage_command) {
                limits |= Duty;
            }
            const double rate = inductance == 0.0 ? kNoLag : resistance / inductance;
            found = held_between(exponential_step(current, (applied - back) / resistance, rate, period), -current_max, current_max,
                                 Current, limits);
        } else if (mode == 1) {
            const double target = held_between(current_command, -current_max, current_max);
            if (target != current_command) {
                limits |= Current;
            }
            found = held_between(exponential_step(current, target, lag == 0.0 ? kNoLag : 1.0 / lag, period),
                                 (-voltage_max - back) / resistance, (voltage_max - back) / resistance, BusHeadroom, limits);
            applied = resistance * found.mean + back;
        }
        current = found.end;
        const double power = applied * found.mean;
        return {found.end, found.mean, kt * found.mean, applied, power, bus > 0.0 ? power / bus : 0.0, limits};
    }

    double measured(double normal) const { return measured_current(current, noise, current_step, normal); }

    /// The wheel's `angle` [rad] in counts, as the unsigned 32-bit number of the encoder.
    double count(double angle) const
    {
        const double all = std::floor(angle / (2.0 * std::numbers::pi) * counts);
        return static_cast<double>(static_cast<std::uint32_t>(static_cast<std::int64_t>(all)));
    }
};

struct Coil {
    double resistance_20 = 0.0;  // [ohm] at 20 degC
    double inductance = 0.0;     // [H]
    double tempco = 0.0;         // [1/K]
    double current_max = 0.0;    // [A]
    double duty_max = 0.0;       // [-]
    double lag = 0.0;            // [s]
    double noise = 0.0;          // [A]
    double current_step = 0.0;   // [A]
    double dipole_max = 0.0;     // [A*m^2]
    double dipole_per_amp = 0.0; // [m^2]

    struct Step {
        double current = 0.0, mean_current = 0.0, dipole = 0.0, voltage = 0.0, power = 0.0;  // [A, A, A*m^2, V, W]
        int limits = 0;
    };

    double current = 0.0;  // [A]

    /// `mode` 1: a duty with its sign, 2: a current, else the bridge is open.
    Step step(int mode, double duty, double polarity, double current_command, double period, double bus_voltage, double temperature)
    {
        const double resistance = resistance_20 * std::max(1.0 + tempco * (temperature - 20.0), 1e-3);
        const double bus = std::max(0.0, bus_voltage);
        int limits = 0;
        Currents found;
        double applied = 0.0;
        if (mode == 1) {
            const double used = held_between(duty, 0.0, duty_max);
            if (used != duty) {
                limits |= Duty;
            }
            const double sign = polarity > 0.0 ? 1.0 : polarity < 0.0 ? -1.0 : 0.0;
            applied = sign * used * bus;
            const double rate = inductance == 0.0 ? kNoLag : resistance / inductance;
            found = held_between(exponential_step(current, applied / resistance, rate, period), -current_max, current_max, Current, limits);
        } else if (mode == 2) {
            const double target = held_between(current_command, -current_max, current_max);
            if (target != current_command) {
                limits |= Current;
            }
            const double most = duty_max * bus / resistance;
            found = held_between(exponential_step(current, target, lag == 0.0 ? kNoLag : 1.0 / lag, period), -most, most, BusHeadroom, limits);
            applied = resistance * found.mean;
        }
        current = found.end;
        double dipole = dipole_per_amp * found.mean;
        if (std::abs(dipole) > dipole_max) {
            dipole = std::copysign(dipole_max, dipole);
            limits |= Saturation;
        }
        return {found.end, found.mean, dipole, applied, applied * found.mean, limits};
    }

    /// The coil is broken: no current.
    Step open_step()
    {
        current = 0.0;
        Step none;
        none.limits = Open;
        return none;
    }

    double measured(double normal) const { return measured_current(current, noise, current_step, normal); }
};

/// The times are in ticks of the driver's timer.
struct Valve {
    enum class Stuck { No, Closed, Open };

    std::int64_t open_delay = 0, close_delay = 0;
    bool drive = false, open = false;
    std::optional<std::int64_t> opens_at, shuts_at;
    std::int64_t cycles = 0;

    /// Tick `k` with the driver `driven`; `pull_in`: the bus can move the valve. Whether its future changed.
    bool tick(std::int64_t k, bool driven, bool pull_in, Stuck stuck)
    {
        const bool was_open = open;
        const auto opened_at = opens_at, shut_at = shuts_at;
        if (driven && !drive) {
            ++cycles;
            shuts_at.reset();
            if (!open && pull_in) {
                opens_at = k + open_delay;
            }
        } else if (drive && !driven) {
            opens_at.reset();  // a pulse shorter than the open delay never opens it
            if (open) {
                shuts_at = k + close_delay;
            }
        }
        drive = driven;
        if (opens_at && k >= *opens_at) {
            open = true;
            opens_at.reset();
        }
        if (shuts_at && k >= *shuts_at) {
            open = false;
            shuts_at.reset();
        }
        if (stuck != Stuck::No) {
            open = stuck == Stuck::Open;
            opens_at.reset();
            shuts_at.reset();
        } else if (open && !driven && !shuts_at) {  // freed of its fault, it follows the driver again
            shuts_at = k + close_delay;
        } else if (!open && driven && !opens_at && pull_in) {
            opens_at = k + open_delay;
        }
        return open != was_open || opens_at != opened_at || shuts_at != shut_at;
    }

    /// From tick `k`, the ticks that the valve stays open as far as is known: to its close, or to `horizon`.
    std::int64_t on_ticks(std::int64_t k, std::int64_t horizon) const
    {
        return !open ? 0 : shuts_at ? *shuts_at - k : std::max<std::int64_t>(horizon - k, 1);
    }
};

/// The ticks of a step in which a driver is open: from `first`, before `end`.
struct OpenTicks {
    std::int64_t first, end;

    OpenTicks(double open_at_ns, double close_at_ns, double period_ns, double tick_ns, std::int64_t ticks) : first(ticks), end(ticks)
    {
        if (open_at_ns >= period_ns || close_at_ns <= open_at_ns) {
            return;
        }
        const auto tick_of = [&](double ns) { return std::min(static_cast<std::int64_t>(std::nearbyint(ns / tick_ns)), ticks); };
        first = tick_of(open_at_ns);
        end = std::max(first, close_at_ns >= period_ns ? ticks : tick_of(close_at_ns));
    }
};

}  // namespace sms::firmware
