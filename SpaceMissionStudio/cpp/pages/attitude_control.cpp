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

#include "attitude_control.h"

#include "choice_field.h"
#include "form.h"
#include "marks.h"
#include "param_editor.h"
#include "readouts.h"

#include <QHBoxLayout>
#include <QJsonArray>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>

#include <utility>

using namespace Qt::Literals::StringLiterals;

namespace sms {

ModeParams::ModeParams(QJsonObject modes, ChoiceField* mode, QWidget* parent)
    : ValueEditor(parent)
    , m_modes(std::move(modes))
    , m_mode(mode)
    , m_params(new ParamEditor)
{
    setProperty(kScope, true);
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    auto* top = new QHBoxLayout;
    auto* legend = Form::quiet(new QLabel(u"Unticked parameters use the default. Hover a name for details."_s));
    legend->setWordWrap(true);
    top->addWidget(legend, 1);
    auto* reset = new QPushButton(u"Reset to template"_s);
    reset->setObjectName(u"reset_template_button"_s);
    reset->setToolTip(u"Put this mode's parameters back to a working example."_s);
    reset->setAutoDefault(false);
    reset->setProperty(kPath, u""_s);
    reset->setProperty(kTold, true);
    top->addWidget(reset);
    all->addLayout(top);
    all->addWidget(m_params);
    connect(reset, &QPushButton::clicked, this, [this] {
        show(m_modes[m_shown][u"template"].toObject());
        emit edited();
    });
    connect(m_params, &ParamEditor::edited, this, &ModeParams::edited);
}

void
ModeParams::changeMode()
{
    QString problem;
    const QJsonObject left = m_params->record(&problem);
    if (problem.isEmpty())
        m_left[m_shown] = { left, m_params->othersText() };
    const QString now = m_mode->currentData().toString();
    if (const auto before = m_left.constFind(now); before != m_left.constEnd()) {
        show(before->params);
        m_params->setOthersText(before->othersText);
    } else {
        show(m_modes[now][u"template"].toObject());
    }
    emit edited();
}

void
ModeParams::show(const QJsonObject& params)
{
    m_shown = m_mode->currentData().toString();
    m_params->show(m_modes[m_shown][u"params"].toArray(), u"This mode has no parameters."_s, params);
}

void
ModeParams::setValue(const QJsonValue& params)
{
    show(params.toObject());
}

QJsonValue
ModeParams::value(QString* problem) const
{
    return m_params->record(problem);
}

namespace {

/// Keeps K and P at what the design gives while it is on. A design that was opened with other gains (the inertia changed
/// elsewhere, or the file was edited) leaves them alone until the user applies or edits it: opening a scenario never
/// changes a run.
class GainDesign : public QObject
{
  public:
    GainDesign(Form& form, ParamEditor* gains, QPushButton* apply)
        : QObject(&form)
        , m_form(form)
        , m_gains(gains)
        , m_apply(apply)
    {
        form.on(kDesign, [this](const QJsonValue& design) {
            m_on = design.isObject();
            m_gains->lock({ u"K"_s, u"P"_s },
                          m_on ? u"Worked out from the bandwidth and damping above. Turn the design off to type it."_s
                               : QString());
        });
        connect(&form, &Form::edited, this, [this](const QString& path) {
            if (path.startsWith(kDesign) && m_on)
                m_touched = m_due = m_follows = true;
        });
        connect(apply, &QPushButton::clicked, this, [this] {
            m_follows = true;
            write();
        });
        form.hear(u"designed gains"_s, [this](const QJsonValue& gains) {
            const QJsonObject before = std::exchange(m_designed, gains.toObject());
            if (m_on && m_follows && (std::exchange(m_due, false) || (!before.isEmpty() && before != m_designed)))
                write();
        });
        form.hear(u"design does not fit"_s, [this](const QJsonValue& why) {
            if (std::exchange(m_opened, true) == false)
                m_follows = m_on && why.toArray().isEmpty();
            m_apply->setVisible(m_on && !why.toArray().isEmpty());
        });
        // The first time the design is turned on it starts from what the gains in force give, so the loop stays as it is.
        form.hear(u"design of the gains"_s, [this](const QJsonValue& design) {
            if (!m_on && !m_touched)
                for (const auto& [key, value] : design.toObject().asKeyValueRange())
                    m_form.fill(kDesign + u"."_s + key.toString(), value);
        });
    }

