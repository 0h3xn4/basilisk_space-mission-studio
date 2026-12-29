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


#include "mission_view.h"
#include "model_figure.h"

#include <QJsonArray>
#include <QTest>

#include <cmath>

using sms::MissionData;
using sms::MissionScene;
using sms::MissionView;
using sms::ModelFigure;
using sms::Vec3;

namespace {

/// A satellite of one triangle, three frames on a circle, its only triangle a solar array with a drive.
QJsonObject
runOf(const QJsonValue& angles)
{
    const QJsonArray still{1, 0, 0, 0, 1, 0, 0, 0, 1};
    const QJsonObject mesh{{"p", QJsonArray{0.0, 0.0, 0.0, 0.002, 0.0, 0.0, 0.0, 0.002, 0.0}},
                           {"n", QJsonArray{0, 0, 1, 0, 0, 1, 0, 0, 1}},
                           {"c", QJsonArray{1, 0, 0, 1, 0, 0, 1, 0, 0}}};
    const QJsonObject drive{{"array", "wing"},          {"runs", QJsonArray{QJsonArray{0, 1}}},
                            {"o", QJsonArray{0, 0, 0}}, {"a", QJsonArray{1, 0, 0}},
                            {"h", QJsonValue()},        {"a0", 5.0},
                            {"t0", 0.0},                {"angle", angles},
                            {"tip", QJsonValue()}};
    const QJsonArray places{QJsonArray{7000, 0, 0}, QJsonArray{0, 7000, 0}, QJsonArray{-7000, 0, 0}};
    const QJsonArray speeds{QJsonArray{0, 7.5, 0}, QJsonArray{-7.5, 0, 0}, QJsonArray{0, -7.5, 0}};
    const QJsonObject craft{{"name", "sat"},   {"size", 0.002},
                            {"pos", places},   {"vel", speeds},
                            {"alt", QJsonArray{622, 622, 622}}, {"dcm", QJsonArray{still, still, still}},
                            {"path", places},  {"mesh", mesh},
                            {"turns", QJsonArray{drive}}};
    return {{"epoch_ms", 1893486600000.0},
            {"times", QJsonArray{0, 1450, 2900}},
            {"body", QJsonObject{{"name", "Earth"}, {"radius", 6378.137}, {"flattening", 0.00335}, {"earth", true},
                                 {"rotation", QJsonArray{0.0, 0.1, 0.2}}}},
            {"sun", QJsonArray{places[0], places[0], places[0]}},
            {"crafts", QJsonArray{craft}},
            {"extent", 7700.0},
            {"orbit_fraction", 0.05}};
}

/// Two unit squares across x, "near" 1 m before "behind", and a dashed line with words between them, seen from +x.
ModelFigure
squares(bool parallel, bool axes = false)
{
    static const std::vector<double> kNear{1, -0.5, -0.5, 1, 0.5, -0.5, 1, 0.5, 0.5, 1, -0.5, 0.5};
    static const std::vector<double> kBehind{0, -0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5};
    static const std::vector<double> kCorners{0, 1, 2, 0, 2, 3};
    static const std::vector<double> kLine{0.5, 0, 2, 0.5, 1, 2, std::nan(""), 0, 0, 0.5, 1, 3};
    const auto square = [](const char* name, int points) {
        return QJsonObject{{"name", name}, {"part", name}, {"hover", QStringLiteral("a square, ") + name},
                           {"points", QJsonObject{{"array", points}}}, {"triangles", QJsonObject{{"array", 2}}},
                           {"colour", "#808080"}, {"lighting", QJsonArray{1, 0, 0}}};
    };
    QJsonObject spec{{"traces", QJsonArray{square("behind", 1), square("near", 0),
                                           QJsonObject{{"name", "line"}, {"hover", "%{text}"}, {"lines", true},
                                                       {"words", true}, {"dashed", true}, {"width", 3},
                                                       {"texts", QJsonArray{"", "end"}},
                                                       {"points", QJsonObject{{"array", 3}}}, {"colour", "#ff0000"},
                                                       {"text", QJsonObject{{"array", 4}}}}}},
                     {"camera", QJsonObject{{"eye", QJsonArray{2, 0, 0}}, {"up", QJsonArray{0, 0, 1}},
                                            {"center", QJsonArray{0, 0, 0}}}},
                     {"parallel", parallel}, {"background", "#ffffff"}, {"ink", "#000000"}, {"revision", "1"}};
    if (axes) {
        spec["axes"] = QJsonObject{{"titles", QJsonArray{"x", "y", "z"}}, {"grid", "#dddddd"}, {"zero", "#888888"}};
    }
    static const std::vector<double> kWords{0, 1, 0, 1};
    return ModelFigure(spec, {kNear, kBehind, kCorners, kLine, kWords}, 0);
}

QJsonObject
craftOf(const QJsonObject& state)
{
    return state[u"crafts"][0].toObject();
}

} // namespace

