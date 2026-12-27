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
// What edits one value of the record that is more than a number or a text: a list, a target.
// The scenario page Environment: gravity, the simulation's settings, atmosphere and drag, and the force model.

#include "pages.h"

#include "check_list.h"
#include "choice_field.h"
#include "form.h"
#include "json_path.h"
#include "marks.h"
#include "model_choice.h"
#include "readouts.h"

#include <QDoubleValidator>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QLabel>
#include <QPushButton>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kDefaultDegree = 2;    // of the gravity field, once it is turned on
constexpr int kNameWidth = 280;      // [px] of a file's name
constexpr double kMaxStep = 1.0e6;   // [s]
constexpr double kMaxPeriod = 86400; // [s]
constexpr double kTolerances[] = { 1e-14, 1e-2 }; // the widest bounds of the four parameters

/// {"name", "label", "field": its gravity field or null, "degree": the field's highest, "small": a body with a shape
/// model, "albedo": it has a map}
QJsonObject
bodyNamed(const QJsonArray& bodies, const QString& name)
{
    for (const QJsonValue& body : bodies)
        if (body["name"_L1] == name)
            return body.toObject();
    return {};
}

/// The ephemeris that is not on this computer, and the button that gets it.
void
ephemeris(Form& form)
{
    form.choice("sim_settings.ephemeris",
                "Ephemeris",
                { { "DE430", "DE430 (JPL 2013, with the app)" }, { "DE440", "DE440 (JPL 2020, a download)" } },
                "Where the run reads the Sun, the Moon and the planets: their positions for third-body gravity, "
                "eclipses, solar pressure and pointing. DE430 comes with the app; DE440, JPL's newer fit, is a "
                "114 MiB download from NAIF. Both cover 1550 to 2650.");
    auto* place = new QWidget;
    auto* side = new QHBoxLayout(place);
    side->setContentsMargins(0, 0, 0, 0);
    auto* note = new QLabel;
    note->setWordWrap(true);
    note->setProperty("tone", "caution");
    auto* download = new QPushButton("Download DE440...");
    download->setToolTip("Opens Reference data, which asks before it downloads de440.bsp.");
    side->addWidget(note, 1);
    side->addWidget(download);
    form.row(QString(), place);
    form.give("ephemeris row", place);
    form.give("ephemeris note", note);
    form.give("ephemeris download", download);
    QObject::connect(download, &QPushButton::clicked, &form, [&form] { form.ask("download", "planetary_ephemeris"); });
    form.setRowVisible("ephemeris row", false);
    form.hear("ephemeris note", [&form, note](const QJsonValue& text) {
        note->setText(text.toString());
        form.setRowVisible("ephemeris row", text.isString());
    });
}

