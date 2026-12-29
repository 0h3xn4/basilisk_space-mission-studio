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

#include "spacecraft_tables.h"

#include "flow_layout.h"
#include "marks.h"
#include "measures.h"
#include "number_field.h"

#include <QDialog>
#include <QDialogButtonBox>
#include <QFormLayout>
#include <QLabel>
#include <QPushButton>
#include <QTableWidget>

#include <cmath>
#include <numbers>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

using Takes = TableEditor::Takes;

/// As the table shows it, to a nanometre: the cosine of 90 deg is 0, not 6e-17.
double
rounded(double metres)
{
    return std::round(metres * 1e9) / 1e9 + 0.0; // + 0.0: -0 is 0
}

QJsonObject
facet(const QString& name,
      double area,
      const QJsonArray& normal,
      const QJsonArray& at,
      double specular = 0.3,
      double diffuse = 0.1)
{
    return { { u"name"_s, name },         { u"area_m2"_s, area },    { u"normal_b"_s, normal },
             { u"location_b"_s, at },     { u"drag_coeff"_s, 2.2 }, // [-] free-molecular flat plate, usual in low orbit
             { u"specular_coeff"_s, specular }, { u"diffuse_coeff"_s, diffuse } };
}

/// The tip of a table of segments, after what kind of segment it has.
QString
segmentTip(const QString& kind)
{
    return kind +
    u" All positions and directions are in the body frame, with every joint at zero. Attached to: the segment that "
    u"carries it, empty for the body. The mass is part of the dry mass; a segment without mass is only a joint. Motor: "
    u"how stiffly the joint follows its command. Moves: when each move starts and where it goes, such as 10: 30; 120: "
    u"0. Moved by: a motor follows the plan; a spring is released at the one move. Latch: how stiff the joint is once it "
    u"has reached its target, 0 for no latch. Solar cells make power with a power system, and turn with the segment."_s;
}

/// The columns of a segment that opens during the run: what moves it, its latch and its solar cells.
QList<TableEditor::Column>
withDeployment(QList<TableEditor::Column> columns)
{
    return columns << QList<TableEditor::Column>{
        { u"Moved by"_s,
          u"drive"_s,
          Takes::Word,
          1.0,
          { { u"motor"_s, u"motor"_s }, { u"spring"_s, u"spring"_s } } },
        { u"Latch [Hz]"_s, u"latch_frequency_hz"_s },
        { u"Latch damping ratio"_s, u"latch_damping_ratio"_s },
        { u"Solar cells [m^2]"_s, u"cell_area_m2"_s },
        { u"Cells face (x, y, z)"_s, u"cell_normal_b"_s, Takes::Vector },
        { u"Cells covered until the move"_s, u"cells_covered_until_move"_s, Takes::YesNo }
    };
}

/// What a new segment of an arm and of a boom share.
QJsonObject
segment(const QString& name)
{
    return { { u"name"_s, name },
             { u"attached_to"_s, QString() },
             { u"mass_kg"_s, 1 },
             { u"center_of_mass_b_m"_s, QJsonArray{ 0, 0, 0 } },
             { u"inertia_kg_m2"_s, QJsonArray{ 0.1, 0, 0, 0, 0.1, 0, 0, 0, 0.1 } },
             { u"drive_frequency_hz"_s, 0.1 },
             { u"drive_damping_ratio"_s, 1 },
             { u"moves"_s, QJsonArray() },
             { u"drive"_s, u"motor"_s },
             { u"latch_frequency_hz"_s, 0 },
             { u"latch_damping_ratio"_s, 0.02 },
             { u"cell_area_m2"_s, 0 },
             { u"cell_normal_b"_s, QJsonArray{ 0, 0, 1 } },
             { u"cells_covered_until_move"_s, false } };
}

double
startOfNextTarget(const TableEditor& targets) // [day]
{
    const int rows = targets.rowCount();
    return rows == 0 ? 0.0 : targets.number(rows - 1, 0, rows - 1.0) + 1.0;
}