class TestView3d : public QObject
{
    Q_OBJECT

  private slots:
    void aDrivenArrayTurnsWithTheFrame()
    {
        MissionScene scene;
        scene.load(MissionData::read(runOf(QJsonArray{0.0, 30.0, 60.0})), false);
        for (const auto& [frame, angle] : {std::pair<std::size_t, QString>{0, "0 0"}, {2, "60 0"}, {1, "30 0"}}) {
            scene.setFrame(frame);
            (void)scene.scene(QSize(200, 100), 1.0, true);
            QCOMPARE(craftOf(scene.state())[u"turned"][0].toString(), angle);
        }
    }

    void anArrayWithoutAnglesStaysAtItsStart()
    {
        MissionScene scene;
        scene.load(MissionData::read(runOf(QJsonValue())), false);
        (void)scene.scene(QSize(200, 100), 1.0, true);
        QCOMPARE(craftOf(scene.state())[u"turned"][0].toString(), QStringLiteral("5 0"));
    }

    /// Decision MB-37: a segment of an arm goes where its pose puts it, and stays at its only pose.
    void aSegmentOfAnArmGoesWhereItsJointsPutIt()
    {
        const QJsonArray start{1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0}, turned{0, -1, 0, 1, 0, 0, 0, 0, 1, 0.5, 0.25, 0};
        for (const auto& [poses, at] : {std::pair{QJsonArray{start, turned, start}, QJsonArray{0.5, 0.25, 0.0}},
                                        {QJsonArray{turned}, QJsonArray{0.5, 0.25, 0.0}},
                                        {QJsonArray{start}, QJsonArray{0.0, 0.0, 0.0}}}) {
            QJsonObject run = runOf(QJsonValue());
            QJsonObject craft = run[u"crafts"][0].toObject();
            craft[u"turns"] = QJsonArray{
              QJsonObject{{"segment", "fore"}, {"runs", QJsonArray{QJsonArray{0, 1}}}, {"pose", poses}}};
            run[u"crafts"] = QJsonArray{craft};
            MissionScene scene;
            scene.load(MissionData::read(run), false);
            scene.setFrame(1);
            (void)scene.scene(QSize(200, 100), 1.0, true);
            QCOMPARE(craftOf(scene.state())[u"segments"][0].toArray(), at);
        }
    }

    void newFramesComeBehindTheOldOnes()
    {
        MissionScene scene;
        scene.load(MissionData::read(runOf(QJsonArray{0.0})), false);
        scene.append({{"times", QJsonArray{4350}},
                      {"crafts", QJsonArray{QJsonObject{{"pos", QJsonArray{QJsonArray{0, -7000, 0}}},
                                                        {"vel", QJsonArray{QJsonArray{7.5, 0, 0}}},
                                                        {"alt", QJsonArray{622}},
                                                        {"dcm", QJsonArray{QJsonArray{1, 0, 0, 0, 1, 0, 0, 0, 1}}},
                                                        {"path", QJsonArray{QJsonArray{0, -7000, 0}}}}}},
                      {"rotation", QJsonArray{0.3}},
                      {"sun", QJsonArray{QJsonArray{1, 0, 0}}},
                      {"extent", 7700.0}});
        scene.setFrame(3);
        const QJsonObject said = scene.state();
        QCOMPARE(said[u"frames"].toInt(), 4);
        QCOMPARE(said[u"times"][1].toDouble(), 4350.0);
        QCOMPARE(said[u"rotation"].toDouble(), 0.3);
        QCOMPARE(craftOf(said)[u"world"][1].toDouble(), -7000.0);
    }