void
gravity(Form& form, const QJsonObject& offers)
{
    const QJsonArray bodies = offers["bodies"_L1].toArray();
    const QString fields = offers["fields"_L1].toString();
    QList<Choice> centres;
    for (const QJsonValue& body : bodies)
        centres << Choice{ body["name"_L1],
                           body["label"_L1].toString(),
                           "central_body: " + body["name"_L1].toString() };

    form.group("Gravity");
    form.choice("gravity.central_body",
                "Central body",
                centres,
                "Which body's gravity dominates this scenario's orbit – every spacecraft's position/velocity is "
                "relative to this body, and it's what 'altitude' means throughout this app. Changing it also changes "
                "which bodies are even available as third-body perturbers below (a body can't perturb itself).");

    const QString degreePath = "gravity.central_body_degree";
    NumberField* degree = form.optionalNumber(
        degreePath,
        "Enable spherical-harmonics gravity",
        "Degree/order",
        { .minimum = 0,
          .maximum = offers["highestDegree"_L1].toDouble(),
          .initial = kDefaultDegree,
          .whole = true,
          .none = 0 },
        "How many terms of the real gravity field to include – higher captures finer mass-distribution detail at the "
        "cost of more compute per step. Degree 2 alone already captures J2 (by far the dominant term); low double "
        "digits (e.g. 8-10) is a common practical choice for most mission-design work.\n"
        "ECSS-E-ST-10-04C 4.2.2a: Earth orbits need degree and order 70 or more. The highest degree depends on the "
        "central body: " +
            offers["fieldDegrees"_L1].toString() +
            ". Jupiter's field has the zonal terms only. Explain (Scenario › Overview) notes when the degree leaves "
            "out more than the SRP acceleration (4.2.1b).");
    auto* harmonics = qobject_cast<QCheckBox*>(form.field(degreePath + u'?'));
    NumberField* order = form.numberWhile(
        harmonics,
        "gravity.central_body_order",
        "Order",
        { .minimum = -1,
          .maximum = kDefaultDegree,
          .initial = -1,
          .whole = true,
          .special = "Same as degree",
          .specialIsNull = true },
        "The highest order of the field's terms, from 0 to the degree. 0 keeps the zonal terms only (J2, J3, ...), "
        "which depend on latitude alone; a higher order adds the terms that depend on longitude too. Same as degree "
        "is the full field.");
    QObject::connect(degree, &NumberField::valueChanged, order, [order](double value) { order->setRange(-1, value); });
    QObject::connect(harmonics, &QCheckBox::toggled, degree, [degree](bool on) {
        if (on && degree->value() == 0)
            degree->setValue(kDefaultDegree);
    });

    QCheckBox* shape = form.check(
        "gravity.polyhedral_gravity",
        "Gravity from the shape model (small bodies)",
        "A small body's gravity from its shape at constant density (Basilisk's polyhedralGravityModel; 433 Eros: the "
        "NEAR shape, 7790 facets) instead of a point mass. Close to an elongated body like Eros the difference is tens "
        "of percent. A simulated day takes about 1.5 minutes of computing (10 s steps, RKF78).");
    QCheckBox* albedo = form.check(
        "gravity.albedo",
        "Reflected sunlight on the sun sensors (albedo)",
        "The sunlight the central body reflects onto the coarse sun sensors (Basilisk's albedo module): Earth from the "
        "CERES 2018 albedo map, Mars from the TES map, 5° × 5° cells. An Earth-facing sensor can see a quarter of the "
        "direct sunlight, which biases a sun heading estimated from the sensors (template 14). Needs the Sun among "
        "the third bodies. Solar panels are not affected (Basilisk's simpleSolarPanel takes no albedo).");
    auto* others = new CheckList;
    form.edit("gravity.third_body_perturbers",
              "Third-body perturbers",
              others,
              { .tip = "Other bodies whose OWN gravity also pulls on the spacecraft (in addition to the central body "
                       "above) – e.g. checking the Sun and the Moon for an Earth-orbiting spacecraft adds real "
                       "lunisolar perturbation, which matters more the higher the orbit (negligible in low LEO, "
                       "significant at GEO and beyond)." });
    modelChoice(form, "Shadowing bodies", offers["shadowing"_L1].toObject());
    ephemeris(form);

    const auto showDegree = [fields, harmonics, degree, order] {
        const bool offered = harmonics->isEnabledTo(harmonics->window());
        const QString reason =
            offered ? u"Off: the central body is a point mass. Tick Enable spherical-harmonics gravity to set it."_s
                    : u"Off: spherical-harmonics gravity needs a gravity field: %1. Choose one of them as the central "
                      "body, then tick Enable spherical-harmonics gravity."_s.arg(fields);
        for (NumberField* field : { degree, order })
            Form::setOffReason(field, offered && harmonics->isChecked(), reason);
    };
    QObject::connect(harmonics, &QCheckBox::toggled, degree, showDegree);
    form.on("gravity.central_body", [=, &form](const QJsonValue& central) {
        QList<Choice> pulling;
        for (const QJsonValue& body : bodies)
            if (body["pulls"_L1].toBool() && body["name"_L1] != central)
                pulling << Choice{ body["name"_L1], body["label"_L1].toString(), body["name"_L1].toString() };
        const QJsonValue before = valueAt(form.record(), "gravity.third_body_perturbers");
        others->setChoices(pulling);
        others->setEntries(before.toArray());
        if (before.toArray().contains(central)) // it cannot pull on what orbits it
            emit others->edited();

        const QJsonObject body = bodyNamed(bodies, central.toString());
        const QString field = body["field"_L1].toString();
        if (field.isEmpty()) {
            harmonics->setChecked(false);
            Form::setOwnTip(harmonics, {});
        } else {
            degree->setRange(0, body["degree"_L1].toDouble());
            Form::setOwnTip(
                harmonics,
                u"Checking this ON replaces the idealized point-mass gravity model with the central body's real, lumpy "
                "mass distribution (the %1 gravity field, up to degree %2) – this is what makes effects like J2 "
                "nodal/apsidal precession real rather than absent, and is REQUIRED for a genuine Sun-synchronous "
                "orbit to actually stay Sun-synchronous over time. Point-mass gravity alone (this unchecked) has no "
                "such precession at all."_s.arg(field)
                    .arg(body["degree"_L1].toInt()));
        }
        Form::setOffReason(harmonics,
                           !field.isEmpty(),
                           u"Off: spherical-harmonics gravity needs a gravity field: %1. Choose one of them as the "
                           "central body to turn it on."_s.arg(fields));
        showDegree();
        const auto onlyFor = [](QCheckBox* tick, bool offered, const QString& reason) {
            if (!offered)
                tick->setChecked(false);
            Form::setOffReason(tick, offered, reason);
        };
        onlyFor(shape,
                body["small"_L1].toBool(),
                "Off: gravity from a shape model is for a small body. Choose 433 Eros as the central body to turn it "
                "on.");
        onlyFor(albedo,
                body["albedo"_L1].toBool(),
                "Off: the central body has no albedo map. Choose Earth or Mars as the central body to turn it on.");
    });
}

