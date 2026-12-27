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

#include "figure_grid.h"

#include <QApplication>
#include <QElapsedTimer>
#include <QImage>
#include <QJsonArray>
#include <QJsonDocument>
#include <QMouseEvent>
#include <QSignalSpy>
#include <QTest>

#include <array>
#include <cmath>
#include <limits>

namespace {

constexpr double kNone = std::numeric_limits<double>::quiet_NaN();

/// The figure of one line `y` over `x`, with `more` in its layout.
sms::Figure
figureOf(const std::vector<double>& x, const std::vector<double>& y, const QByteArray& more = "", const QByteArray& trace = "")
{
    const QByteArray json = R"({"data": [{"name": "a", "x": {"array": 0}, "y": {"array": 1}, "line": {"color": "#ff0000"})" +
                            trace + R"(}], "layout": {"margin": {"l": 60, "r": 20, "t": 40, "b": 40})" + more + "}}";
    QJsonParseError error;
    const QJsonDocument spec = QJsonDocument::fromJson(json, &error);
    Q_ASSERT_X(error.error == QJsonParseError::NoError, "figureOf", json.constData());
    return sms::readFigure(spec.object(), {x, y});
}

QPoint
onPlot(const sms::FigureView& view, double acrossX, double downY)
{
    const QRectF area = sms::plotArea(view.figure(), view.shown(), view.size(), view.font());
    return QPointF(area.left() + acrossX * area.width(), area.top() + downY * area.height()).toPoint();
}

/// Sent straight to the widget: QTest::mouseMove moves the system's cursor, and an event may or may not follow.
void
moveTo(QWidget* view, QPoint at, Qt::MouseButtons buttons = {})
{
    QMouseEvent event(QEvent::MouseMove, QPointF(at), QPointF(view->mapToGlobal(at)), Qt::NoButton, buttons, {});
    QApplication::sendEvent(view, &event);
}

void
drag(QWidget* view, QPoint from, QPoint to)
{
    QTest::mousePress(view, Qt::LeftButton, {}, from);
    moveTo(view, (from + to) / 2, Qt::LeftButton);
    moveTo(view, to, Qt::LeftButton);
    QTest::mouseRelease(view, Qt::LeftButton, {}, to);
}

} // namespace

class TestFigures : public QObject
{
    Q_OBJECT

  private slots:
    void theRangeHoldsTheLineWithRoomAboveAndBelow()
    {
        const auto figure = figureOf({0, 1, 2}, {10, kNone, 20});
        QCOMPARE(sms::autoRange(figure, true), sms::Range(0.0, 2.0));
        const auto [low, high] = sms::autoRange(figure, false);
        QVERIFY(low < 10.0 && low > 9.0 && high > 20.0 && high < 21.0);
    }

    void aSteadyLineAndAnEmptyOneHaveARange()
    {
        QCOMPARE(sms::autoRange(figureOf({0, 1}, {5, 5}), false), sms::Range(4.0, 6.0));
        QCOMPARE(sms::autoRange(figureOf({}, {}), false), sms::Range(0.0, 1.0));
        const auto included = figureOf({0, 1}, {5, 5}, R"(, "yaxis": {"autorangeoptions": {"include": [0, 10]}})");
        const auto [low, high] = sms::autoRange(included, false);
        QVERIFY(low <= 0.0 && high > 10.0);
    }

    void aGivenRangeStays()
    {
        const auto figure = figureOf({0, 1}, {0, 9}, R"(, "yaxis": {"range": [0.0, 1.02]})");
        sms::FigureView view;
        view.setFigure(figure);
        QCOMPARE(view.shown().y, sms::Range(0.0, 1.02));
    }

    void largeNumbersAreDigitsNotPowersOfTen()
    {
        sms::Axis axis;
        axis.grouped = true;
        const auto marks = sms::marksOf(axis, {0.0, 7.0e6}, 7);
        QCOMPARE(marks.size(), std::size_t{8});
        QCOMPARE(marks[7].text, QStringLiteral("7,000,000"));
        QCOMPARE(sms::marksOf(axis, {-0.002, 0.002}, 4)[0].text, QStringLiteral("−0.002"));
        QCOMPARE(sms::valueText(axis, 6778136.6, {6.7e6, 6.9e6}), QStringLiteral("6,778,137"));
    }