    void thePointerFindsWhatIsInFront_data()
    {
        QTest::addColumn<bool>("parallel");
        QTest::newRow("perspective") << false;
        QTest::newRow("parallel rays") << true;
    }
    void thePointerFindsWhatIsInFront()
    {
        QFETCH(bool, parallel);
        const ModelFigure figure = squares(parallel);
        const QSizeF size(400, 300);
        const double scale = figure.state()[u"scale"].toDouble();
        const QJsonArray centre = figure.state()[u"centre"].toArray();
        const auto at = [&](double x, double y, double z) {
            const Vec3 place{x - centre[0].toDouble(), y - centre[1].toDouble(), z - centre[2].toDouble()};
            return *sms::project(place * (1.0 / scale), size, figure.camera());
        };
        const auto name = [&](QPointF where) {
            const auto found = figure.at(where, size, figure.camera());
            return found ? figure.traces()[found->trace].name : QString();
        };
        QCOMPARE(name(at(1.0, 0.1, -0.2)), QStringLiteral("near"));
        QCOMPARE(name(QPointF(2, 298)), QString());
        const auto line = figure.at(at(0.5, 0.9, 2.0) + QPointF(0, 3), size, figure.camera());
        QVERIFY(line);
        QCOMPARE(figure.hoverText(*line), QStringLiteral("end")); // the nearer end
        // Along the sight a square 1 m closer is larger, but not with parallel rays.
        const double close = at(1, 0.5, 0).x() - at(1, -0.5, 0).x(), behind = at(0, 0.5, 0).x() - at(0, -0.5, 0).x();
        QCOMPARE(close > 1.01 * behind, !parallel);
    }

    void aFigureIsDrawnOnce()
    {
        ModelFigure figure = squares(false, true);
        const auto changes = figure.changes();
        QVERIFY(!changes.empty());
        QVERIFY(figure.changes().empty());
        // Three sides of the box, two squares and the line; the shapes' numbers go on from the last figure's.
        const auto items = figure.items(figure.camera(), 2.0);
        QCOMPARE(items.size(), std::size_t{6});
        QCOMPARE(items.back().sizePx, 6.0);
        QVERIFY(items.back().dash > 0.0);
        QCOMPARE(figure.firstShape(), 1);
        QCOMPARE(figure.lastShape(), 9);
    }

    void theWidgetDrawsWhatItIsGiven()
    {
        MissionView view(QStringLiteral(SMS_SOURCE_DIR "/spacemissionstudio/gui/assets/mission_view"));
        view.resize(320, 200);
        view.setStyle({{"mode", "dark"}, {"space", "#000000"}, {"panel", QJsonObject{{"back", "#202020"}}}});
        view.load(MissionData::read(runOf(QJsonArray{0.0, 30.0, 60.0})), false);
        view.setReduced(true);
        view.show();
        const QString why = view.state()[u"why"].toString();
        if (!why.isEmpty()) {
            QVERIFY(view.snapshot(1).isNull());
            QVERIFY(!view.grab().isNull()); // it says why instead
            QSKIP(qPrintable(QStringLiteral("no picture without OpenGL 3.3: ") + why));
        }
        QTRY_VERIFY_WITH_TIMEOUT(!view.state()[u"waiting"].toBool() && view.state()[u"drawn"].toInt() > 0, 20000);
        QCOMPARE(view.state()[u"fault"].toString(), QString());
        const QImage picture = view.snapshot(1);
        QCOMPARE(picture.size(), QSize(320, 200));
        QVERIFY(qGray(picture.pixel(160, 100)) > 5); // the Earth
    }
};

QTEST_MAIN(TestView3d)
#include "test_view3d.moc"