/// A parameter of the project's configuration. The app tells the two as "tolerances", [{"text", "tip", "off": why it
/// can't be set, or null}, ...], and is asked to "set tolerance" [which, text].
void
tolerances(Form& form)
{
    QLineEdit* fields[2];
    for (int which = 0; which < 2; ++which) {
        auto* field = fields[which] = new QLineEdit;
        field->setProperty(kTold, true);
        auto* takes = new QDoubleValidator(kTolerances[0], kTolerances[1], 20, field);
        takes->setNotation(QDoubleValidator::ScientificNotation);
        field->setValidator(takes);
        form.row(which == 0 ? "Relative tolerance" : "Absolute tolerance", field);
        form.give(which == 0 ? "relative tolerance" : "absolute tolerance", field);
        QObject::connect(field, &QLineEdit::editingFinished, &form, [&form, field, which] {
            form.ask("set tolerance", QJsonArray{ which, field->text() });
        });
    }
    form.told("tolerances note", "secondary");
    form.hear("tolerances", [relative = fields[0], absolute = fields[1]](const QJsonValue& now) {
        int which = 0;
        for (QLineEdit* field : { relative, absolute }) {
            const QJsonValue one = now[which++];
            field->setText(one["text"_L1].toString());
            Form::setOwnTip(field, one["tip"_L1].toString());
            Form::setOffReason(field, one["off"_L1].isNull(), one["off"_L1].toString());
        }
    });
}