/// The closest approach [m] in the radial/cross-track plane over an orbit, for relative orbital elements in metres and
/// da = 0 (D'Amico and Montenbruck 2006).
double
closestApproach(double ex, double ey, double ix, double iy)
{
    // Not std::hypot: compiled on a new system it needs that system's C library.
    const auto length = [](double x, double y) { return std::sqrt(x * x + y * y); };
    const double under = ex * ex + ey * ey + ix * ix + iy * iy + length(ex + ix, ey + iy) * length(ex - ix, ey - iy);
    return under == 0.0 ? 0.0 : std::numbers::sqrt2 * std::abs(ex * ix + ey * iy) / std::sqrt(under);
}

/// Asks for a box-shaped bus and an optional flat solar array.
class BoxDialog : public QDialog
{
  public:
    explicit BoxDialog(QWidget* parent)
        : QDialog(parent)
        , m_rows(new QFormLayout)
    {
        setWindowTitle(u"Box + solar array"_s);
        auto* all = new QVBoxLayout(this);
        auto* hint = new QLabel(u"Six bus faces centred on the body origin, plus a two-sided array. Offset the array "
                                u"to one side to see its torque."_s);
        hint->setWordWrap(true);
        all->addWidget(hint);
        all->addLayout(m_rows);
        m_size = row(u"Bus size x, y, z"_s, u"m"_s, 0.01, 50, { 1.2, 1.2, 1.5 });
        m_area = row(u"Array area"_s, u"m^2"_s, 0, 1000, { 2.5 }).first();
        m_area->setToolTip(u"0 for no solar array"_s);
        m_normal = row(u"Array normal x, y, z (body frame B)"_s, {}, -1, 1, { 0, 0, 1 });
        m_centre = row(u"Array centre x, y, z"_s, u"m"_s, -50, 50, { 0, 0, 0.75 });
        m_problem = new QLabel(u"The array normal must not be zero."_s);
        m_problem->setProperty("tone", "danger");
        m_problem->hide();
        all->addWidget(m_problem);
        auto* buttons = new QDialogButtonBox(QDialogButtonBox::Ok | QDialogButtonBox::Cancel);
        connect(buttons, &QDialogButtonBox::accepted, this, [this] {
            const bool flat = m_area->value() > 0 && m_normal[0]->value() == 0 && m_normal[1]->value() == 0 &&
                              m_normal[2]->value() == 0;
            m_problem->setVisible(flat);
            if (!flat)
                accept();
        });
        connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
        all->addWidget(buttons);
    }

    QJsonArray
    facets() const
    {
        const double x = m_size[0]->value();
        const double y = m_size[1]->value();
        const double z = m_size[2]->value();
        QJsonArray facets;
        const auto face = [&facets](const QString& name, double area, const QJsonArray& normal, const QJsonArray& at) {
            facets << facet(u"bus "_s + name, std::round(area * 1e4) / 1e4, normal, at, 0.336, 0.139);
        };
        face(u"+x"_s, y * z, { 1, 0, 0 }, { x / 2, 0, 0 });
        face(u"-x"_s, y * z, { -1, 0, 0 }, { -x / 2, 0, 0 });
        face(u"+y"_s, x * z, { 0, 1, 0 }, { 0, y / 2, 0 });
        face(u"-y"_s, x * z, { 0, -1, 0 }, { 0, -y / 2, 0 });
        face(u"+z"_s, x * y, { 0, 0, 1 }, { 0, 0, z / 2 });
        face(u"-z"_s, x * y, { 0, 0, -1 }, { 0, 0, -z / 2 });
        if (m_area->value() <= 0)
            return facets;
        QJsonArray front;
        QJsonArray back;
        QJsonArray at;
        for (int k = 0; k < 3; ++k) {
            front << m_normal[k]->value();
            back << 0.0 - m_normal[k]->value();
            at << m_centre[k]->value();
        }
        facets << facet(u"array front"_s, m_area->value(), front, at, 0.16, 0.16);
        facets << facet(u"array back"_s, m_area->value(), back, at, 0.0, 0.56);
        return facets;
    }

