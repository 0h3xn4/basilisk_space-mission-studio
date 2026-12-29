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

/// The comparison of a program's answers with the modules of the simulation,
/// step by step: the same numbers as Comparator.add of sil/report.py.
#pragma once

#include "numbers.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <vector>

namespace sms::sil {

class Residuals {
  public:
    struct Run {
        std::size_t offset, count;
        Kind kind;
    };
    /// The numbers of a port and what is kept of each.
    struct PortSums {
        bool output = false;  // its values are sampled too, not only the residuals
        std::vector<Run> runs;
        std::vector<double> largest, time_of_largest_s, largest_reference, sum_of_squares;
        std::vector<double> samples, values;  // one row for each sample
        std::uint64_t steps = 0, missing = 0;
        std::vector<double> ours, theirs;
    };
    struct Worst {
        double value = 0.0;
        int port = -1, number = 0;
        double time_s = 0.0;
    };

    void add_port() { ports_.emplace_back(); }
    /// The port added last is one of the outputs.
    void is_output() { ports_.back().output = true; }
    void add_run(std::size_t offset, std::size_t count, Kind kind)
    {
        PortSums& port = ports_.back();
        port.runs.push_back({offset, count, kind});
        const std::size_t size = port.largest.size() + count;
        for (std::vector<double>* each :
             {&port.largest, &port.time_of_largest_s, &port.largest_reference, &port.sum_of_squares, &port.ours, &port.theirs}) {
            each->resize(size);
        }
    }
    void sample(std::uint64_t every, std::uint64_t most)
    {
        every_ = every;
        most_ = most;
    }

    void add(double time_s, const std::vector<Payload>& program, const std::vector<Bytes>& modules)
    {
        const bool sampled = steps_ % every_ == 0 && sample_times_s_.size() < most_;
        if (sampled) {
            sample_times_s_.push_back(time_s);
        }
        last_ = {};
        for (std::size_t p = 0; p < ports_.size(); ++p) {
            PortSums& port = ports_[p];
            read_all(port, modules[p], port.ours);
            const std::size_t size = port.ours.size();
            for (std::size_t i = 0; i < size; ++i) {
                const double value = std::fabs(port.ours[i]);
                double& largest = port.largest_reference[i];
                largest = std::isnan(largest) || std::isnan(value) ? kNan : std::max(largest, value);
            }
            if (!program[p]) {
                ++port.missing;
                if (sampled) {
                    port.samples.insert(port.samples.end(), size, kNan);
                    if (port.output) {
                        port.values.insert(port.values.end(), size, kNan);
                    }
                }
                continue;
            }
            read_all(port, *program[p], port.theirs);
            if (sampled && port.output) {
                port.values.insert(port.values.end(), port.theirs.begin(), port.theirs.end());
            }
            compare(p, port, time_s, sampled);
        }
        last_time_s_ = time_s;
        ++steps_;
    }

    const std::vector<PortSums>& ports() const { return ports_; }
    const std::vector<double>& sample_times_s() const { return sample_times_s_; }
    std::uint64_t steps() const { return steps_; }
    double last_time_s() const { return last_time_s_; }
    /// The largest residual of the last step, and of the run.
    const Worst& last() const { return last_; }
    const Worst& worst() const { return worst_; }

  private:
    static constexpr double kNan = std::numeric_limits<double>::quiet_NaN();
    static constexpr double kInfinite = std::numeric_limits<double>::infinity();

    static void read_all(const PortSums& port, const Bytes& payload, std::vector<double>& to)
    {
        std::size_t at = 0;
        for (const Run& run : port.runs) {
            const std::size_t octets = octets_of(run.kind);
            for (std::size_t i = 0; i < run.count; ++i) {
                to[at++] = read(run.kind, payload.data() + run.offset + i * octets);
            }
        }
    }

    void compare(std::size_t p, PortSums& port, double time_s, bool sampled)
    {
        Worst found;  // the first of the largest numbers of this port
        for (std::size_t i = 0; i < port.ours.size(); ++i) {
            const double ours = port.ours[i], theirs = port.theirs[i];
            const double residual = ours == theirs ? 0.0 : theirs - ours;  // equal infinities are no error either
            double size = std::fabs(residual);
            if (std::isnan(size)) {  // on one side only it is the worst error there is
                size = std::isnan(ours) && std::isnan(theirs) ? 0.0 : kInfinite;
            }
            if (found.port < 0 || size > found.value) {
                found = {size, static_cast<int>(p), static_cast<int>(i), time_s};
            }
            if (size > port.largest[i]) {
                port.largest[i] = size;
                port.time_of_largest_s[i] = time_s;
            }
            port.sum_of_squares[i] += size * size;
            if (sampled) {
                port.samples.push_back(residual);
            }
        }
        ++port.steps;
        for (Worst* each : {&last_, &worst_}) {
            if (found.value > each->value) {
                *each = found;
            }
        }
    }

    std::vector<PortSums> ports_;
    std::vector<double> sample_times_s_;
    std::uint64_t every_ = 1, most_ = 0, steps_ = 0;
    double last_time_s_ = 0.0;
    Worst last_, worst_;
};

}  // namespace sms::sil