void
settings(Form& form, const QJsonObject& offers)
{
    form.group("Simulation settings");
    form.number("sim_settings.duration_days",
                "Duration [days]",
                { 0.0001, offers["longestDays"_L1].toDouble(), 4, 1, 1 },
                "Total simulated time, starting from the epoch. Longer means more wall-clock run time (roughly "
                "proportional to duration / task rate below) and a bigger recorded dataset – pick just enough to see "
                "what you're looking for (e.g. a few orbits for a quick geometry check, weeks/months for a real "
                "decay/station-keeping study). Over 100 days runs as several shorter simulations, chained.");
    form.told("duration note", "secondary");
    form.number("sim_settings.dynamics_task_rate_s",
                "Dynamics task rate [s]",
                { 0.001, kMaxStep, 3, 1, 10 },
                "How often the dynamics are integrated and recorded – the real numerical time step. Smaller = finer "
                "resolution and better numerical accuracy, but more compute (more steps for the same duration). A "
                "fast-moving/rotating spacecraft (active attitude control, a fast orbit) typically needs a smaller "
                "rate than a slow, coasting one to stay both accurate and stable.");
    form.number("sim_settings.record_interval_s",
                "Record every [s]",
                { .minimum = 0, .maximum = kMaxPeriod, .decimals = 1, .step = 60, .special = "Every step" },
                "How often results are recorded. Long runs need this: a year at a 30 s step is a million samples per "
                "plot. Burns still show however short; passes shorter than this may not.");
    form.told("record note", "caution");
    const Number rate = { .minimum = 0,
                          .maximum = kMaxPeriod,
                          .decimals = 3,
                          .step = 10,
                          .special = "Every step",
                          .specialIsNull = true };
    form.number("sim_settings.environment_task_rate_s",
                "Environment every [s]",
                rate,
                "How often the eclipse, the atmosphere, the space weather, the wind, the magnetic field and the albedo "
                "are worked out: a whole number of dynamics steps. In between they keep their last value, so a run is "
                "faster and an eclipse edge or a density change shows later. Every step is the default.");
    form.number("sim_settings.fsw_task_rate_s",
                "Flight software every [s]",
                rate,
                "How often the attitude flight software runs (guidance, the controller, the wheel and thruster "
                "commands, momentum management, the Sun estimator): a whole number of dynamics steps. The actuators "
                "keep its last command in between, as on a real computer. Every step is the default.");
    form.told("rates note", "caution");

    QList<Choice> integrators;
    for (const QJsonValue& name : offers["integrators"_L1].toArray())
        integrators << Choice{ name, name.toString() };
    form.choice("sim_settings.integrator",
                "Integrator",
                integrators,
                "The numerical method used to step the dynamics forward in time. 'euler'/'rk2' are simple, lower-order "
                "fixed-step methods: a one-day LEO orbit was 130 km off with rk2 at a 10 s step and 1 km at 1 s, and "
                "thousands of km off with euler at any step. 'rkf45'/'rkf78' are higher-order Runge-Kutta-Fehlberg "
                "methods – accurate to centimetres at 10 s, the right choice for an orbit (rkf78 is this app's own "
                "default). 'dp87' (Prince-Dormand 8(7), orbit-only runs) keeps the orbit at a 300 s step, for runs of "
                "months to years: thirty days in a 700 km orbit were 380 m off at 300 s, and 8.6 m with rkf78 at "
                "60 s. A run with thrusters uses rkf45 when rkf78 is chosen: rkf78 gives a pulse shorter than a step "
                "the wrong strength.");
    form.told("integrator note", "caution");
    tolerances(form);
    form.number("sim_settings.seed",
                "Random seed",
                { .minimum = 0, .maximum = 2147483647, .initial = 1, .whole = true },
                "Each sensor's noise, the navigation error and random faults draw from their own seed, derived from "
                "this one: the same seed gives the same run; another gives another realisation of the noise.");
}

/// What the file that the run reads is, as the app finds it: "space-weather file", its notes and its problems.
void
fileOfTheRun(Form& form)
{
    auto* sheet =
        new ValueSheet({ "The space-weather file the run reads",
                         "Finding the file...",
                         "As 'spacemissionstudio spaceweather-resolve' finds it, for the epoch and the duration of "
                         "the scenario.",
                         kNameWidth });
    form.readout("space-weather file", sheet);
    form.readout("space-weather notes", new NoteList(NoteList::Kind::Note));
    form.readout("space-weather problems", new NoteList(NoteList::Kind::Warning));
}

