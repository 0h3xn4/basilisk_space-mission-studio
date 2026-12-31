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


#include "craft_values.h"
#include "globe.h"
#include "mission_view.h"
#include "model_figure.h"

#include <QBuffer>
#include <QFile>
#include <QJsonArray>
#include <QTemporaryDir>
#include <QTest>
#include <QtEndian>

#include <algorithm>
#include <cmath>
#include <numbers>
#include <set>
#include <vector>

using sms::GlobePiece;
using sms::GlobeView;
using sms::MissionData;
using sms::MissionScene;
using sms::MissionView;
using sms::ModelFigure;
using sms::Reference;
using sms::Tile;
using sms::TilePack;
using sms::Turn;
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

/// The colour of a square: another one for each.
QColor
colourOf(const Tile& tile)
{
    return {40 * tile.level, 10 * tile.x, 10 * tile.y};
}

/// A file of squares of 8 x 8 pixels in `folder`, as globe.h describes it.
void
writeSquares(const QString& folder, const std::vector<Tile>& tiles)
{
    QByteArray head = "SMSTILE1", pictures;
    const auto add = [&](auto number) {
        const auto bytes = qToLittleEndian(number);
        head.append(reinterpret_cast<const char*>(&bytes), sizeof(bytes));
    };
    add(std::uint32_t{8});
    add(static_cast<std::uint32_t>(tiles.size()));
    const std::size_t start = 16 + 24 * tiles.size();
    for (const Tile& tile : tiles) {
        QImage picture(8, 8, QImage::Format_RGB32);
        picture.fill(colourOf(tile));
        QByteArray bytes;
        QBuffer buffer(&bytes);
        picture.save(&buffer, "PNG");
        for (const int number : {tile.level, tile.x, tile.y}) {
            add(static_cast<std::uint32_t>(number));
        }
        add(static_cast<std::uint32_t>(bytes.size()));
        add(static_cast<std::uint64_t>(start + static_cast<std::size_t>(pictures.size())));
        pictures += bytes;
    }
    QFile file(folder + QStringLiteral("/01.tiles"));
    QVERIFY(file.open(QIODevice::WriteOnly));
    file.write(head + pictures);
}

/// Levels 1 to 4, but nothing finer than level 1 west of Greenwich.
std::vector<Tile>
manySquares()
{
    std::vector<Tile> tiles;
    for (int level = 1; level <= 4; ++level) {
        for (int y = 0; y < 1 << level; ++y) {
            for (int x = level == 1 ? 0 : 1 << level; x < 2 << level; ++x) {
                tiles.push_back({level, x, y});
            }
        }
    }
    return tiles;
}

/// Seen from `away` [Earth radii] above longitude 90 degrees west or east on the equator, straight down.
GlobeView
above(double away, bool east)
{
    const double y = east ? 1.0 : -1.0;
    GlobeView view;
    view.eye = {0.0, y * away * 6378.137, 0.0};
    view.toCamera = Turn{-y, 0, 0, 0, 0, 1, 0, y, 0}; // west to the left, north up
    view.lensAcross = view.lensUp = 2.0;
    view.high = 600;
    view.radius = 6378.137;
    view.flattening = 0.00335;
    return view;
}

int
finest(const std::vector<GlobePiece>& pieces)
{
    int level = -1;
    for (const GlobePiece& piece : pieces) {
        level = std::max(level, piece.picture.level);
    }
    return level;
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

constexpr double kDeg = std::numbers::pi / 180.0; // [rad]
constexpr double kMu = 398600.4418;               // [km^3/s^2] the Earth's

struct State
{
    Vec3 r; ///< [km]
    Vec3 v; ///< [km/s]
};

/// The state on an orbit of semi-latus rectum `p` [km] and eccentricity `e`, at the angles [deg].
State
stateOf(double p, double e, double i, double raan, double periapsis, double anomaly)
{
    const double f = anomaly * kDeg, speed = std::sqrt(kMu / p);
    const Vec3 r = Vec3{std::cos(f), std::sin(f), 0.0} * (p / (1.0 + e * std::cos(f)));
    const Vec3 v = Vec3{-std::sin(f), e + std::cos(f), 0.0} * speed;
    const Vec3 x{1, 0, 0}, z{0, 0, 1};
    const Turn turn = Turn::about(z, raan * kDeg) * Turn::about(x, i * kDeg) * Turn::about(z, periapsis * kDeg);
    return {turn * r, turn * v};
}

/// The turn from a reference to the body whose 3-2-1 Euler angles these are [deg], as a matrix [BR].
Turn
bodyFrom(double yaw, double pitch, double roll)
{
    return (Turn::about({0, 0, 1}, yaw * kDeg) * Turn::about({0, 1, 0}, pitch * kDeg) *
            Turn::about({1, 0, 0}, roll * kDeg))
      .back();
}

/// The value of the row `name` in the sheet `which` of what `view` shows.
QString
valueOf(const MissionView& view, int which, const QString& name)
{
    for (const QJsonValue row : view.state()[u"values"][u"sheets"][which][u"rows"].toArray()) {
        if (row[0].toString() == name) {
            return row[1].toString();
        }
    }
    return QStringLiteral("no such row");
}

void
near(double seen, double wanted, double within = 1e-9)
{
    QVERIFY2(std::abs(seen - wanted) <= within, qPrintable(QStringLiteral("%1, not %2").arg(seen).arg(wanted)));
}

} // namespace

