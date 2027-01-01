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

#include "pages.h"

#include "choice_field.h"
#include "form.h"
#include "marks.h"

#include <QGridLayout>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QJsonArray>
#include <QLabel>
#include <QMenu>
#include <QPushButton>
#include <QSignalBlocker>
#include <QStandardItemModel>
#include <QTableWidget>
#include <QToolButton>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kLeastWidth = 70;     // [px] three numbers to a row must fit the form's column
constexpr int kMaterialChars = 20;  // the width of a list of materials, not its longest entry's
constexpr int kFaceRow = 30;        // [px]
constexpr int kFaceHeadings = 60;   // [px] with the frame

QList<Choice>
choicesOf(const QJsonValue& offers)
{
    QList<Choice> choices;
    for (const QJsonValue& one : offers.toArray())
        choices << Choice{ one["value"_L1], one["text"_L1].toString() };
    return choices;
}

/// Three numbers of the record at `path` side by side, each with its caption under it. Under, not beside: with captions
/// in the same line, they did not fit the column on a small screen.
QWidget*
threeNumbers(Form& form,
             const QString& path,
             const QString& name,
             const QString& unit,
             const QStringList& captions,
             const Number& takes,
             const QString& tip = {})
{
    auto* holder = new QWidget;
    auto* grid = new QGridLayout(holder);
    grid->setContentsMargins(0, 0, 0, 0);
    grid->setVerticalSpacing(0);
    for (int k = 0; k < 3; ++k) {
        NumberField* field = form.loose(QString("%1[%2]").arg(path).arg(k), name + " " + captions[k], unit, takes);
        field->setMinimumWidth(kLeastWidth);
        field->setButtonSymbols(QAbstractSpinBox::NoButtons);
        auto* caption = new QLabel(captions[k]);
        caption->setProperty("role", "caption");
        caption->setBuddy(field);
        grid->addWidget(field, 0, k);
        grid->addWidget(caption, 1, k, Qt::AlignHCenter);
        grid->setColumnStretch(k, 1);
    }
    holder->setToolTip(tip);
    form.row(name, holder);
    form.give(path + "[]", holder);
    return holder;
}

/// Which faces count as exposed; its value has the others.
class FaceTicks : public ValueEditor
{
  public:
    explicit FaceTicks(const QStringList& faces)
    {
        auto* side = new QHBoxLayout(this);
        side->setContentsMargins(0, 0, 0, 0);
        for (const QString& face : faces) {
            auto* tick = new QCheckBox(face);
            tick->setObjectName(face);
            tick->setProperty(kTold, true);
            side->addWidget(tick);
            m_ticks << tick;
            connect(tick, &QCheckBox::toggled, this, &ValueEditor::edited);
        }
    }

    void
    setValue(const QJsonValue& value) override
    {
        const QJsonArray left = value.toArray();
        for (QCheckBox* tick : m_ticks) {
            const QSignalBlocker quiet(tick);
            tick->setChecked(!left.contains(tick->text()));
        }
    }

    QJsonValue
    value(QString*) const override
    {
        QJsonArray left;
        for (const QCheckBox* tick : m_ticks)
            if (!tick->isChecked())
                left << tick->text();
        return left;
    }

  private:
    QList<QCheckBox*> m_ticks;
};

/// The faces, each with a material and coefficients of its own in place of the part's, or without. Its value has the
/// faces that have something of their own.
class FaceTable : public ValueEditor
{
  public:
    FaceTable(const QStringList& faces, const QJsonArray& materials);

    void setValue(const QJsonValue& value) override;
    QJsonValue value(QString* problem) const override;
    /// The part's own material, whose optics count where a face has none.
    void setPartMaterial(const QString& material);

  private:
    enum Column
    {
        Face,
        Material,
        Diffuse,
        Specular,
        Optics,
    };

    ChoiceField* materialAt(int row) const { return static_cast<ChoiceField*>(m_table->cellWidget(row, Material)); }
    void changed(int row);
    void showOptics();

