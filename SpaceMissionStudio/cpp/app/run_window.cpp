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

#include "run_window.h"

#include "time_plot.h"

#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QListWidget>
#include <QProgressBar>
#include <QPushButton>
#include <QSplitter>
#include <QVBoxLayout>

#include <algorithm>

namespace sms {

RunWindow::RunWindow(EngineCommand command, QWidget* parent)
  : QMainWindow(parent)
  , engine_(std::move(command))
  , file_(new QLabel(tr("No scenario open")))
  , state_(new QLabel)
  , runButton_(new QPushButton(tr("Run")))
  , cancelButton_(new QPushButton(tr("Cancel")))
  , progress_(new QProgressBar)
  , names_(new QListWidget)
  , plot_(new TimePlot)
{
    setWindowTitle(tr("Space Mission Studio (C++ preview)"));
    resize(1100, 650);
    auto* open = new QPushButton(tr("Open scenario"));
    runButton_->setObjectName(QStringLiteral("run"));
    cancelButton_->setObjectName(QStringLiteral("cancel"));
    names_->setObjectName(QStringLiteral("series"));
    state_->setObjectName(QStringLiteral("state"));
    names_->setAccessibleName(tr("Results"));
    progress_->setRange(0, 1000);
    progress_->setTextVisible(false);
    runButton_->setEnabled(false);
    cancelButton_->setEnabled(false);
    state_->setWordWrap(true);
    state_->setTextInteractionFlags(Qt::TextSelectableByMouse);

    auto* bar = new QHBoxLayout;
    bar->addWidget(open);
    bar->addWidget(file_, 1);
    bar->addWidget(progress_);
    bar->addWidget(runButton_);
    bar->addWidget(cancelButton_);
    auto* parts = new QSplitter;
    parts->addWidget(names_);
    parts->addWidget(plot_);
    parts->setStretchFactor(1, 1);
    parts->setSizes({280, 820});
    auto* page = new QWidget;
    auto* column = new QVBoxLayout(page);
    column->addLayout(bar);
    column->addWidget(parts, 1);
    column->addWidget(state_);
    setCentralWidget(page);

    connect(open, &QPushButton::clicked, this, [this] {
        const QString path = QFileDialog::getOpenFileName(this, tr("Open scenario"), {}, tr("Scenario files (*.json)"));
        if (!path.isEmpty()) {
            openScenario(path);
        }
    });
    connect(runButton_, &QPushButton::clicked, this, &RunWindow::run);
    connect(cancelButton_, &QPushButton::clicked, this, &RunWindow::cancel);
    connect(names_, &QListWidget::currentTextChanged, this, &RunWindow::showSeries);

    connect(&engine_, &EngineProcess::phase, this, [this](int number, const QString& text) {
        if (number == run_) {
            state_->setText(text);
        }
    });
    connect(&engine_, &EngineProcess::progress, this, [this](int number, double fraction, const SeriesList& grown) {
        if (number == run_) {
            progress_->setValue(static_cast<int>(1000.0 * fraction));
            state_->setText(tr("Propagating: %1 %").arg(100.0 * fraction, 0, 'f', 0));
            showGrown(grown);
        }
    });
    connect(&engine_, &EngineProcess::finished, this, [this](int number, const RunResultPtr& result) {
        if (number == run_) {
            showResult(result);
        }
    });
    connect(&engine_, &EngineProcess::failed, this, [this](int number, const QString& message) {
        if (number == run_) {
            ended(tr("The run failed: %1").arg(message));
        }
    });
}

bool
RunWindow::openScenario(const QString& path)
{
    QFile file(path);
    const auto json = file.open(QIODevice::ReadOnly) ? QJsonDocument::fromJson(file.readAll()) : QJsonDocument();
    const QJsonArray spacecraft = json.object().value(u"spacecraft").toArray();
    if (spacecraft.isEmpty()) {
        state_->setText(tr("%1 is not a scenario file: it has no spacecraft").arg(path));
        return false;
    }
    path_ = QFileInfo(path).absoluteFilePath();
    live_.clear();
    for (const QJsonValue& one : spacecraft) {
        live_ << one.toObject().value(u"name").toString() + QStringLiteral(".position_N");
    }
    file_->setText(json.object().value(u"name").toString(QFileInfo(path).fileName()));
    file_->setToolTip(path_);
    state_->setText(tr("Ready to run"));
    runButton_->setEnabled(true);
    return true;
}

void
RunWindow::run()
{
    if (path_.isEmpty() || cancelButton_->isEnabled()) {
        return;
    }
    result_.reset();
    names_->clear();
    plot_->setTitle(live_.first(), QStringLiteral("m"));
    plot_->setLines({{tr("x"), {}, {}}, {tr("y"), {}, {}}, {tr("z"), {}, {}}});
    progress_->setValue(0);
    runButton_->setEnabled(false);
    cancelButton_->setEnabled(true);
    state_->setText(tr("Starting Basilisk"));
    run_ = engine_.run(path_, {live_.first()});
}

void
RunWindow::cancel()
{
    engine_.cancel();
    state_->setText(tr("Cancelling"));
}

void
RunWindow::showGrown(const SeriesList& grown)
{
    for (const Series& series : *grown) {
        if (series.name == live_.first()) {
            for (std::size_t k = 0; k < series.data.size(); ++k) {
                plot_->append(k, series.time_s, series.data[k]);
            }
        }
    }
}

void
RunWindow::showResult(const RunResultPtr& result)
{
    result_ = result;
    for (const Series& series : result->series) {
        names_->addItem(series.name);
    }
    const auto found = names_->findItems(live_.first(), Qt::MatchExactly);
    names_->setCurrentItem(found.isEmpty() ? names_->item(0) : found.first());
    QString state = result->cancelled ? tr("Cancelled: the results up to there are shown") : tr("Finished");
    if (!result->warnings.isEmpty()) {
        state += QStringLiteral("\n") + result->warnings.join(u'\n');
    }
    ended(state);
}

void
RunWindow::showSeries(const QString& name)
{
    const Series* series = result_ == nullptr ? nullptr : result_->find(name);
    if (series == nullptr) {
        return;
    }
    std::vector<PlotLine> lines;
    for (std::size_t k = 0; k < series->data.size(); ++k) {
        lines.push_back({series->columns.value(static_cast<qsizetype>(k)), series->time_s, series->data[k]});
    }
    plot_->setTitle(series->name, series->units);
    plot_->setLines(std::move(lines));
}

void
RunWindow::ended(const QString& state)
{
    progress_->setValue(0);
    runButton_->setEnabled(true);
    cancelButton_->setEnabled(false);
    state_->setText(state);
    emit runEnded();
}

} // namespace sms