class TestView3d : public QObject
{
    Q_OBJECT

  private slots:
    void theElementsOfAStateAreThoseItWasMadeFrom_data()
    {
        QTest::addColumn<double>("e");
        QTest::addColumn<double>("i");
        QTest::addColumn<double>("raan");
        QTest::addColumn<double>("periapsis");
        QTest::addColumn<double>("anomaly");
        QTest::newRow("an ellipse") << 0.3 << 63.4 << 250.0 << 270.0 << 200.0;
        QTest::newRow("a retrograde one") << 0.01 << 97.5 << 10.0 << 1.0 << 359.0;
        QTest::newRow("a hyperbola, coming in") << 1.5 << 30.0 << 40.0 << 50.0 << -60.0;
        QTest::newRow("a circle") << 0.0 << 51.6 << 120.0 << 0.0 << 300.0;
        QTest::newRow("on the equator") << 0.2 << 0.0 << 0.0 << 80.0 << 20.0;
        QTest::newRow("a circle on the equator") << 0.0 << 0.0 << 0.0 << 0.0 << 123.0;
    }
    void theElementsOfAStateAreThoseItWasMadeFrom()
    {
        QFETCH(double, e);
        QFETCH(double, i);
        QFETCH(double, raan);
        QFETCH(double, periapsis);
        QFETCH(double, anomaly);
        constexpr double kParameter = 8000.0; // [km]
        const State state = stateOf(kParameter, e, i, raan, periapsis, anomaly);
        const sms::Elements orbit = sms::osculating(state.r, state.v, kMu);
        near(orbit.semiMajorAxis, kParameter / (1.0 - e * e), 1e-6);
        near(orbit.eccentricity, e);
        near(orbit.inclination, i * kDeg);
        near(orbit.raan, raan * kDeg);
        near(orbit.argPeriapsis, periapsis * kDeg);
        near(orbit.trueAnomaly, anomaly * kDeg);
    }

    void whatHasNoMeaningIsNoNumber()
    {
        const Vec3 r{7000, 0, 0};
        QVERIFY(std::isnan(sms::osculating(r, {0, 7.5, 0}, 0.0).semiMajorAxis)); // a body of unknown GM
        const sms::Elements falling = sms::osculating(r, {-3, 0, 0}, kMu);        // straight down: no plane
        QVERIFY(falling.semiMajorAxis > 0.0 && std::isnan(falling.inclination) && std::isnan(falling.trueAnomaly));
        const sms::Elements parabola = sms::osculating(r, {0, std::sqrt(2.0 * kMu / 7000.0), 0}, kMu);
        QVERIFY(std::isnan(parabola.semiMajorAxis));
        near(parabola.eccentricity, 1.0);
        QVERIFY(!sms::referenceAxes(Reference::Rtn, r, {-3, 0, 0}));
    }

    void theQuaternionIsRightWhateverPartIsLargest()
    {
        for (const Vec3& axis : {Vec3{1, 0, 0}, Vec3{0, 1, 0}, Vec3{0, 0, 1}, sms::unit(Vec3{1, -2, 3})}) {
            for (const double angle : {0.0, 30.0, 170.0, 179.999, 190.0, 300.0}) {
                const auto q = sms::quaternion(Turn::about(axis, angle * kDeg).back());
                const double sign = angle > 180.0 ? -1.0 : 1.0; // the scalar part is never negative
                near(q[0], sign * axis.x * std::sin(angle * kDeg / 2.0)); // the vector part first
                near(q[1], sign * axis.y * std::sin(angle * kDeg / 2.0));
                near(q[2], sign * axis.z * std::sin(angle * kDeg / 2.0));
                near(q[3], sign * std::cos(angle * kDeg / 2.0));
            }
        }
    }

