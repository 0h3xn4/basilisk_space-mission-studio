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

// A plot of values against time, painted natively: no web page (decision CPP-4).

#pragma once

#include <QColor>
#include <QRectF>
#include <QString>
#include <QWidget>

#include <utility>
#include <vector>

#if defined(SMS_PLOTS_BUILD)
#define SMS_PLOTS_API Q_DECL_EXPORT
#else
#define SMS_PLOTS_API Q_DECL_IMPORT
#endif

namespace sms {

/// One line: its name in the legend, and its samples.
struct PlotLine
{
    QString name;
    std::vector<double> time_s; ///< [s], never falling
    std::vector<double> values;
};

/// Round axis marks from `low` to `high`, about `wanted` of them (1, 2 or 5 times a power of ten apart).
SMS_PLOTS_API std::vector<double>
axisMarks(double low, double high, int wanted);

/// Several lines over one time axis. The wheel zooms in time about the pointer, a drag moves along it, and a double
/// click shows everything again. A line of any length draws in a time set by the plot's width: only the least and
/// the greatest sample of each pixel column are drawn.
class SMS_PLOTS_API TimePlot : public QWidget
{
    Q_OBJECT

  public:
    explicit TimePlot(QWidget* parent = nullptr);

    void setTitle(const QString& title, const QString& units);
    void setLines(std::vector<PlotLine> lines);
    /// Adds samples to the end of line `index`, as a run sends them.
    void append(std::size_t index, const std::vector<double>& time_s, const std::vector<double>& values);

    const std::vector<PlotLine>& lines() const { return lines_; }
    std::pair<double, double> timeRange() const;    ///< [s] shown now
    std::pair<double, double> valueRange() const;   ///< shown now, in the plot's units
    void showTimeRange(double from_s, double to_s); ///< [s]
    void showAll();

    QSize sizeHint() const override { return {640, 360}; }
    QSize minimumSizeHint() const override { return {240, 160}; }

  protected:
    void paintEvent(QPaintEvent* event) override;
    void wheelEvent(QWheelEvent* event) override;
    void mousePressEvent(QMouseEvent* event) override;
    void mouseMoveEvent(QMouseEvent* event) override;
    void mouseDoubleClickEvent(QMouseEvent* event) override;

  private:
    QRectF area() const;
    std::pair<double, double> fullTimeRange() const;

    QString title_;
    QString units_;
    std::vector<PlotLine> lines_;
    bool all_ = true;    // the whole time range, following new samples
    double from_s_ = 0.0; // [s] the range shown when not all_
    double to_s_ = 1.0;   // [s]
    double dragged_ = 0.0;
};

} // namespace sms