    void datesAreWrittenWithTheirDay()
    {
        sms::Axis axis;
        axis.kind = sms::Axis::Kind::Date;
        const double start = 1893456000.0e3; // [ms] 2030-01-01 00:00 UTC
        const auto hours = sms::marksOf(axis, {start, start + 6.0 * 3600.0e3}, 6);
        QCOMPARE(hours.size(), std::size_t{7});
        QCOMPARE(hours[0].text, QStringLiteral("00:00\nJan 1, 2030"));
        QCOMPARE(hours[2].text, QStringLiteral("02:00"));
        const auto months = sms::marksOf(axis, {start, start + 365.0 * 86400.0e3}, 6);
        QCOMPARE(months[0].text, QStringLiteral("Jan\n2030"));
        QCOMPARE(months[1].text, QStringLiteral("Mar"));
        QCOMPARE(sms::valueText(axis, start + 1.0e3, {start, start + 1.0e6}), QStringLiteral("Jan 1, 2030, 00:00:01"));
    }

    void theHoverTemplateIsFilledIn()
    {
        const auto figure = figureOf({1.23456, 2}, {3.0, 4.0}, "", R"(, "hovertemplate": "Run 7: %{y:.4g}<br>at %{x:.3f} hr<extra></extra>")");
        QCOMPARE(sms::hoverTextOf(figure, figure.traces[0], 0, {0, 2}, {0, 4}), QStringLiteral("Run 7: 3\nat 1.235 hr"));
    }

    void theNearestPointSkipsGaps()
    {
        const auto figure = figureOf({0, 1, 2, 3}, {5, kNone, kNone, 8});
        QCOMPARE(sms::nearestPoint(figure.traces[0], 1.2), std::size_t{0});
        QCOMPARE(sms::nearestPoint(figure.traces[0], 1.9), std::size_t{3});
        QCOMPARE(sms::nearestPoint(figureOf({0}, {kNone}).traces[0], 0.0), std::size_t{1});
    }

    void aDragZoomsEveryLinkedFigureAndADoubleClickShowsAll()
    {
        sms::FigureGrid grid;
        grid.resize(900, 700);
        grid.setCells(3, 1);
        for (int k = 0; k < 3; ++k) {
            grid.setFigure(k, figureOf({0, 5, 10}, {0, 5, 10}), k != 2);
        }
        grid.show();
        QVERIFY(QTest::qWaitForWindowExposed(&grid));
        auto* first = grid.view(0);
        const sms::Range values = first->shown().y;
        drag(first, onPlot(*first, 0.2, 0.5), onPlot(*first, 0.6, 0.5));
        for (int k = 0; k < 2; ++k) {
            QVERIFY(std::abs(grid.view(k)->shown().x.first - 2.0) < 0.05);
            QVERIFY(std::abs(grid.view(k)->shown().x.second - 6.0) < 0.05);
        }
        QCOMPARE(first->shown().y, values); // a flat drag leaves the values
        QCOMPARE(grid.view(2)->shown().x, sms::Range(0.0, 10.0));
        QTest::mouseDClick(first, Qt::LeftButton, {}, onPlot(*first, 0.5, 0.5));
        QCOMPARE(first->shown().x, sms::Range(0.0, 10.0));
        QCOMPARE(grid.view(1)->shown().x, sms::Range(0.0, 10.0));
    }

    void theZoomStaysWhenARunSendsMore()
    {
        sms::FigureView view;
        view.setFigure(figureOf({0, 5, 10}, {0, 5, 10}));
        view.showX(sms::Range(2.0, 4.0));
        view.setFigure(figureOf({0, 5, 10, 15}, {0, 5, 10, 15}));
        QCOMPARE(view.shown().x, sms::Range(2.0, 4.0));
        view.setFigure(figureOf({0, 5, 10}, {0, 5, 10}, R"(, "title": {"text": "Another"})"));
        QCOMPARE(view.shown().x, sms::Range(0.0, 10.0));
    }