  private:
    void
    write()
    {
        if (m_designed.isEmpty())
            return;
        QJsonObject params = m_form.record()[u"control_params"].toObject();
        for (const auto& [key, value] : m_designed.asKeyValueRange())
            params.insert(key.toString(), value);
        if (params == m_form.record()[u"control_params"].toObject())
            return;
        m_form.set(u"control_params"_s, params);
        emit m_form.edited(u"control_params"_s, params);
    }

    static inline const QString kDesign = u"control_design"_s;
    Form& m_form;
    ParamEditor* m_gains;
    QPushButton* m_apply;
    QJsonObject m_designed;
    bool m_on = false;
    bool m_opened = false;  ///< the app has told once whether the gains fit the design
    bool m_touched = false; ///< the design's fields are the user's
    bool m_follows = false;
    bool m_due = false; ///< the user has just edited the design
};

} // namespace

void
controlGains(Form& form, const QJsonObject& offers)
{
    form.optional("control_design",
                  "Gains from bandwidth and damping",
                  "On: K and P are worked out from the loop's natural frequency and damping ratio and this spacecraft's "
                  "inertia, and the file keeps both. Off: type K and P.");
    form.number("control_design.natural_frequency_hz",
                "Bandwidth [Hz]",
                { 1e-6, 1000, 4, 0.005, 0.01 },
                "The natural frequency of the attitude loop for small turns: how fast it answers. Keep it below a tenth "
                "of the flight software rate.");
    form.number("control_design.damping_ratio",
                "Damping ratio",
                { 0.01, 10, 3, 0.05, 0.7 },
                "1 settles without overshoot; 0.7 overshoots by about 5 % and settles sooner.");
    form.choice("control_design.inertia_axis",
                "Design on",
                { { "largest", "Largest moment of inertia" },
                  { "mean", "Mean moment of inertia" },
                  { "smallest", "Smallest moment of inertia" } },
                "K and P are the same about every axis. On the largest moment, every axis gets at least this bandwidth "
                "and damping.");
    QLabel* gives = form.hint({}, "design gives");
    form.hear(u"design gives"_s, [gives](const QJsonValue& text) { gives->setText(text.toString()); });
    form.readout(u"design does not fit"_s, new NoteList(NoteList::Kind::Warning));
    QPushButton* apply =
        form.button("apply design", "Apply design", "Put the gains this design gives for the inertia now into K and P.");
    apply->setAutoDefault(false);
    apply->hide();

    form.group("Control gains (MRP feedback)", {}, "control_params group");
    auto* sheet = new ValueSheet({ .title = u"Applied while unticked"_s });
    sheet->setToolTip(offers[u"tip"].toString());
    form.readout(u"gains without a tick"_s, sheet);
    auto* gains = new ParamEditor;
    gains->setProperty(kScope, true);
    gains->setParams(offers[u"params"].toArray(), u"No parameters."_s);
    form.edit("control_params", {}, gains);
    form.hear(u"default gains"_s, [gains](const QJsonValue& shown) { gains->setDefaults(shown.toObject()); });
    form.readout(u"what the gains give"_s,
                 new ValueTable({ u"What the gains give"_s,
                                { u"Axis"_s, u"Frequency [Hz]"_s, u"Damping"_s, u"Settling [s]"_s, u"Overshoot [%]"_s },
                                u"Small turns about each body axis, settling to 2 % of the first error. Actuator limits "
                                "and the flight software step are left out."_s }));
    form.readout(u"notes on the gains"_s, new NoteList(NoteList::Kind::Warning));
    new GainDesign(form, gains, apply);
}

} // namespace sms