    void theQuaternionGivesTheAttitudeMatrixOfMarkleyAndCrassidis()
    {
        // A(q) = (q4^2 - |v|^2) I + 2 v v^T - 2 q4 [v x], from the reference to the body, with q = (v, q4)
        // (Markley, Attitude Representations for Kalman Filtering, AAS 01-309, equations 1 and 3).
        const Turn dcm = bodyFrom(130.0, -40.0, -160.0);
        const auto [q1, q2, q3, q4] = sms::quaternion(dcm);
        const std::array<double, 3> v{q1, q2, q3};
        const std::array<double, 9> cross{0, -q3, q2, q3, 0, -q1, -q2, q1, 0};
        const Vec3 units[3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
        for (std::size_t column = 0; column < 3; ++column) {
            const Vec3 seen = dcm * units[column];
            const std::array<double, 3> actual{seen.x, seen.y, seen.z};
            for (std::size_t row = 0; row < 3; ++row) {
                const double same = row == column ? q4 * q4 - q1 * q1 - q2 * q2 - q3 * q3 : 0.0;
                near(actual[row], same + 2.0 * v[row] * v[column] - 2.0 * q4 * cross[3 * row + column]);
            }
        }
    }

    void theEulerAnglesAreYawPitchRoll()
    {
        const sms::EulerAngles seen = sms::yawPitchRoll(bodyFrom(130.0, -40.0, -160.0));
        near(seen.yaw, 130.0 * kDeg);
        near(seen.pitch, -40.0 * kDeg);
        near(seen.roll, -160.0 * kDeg);
        // Pitched straight up only roll less yaw is left: all of it is in the yaw.
        const sms::EulerAngles locked = sms::yawPitchRoll(bodyFrom(50.0, 90.0, 20.0));
        near(locked.pitch, 90.0 * kDeg, 1e-7);
        near(locked.yaw, 30.0 * kDeg);
        QCOMPARE(locked.roll, 0.0);
    }

    void theOrbitFramesAreAsTheirNamesSay()
    {
        const Vec3 r{0, 7000, 0}, v{0, 1, 7.5}; // going up north, on the +y side: the orbit normal is +x
        const Turn rtn = *sms::referenceAxes(Reference::Rtn, r, v), lvlh = *sms::referenceAxes(Reference::Lvlh, r, v);
        near(sms::length(rtn * Vec3{0, 1, 0} - Vec3{1, 0, 0}), 0.0); // out is its x
        near(sms::length(rtn * Vec3{0, 0, 1} - Vec3{0, 1, 0}), 0.0); // along the track its y
        near(sms::length(rtn * Vec3{1, 0, 0} - Vec3{0, 0, 1}), 0.0); // the normal its z
        near(sms::length(lvlh * Vec3{0, 0, 1} - Vec3{1, 0, 0}), 0.0);
        near(sms::length(lvlh * Vec3{1, 0, 0} - Vec3{0, -1, 0}), 0.0);
        near(sms::length(lvlh * Vec3{0, -1, 0} - Vec3{0, 0, 1}), 0.0); // down is its z
    }

    void theSheetsSayWhatTheFrameShows()
    {
        QJsonObject run = runOf(QJsonArray{0.0});
        QJsonObject body = run["body"].toObject();
        body["mu"] = kMu;
        run["body"] = body;
        MissionView view(QStringLiteral("."));
        view.resize(700, 600);
        view.load(MissionData::read(run), false);
        QVERIFY(view.state()[u"values"][u"sheets"].toArray().isEmpty());
        QVERIFY(view.setToggle(QStringLiteral("orbitValues"), true));
        QVERIFY(view.setToggle(QStringLiteral("attitudeValues"), true));
        QCOMPARE(view.state()[u"values"][u"craft"].toString(), QStringLiteral("sat"));
        QCOMPARE(view.state()[u"values"][u"sheets"][0][u"frame"].toString(), QStringLiteral("Earth, EME2000"));
        QCOMPARE(valueOf(view, 0, QStringLiteral("Altitude")), QStringLiteral("622.000"));
        QCOMPARE(valueOf(view, 0, QStringLiteral("Speed")), QStringLiteral("7.500000"));
        QCOMPARE(valueOf(view, 0, QStringLiteral("Inclination")), QStringLiteral("0.000"));
        QCOMPARE(valueOf(view, 1, QStringLiteral("q4 (scalar)")), QStringLiteral("1.000000"));
        QCOMPARE(valueOf(view, 1, QStringLiteral("Yaw")), QStringLiteral("0.000"));
        view.setFrame(1); // a quarter round: the body stays, the orbit frame has turned
        view.setValues(0, QStringLiteral("rtn"));
        QCOMPARE(view.state()[u"values"][u"sheets"][1][u"frame"].toString(), QStringLiteral("body from RTN"));
        QCOMPARE(valueOf(view, 1, QStringLiteral("Yaw")), QStringLiteral("-90.000"));
        QCOMPARE(valueOf(view, 1, QStringLiteral("q3")), QStringLiteral("-0.707107"));
        view.setValues(7, QString()); // no such spacecraft: the last one
        QCOMPARE(view.state()[u"values"][u"craft"].toString(), QStringLiteral("sat"));
    }

    void theBodyRateIsFromInertialAxesWhateverTheReference()
    {
        QJsonObject run = runOf(QJsonArray{0.0}), craft = run["crafts"][0].toObject();
        const auto rows = [&](Reference from) { return sms::attitudeSheet(MissionData::read(run), 0, 1, from).rows; };
        QCOMPARE(rows(Reference::Inertial).size(), std::size_t{7}); // a run that did not record it: no such rows
        craft["rate"] = QJsonArray{QJsonArray{0, 0, 0}, QJsonArray{kDeg, -0.5 * kDeg, 0}, QJsonArray{0, 0, 0}};
        run["crafts"] = QJsonArray{craft};
        for (const Reference from : {Reference::Inertial, Reference::Rtn, Reference::Lvlh}) {
            const auto seen = rows(from);
            QCOMPARE(seen.size(), std::size_t{11});
            QCOMPARE(seen[7].group, QStringLiteral("Body rate"));
            QCOMPARE(seen[7].note, QStringLiteral("from EME2000"));
            QCOMPARE(seen[7].value, QStringLiteral("1.000000"));
            QCOMPARE(seen[8].value, QStringLiteral("-0.500000"));
            QCOMPARE(seen[9].value, QStringLiteral("0.000000"));
            QCOMPARE(seen[9].unit, QStringLiteral("deg/s"));
            QCOMPARE(seen[10].value, QStringLiteral("1.118034")); // the size of all three
        }
    }

    void aLiveRunSaysWhenItsBodyRateComes()
    {
        QJsonObject run = runOf(QJsonArray{0.0});
        run["live"] = true;
        const auto rows = sms::attitudeSheet(MissionData::read(run), 0, 0, Reference::Inertial).rows;
        QCOMPARE(rows.size(), std::size_t{8}); // the attitude itself, then the note
        QCOMPARE(rows[7].name, QStringLiteral("Body rate: once the run has finished"));
        QVERIFY(rows[7].value.isEmpty() && rows[7].unit.isEmpty());
    }

    void theSunSensorsHaveASwitchOfTheirOwn()
    {
        const auto item = [](const char* kind, double fov, const QJsonValue& plume) {
            return QJsonObject{{"name", kind}, {"kind", kind}, {"p", QJsonArray{0, 0, 0}}, {"b", QJsonArray{0, 0, 1}},
                               {"fov", fov},   {"plume", plume}};
        };
        QJsonObject run = runOf(QJsonArray{0.0}), craft = run["crafts"][0].toObject();
        craft["equipment"] = QJsonArray{item("coarse_sun_sensor", 110, QJsonValue()), item("star_tracker", 20, 5),
                                        item("fine_sun_sensor", 120, QJsonValue())};
        run["crafts"] = QJsonArray{craft};
        MissionView view(QStringLiteral("."));
        view.load(MissionData::read(run), false);
        const auto cones = [&] { return view.state()[u"crafts"][0][u"cones"].toArray(); };
        QCOMPARE(cones(), (QJsonArray{true, true, true, true})); // the tracker's field of view and its plume between
        QVERIFY(view.setToggle(QStringLiteral("sunSensors"), false));
        QCOMPARE(cones(), (QJsonArray{false, true, true, false}));
        QVERIFY(view.setToggle(QStringLiteral("sunSensors"), true));
        QVERIFY(view.setToggle(QStringLiteral("cones"), false));
        QCOMPARE(cones(), (QJsonArray{true, false, false, true}));
    }

    void anAttitudeThatIsOnlyDrawnIsNotShownAsAValue()
    {
        QJsonObject run = runOf(QJsonArray{0.0}), craft = run["crafts"][0].toObject();
        craft["nominal"] = true;
        run["crafts"] = QJsonArray{craft};
        const auto rows = sms::attitudeSheet(MissionData::read(run), 0, 0, Reference::Inertial).rows;
        QCOMPARE(rows.size(), std::size_t{1});
        QCOMPARE(rows[0].name, QStringLiteral("No attitude in this run"));
    }

    void theSheetsKeepInsideTheView()
    {
        MissionView view(QStringLiteral("."));
        view.load(MissionData::read(runOf(QJsonArray{0.0})), false);
        view.setToggle(QStringLiteral("orbitValues"), true);
        view.setToggle(QStringLiteral("attitudeValues"), true);
        const auto box = [&](int which) { return view.state()[u"values"][u"sheets"][which][u"box"]; };
        // The heights are those of the boxes: how large the letters are depends on the machine's fonts.
        const auto low = [&](int which) { return static_cast<int>(box(which)[1].toDouble() + box(which)[3].toDouble()); };
        view.resize(3000, 1500); // one under the other
        QCOMPARE(box(1)[0].toDouble(), box(0)[0].toDouble());
        QVERIFY(box(1)[1].toDouble() >= box(0)[1].toDouble() + box(0)[3].toDouble());
        const int bothClosed = low(1);
        view.setToggle(QStringLiteral("orbitDetails"), true);
        const int orbitOpen = low(0), bothOpen = low(1);
        QVERIFY(bothClosed < orbitOpen); // closed, both are small
        view.resize(3000, bothOpen - 4); // too low for that: side by side
        QCOMPARE(box(1)[1].toDouble(), box(0)[1].toDouble());
        QVERIFY(box(1)[0].toDouble() >= box(0)[0].toDouble() + box(0)[2].toDouble());
        QVERIFY(low(0) <= bothOpen - 4 && low(1) <= bothOpen - 4);
        QVERIFY(view.state()[u"values"][u"sheets"][0][u"open"].toBool());
        view.resize(3000, orbitOpen - 4); // no room for the open orbit: closed, however it was left
        QVERIFY(!view.state()[u"values"][u"sheets"][0][u"open"].toBool() && box(0).isArray());
        view.resize(static_cast<int>(box(0)[0].toDouble() + 1.5 * box(0)[2].toDouble()), bothClosed - 4); // and too narrow: the orbit's only
        QVERIFY(box(0).isArray() && box(1).isNull());
        view.resize(40, 40);
        QVERIFY(box(0).isNull() && box(1).isNull());
    }

    void aClickOpensASectionAndADragTurnsTheView()
    {
        QJsonObject run = runOf(QJsonArray{0.0}), body = run["body"].toObject();
        body["mu"] = kMu;
        run["body"] = body;
        MissionView view(QStringLiteral(SMS_SOURCE_DIR "/spacemissionstudio/gui/assets/mission_view"));
        view.resize(700, 600);
        view.setStyle({{"mode", "dark"}, {"space", "#000000"}, {"panel", QJsonObject{{"back", "#202020"}}}});
        view.load(MissionData::read(run), false);
        view.setToggle(QStringLiteral("orbitValues"), true);
        view.setToggle(QStringLiteral("attitudeValues"), true);
        const auto names = [&](int which) {
            QStringList out;
            for (const QJsonValue row : view.state()[u"values"][u"sheets"][which][u"drawn"].toArray()) {
                out << row[0].toString() + u' ' + row[1].toString();
            }
            return out;
        };
        const QStringList orbit{QStringLiteral("Altitude 622.0"), QStringLiteral("Speed 7.500"),
                                QStringLiteral("Inclination 0.00")};
        const QStringList attitude{QStringLiteral("Yaw 0.0"), QStringLiteral("Pitch 0.0"), QStringLiteral("Roll 0.0")};
        QCOMPARE(names(0), orbit);
        QCOMPARE(names(1), attitude);
        view.setReduced(true);
        view.show();
        if (!view.state()[u"why"].toString().isEmpty()) {
            QSKIP("no picture without OpenGL 3.3, and a click is on what the picture shows");
        }
        QTRY_VERIFY_WITH_TIMEOUT(!view.state()[u"waiting"].toBool() && view.state()[u"drawn"].toInt() > 0, 20000);
        QStringList told;
        view.onDetails = [&](const QString& name, bool on) { told << name + (on ? u" on" : u" off"); };
        const auto middle = [&](int which) {
            const QJsonValue box = view.state()[u"values"][u"sheets"][which][u"box"];
            return QPoint(qRound(box[0].toDouble() + box[2].toDouble() / 2), qRound(box[1].toDouble() + box[3].toDouble() - 12));
        };
        QTest::mouseClick(&view, Qt::LeftButton, {}, middle(1));
        QCOMPARE(names(0), orbit); // only the one that was clicked
        QCOMPARE(names(1).size(), 7);
        QCOMPARE(names(1).last(), QStringLiteral("q4 (scalar) 1.000000"));
        QTest::mouseClick(&view, Qt::LeftButton, {}, middle(0));
        QCOMPARE(names(0).size(), 10);
        QCOMPARE(names(0).first(), QStringLiteral("Altitude 622.000"));
        const QJsonValue camera = view.state()[u"camera"];
        QTest::mousePress(&view, Qt::LeftButton, {}, middle(0));
        QTest::mouseMove(&view, middle(0) + QPoint(60, 0));
        QTest::mouseRelease(&view, Qt::LeftButton, {}, middle(0) + QPoint(60, 0));
        QCOMPARE(names(0).size(), 10);
        QVERIFY(view.state()[u"camera"] != camera);
        QCOMPARE(told, (QStringList{QStringLiteral("attitudeDetails on"), QStringLiteral("orbitDetails on")}));
    }

    void theFirstValuesAreThoseTheScenarioIsAbout()
    {
        QJsonObject run = runOf(QJsonArray{0.0}), body = run["body"].toObject();
        body["mu"] = kMu;
        run["body"] = body;
        QJsonObject first = run["crafts"][0].toObject(), second = first;
        const auto row = [](const char* section, const char* name, double value, double rank) {
            return QJsonObject{{"section", section}, {"name", name}, {"unit", "x"}, {"v", QJsonArray{value, value, value}},
                               {"digits", 3}, {"brief", 0}, {"rank", rank}, {"words", QJsonArray{}}};
        };
        const auto shown = [&](const QJsonObject& values, const char* reference = "scenario") {
            first["values"] = values;
            run["crafts"] = QJsonArray{first, second};
            MissionView view(QStringLiteral("."));
            view.resize(900, 900);
            view.load(MissionData::read(run), false);
            for (const char* name : {"orbitValues", "attitudeValues", "systemsValues"}) {
                view.setToggle(QLatin1String(name), true);
            }
            view.setValues(0, QLatin1String(reference));
            view.setFrame(1);
            QStringList out;
            for (const QJsonValue sheet : view.state()[u"values"][u"sheets"].toArray()) {
                for (const QJsonValue line : sheet[u"drawn"].toArray()) {
                    out << line[0].toString() + u' ' + line[1].toString();
                }
            }
            return out;
        };
        const QString altitude = QStringLiteral("Altitude 622.0"), speed = QStringLiteral("Speed 7.500");
        // An attitude that follows the orbit is measured from it; the frame is a quarter round.
        QVERIFY(shown({{"along_orbit", true}}).contains(QStringLiteral("Yaw -90.0")));
        QVERIFY(shown({{"along_orbit", true}}, "eme2000").contains(QStringLiteral("Yaw 0.0")));
        // With an aim, the error stands for the three angles.
        QCOMPARE(shown({{"aim", "orbit"}, {"controlled", true}}),
                 (QStringList{altitude, speed, QStringLiteral("Inclination 0.00"), QStringLiteral("Pointing error 90.000")}));
        QVERIFY(shown({{"aim", "inertial"}, {"asked", QJsonArray{1, 0, 0, 0, 1, 0, 0, 0, 1}}}).contains(QStringLiteral("Pointing error 0.000")));
        QVERIFY(shown({{"aim", "velocity"}}).contains(QStringLiteral("Pointing error 90.000")));
        // At a target: the centre is along -y at this frame, and a place over the pole 45 deg from it.
        QVERIFY(shown({{"aim", "centre"}, {"axis", QJsonArray{0, -1, 0}}}).contains(QStringLiteral("Pointing error 0.000")));
        run["stations"] = QJsonArray{QJsonObject{{"name", "north"}, {"p", QJsonArray{0, 0, 7000}}, {"min_el", 5}}};
        QVERIFY(shown({{"aim", "station"}, {"aim_name", "north"}, {"axis", QJsonArray{0, -1, 0}}})
                  .contains(QStringLiteral("Pointing error 45.000")));
        QVERIFY(shown({{"aim", "target"}, {"aim_name", "Moon"}}).contains(QStringLiteral("Yaw 0.0"))); // no error to show
        run.remove("stations");
        // Six at most, the lowest ranks; a row of the results stands for the view's own error.
        const QJsonArray rows{row("systems", "Battery", 88.4, 5.0), row("systems", "Data", 2.0, 6.0), row("systems", "Wheel", 9.0, 10.0),
                              row("systems", "Energy", 7.0, -1.0), row("attitude", "Pointing error", 4.0, 2.0),
                              row("systems", "Mode", 1.0, 2.5)};
        QCOMPARE(shown({{"aim", "orbit"}, {"burns", true}, {"rows", rows}}),
                 (QStringList{altitude, speed, QStringLiteral("Pointing error 4"), QStringLiteral("Battery 88"),
                              QStringLiteral("Data 2"), QStringLiteral("Mode 1")}));
        // Words, and no number at a frame.
        QJsonObject mode = row("systems", "Mode", 1.0, 2.0), gap = row("systems", "Gap", 1.0, 2.0);
        mode["words"] = QJsonArray{"sun", "station"};
        gap["v"] = QJsonArray{1.0, QJsonValue(), 1.0};
        const QStringList said = shown({{"rows", QJsonArray{mode, gap}}});
        QVERIFY(said.contains(QStringLiteral("Mode station")) && said.contains(QStringLiteral("Gap \u2014")));
        // The one it flies with: 3 km further out, and in metres.
        second["name"] = "other";
        second["pos"] = QJsonArray{QJsonArray{7003, 0, 0}, QJsonArray{0, 7003, 0}, QJsonArray{0, 7003, 0}};
        const QStringList pair = shown({{"partner", 1}});
        QVERIFY(pair.contains(QStringLiteral("Distance to other 3000.0")) && pair.contains(QStringLiteral("Range rate 0.00")));
    }

    void aLiveRunsRowsGrowWithItsFrames()
    {
        QJsonObject run = runOf(QJsonArray{0.0}), craft = run["crafts"][0].toObject();
        const QJsonObject battery{{"section", "systems"}, {"name", "Battery"}, {"unit", "%"}, {"v", QJsonArray{90, 80, 70}},
                                  {"digits", 2}, {"brief", 0}, {"rank", 5.0}};
        craft["rate"] = QJsonArray{QJsonArray{0, 0, 0}, QJsonArray{0, 0, 0}, QJsonArray{0, 0, 0}};
        craft["values"] = QJsonObject{{"rows", QJsonArray{battery}}, {"more_later", true}};
        run["crafts"] = QJsonArray{craft};
        run["live"] = true;
        MissionData data = MissionData::read(run);
        const QJsonArray still{1, 0, 0, 0, 1, 0, 0, 0, 1};
        data.append({{"times", QJsonArray{4000}},
                     {"crafts", QJsonArray{QJsonObject{{"pos", QJsonArray{QJsonArray{7000, 0, 0}}}, {"vel", QJsonArray{QJsonArray{0, 7.5, 0}}},
                                                       {"dcm", QJsonArray{still}}, {"rate", QJsonArray{QJsonArray{kDeg, 0, 0}}},
                                                       {"rows", QJsonArray{QJsonArray{60}}}}}}});
        const auto systems = sms::systemsSheet(data, 0, 3).rows;
        QCOMPARE(systems.size(), std::size_t{2}); // and that there is more once the run has finished
        QCOMPARE(systems[0].value, QStringLiteral("60.00"));
        QCOMPARE(sms::systemsSheet(data, 0, 2).rows[0].value, QStringLiteral("70.00"));
        QCOMPARE(sms::attitudeSheet(data, 0, 3, Reference::Inertial).rows.back().value, QStringLiteral("1.000000"));
    }

    void aStationInViewIsNamed()
    {
        QJsonObject run = runOf(QJsonArray{0.0});
        const auto station = [](const char* name, int first, int then) {
            return QJsonObject{{"name", name}, {"p", QJsonArray{6378, 0, 0}}, {"min_el", 5}, {"visible", QJsonArray{QJsonArray{first, then, 0}}}};
        };
        run["stations"] = QJsonArray{station("north", 0, 1), station("south", 1, 1)};
        const MissionData data = MissionData::read(run);
        const auto contact = [&](std::size_t frame) { return sms::systemsSheet(data, 0, frame).rows.front(); };
        QCOMPARE(contact(0).brief, QStringLiteral("south"));
        QCOMPARE(contact(1).value, QStringLiteral("north, south"));
        QCOMPARE(contact(1).brief, QStringLiteral("2 stations"));
        QCOMPARE(contact(2).brief, QStringLiteral("none"));
        QVERIFY(sms::systemsSheet(MissionData::read(runOf(QJsonArray{0.0})), 0, 0).rows.empty());
    }

    void anotherFrameForTheElements()
    {
        QJsonObject run = runOf(QJsonArray{0.0});
        QJsonObject body = run["body"].toObject(), craft = run["crafts"][0].toObject();
        body["mu"] = kMu;
        craft["element_dcm"] = QJsonArray{QJsonArray{1, 0, 0}, QJsonArray{0, 0, 1}, QJsonArray{0, -1, 0}};
        craft["element_frame"] = "equator of epoch";
        craft["alt"] = QJsonValue();
        run["body"] = body;
        run["crafts"] = QJsonArray{craft};
        const sms::ValueSheet sheet = sms::orbitSheet(MissionData::read(run), 0, 0);
        QCOMPARE(sheet.frame, QStringLiteral("Earth, equator of epoch"));
        QCOMPARE(sheet.rows[0].name, QStringLiteral("Distance from centre"));
        QCOMPARE(sheet.rows[0].value, QStringLiteral("7000.000"));
        const auto inclination = std::find_if(sheet.rows.begin(), sheet.rows.end(), [](const sms::ValueRow& row) {
            return row.name == QStringLiteral("Inclination");
        });
        QVERIFY(inclination != sheet.rows.end());
        QCOMPARE(inclination->value, QStringLiteral("90.000")); // the equator of EME2000 is upright in it
    }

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

    void aFolderOfSquaresIsRead()
    {
        const QTemporaryDir folder;
        QVERIFY(TilePack::open(folder.path()) == nullptr); // nothing in it
        writeSquares(folder.path(), {{1, 0, 0}, {1, 3, 1}, {2, 7, 3}});
        const auto pack = TilePack::open(folder.path());
        QVERIFY(pack != nullptr);
        QCOMPARE(pack->pixels(), 8);
        QCOMPARE(pack->coarsest(), 1);
        QCOMPARE(pack->finest(), 2);
        QVERIFY(pack->has({2, 7, 3}) && !pack->has({2, 0, 0}));
        for (const Tile& tile : {Tile{1, 0, 0}, Tile{1, 3, 1}, Tile{2, 7, 3}}) {
            QCOMPARE(pack->load(tile).pixelColor(4, 4), colourOf(tile));
        }
        QVERIFY(pack->load({2, 0, 0}).isNull());
    }

    void aFileThatIsSomethingElseIsLeftAlone_data()
    {
        QTest::addColumn<QByteArray>("bytes");
        QTest::newRow("empty") << QByteArray();
        QTest::newRow("another file") << QByteArray(200, 'x');
        QTest::newRow("cut in its list") << QByteArray("SMSTILE1\x08\0\0\0\xff\0\0\0", 16);
        QTest::newRow("too many squares") << QByteArray("SMSTILE1\x08\0\0\0\xff\xff\xff\xff", 16);
    }

    void aFileThatIsSomethingElseIsLeftAlone()
    {
        QFETCH(QByteArray, bytes);
        const QTemporaryDir folder;
        QFile file(folder.path() + QStringLiteral("/01.tiles"));
        QVERIFY(file.open(QIODevice::WriteOnly));
        file.write(bytes);
        file.close();
        QVERIFY(TilePack::open(folder.path()) == nullptr);
    }

    void theNearerTheFinerTheSquares()
    {
        const QTemporaryDir folder;
        writeSquares(folder.path(), manySquares());
        const auto pack = TilePack::open(folder.path());
        QVERIFY(pack != nullptr);
        const auto from = [&](double away) { return finest(piecesFor(above(away, true), *pack, 0, 1.0, 1000)); };
        QCOMPARE(from(400.0), -1); // the picture of the whole Earth is fine enough
        QCOMPARE(from(1.2), 4);
        int last = 4;
        for (const double away : {1.5, 3.0, 10.0, 30.0, 100.0, 400.0}) {
            const int level = from(away);
            QVERIFY2(level <= last, qPrintable(QStringLiteral("%1 radii: %2").arg(away).arg(level)));
            last = level;
        }
    }

    void whatIsNotSeenHasNoSquares()
    {
        const QTemporaryDir folder;
        writeSquares(folder.path(), manySquares());
        const auto pack = TilePack::open(folder.path());
        QVERIFY(pack != nullptr);
        const auto pieces = piecesFor(above(1.1, true), *pack, 0, 1.0, 1000);
        QVERIFY(!pieces.empty());
        for (const GlobePiece& piece : pieces) { // 24.6 degrees to the horizon, around 90 degrees east on the equator
            const double size = 180.0 / (1 << piece.patch.level);
            const double west = -180.0 + size * piece.patch.x, north = 90.0 - size * piece.patch.y;
            QVERIFY(west < 90.0 + 45.0 && west + size > 90.0 - 45.0);
            QVERIFY(north > -45.0 && north - size < 45.0);
        }
    }

    void withoutAFinerSquareTheCoarserOneIsShown()
    {
        const QTemporaryDir folder;
        writeSquares(folder.path(), manySquares());
        const auto pack = TilePack::open(folder.path());
        QVERIFY(pack != nullptr);
        QCOMPARE(finest(piecesFor(above(1.05, false), *pack, 0, 1.0, 1000)), 1);
    }

    void aViewNeverWantsMoreSquaresThanAllowed()
    {
        const QTemporaryDir folder;
        writeSquares(folder.path(), manySquares());
        const auto pack = TilePack::open(folder.path());
        QVERIFY(pack != nullptr);
        for (const std::size_t most : {std::size_t{0}, std::size_t{3}, std::size_t{20}}) {
            std::set<Tile> pictures;
            double covered = 0.0; // of the view: whatever the number, no hole
            for (const GlobePiece& piece : piecesFor(above(1.3, true), *pack, 0, 0.1, most)) {
                if (piece.picture.level >= 0) {
                    pictures.insert(piece.picture);
                }
                covered += std::pow(4.0, -piece.patch.level);
            }
            QVERIFY(pictures.size() <= most);
            QVERIFY(covered >= 0.5); // two squares of level 1 or more are in sight
        }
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