  private:
    QList<NumberField*>
    row(const QString& label, const QString& unit, double minimum, double maximum, const QList<double>& initial)
    {
        QList<NumberField*> fields;
        auto* side = new QHBoxLayout;
        for (const double value : initial)
            side->addWidget(fields.emplace_back(new NumberField(minimum, maximum, value, 3, unit)));
        m_rows->addRow(label, side);
        return fields;
    }

    QFormLayout* m_rows;
    QList<NumberField*> m_size;
    NumberField* m_area;
    QList<NumberField*> m_normal;
    QList<NumberField*> m_centre;
    QLabel* m_problem;
};

} // namespace

TableEditor::Kind
facetTable()
{
    TableEditor::Kind kind{ u"Facet"_s,
                            { { u"Name"_s, u"name"_s, Takes::Text },
                              { u"Area [m^2]"_s, u"area_m2"_s },
                              { u"Normal x [-]"_s, u"normal_b[0]"_s },
                              { u"Normal y [-]"_s, u"normal_b[1]"_s },
                              { u"Normal z [-]"_s, u"normal_b[2]"_s },
                              { u"CoP x [m]"_s, u"location_b[0]"_s },
                              { u"CoP y [m]"_s, u"location_b[1]"_s },
                              { u"CoP z [m]"_s, u"location_b[2]"_s },
                              { u"Cd [-]"_s, u"drag_coeff"_s },
                              { u"Specular [-]"_s, u"specular_coeff"_s },
                              { u"Diffuse [-]"_s, u"diffuse_coeff"_s } },
                            [](const TableEditor& table) {
                                QStringList names;
                                for (int row = 0; row < table.rowCount(); ++row)
                                    names << table.cell(row, 0);
                                int number = table.rowCount() + 1;
                                while (names.contains(u"facet-%1"_s.arg(number)))
                                    ++number;
                                return QJsonValue(
                                    facet(u"facet-%1"_s.arg(number), 1.0, { 1.0, 0.0, 0.0 }, { 0.0, 0.0, 0.0 }));
                            },
                            {} };
    kind.digits = 12; // of 0.6400000000000001, 0.64
    kind.rightAligned = true;
    return kind;
}

TableEditor::Kind
gainTable()
{
    return { u"Antenna gain"_s,
             { { u"Off boresight [deg]"_s, u"[0]"_s }, { u"Gain [dBi]"_s, u"[1]"_s } },
             [](const TableEditor& table) {
                 const double last = table.number(table.rowCount() - 1, 0, -30.0); // [deg]
                 return QJsonValue(QJsonArray{ std::min(last + 30.0, 180.0), 0.0 });
             },
             u"Read these off the antenna's datasheet pattern, from 0° (boresight) up. Gains between the rows are "
             u"interpolated in dB; beyond the last row the last gain holds."_s };
}

TableEditor::Kind
hingedSegmentTable()
{
    return { u"Hinged segment"_s,
             withDeployment({ { u"Name"_s, u"name"_s, Takes::Text },
               { u"Attached to"_s, u"attached_to"_s, Takes::Text },
               { u"Mass [kg]"_s, u"mass_kg"_s },
               { u"Joint at [m] (x, y, z)"_s, u"joint_position_b_m"_s, Takes::Vector },
               { u"Turns about (x, y, z)"_s, u"joint_axis_b"_s, Takes::Vector },
               { u"Center of mass [m] (x, y, z)"_s, u"center_of_mass_b_m"_s, Takes::Vector },
               { u"Inertia [kg*m^2] (Ixx, Iyy, Izz)"_s, u"inertia_kg_m2"_s, Takes::Matrix },
               { u"Start [deg]"_s, u"initial_angle_deg"_s },
               { u"Max rate [deg/s]"_s, u"max_rate_deg_s"_s },
               { u"Max acceleration [deg/s^2]"_s, u"max_acceleration_deg_s2"_s },
               { u"Motor or spring [Hz]"_s, u"drive_frequency_hz"_s },
               { u"Damping ratio"_s, u"drive_damping_ratio"_s },
               { u"Moves (s: °; ...)"_s, u"moves"_s, Takes::Moves } }),
             [](const TableEditor& table) {
                 QJsonObject entry = segment(u"arm-%1"_s.arg(table.rowCount() + 1));
                 entry[u"joint_position_b_m"_s] = QJsonArray{ 0, 0, 0 };
                 entry[u"joint_axis_b"_s] = QJsonArray{ 0, 1, 0 };
                 entry[u"initial_angle_deg"_s] = 0;
                 entry[u"max_rate_deg_s"_s] = 1;
                 entry[u"max_acceleration_deg_s2"_s] = 0.1;
                 return QJsonValue(entry);
             },
             segmentTip(u"Each row is a rigid segment that turns about a line through its joint."_s) };
}