    QTableWidget* m_table;
    QLabel* m_problem;
    QList<QJsonValue> m_own; ///< of each face as the record has it; undefined once the user changed the row
    QHash<QString, QString> m_optics;
    QString m_partMaterial;
};

FaceTable::FaceTable(const QStringList& faces, const QJsonArray& materials)
    : m_table(new QTableWidget(static_cast<int>(faces.size()), 5))
    , m_problem(new QLabel)
    , m_own(faces.size(), QJsonValue::Null)
{
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    all->addWidget(m_table);
    all->addWidget(m_problem);
    m_problem->setObjectName("problem");
    m_problem->setWordWrap(true);
    m_problem->setProperty("tone", "caution");
    m_problem->hide();
    m_table->setObjectName("table");
    m_table->setProperty(kTold, true);
    m_table->setHorizontalHeaderLabels({ "Face", "Material", "Diffuse", "Specular", "Optics (BOL→EOL)" });
    m_table->verticalHeader()->setVisible(false);
    m_table->setShowGrid(false);
    m_table->horizontalHeader()->setDefaultAlignment(Qt::AlignLeft | Qt::AlignVCenter);
    m_table->setToolTip("Blank: the part's own material and coefficients. A face's diffuse and specular reflection must "
                        "sum to at most 1.");
    m_table->setMinimumHeight(kFaceHeadings + kFaceRow * static_cast<int>(faces.size()));
    auto* offered = new QStandardItemModel(this); // one list for the fields of all faces
    for (const QJsonValue& one : materials) {
        auto* item = new QStandardItem(one["value"_L1].toString().isEmpty() ? "(the part's)" : one["text"_L1].toString());
        item->setData(one["value"_L1].toString(), Qt::UserRole);
        offered->appendRow(item);
        m_optics.insert(one["value"_L1].toString(), one["optics"_L1].toString());
    }
    for (int row = 0; row < faces.size(); ++row) {
        for (const int column : { Face, Diffuse, Specular, Optics })
            m_table->setItem(row, column, new QTableWidgetItem);
        m_table->item(row, Face)->setText(faces[row]);
        for (const int column : { Face, Optics })
            m_table->item(row, column)->setFlags(m_table->item(row, column)->flags() & ~Qt::ItemIsEditable);
        auto* field = new ChoiceField;
        field->setProperty(kTold, true);
        field->setModel(offered);
        field->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
        field->setMinimumContentsLength(kMaterialChars);
        m_table->setCellWidget(row, Material, field);
        connect(field, &QComboBox::currentIndexChanged, this, [this, row] {
            showOptics();
            changed(row);
        });
    }
    connect(m_table, &QTableWidget::itemChanged, this, [this](const QTableWidgetItem* item) { changed(item->row()); });
}

void
FaceTable::changed(int row)
{
    m_own[row] = QJsonValue::Undefined;
    QString problem;
    value(&problem);
    m_problem->setText(problem);
    m_problem->setVisible(!problem.isEmpty());
    emit edited();
}

void
FaceTable::setValue(const QJsonValue& value)
{
    const QSignalBlocker quiet(m_table);
    for (int row = 0; row < m_table->rowCount(); ++row) {
        QJsonValue own = QJsonValue::Null;
        for (const QJsonValue& one : value.toArray())
            if (one["face"_L1].toString() == m_table->item(row, Face)->text())
                own = one;
        m_own[row] = own;
        const QSignalBlocker quietField(materialAt(row));
        materialAt(row)->setCurrentIndex(std::max(0, materialAt(row)->findData(own["material"_L1].toString())));
        for (const auto& [column, key] : { std::pair{ Diffuse, "diffuse_coeff"_L1 }, { Specular, "specular_coeff"_L1 } }) {
            const QJsonValue number = own[key];
            m_table->item(row, column)->setText(number.isDouble() ? QString::number(number.toDouble(), 'g', 6) : QString());
        }
    }
    m_problem->hide();
    showOptics();
    m_table->resizeColumnsToContents();
}

