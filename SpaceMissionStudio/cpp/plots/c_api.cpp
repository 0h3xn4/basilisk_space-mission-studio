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

#include "time_plot.h"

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