TableEditor::Kind
instrumentTable()
{
    return { u"Instrument"_s,
             { { u"Name"_s, u"name"_s, Takes::Text },
               { u"Data rate [kbit/s]"_s, u"data_rate_bps"_s, Takes::Number, 1e-3 },
               { u"Power [W]"_s, u"power_w"_s },
               { u"On board at start [Gbit]"_s, u"initial_data_gbit"_s } },
             [](const TableEditor& table) {
                 bool housekeeping = false;
                 for (int row = 0; row < table.rowCount(); ++row)
                     housekeeping = housekeeping || table.cell(row, 0) == u"housekeeping";
                 return QJsonValue(QJsonObject{
                     { u"name"_s, housekeeping ? u"instrument-%1"_s.arg(table.rowCount() + 1) : u"housekeeping"_s },
                     { u"data_rate_bps"_s, 4000 },
                     { u"power_w"_s, 0 },
                     { u"initial_data_gbit"_s, 0 } });
             },
             u"Each instrument writes at its data rate into its own memory partition. Give an orbit-average rate for "
             u"an instrument that does not run all the time."_s };
}

TableEditor::Kind
roeTargetTable()
{
    TableEditor::Kind kind{ u"ROE target"_s,
                            { { u"Start [day]"_s, u"start_day"_s },
                              { u"a·δa [m]"_s, u"roe_m[0]"_s },
                              { u"a·δλ [m]"_s, u"roe_m[1]"_s },
                              { u"a·δex [m]"_s, u"roe_m[2]"_s },
                              { u"a·δey [m]"_s, u"roe_m[3]"_s },
                              { u"a·δix [m]"_s, u"roe_m[4]"_s },
                              { u"a·δiy [m]"_s, u"roe_m[5]"_s } },
                            [](const TableEditor& table) {
                                return QJsonValue(QJsonObject{ { u"start_day"_s, startOfNextTarget(table) },
                                                               { u"roe_m"_s, QJsonArray{ 0, 0, 0, 0, 0, 0 } } });
                            },
                            u"Each row is a formation, held from its start day until the next row's (the first row "
                            u"starts at day 0). The six numbers are the chief's semi-major axis times the relative "
                            u"orbital elements: relative semi-major axis, mean longitude (along-track offset, + "
                            u"ahead), eccentricity vector (radial motion) and inclination vector (cross-track "
                            u"motion)."_s };
    kind.digits = 15;
    return kind;
}

