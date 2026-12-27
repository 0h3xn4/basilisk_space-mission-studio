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

// Basilisk runs in a Python process of their own (decision CPP-2).

#pragma once

#include "frames.h"

#include <QObject>
#include <QStringList>
#include <QThread>

#include <memory>
#include <vector>

namespace sms {

/// The results of a run, shared and never changed.
struct RunResult
{
    std::vector<Series> series;
    QStringList warnings;
    bool cancelled = false;

    const Series* find(const QString& name) const;
};
using RunResultPtr = std::shared_ptr<const RunResult>;
using SeriesList = std::shared_ptr<const std::vector<Series>>;

/// How to start the engine host.
struct EngineCommand
{
    QString python;     ///< the interpreter that has spacemissionstudio and Basilisk
    QString pythonPath; ///< a folder to add to PYTHONPATH, or empty

    /// SMS_ENGINE_PYTHON and SMS_ENGINE_PYTHONPATH, else the "python3" ("python" on Windows) of PATH.
    static EngineCommand fromEnvironment();
};

/// One engine host. The process is read and its numbers are unpacked in a thread of this object, so neither a run
/// nor a large result holds the window. Every signal comes on the thread that made the object.
class EngineProcess : public QObject
{
    Q_OBJECT

  public:
    explicit EngineProcess(EngineCommand command, QObject* parent = nullptr);
    ~EngineProcess() override; ///< ends the process, also in the middle of a run

    /// Runs the scenario in `path`. The host is started when there is none. `live` names the series to send as they
    /// grow. Returns the run's number, which its signals carry.
    int run(const QString& path, const QStringList& live = {});
    /// Ends the run at its next checkpoint; it then finishes with `cancelled` and its results up to there.
    void cancel();

  signals:
    void phase(int run, const QString& text);
    void progress(int run, double fraction, sms::SeriesList grown);
    void finished(int run, sms::RunResultPtr result);
    /// The run failed, or the host ended in the middle of it: why.
    void failed(int run, const QString& message);
    /// What Basilisk and the host print.
    void printed(const QString& text);

  private:
    class Link;
    QThread thread_;
    Link* link_;
    int runs_ = 0;
};

} // namespace sms

Q_DECLARE_METATYPE(sms::RunResultPtr)
Q_DECLARE_METATYPE(sms::SeriesList)
