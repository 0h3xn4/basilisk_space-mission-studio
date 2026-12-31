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
#include "without_python.hpp"  // Python.h is the first header

#include "liveView.h"

#include "architecture/msgPayloadDefCpp/DataStorageStatusMsgPayload.h"
#include "fine_timer.hpp"

#include <algorithm>
#include <chrono>
#include <deque>
#include <mutex>
#include <optional>
#include <thread>
#include <utility>

using Clock = std::chrono::steady_clock;
using Seconds = std::chrono::duration<double>;

namespace {

constexpr Seconds kSlice{ 0.05 };      // the longest sleep before a look at Cancel and at a new pace
constexpr Seconds kCatchUpLimit{ 1.0 }; // a run so far behind its pace starts its pace again from where it is

}  // namespace

struct LiveSamples::Parts {
    mutable std::mutex lock;
    std::deque<std::vector<double>> waiting;
    std::uint64_t count = 0;
    double pacing = 0.0;
    std::optional<std::pair<Clock::time_point, double>> origin;  // of the pace: the clock, and the time of the run [s]
    bool hurried = false;
    Seconds waited{ 0.0 };
    std::optional<sms::link::FineTimer> timer;  // while there is a pace

    void keep(std::vector<double> sample)
    {
        const std::lock_guard held(lock);
        waiting.push_back(std::move(sample));
        ++count;
    }

    /// When the run may go on after `t` [s]; none: now.
    std::optional<Clock::time_point> due_at(double t)
    {
        const std::lock_guard held(lock);
        const auto now = Clock::now();
        if (pacing <= 0.0 || hurried) {
            return {};
        }
        if (!origin) {
            origin.emplace(now, t);
        }
        const auto due = origin->first + std::chrono::duration_cast<Clock::duration>(Seconds((t - origin->second) / pacing));
        if (now - due > kCatchUpLimit) {  // slower than the pace: no rush to catch up
            origin.emplace(now, t);
            return {};
        }
        return due > now ? std::optional(due) : std::nullopt;
    }

    /// Whether the pace that a wait counts from is still there.
    bool holds() const
    {
        const std::lock_guard held(lock);
        return origin.has_value() && !hurried;
    }

    void wait(double t)
    {
        const auto due = due_at(t);
        if (!due) {
            return;
        }
        const auto start = Clock::now();
        sms::link::without_python([this, &due] {
            while (holds() && Clock::now() < *due) {
                std::this_thread::sleep_until(std::min(*due, Clock::now() + std::chrono::duration_cast<Clock::duration>(kSlice)));
            }
        });
        const std::lock_guard held(lock);
        waited += Clock::now() - start;
    }
};

LiveSamples::LiveSamples() : parts_(std::make_unique<Parts>()) {}
LiveSamples::~LiveSamples() = default;

void LiveSamples::setPacing(double factor)
{
    const std::lock_guard held(parts_->lock);
    parts_->pacing = std::max(factor, 0.0);
    parts_->origin.reset();
    if (parts_->pacing <= 0.0) {
        parts_->timer.reset();
    } else if (!parts_->timer) {
        parts_->timer.emplace();
    }
}

void LiveSamples::hurry()
{
    const std::lock_guard held(parts_->lock);
    parts_->hurried = true;
}

std::vector<double> LiveSamples::take(std::uint64_t limit)
{
    std::deque<std::vector<double>> taken;
    {
        const std::lock_guard held(parts_->lock);
        std::deque<std::vector<double>>& waiting = parts_->waiting;
        if (limit >= waiting.size()) {
            taken.swap(waiting);
        } else {
            const auto end = waiting.begin() + static_cast<std::ptrdiff_t>(limit);
            taken.assign(std::make_move_iterator(waiting.begin()), std::make_move_iterator(end));
            waiting.erase(waiting.begin(), end);
        }
    }
    std::vector<double> numbers;
    for (const std::vector<double>& sample : taken) {
        numbers.insert(numbers.end(), sample.begin(), sample.end());
    }
    return numbers;
}

std::uint64_t LiveSamples::pending() const
{
    const std::lock_guard held(parts_->lock);
    return parts_->waiting.size();
}

std::uint64_t LiveSamples::count() const
{
    const std::lock_guard held(parts_->lock);
    return parts_->count;
}

double LiveSamples::waitedS() const
{
    const std::lock_guard held(parts_->lock);
    return parts_->waited.count();
}

std::uint64_t storageLevelAddress(std::uint64_t payload)
{
    return reinterpret_cast<std::uint64_t>(&reinterpret_cast<const DataStorageStatusMsgPayload*>(payload)->storageLevel);
}

void LiveProbe::addNumber(std::uint64_t address, double instead)
{
    numbers_.push_back({ reinterpret_cast<const double*>(address), instead });
}

void LiveProbe::setTimes(std::uint64_t firstNs, std::uint64_t everyNs, double offsetS)
{
    next_ns_ = firstNs;
    every_ns_ = everyNs;
    offset_s_ = offsetS;
}

void LiveProbe::UpdateState(std::uint64_t CurrentSimNanos)
{
    if (samples_ == nullptr || every_ns_ == 0 || CurrentSimNanos < next_ns_) {
        return;
    }
    next_ns_ += ((CurrentSimNanos - next_ns_) / every_ns_ + 1) * every_ns_;
    const double t = static_cast<double>(CurrentSimNanos) * 1e-9 + offset_s_;  // [s]
    std::vector<double> sample;
    sample.reserve(numbers_.size() + 1);
    sample.push_back(t);
    for (const Number& number : numbers_) {
        sample.push_back(number.at != nullptr ? *number.at : number.instead);
    }
    samples_->parts_->keep(std::move(sample));
    samples_->parts_->wait(t);
}
