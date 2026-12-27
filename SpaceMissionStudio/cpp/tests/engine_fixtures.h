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

// What the tests of real Basilisk runs share.

#pragma once

#include "engine_process.h"

#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QTimer>

#include <algorithm>
#include <cmath>
#include <vector>

namespace sms::fixtures {

inline const QString kSource = QStringLiteral(SMS_SOURCE_DIR);

inline QString
templatePath(const QString& stem)
{
    return QDir::cleanPath(kSource + "/spacemissionstudio/scenarios/templates/" + stem + ".json");
}

inline QJsonObject
readJson(const QString& path)
{
    QFile file(path);
    return file.open(QIODevice::ReadOnly) ? QJsonDocument::fromJson(file.readAll()).object() : QJsonObject();
}

/// The engine of this checkout: this source folder first on PYTHONPATH.
inline EngineCommand
engine()
{
    EngineCommand command = EngineCommand::fromEnvironment();
    command.pythonPath = QDir::cleanPath(kSource);
    return command;
}

/// A copy of a template in `folder` that flies `days`; its path.
inline QString
flying(const QString& stem, double days, const QString& folder)
{
    QJsonObject scenario = readJson(templatePath(stem));
    QJsonObject settings = scenario.value("sim_settings").toObject();
    settings.insert("duration_days", days);
    scenario.insert("sim_settings", settings);
    const QString path = folder + "/" + stem + ".json";
    QFile file(path);
    if (file.open(QIODevice::WriteOnly)) {
        file.write(QJsonDocument(scenario).toJson());
    }
    return path;
}

/// How long the event loop did not answer: a timer that should fire every 2 ms notes the longest wait and all
/// time beyond 50 ms (design rule 6: nothing over about 50 ms on the window's thread).
class HoldMeter : public QObject
{
  public:
    HoldMeter()
    {
        connect(&timer_, &QTimer::timeout, this, [this] {
            const double gap = static_cast<double>(clock_.nsecsElapsed()) / 1.0e6;
            clock_.start();
            longest_ = std::max(longest_, gap);
            beyond_ += gap > 50.0;
        });
        timer_.setTimerType(Qt::PreciseTimer);
        clock_.start();
        timer_.start(2);
    }
    double longest() const { return longest_; } ///< [ms]
    int beyond50ms() const { return beyond_; }

  private:
    QTimer timer_;
    QElapsedTimer clock_;
    double longest_ = 0.0;
    int beyond_ = 0;
};

/// Every difference between a run and the fingerprint of tests/golden/<stem>.json (tests/golden_capture.py): units,
/// columns, and per column its first, last, least, greatest and mean value, within `relative` of the column's
/// greatest magnitude. For series that are not angles.
inline QStringList
differences(const RunResult& result, const QString& stem, double relative)
{
    QStringList found;
    const QJsonObject golden =
        readJson(kSource + "/tests/golden/" + stem + ".json").value("run").toObject().value("series").toObject();
    if (golden.isEmpty()) {
        found << "no stored fingerprint for " + stem;
    }
    if (golden.size() != static_cast<qsizetype>(result.series.size())) {
        found << QString("%1 series, stored %2").arg(result.series.size()).arg(golden.size());
    }
    const auto check = [&](const QString& where, const std::vector<double>& column, const QJsonObject& stored,
                           double floor) {
        double least = column.front(), greatest = column.front(), sum = 0.0;
        for (const double value : column) {
            least = std::min(least, value);
            greatest = std::max(greatest, value);
            sum += value;
        }
        const double scale = std::max(std::abs(least), std::abs(greatest));
        const auto same = [&](const char* what, double value, double expected) {
            if (!(std::abs(value - expected) <= relative * scale + floor)) {
                found << QString("%1 %2: %3, stored %4").arg(where, what).arg(value, 0, 'g', 17).arg(expected, 0, 'g', 17);
            }
        };
        same("first", column.front(), stored.value("first").toDouble());
        same("last", column.back(), stored.value("last").toDouble());
        same("min", least, stored.value("min").toDouble());
        same("max", greatest, stored.value("max").toDouble());
        same("mean", sum / static_cast<double>(column.size()), stored.value("mean").toDouble());
    };
    for (const Series& series : result.series) {
        const QJsonObject stored = golden.value(series.name).toObject();
        if (stored.isEmpty()) {
            found << series.name + " is not in the stored fingerprint";
            continue;
        }
        if (series.units != stored.value("units").toString()) {
            found << series.name + " units " + series.units;
        }
        if (series.units == "rad" || series.units == "deg" || series.time_s.empty()) {
            continue; // angles of a circular orbit wrap and are ill-conditioned; the Python suite compares them
        }
        check(series.name + " time", series.time_s, stored.value("time_s").toObject(), 0.0);
        const QJsonArray columns = stored.value("data").toArray();
        if (columns.size() != static_cast<qsizetype>(series.data.size())) {
            found << series.name + " has another number of columns";
            continue;
        }
        const double floor = series.units == "-" ? 1.0e-9 : 0.0; // a circular orbit's eccentricity is noise
        for (std::size_t k = 0; k < series.data.size(); ++k) {
            check(series.name + " " + series.columns.value(static_cast<qsizetype>(k)), series.data[k],
                  columns.at(static_cast<qsizetype>(k)).toObject(), floor);
        }
    }
    return found;
}

} // namespace sms::fixtures