    void thePointerAndAClickSayWhereTheyAre()
    {
        sms::FigureGrid grid;
        grid.resize(600, 400);
        grid.setCells(1, 1);
        grid.setFigure(0, figureOf({0, 1, 2, 3, 4}, {0, 1, 4, 9, 16}, R"(, "hovermode": "x unified")"), true);
        grid.show();
        QVERIFY(QTest::qWaitForWindowExposed(&grid));
        QSignalSpy hovered(&grid, &sms::FigureGrid::hovered);
        QSignalSpy clicked(&grid, &sms::FigureGrid::clicked);
        QSignalSpy selected(&grid, &sms::FigureGrid::selected);
        auto* view = grid.view(0);
        moveTo(view, onPlot(*view, 0.52, 0.5));
        QVERIFY(!hovered.empty());
        QCOMPARE(hovered.last().at(1).toDouble(), 2.0);
        QTest::mouseClick(view, Qt::LeftButton, {}, onPlot(*view, 0.74, 0.5));
        QCOMPARE(clicked.count(), 1);
        QCOMPARE(clicked[0].at(1).toDouble(), 3.0);
        QCOMPARE(selected.count(), 0);
        QTest::mouseClick(view, Qt::LeftButton, {}, QPoint(4, 390)); // beside the plot
        QCOMPARE(selected.count(), 1);
        moveTo(view, QPoint(4, 390));
        QVERIFY(std::isnan(hovered.last().at(1).toDouble()));
    }

    void aClickInTheLegendHidesALine()
    {
        const std::vector<double> x{0, 1};
        const std::vector<double> y{0, 1};
        const auto spec = QJsonDocument::fromJson(R"({"data": [
            {"name": "first", "x": {"array": 0}, "y": {"array": 1}}, {"name": "second", "x": {"array": 0}, "y": {"array": 1}}],
            "layout": {"showlegend": true, "legend": {"orientation": "h", "y": 1.02}, "margin": {"l": 60, "r": 20, "t": 60, "b": 40}}})");
        sms::FigureView view;
        view.resize(600, 400);
        view.setFigure(sms::readFigure(spec.object(), {x, y}));
        const QRectF area = sms::plotArea(view.figure(), view.shown(), view.size(), view.font());
        const QPoint last = QPointF(area.right() - 30.0, area.top() - 12.0).toPoint();
        QTest::mouseClick(&view, Qt::LeftButton, {}, last);
        QVERIFY(view.figure().traces[0].visible);
        QVERIFY(!view.figure().traces[1].visible);
        view.setFigure(sms::readFigure(spec.object(), {x, y})); // the next samples of a run
        QVERIFY(!view.figure().traces[1].visible);
        QTest::mouseClick(&view, Qt::LeftButton, {}, last);
        QVERIFY(view.figure().traces[1].visible);
    }

    void aPictureHoldsTheLineTheTitleAndTheFooter()
    {
        sms::FigureGrid grid;
        grid.setCells(1, 1);
        grid.setFigure(0, figureOf({0, 1}, {0, 1}, R"(, "title": {"text": "Altitude<br><span>t0 = 2030</span>"})"), true);
        const QByteArray svg = grid.picture(0, true, {700, 450}, QStringLiteral("Run 1 <today>"));
        QVERIFY(svg.startsWith("<svg"));
        for (const char* text : {"Altitude", "t0 = 2030", "Run 1 &lt;today&gt;", "#ff0000"}) {
            QVERIFY2(svg.contains(text), text);
        }
        const QImage png = QImage::fromData(grid.picture(0, false, {700, 450}, {}));
        QCOMPARE(png.size(), QSize(1400, 900));
        bool red = false;
        for (int x = 0; x < png.width() && !red; x += 3) {
            for (int y = 0; y < png.height() && !red; ++y) {
                red = png.pixelColor(x, y) == QColor(255, 0, 0);
            }
        }
        QVERIFY(red);
        QVERIFY(grid.picture(3, false, {700, 450}, {}).isEmpty());
    }

    void aMillionSamplesFollowTheMouse()
    {
        std::vector<double> x(1000000);
        std::vector<double> y(x.size());
        for (std::size_t k = 0; k < x.size(); ++k) {
            x[k] = static_cast<double>(k);
            y[k] = std::sin(1.0e-4 * x[k]) + 0.1 * std::sin(x[k]);
        }
        sms::FigureView view;
        view.resize(900, 500);
        view.setFigure(figureOf(x, y));
        view.grab();
        QElapsedTimer timer;
        timer.start();
        for (int k = 0; k < 10; ++k) {
            view.showX(sms::Range(1.0e4 * k, 9.0e5));
            view.grab();
        }
        const double each = static_cast<double>(timer.nsecsElapsed()) / 1.0e7; // [ms]
        qInfo("a new zoom of a million samples: %.1f ms", each);
        QVERIFY(each < 250.0);
    }
};

QTEST_MAIN(TestFigures)
#include "test_figures.moc"
