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

#include "sms_plots.h"

#include "figure_grid.h"
#include "time_plot.h"

#include <QJsonDocument>

int
sms_plots_abi(void)
{
    return 1;
}

const char*
sms_plots_qt(void)
{
    return QT_VERSION_STR;
}

void*
sms_time_plot_new(void* parent)
{
    return static_cast<QWidget*>(new sms::TimePlot(static_cast<QWidget*>(parent)));
}

void
sms_time_plot_title(void* plot, const char* title_utf8, const char* units_utf8)
{
    if (auto* widget = qobject_cast<sms::TimePlot*>(static_cast<QWidget*>(plot))) {
        widget->setTitle(QString::fromUtf8(title_utf8), QString::fromUtf8(units_utf8));
    }
}

void
sms_time_plot_lines(void* plot,
                    const char* const* names_utf8,
                    int64_t lines,
                    const double* time_s,
                    const double* values,
                    int64_t samples)
{
    auto* widget = qobject_cast<sms::TimePlot*>(static_cast<QWidget*>(plot));
    if (widget == nullptr || lines < 0 || samples < 0) {
        return;
    }
    std::vector<sms::PlotLine> shown(static_cast<std::size_t>(lines));
    for (int64_t k = 0; k < lines; ++k) {
        sms::PlotLine& line = shown[static_cast<std::size_t>(k)];
        line.name = QString::fromUtf8(names_utf8[k]);
        line.time_s.assign(time_s, time_s + samples);
        line.values.resize(static_cast<std::size_t>(samples));
        for (int64_t i = 0; i < samples; ++i) {
            line.values[static_cast<std::size_t>(i)] = values[i * lines + k];
        }
    }
    widget->setLines(std::move(shown));
}

namespace {

sms::FigureGrid*
gridOf(void* grid)
{
    return qobject_cast<sms::FigureGrid*>(static_cast<QWidget*>(grid));
}

} // namespace

void*
sms_figures_new(void* parent, sms_figures_event event)
{
    auto* grid = new sms::FigureGrid(static_cast<QWidget*>(parent));
    if (event != nullptr) {
        QObject::connect(grid, &sms::FigureGrid::hovered, grid, [event](int k, double x) { event('h', k, x); });
        QObject::connect(grid, &sms::FigureGrid::clicked, grid, [event](int k, double x) { event('c', k, x); });
        QObject::connect(grid, &sms::FigureGrid::selected, grid, [event](int k) { event('s', k, 0.0); });
        QObject::connect(grid, &sms::FigureGrid::lineageAsked, grid, [event](int k) { event('l', k, 0.0); });
    }
    return static_cast<QWidget*>(grid);
}

void
sms_figures_cells(void* grid,
                  int count,
                  int columns,
                  int selected,
                  const char* surface,
                  const char* border,
                  const char* accent,
                  int lineage)
{
    if (auto* figures = gridOf(grid)) {
        figures->setColours(sms::readColour(QString::fromUtf8(surface)),
                            sms::readColour(QString::fromUtf8(border)),
                            sms::readColour(QString::fromUtf8(accent)));
        figures->setLineageShown(lineage != 0);
        figures->setCells(count, columns);
        figures->setSelected(selected);
    }
}

int
sms_figures_set(void* grid,
                int index,
                const char* json_utf8,
                int linked,
                const double* values,
                const int64_t* starts,
                int64_t arrays)
{
    auto* figures = gridOf(grid);
    const QJsonDocument spec = QJsonDocument::fromJson(json_utf8);
    if (figures == nullptr || !spec.isObject() || arrays < 0) {
        return 1;
    }
    std::vector<std::span<const double>> given;
    for (int64_t k = 0; k < arrays; ++k) {
        given.emplace_back(values + starts[k], static_cast<std::size_t>(starts[k + 1] - starts[k]));
    }
    figures->setFigure(index, sms::readFigure(spec.object(), given), linked != 0);
    return 0;
}

void
sms_figures_select(void* grid, int index)
{
    if (auto* figures = gridOf(grid)) {
        figures->setSelected(index);
    }
}

void
sms_figures_cursor(void* grid, const double* x, int count)
{
    if (auto* figures = gridOf(grid)) {
        for (int k = 0; k < std::min(count, figures->count()); ++k) {
            figures->view(k)->setCursorAt(x[k]);
        }
    }
}

void
sms_figures_picture(void* grid,
                    int index,
                    int format,
                    int width,
                    int height,
                    const char* footer_utf8,
                    void (*take)(const char* bytes, int64_t size))
{
    if (const auto* figures = gridOf(grid)) {
        const QByteArray bytes = figures->picture(index, format == 's', {width, height}, QString::fromUtf8(footer_utf8));
        take(bytes.constData(), bytes.size());
    }
}