TableEditor::Kind
slidingSegmentTable()
{
    return { u"Sliding segment"_s,
             withDeployment({ { u"Name"_s, u"name"_s, Takes::Text },
               { u"Attached to"_s, u"attached_to"_s, Takes::Text },
               { u"Mass [kg]"_s, u"mass_kg"_s },
               { u"Slides toward (x, y, z)"_s, u"joint_axis_b"_s, Takes::Vector },
               { u"Center of mass [m] (x, y, z)"_s, u"center_of_mass_b_m"_s, Takes::Vector },
               { u"Inertia [kg*m^2] (Ixx, Iyy, Izz)"_s, u"inertia_kg_m2"_s, Takes::Matrix },
               { u"Start [m]"_s, u"initial_extension_m"_s },
               { u"Max speed [m/s]"_s, u"max_speed_m_s"_s },
               { u"Max acceleration [m/s^2]"_s, u"max_acceleration_m_s2"_s },
               { u"Motor or spring [Hz]"_s, u"drive_frequency_hz"_s },
               { u"Damping ratio"_s, u"drive_damping_ratio"_s },
               { u"Moves (s: m; ...)"_s, u"moves"_s, Takes::Moves } }),
             [](const TableEditor& table) {
                 QJsonObject entry = segment(u"mast-%1"_s.arg(table.rowCount() + 1));
                 entry[u"joint_axis_b"_s] = QJsonArray{ 1, 0, 0 };
                 entry[u"initial_extension_m"_s] = 0;
                 entry[u"max_speed_m_s"_s] = 0.05;
                 entry[u"max_acceleration_m_s2"_s] = 0.005;
                 return QJsonValue(entry);
             },
             segmentTip(u"Each row is a rigid segment that slides along a line."_s) };
}

TableEditor::Kind
sloshTable()
{
    return { u"Slosh"_s,
             { { u"Name"_s, u"name"_s, Takes::Text },
               { u"Model"_s,
                 u"model"_s,
                 Takes::Word,
                 1.0,
                 { { u"spring_mass"_s, u"spring-mass"_s }, { u"pendulum"_s, u"pendulum"_s } } },
               { u"Mass [kg]"_s, u"mass_kg"_s },
               { u"Position [m] (x, y, z)"_s, u"position_b_m"_s, Takes::Vector },
               { u"Axis (x, y, z)"_s, u"axis_b"_s, Takes::Vector },
               { u"Frequency [Hz]"_s, u"frequency_hz"_s },
               { u"Damping ratio"_s, u"damping_ratio"_s },
               { u"Initial displacement [m]"_s, u"initial_displacement_m"_s },
               { u"Pendulum length [m]"_s, u"length_m"_s },
               { u"Pendulum damping [N*s/m]"_s, u"damping_n_s_m"_s } },
             [](const TableEditor& table) {
                 return QJsonValue(QJsonObject{ { u"name"_s, u"tank-%1"_s.arg(table.rowCount() + 1) },
                                                { u"model"_s, u"spring_mass"_s },
                                                { u"mass_kg"_s, 1 },
                                                { u"position_b_m"_s, QJsonArray{ 0, 0, 0 } },
                                                { u"axis_b"_s, QJsonArray{ 1, 0, 0 } },
                                                { u"frequency_hz"_s, 0.1 },
                                                { u"damping_ratio"_s, 0.001 },
                                                { u"initial_displacement_m"_s, 0 },
                                                { u"length_m"_s, 0.1 },
                                                { u"damping_n_s_m"_s, 0 } });
             },
             u"Each row is the part of a tank's liquid that sloshes. Spring-mass: a mass that moves along the axis "
             u"from its position, at the frequency and damping ratio of the tank's slosh analysis. Pendulum: a mass on "
             u"a rod of the pendulum length from the tank's centre (the position), resting along the axis, the way "
             u"thrust settles the liquid. The mass is part of the dry mass."_s };
}

