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
/// What the modules have in common that keep logs under the names of the Python
/// code that they replace.

#pragma once

#include "logs.hpp"
#include "numbers.hpp"

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"

#include <cstdint>
#include <map>
#include <string>
#include <vector>

/// @brief A module that keeps logs.
class LoggedModule : public SysModel {
  public:
    LoggedModule() = default;
    ~LoggedModule() override = default;

    /// @brief One of the logs, by its name in Python. A log of vectors has their numbers one after the other.
    std::vector<double> log(const std::string& name) const
    {
        const auto found = logs_.find(name);
        return found == logs_.end() ? std::vector<double>{} : found->second;
    }

    double logInterval = 0.0; //!< [s] between two records

#ifndef SWIG
  protected:
    template <typename Payload> void send(Message<Payload>& message, Payload payload, uint64_t now)
    {
        message.write(&payload, moduleID, now);
    }
    bool due(double t) { return thinner_.due(t, logInterval); }
    void record(const char* name, double value) { logs_[name].push_back(value); }
    template <typename Numbers> void recordAll(const char* name, const Numbers& values)
    {
        std::vector<double>& log = logs_[name];
        log.insert(log.end(), values.begin(), values.end());
    }
    /// The next record is due at once, and the logs are empty.
    void startLogs()
    {
        thinner_ = {};
        logs_.clear();
    }

  private:
    sms::steps::LogThinner thinner_;
    std::map<std::string, std::vector<double>, std::less<>> logs_;
#endif
};