QJsonValue
FaceTable::value(QString* problem) const
{
    QJsonArray faces;
    QString first;
    for (int row = 0; row < m_table->rowCount(); ++row) {
        if (!m_own[row].isUndefined()) { // as it was: the cells show a number with fewer digits
            if (m_own[row].isObject())
                faces << m_own[row];
            continue;
        }
        const QString face = m_table->item(row, Face)->text();
        QJsonObject own{ { "face", face }, { "material", materialAt(row)->currentData().toString() } };
        for (const auto& [column, key, name] :
             { std::tuple{ Diffuse, "diffuse_coeff"_L1, "diffuse" }, { Specular, "specular_coeff"_L1, "specular" } }) {
            const QString text = m_table->item(row, column)->text().trimmed().replace(u',', u'.');
            bool reads = false;
            const double number = text.toDouble(&reads);
            const bool taken = reads && number >= 0 && number <= 1;
            if (!text.isEmpty() && !taken && first.isEmpty())
                first = QString("%1: %2 must be a number in [0, 1]").arg(face, name);
            own.insert(key, taken ? QJsonValue(number) : QJsonValue(QJsonValue::Null));
        }
        if (!own["material"_L1].toString().isEmpty() || !own["diffuse_coeff"_L1].isNull() || !own["specular_coeff"_L1].isNull())
            faces << own;
    }
    if (problem)
        *problem = first;
    return faces;
}

void
FaceTable::setPartMaterial(const QString& material)
{
    m_partMaterial = material;
    showOptics();
}

void
FaceTable::showOptics()
{
    const QSignalBlocker quiet(m_table);
    for (int row = 0; row < m_table->rowCount(); ++row) {
        const QString own = materialAt(row)->currentData().toString();
        const QString chosen = own.isEmpty() ? m_partMaterial : own;
        QTableWidgetItem* cell = m_table->item(row, Optics);
        cell->setText(m_optics.value(chosen));
        cell->setToolTip(chosen.isEmpty()
                             ? QString("No material: thermal takes the optics from the thermal section.")
                             : QString("%1 material: %2. Thermal takes the optics at the case's mission age, between these "
                                       "values.")
                                   .arg(own.isEmpty() ? "The part's" : "The face's", chosen));
    }
}

/// What moves the part to a place that depends on something else: quarter turns, the face of another part, an axis, a
/// mirrored copy. Each asks the app, which knows the geometry.
QWidget*
placeRow(Form& form, bool alone)
{
    const auto button = [&form](const QString& name, const QString& text, const QString& tip) {
        auto* made = new QPushButton(text);
        made->setObjectName(name);
        made->setToolTip(tip);
        return made;
    };
    auto* place = new QWidget;
    auto* lines = new QVBoxLayout(place);
    lines->setContentsMargins(0, 0, 0, 0);
    auto* axis = new ChoiceField;
    axis->setObjectName("turn_axis");
    axis->setAccessibleName("Turn about");
    axis->setProperty(kTold, true);
    for (const char* one : { "x", "y", "z" })
        axis->addItem(QString("About body %1").arg(one), one);
    QPushButton* minus = button("turn_minus",
                                "−90°",
                                "Turns the part a quarter turn clockwise about the chosen body axis, seen from its tip "
                                "(Ctrl+[).");
    QPushButton* plus = button("turn_plus",
                               "+90°",
                               "Turns the part a quarter turn anticlockwise about the chosen body axis, seen from its tip "
                               "(Ctrl+]).");
    auto* turn = new QHBoxLayout;
    turn->addWidget(axis, 1);
    turn->addWidget(minus);
    turn->addWidget(plus);
    lines->addLayout(turn);
    QPushButton* against = button("place_button",
                                  "Place against...",
                                  "Puts a face of this part on a face of another part, facing it, with a gap.");
    Form::setOffReason(
        against, !alone, "Add another part first: there is nothing to place this one against.");
    QPushButton* point =
        button("point_button", "Point an axis...", "Turns the part so one of its own axes points along a body axis.");
    auto* mirror = new QToolButton;
    mirror->setObjectName("mirror_button");
    mirror->setProperty("tertiary", true); // framed, as the buttons beside it
    mirror->setText("Mirror copy");
    mirror->setPopupMode(QToolButton::InstantPopup);
    mirror->setToolTip("Adds a mirrored copy of this part across a body plane, with +y and -y swapped in its name (for a y "
                       "mirror).");
    auto* planes = new QMenu(mirror);
    mirror->setMenu(planes);
    for (const char* plane : { "x", "y", "z" })
        planes->addAction(QString("Across the %1 = 0 plane").arg(plane), &form, [&form, plane] {
            form.ask("mirror", plane);
        });
    auto* actions = new QHBoxLayout;
    actions->addWidget(against);
    actions->addWidget(point);
    actions->addWidget(mirror);
    lines->addLayout(actions);
    QObject::connect(minus, &QPushButton::clicked, &form, [&form] { form.ask("turn", -90); });
    QObject::connect(plus, &QPushButton::clicked, &form, [&form] { form.ask("turn", 90); });
    QObject::connect(against, &QPushButton::clicked, &form, [&form] { form.ask("place against"); });
    QObject::connect(point, &QPushButton::clicked, &form, [&form] { form.ask("point an axis"); });
    return place;
}

} // namespace