TableEditor::Kind
solarArrayTable()
{
    return { u"Solar array"_s,
             { { u"Name"_s, u"name"_s, Takes::Text },
               { u"Mass [kg]"_s, u"mass_kg"_s },
               { u"Span [m]"_s, u"span_m"_s },
               { u"Width [m]"_s, u"width_m"_s },
               { u"Hinge at [m] (x, y, z)"_s, u"hinge_position_b"_s, Takes::Vector },
               { u"Extends toward (x, y, z)"_s, u"deploy_direction_b"_s, Takes::Vector },
               { u"Cell-side normal (x, y, z)"_s, u"normal_b"_s, Takes::Vector },
               { u"First mode [Hz]"_s, u"first_mode_hz"_s },
               { u"Damping ratio"_s, u"damping_ratio"_s },
               { u"Initial deflection [deg]"_s, u"initial_deflection_deg"_s },
               { u"Initial rate [deg/s]"_s, u"initial_rate_deg_s"_s },
               { u"Generates power"_s, u"generates_power"_s, Takes::YesNo },
               { u"Drive"_s,
                 u"drive"_s,
                 Takes::Word,
                 1.0,
                 { { u"fixed"_s, u"fixed"_s },
                   { u"sun_tracking"_s, u"Sun tracking"_s },
                   { u"sun_tracking_two_axis"_s, u"Sun tracking (two axes)"_s } } },
               { u"Drive max rate [deg/s]"_s, u"drive_max_rate_deg_s"_s },
               { u"Drive initial angle [deg]"_s, u"drive_initial_angle_deg"_s },
               { u"Min stop [deg]"_s, u"drive_min_angle_deg"_s, Takes::NumberOrNone },
               { u"Max stop [deg]"_s, u"drive_max_angle_deg"_s, Takes::NumberOrNone },
               { u"Elevation limit [deg]"_s, u"drive_elevation_limit_deg"_s },
               { u"Initial elevation [deg]"_s, u"drive_initial_elevation_deg"_s },
               { u"Drive power [W]"_s, u"drive_power_w"_s } },
             [](const TableEditor& table) {
                 const int number = table.rowCount() + 1;
                 const int side = number % 2 == 1 ? 1 : -1;
                 return QJsonValue(QJsonObject{ { u"name"_s, u"wing-%1"_s.arg(number) },
                                                { u"mass_kg"_s, 5 },
                                                { u"span_m"_s, 1.2 },
                                                { u"width_m"_s, 0.6 },
                                                { u"hinge_position_b"_s, QJsonArray{ 0, 0.4 * side, 0 } },
                                                { u"deploy_direction_b"_s, QJsonArray{ 0, side, 0 } },
                                                { u"normal_b"_s, QJsonArray{ 0, 0, 1 } },
                                                { u"first_mode_hz"_s, 1 },
                                                { u"damping_ratio"_s, 0.01 },
                                                { u"initial_deflection_deg"_s, 0 },
                                                { u"initial_rate_deg_s"_s, 0 },
                                                { u"generates_power"_s, true },
                                                { u"drive"_s, u"fixed"_s },
                                                { u"drive_max_rate_deg_s"_s, 0.5 },
                                                { u"drive_initial_angle_deg"_s, 0 },
                                                { u"drive_min_angle_deg"_s, QJsonValue::Null },
                                                { u"drive_max_angle_deg"_s, QJsonValue::Null },
                                                { u"drive_elevation_limit_deg"_s, 60 },
                                                { u"drive_initial_elevation_deg"_s, 0 },
                                                { u"drive_power_w"_s, 0 } });
             },
             u"Each array is a flat panel on a spring-damper hinge at its root. First mode: its first bending "
             u"frequency with the spacecraft held fixed, from the array's structural analysis. Mass is part of the dry "
             u"mass; the inertia above is the body's without the arrays. Drive: \"Sun tracking\" turns the array about "
             u"the direction it extends toward, so its cell side faces the Sun as well as one axis allows, at no more "
             u"than the drive's max rate; \"fixed\" holds it at the drive's initial angle. Min and max stop: the drive "
             u"turns only between them (both empty: none). \"Sun tracking (two axes)\" also tips the array about its "
             u"hinge line, within the elevation limit. Drive power: drawn from the battery while it tracks."_s };
}

void
addBoxGenerator(TableEditor* facets)
{
    QPushButton* box = facets->addButton(u"box_button"_s,
                                         u"Box + solar array..."_s,
                                         u"Replace the table with a box-shaped bus and a flat solar array"_s);
    QObject::connect(box, &QPushButton::clicked, facets, [facets] {
        auto* dialog = new BoxDialog(facets);
        dialog->setAttribute(Qt::WA_DeleteOnClose);
        QObject::connect(dialog, &QDialog::accepted, facets, [facets, dialog] {
            facets->setEntries(dialog->facets());
            emit facets->edited();
        });
        dialog->open();
    });
}

