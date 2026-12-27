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

// The first window of the C++ app: open a scenario, run it in Basilisk, watch and read its results.

#pragma once

#include "engine_process.h"

#include <QMainWindow>

class QLabel;
class QListWidget;
class QProgressBar;
class QPushButton;

namespace sms {

class TimePlot;

class RunWindow : public QMainWindow
{
    Q_OBJECT

  public:
    explicit RunWindow(EngineCommand command, QWidget* parent = nullptr);

    /// Takes a scenario file to run; false (and says why) when it is not one.
    bool openScenario(const QString& path);
    RunResultPtr result() const { return result_; }

  public slots:
    void run();
    void cancel();

  signals:
    void runEnded(); ///< finished, cancelled or failed

  private:
    void showSeries(const QString& name);
    void showGrown(const SeriesList& grown);
    void showResult(const RunResultPtr& result);
    void ended(const QString& state);

    EngineProcess engine_;
    QString path_;
    QStringList live_; // the series shown while the run goes: each spacecraft's position
    RunResultPtr result_;
    int run_ = 0;
    QLabel* file_;
    QLabel* state_;
    QPushButton* runButton_;
    QPushButton* cancelButton_;
    QProgressBar* progress_;
    QListWidget* names_;
    TimePlot* plot_;
};

} // namespace sms