void
atmosphere(Form& form, const QJsonObject& offers)
{
    const QString ownFile = "Your own file";
    const QString weather = "space_weather.";
    form.group("Atmosphere && drag");
    form.note("Drag and solar radiation pressure are set per spacecraft, in its Mass and drag section.");
    form.choice(weather + "atmosphere_model",
                "Atmosphere model",
                { { "nrlmsise00", "NRLMSISE-00 (real space weather)" },
                  { "exponential", "Exponential (simple, no space weather)" },
                  { "tabular", "Tabular (a published profile, no space weather)" },
                  { "jacchia_roberts", "Jacchia-Roberts (GMAT's, real space weather)" },
                  { "constant", "Constant (one density everywhere)" } },
                "What atmospheric density model drag (see each spacecraft's own 'Enable atmospheric drag' checkbox) is "
                "actually computed from. NRLMSISE-00 is a real, physically-detailed density model that responds to "
                "solar/geomagnetic activity (set via Source/Solar activity below); Jacchia-Roberts (GMAT's model) "
                "reads the same space weather; Exponential is a much simpler fallback with no space-weather dependence "
                "at all – only use it when you specifically want to isolate drag's effect from solar-cycle "
                "variability.");
    QList<Choice> tables;
    for (const QJsonValue& table : offers["atmosphereTables"_L1].toArray())
        tables << Choice{ table["name"_L1], table["text"_L1].toString(), table["tip"_L1].toString() };
    QWidget* table = form.choice(weather + "atmosphere_table",
                                 "Atmosphere table",
                                 tables,
                                 "The profile the tabular model interpolates: density by altitude only, the same "
                                 "everywhere and at every time, and 0 above its top. Basilisk ships these tables; "
                                 "hover an item for its source.");
    form.file(weather + "atmosphere_table_file",
              "Table file",
              { "Select an atmosphere table",
                "Tables (*.csv *.txt *.dat);;All files (*)",
                "only used with Your own table" },
              "Your atmosphere table: a CSV or text file with one row per altitude: the altitude [km], the density "
              "[kg/m^3] and optionally the temperature [K]. Altitudes rise from row to row; a header line and lines "
              "starting with # are skipped. Drag is 0 outside the table. A relative path is read from the scenario "
              "file's folder.");
    NumberField* density = form.number(weather + "constant_density_kg_m3",
                                   "Constant density",
                                   { .minimum = 0,
                                     .maximum = offers["highestDensity"_L1].toDouble(),
                                     .decimals = 0,
                                     .specialIsNull = true },
                                   "The density the constant atmosphere gives at every altitude and time [kg/m^3], "
                                   "e.g. 1e-12 near 400 km. For checks and teaching: drag with no altitude or solar "
                                   "dependence.");
    density->setUnit("kg/m^3");
    const QString bundled = "Bundled with the app";
    QWidget* source = form.choice(weather + "source",
                                  "Source",
                                  { { "bundled", bundled }, { "local_file", ownFile } },
                                  "Where NRLMSISE-00's observed F10.7 and Ap come from – real data only. " + bundled +
                                      ": CelesTrak's record shipped with the app (since 1957, plus a 45-day "
                                      "forecast); a newer copy from the startup download is used automatically. " +
                                      ownFile +
                                      ": a CelesTrak file of yours. Later days use NASA MSFC's prediction (below).");
    form.file(weather + "local_file_path",
              "Local file",
              { "Select a CelesTrak space-weather file",
                "Space weather (*.txt *.csv)",
                "only used when Source is " + ownFile },
              "A CelesTrak space-weather file (SW-All.txt or .csv) you downloaded yourself – only read when Source "
              "above is " +
                  ownFile + ". This app never fetches it at run time.");
    QWidget* activity = form.choice(weather + "forecast_percentile",
                                    "Solar activity",
                                    { { 50.0, "Nominal: 50th percentile (AD10 end of life)" },
                                      { 95.0, "Conservative: 95th percentile (AD10 operations)" },
                                      { 5.0, "Low: 5th percentile" } },
                                    "Solar activity past the observations: NASA MSFC's predicted solar cycle (F10.7 "
                                    "and Ap) at this percentile. ESA AD10 (EOP-FM/2024-07-177) Sec. 5.9: 95th for "
                                    "operations budgets, 50th for end of life. Observed days always use the "
                                    "observations.");
    form.file(weather + "msfc_file_path",
              "MSFC prediction",
              { "Select an MSFC prediction table", "Text (*.txt)", "(MSFC prediction shipped with the app)" },
              "Your own NASA MSFC prediction table (e.g. dec2026f10-prd.txt), to keep a study on the file it started "
              "with. Empty: the one shipped with the app.");
    QLineEdit* cache = form.text(weather + "cache_dir",
                                 "Cache directory (advanced)",
                                 "Overrides where engine.spaceweather caches fetched space-weather data on disk. "
                                 "Rarely needed – leave blank unless you specifically need a non-default cache "
                                 "location (e.g. a read-only home directory).");
    cache->setPlaceholderText("(default cache directory)");
    fileOfTheRun(form);

    const auto show = [=, &form] {
        const auto now = [&](const QString& name) { return valueAt(form.record(), weather + name).toString(); };
        const auto file = [&](const QString& name, bool on, const QString& reason) {
            for (const QString& part : { QString(), u" browse"_s })
                Form::setOffReason(form.field(weather + name + part), on, reason);
        };
        const QString model = now("atmosphere_model");
        const bool reads = model == "nrlmsise00"_L1 || model == "jacchia_roberts"_L1;
        const QString noWeather = "Off: only NRLMSISE-00 and Jacchia-Roberts read space weather. Choose one of them as "
                                  "the Atmosphere model to set it.";
        Form::setOffReason(source, reads, noWeather);
        Form::setOffReason(activity, reads, noWeather);
        file("msfc_file_path", reads, noWeather);
        file("local_file_path",
             reads && now("source") == "local_file"_L1,
             reads ? "Off: the space weather comes from the Source chosen. Choose " + ownFile +
                         " as the Source to give a file."
                   : noWeather);
        const bool tabular = model == "tabular"_L1;
        Form::setOffReason(table,
                           tabular,
                           "Off: the atmosphere model is not the tabular one. Choose Tabular as the Atmosphere model "
                           "to pick a table.");
        Form::setOffReason(density,
                           model == "constant"_L1,
                           "Off: the atmosphere model is not the constant one. Choose Constant as the Atmosphere model "
                           "to give a density.");
        file("atmosphere_table_file",
             tabular && valueAt(form.record(), weather + "atmosphere_table") == offers["ownTable"_L1],
             tabular ? "Off: the Atmosphere table is a published one. Choose Your own table to give a file."
                     : "Off: the atmosphere model is not the tabular one. Choose Tabular as the Atmosphere model and "
                       "Your own table as the Atmosphere table to give a file.");
    };
    for (const char* name : { "atmosphere_model", "atmosphere_table", "source" })
        form.on(weather + name, [show](const QJsonValue&) { show(); });

    // An empty field takes the file that the app fetched last, but only once the source is a file.
    auto* local = qobject_cast<QLineEdit*>(form.field(weather + "local_file_path"));
    form.on(weather + "source", [local](const QJsonValue& source) {
        local->setProperty("smsTakesNewest", source == "local_file"_L1 && local->text().trimmed().isEmpty());
    });
    form.hear("newest space-weather file", [local](const QJsonValue& path) {
        if (local->property("smsTakesNewest").toBool() && path.isString())
            local->setText(path.toString());
        local->setProperty("smsTakesNewest", false);
    });
}