void
addSafeFormation(TableEditor* targets)
{
    auto* rows = static_cast<QVBoxLayout*>(targets->layout());
    auto* holder = new QWidget;
    auto* side = new FlowLayout(holder);
    side->addWidget(new QLabel(u"Passively safe:"_s));
    const auto field = [side](const QString& name, double minimum, double maximum, double value, const QString& unit) {
        auto* number = new NumberField(minimum, maximum, value, 1, unit);
        number->setObjectName(name);
        number->setProperty(kTold, true); // what a button uses is not in the record
        number->setMaximumWidth(kNumberWidth);
        side->addWidget(number);
        return number;
    };
    NumberField* along = field(u"safe_along_m"_s, -1e6, 1e6, 0, u"m along"_s);
    NumberField* radial = field(u"safe_radial_m"_s, 0, 1e5, 300, u"m radial"_s);
    NumberField* cross = field(u"safe_cross_m"_s, 0, 1e5, 300, u"m cross"_s);
    NumberField* phase = field(u"safe_phase_deg"_s, -360, 360, 90, u"deg"_s);
    rows->addWidget(holder);

    auto* add = new QPushButton(u"Add safe formation"_s);
    add->setObjectName(u"safe_add_button"_s);
    add->setAutoDefault(false);
    add->setProperty(kTold, true);
    add->setToolTip(u"Adds a target one day after the last row: the follower centred the given distance along-track "
                    u"from the chief, circling it on an ellipse of the given radial and cross-track half-sizes, with "
                    u"parallel eccentricity and inclination vectors. The two spacecraft then never cross in the "
                    u"radial/cross-track plane, even when the along-track spacing is lost. A phase of 90° is the one "
                    u"J2 keeps."_s);
    rows->addWidget(add, 0, Qt::AlignLeft); // on a line of its own: beside the fields it makes the page too wide
    QObject::connect(add, &QPushButton::clicked, targets, [targets, along, radial, cross, phase] {
        const double angle = phase->value() * std::numbers::pi / 180.0;
        targets->append(QJsonObject{ { u"start_day"_s, startOfNextTarget(*targets) },
                                     { u"roe_m"_s,
                                       QJsonArray{ 0.0,
                                                   along->value(),
                                                   rounded(radial->value() * std::cos(angle)),
                                                   rounded(radial->value() * std::sin(angle)),
                                                   rounded(cross->value() * std::cos(angle)),
                                                   rounded(cross->value() * std::sin(angle)) } } });
        targets->table()->selectRow(targets->rowCount() - 1);
    });

    auto* margin = new QLabel;
    margin->setObjectName(u"margin_label"_s);
    margin->setWordWrap(true);
    rows->addWidget(margin);
    const auto show = [targets, margin] {
        const QModelIndexList selected = targets->table()->selectionModel()->selectedIndexes();
        int row = targets->rowCount() - 1;
        if (!selected.isEmpty())
            row = std::ranges::min(selected, {}, &QModelIndex::row).row();
        if (row < 0) {
            margin->clear();
            return;
        }
        double roe[6];
        for (int k = 0; k < 6; ++k) {
            QString problem;
            roe[k] = targets->cellValue(row, k + 1, &problem).toDouble();
            if (!problem.isEmpty()) {
                margin->setText(problem);
                return;
            }
        }
        const double closest = closestApproach(roe[2], roe[3], roe[4], roe[5]);
        margin->setText(u"Row %1: closest radial/cross-track approach %2 m%3"_s.arg(
            QString::number(row + 1),
            QString::number(closest, 'f', 1),
            closest > 1e-3 ? QString() : u" (the orbits cross: not passively safe)"_s));
    };
    QObject::connect(targets->table(), &QTableWidget::itemSelectionChanged, margin, show);
    QObject::connect(targets->table(), &QTableWidget::itemChanged, margin, show);
    QObject::connect(targets->table()->model(), &QAbstractItemModel::rowsRemoved, margin, show);
}

} // namespace sms