/// A part of the 3D model, with "faces" beside its own fields: what each face has of its own. Offers {"shape", "from",
/// "dimensions": [{"value", "text"}], "faces": [...], "groups": [{"value", "text"}], "materials": [{"value", "text",
/// "optics"}], "maturities": [{"value", "text"}], "policy", "alone"}.
void
modelPartPage(Form& form, const PageContext& context)
{
    const QJsonObject& offers = context.offers;
    const QString shape = offers["shape"_L1].toString();
    QStringList faces;
    for (const QJsonValue& face : offers["faces"_L1].toArray())
        faces << face.toString();
    const Number coefficient{ .minimum = 0, .maximum = 1, .decimals = 3, .step = 0.05 };

    form.text("name", "Name");
    if (shape == "mesh"_L1)
        form.fact("From", offers["from"_L1].toString())->setWordWrap(true);
    else
        form.fact("Shape", shape);
    for (const Choice& dimension : choicesOf(offers["dimensions"_L1]))
        form.number("dimensions_m." + dimension.value.toString(),
                    dimension.text + " [m]",
                    { .minimum = 0.001, .maximum = 1000, .decimals = 3, .step = 0.1, .initial = 1 });
    if (shape == "prism"_L1)
        form.number("sides", "Sides", { .minimum = 3, .maximum = 64, .decimals = 0, .whole = true });
    if (shape == "cylinder"_L1 || shape == "cone"_L1 || shape == "sphere"_L1)
        form.number("segments",
                    "Segments",
                    { .minimum = 8, .maximum = 256, .decimals = 0, .whole = true },
                    "Flat sides it is drawn and faceted with; its mass properties are exact.");
    const QString positionTip = "x, y, z of the part's centre, from body point B.";
    const QString rotationTip = "Roll, pitch, yaw: the part's axes turned from the body axes by yaw about z, then pitch about "
                                "the new y, then roll about the new x.";
    QWidget* position = threeNumbers(form,
                                     "position_b_m",
                                     "Position",
                                     "m",
                                     { "x", "y", "z" },
                                     { .minimum = -100, .maximum = 100, .decimals = 3, .step = 0.05 });
    QWidget* rotation = threeNumbers(form,
                                     "rotation_deg",
                                     "Rotation",
                                     "deg",
                                     { "roll", "pitch", "yaw" },
                                     { .minimum = -360, .maximum = 360, .decimals = 3, .step = 5 });
    form.on("group", [=](const QJsonValue& group) {
        const QString where =
            group.toString().isEmpty() ? QString() : QString("In the frame of group %1: ").arg(group.toString());
        position->setToolTip(where + positionTip);
        rotation->setToolTip(where + rotationTip);
    });
    form.choice("group",
                "Group",
                choicesOf(offers["groups"_L1]),
                "The group the part is placed in: its position and rotation are in the group's frame. A part put in a "
                "group stays where it is. The Groups tab makes groups.");
    QWidget* place = placeRow(form, offers["alone"_L1].toBool());
    form.row("Place", place);
    form.give("place", place);
    if (shape == "mesh"_L1)
        threeNumbers(form,
                     "scale",
                     "Scale",
                     {},
                     { "x", "y", "z" },
                     { .minimum = -1000, .maximum = 1000, .decimals = 4, .step = 0.05, .initial = 1 });
    auto* colour = new QPushButton;
    QObject::connect(colour, &QPushButton::clicked, &form, [&form] { form.ask("pick a colour"); });
    form.row("Colour", colour);
    form.give("color", colour);
    QCheckBox* shown =
        form.check("visible", "Shown", "Drawn in the 3D views. A hidden part keeps its mass and facets.", true);
    form.beside("color", shown);

    form.group("Mass");
    form.number("mass_kg", "Mass [kg]", { .minimum = 0, .maximum = 1e6, .decimals = 3 });
    auto* fromDensity = new QPushButton("From density");
    fromDensity->setToolTip("Material density times the part's volume (a solid part with a material that has a density).");
    QObject::connect(fromDensity, &QPushButton::clicked, &form, [&form] { form.ask("mass from density"); });
    form.beside("mass_kg", fromDensity);
    form.give("mass_from_density", fromDensity);
    auto* none = new QLabel("0 kg: this part adds no mass. Give it one, or untick \"Counts\" below when its mass is in "
                            "another part.");
    none->setProperty("role", "caption");
    none->setWordWrap(true);
    form.row(none);
    form.give("no mass", none);
    const auto showNone = [&form](const QJsonValue&) {
        form.setRowVisible("no mass",
                           form.record()["counts_toward_mass"_L1].toBool() && form.record()["mass_kg"_L1].toDouble() <= 0);
    };
    form.on("mass_kg", showNone);
    form.on("counts_toward_mass", showNone);
    form.choice("distribution",
                "Spread",
                { { "solid", "Solid (through the volume)" }, { "shell", "Shell (over the surface)" } });
    form.check("counts_toward_mass",
               "Counts toward the spacecraft's mass",
               "Untick for a part whose mass is modelled elsewhere, such as a flexible solar array (its mass is in the "
               "array's own settings).",
               true);

    form.group("Surface (drag and solar pressure)");
    form.check("in_surface_model", "Its outer faces are facets", {}, true);
    if (!faces.isEmpty())
        form.edit("excluded_faces",
                  "Faces",
                  new FaceTicks(faces),
                  { .tip = "Untick a face that touches another part, so it is not counted as exposed." });
    form.number("drag_coeff", "Drag coefficient", { .minimum = 0, .maximum = 10, .decimals = 3, .step = 0.05 });
    form.number("specular_coeff", "Specular reflection", coefficient);
    form.number("diffuse_coeff", "Diffuse reflection", coefficient);
    if (!faces.isEmpty()) {
        auto* table = new FaceTable(faces, offers["materials"_L1].toArray());
        form.edit("faces", "Per face", table);
        form.on("material", [table](const QJsonValue& material) { table->setPartMaterial(material.toString()); });
    }

    form.group("Material and mass budget");
    ChoiceField* material =
        form.choice("material",
                    "Material",
                    choicesOf(offers["materials"_L1]),
                    "Used by the re-entry estimate (melting, heat of fusion), the surface exposure (erosion yield) and the "
                    "design checks. The library's materials are sourced.");
    material->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
    material->setMinimumContentsLength(kMaterialChars);
    form.choice("maturity",
                "Maturity",
                choicesOf(offers["maturities"_L1]),
                QString("The mass budget's maturity category (%1): it sets the growth allowance on the part's mass")
                    .arg(offers["policy"_L1].toString()));
    form.text("subsystem", "Subsystem")
        ->setPlaceholderText("Groups the mass budget, e.g. structure, power, propulsion");
}

} // namespace sms