/// Each force of each spacecraft, with its model and a button that shows the field that sets it.
void
forces(Form& form)
{
    form.group("Force model");
    form.readout("force model",
                 new ValueTable({ .title = {}, .headings = { "Spacecraft", "Force", "Model" },
                                  .numbers = false,
                                  .wraps = 2,
                                  .open = [&form](const QString& path) { form.ask("show field", path); } }));
    auto* caption = new QLabel("Not modelled");
    caption->setProperty("role", "caption");
    form.row(caption);
    form.give("not modelled title", caption);
    form.readout("not modelled", new NoteList(NoteList::Kind::Note));
    QLabel* empty = form.hint("Shown once the scenario can be read.", "no force model");
    form.field("force model")->hide();
    caption->hide();
    form.hear("force model", [empty](const QJsonValue& rows) { empty->setVisible(rows.isNull()); });
    form.hear("not modelled", [caption](const QJsonValue& lines) { caption->setHidden(lines.toArray().isEmpty()); });
}

} // namespace

void
environmentPage(Form& form, const PageContext& context)
{
    form.note("Gravity, perturbations, integrator and space weather for every orbit in this scenario.");
    form.plain();
    gravity(form, context.offers);
    settings(form, context.offers);
    atmosphere(form, context.offers);
    forces(form);
    form.finish();
}

} // namespace sms
