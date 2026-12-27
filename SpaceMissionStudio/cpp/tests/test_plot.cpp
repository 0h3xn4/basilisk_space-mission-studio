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

#include "time_plot.h"

#include <QElapsedTimer>
#include <QPainter>
#include <QTest>
#include <QWheelEvent>

#include <cmath>

namespace {

sms::PlotLine
wave(int count)
{
    sms::PlotLine line{"wave", {}, {}};
    for (int i = 0; i < count; ++i) {
        line.time_s.push_back(i);
        line.values.push_back(std::sin(1.0e-3 * i));
    }
    return line;
}

} // namespace

class TestPlot : public QObject
{
    Q_OBJECT

  private slots:
    void marksAreRound()
    {
        QVERIFY((sms::axisMarks(0.0, 10.0, 5) == std::vector<double>{0, 2, 4, 6, 8, 10}));
        const auto marks = sms::axisMarks(-0.13, 0.31, 4);
        QCOMPARE(marks.size(), std::size_t{2}); // 0 and 0.2
        QVERIFY(sms::axisMarks(1.0, 1.0, 5).empty());
        QVERIFY(sms::axisMarks(0.0, std::nan(""), 5).empty());
    }

    void theLineIsPaintedInItsColour()
    {
        sms::TimePlot plot;
        plot.resize(600, 400);
        QPalette light;
        light.setColor(QPalette::Base, Qt::white);
        light.setColor(QPalette::Text, Qt::black);
        plot.setPalette(light);
        QFont grey = plot.font(); // letters smoothed with coloured edges would count as a blue line
        grey.setStyleStrategy(QFont::NoSubpixelAntialias);
        plot.setFont(grey);
        const auto painted = [&] {
            const QImage image = plot.grab().toImage();
            int count = 0;
            for (int y = 0; y < image.height(); ++y) {
                for (int x = 0; x < image.width(); ++x) {
                    const QColor c = image.pixelColor(x, y);
                    count += c.blue() > c.red() + 60 && c.blue() > c.green() + 60;
                }
            }
            return count;
        };
        QCOMPARE(painted(), 0);
        plot.setLines({wave(5000)});
        QVERIFY(painted() > 300);
    }

    void theWheelZoomsAndADoubleClickShowsAll()
    {
        sms::TimePlot plot;
        plot.resize(600, 400);
        plot.show();
        plot.setLines({wave(1001)});
        QCOMPARE(plot.timeRange(), std::pair(0.0, 1000.0));
        const QPointF middle(350, 200);
        QWheelEvent wheel(middle, plot.mapToGlobal(middle), {}, {0, 240}, Qt::NoButton, Qt::NoModifier,
                          Qt::NoScrollPhase, false);
        QCoreApplication::sendEvent(&plot, &wheel);
        const auto [from, to] = plot.timeRange();
        QVERIFY(from > 0.0 && to < 1000.0);
        QVERIFY(std::abs((to - from) - 640.0) < 1.0e-6);
        QTest::mouseDClick(&plot, Qt::LeftButton);
        QCOMPARE(plot.timeRange(), std::pair(0.0, 1000.0));
    }

    void aConstantLineHasRoomAroundIt()
    {
        sms::TimePlot plot;
        plot.setLines({{"e", {0, 1, 2}, {0, 0, 0}}});
        const auto [low, high] = plot.valueRange();
        QVERIFY(low < 0.0 && high > 0.0);
    }

    void aLongLineDrawsQuickly()
    {
        sms::TimePlot plot;
        plot.resize(1200, 700);
        plot.setLines({wave(1000000), wave(1000000), wave(1000000)});
        plot.grab(); // fonts and caches
        QElapsedTimer timer;
        timer.start();
        plot.grab();
        const double ms = static_cast<double>(timer.nsecsElapsed()) / 1.0e6;
        qInfo("three lines of a million samples: %.1f ms", ms);
        QVERIFY2(ms < 200.0, "a repaint of three million samples takes too long");
    }
};

QTEST_MAIN(TestPlot)
#include "test_plot.moc"
