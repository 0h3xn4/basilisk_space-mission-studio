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

#include "param_editor.h"

#include "form.h"
#include "marks.h"
#include "measures.h"
#include "pages.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QPlainTextEdit>
#include <QScopedValueRollback>
#include <QToolButton>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

namespace {

constexpr int kOthersHeight = 90; // [px]

} // namespace

ParamEditor::ParamEditor(QWidget* parent)
    : ValueEditor(parent)
    , m_more(new QToolButton)
    , m_others(new QPlainTextEdit(u"{}"_s))
{
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    all->setSpacing(kSpaceMedium);
    m_more->setObjectName(u"advanced_toggle"_s);
    m_more->setText(u"Advanced: other parameters (JSON)"_s);
    m_more->setCheckable(true);
    m_more->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
    m_more->setArrowType(Qt::RightArrow);
    m_more->setProperty(kTold, true);
    all->addWidget(m_more);
    m_others->setObjectName(u"params_edit"_s);
    m_others->setTabChangesFocus(true);
    m_others->setPlaceholderText(uR"(Extra parameters the form above does not cover, e.g. {"key": 1.0})"_s);
    m_others->setFixedHeight(kOthersHeight);
    m_others->setProperty(kPath, u""_s); // its keys are the record's own
    m_others->setProperty(kTold, true);
    m_others->hide();
    all->addWidget(m_others);
    connect(m_more, &QToolButton::toggled, this, [this](bool on) {
        m_others->setVisible(on);
        m_more->setArrowType(on ? Qt::DownArrow : Qt::RightArrow);
    });
    connect(m_others, &QPlainTextEdit::textChanged, this, [this] {
        if (!m_loading)
            emit edited();
    });
}

void
ParamEditor::setParams(const QJsonArray& params, const QString& emptyText)
{
    if (m_rows != nullptr) {
        m_rows->hide(); // deleted once the click that may have led here is done
        layout()->removeWidget(m_rows);
        m_rows->deleteLater();
    }
    m_params = params;
    m_rows = newPage(u"params"_s,
                     { {}, {}, { { u"params"_s, params }, { u"emptyText"_s, emptyText }, { u"headings"_s, true } } });
    connect(m_rows, &Form::edited, this, &ParamEditor::edited);
    for (const QJsonValue& param : params) { // of two that exclude each other, a tick of one takes that of the other
        const auto tick = [this](const QJsonValue& key) {
            return qobject_cast<QCheckBox*>(m_rows->field(key.toString() + u'?'));
        };
        QCheckBox* one = tick(param[u"key"]);
        QCheckBox* other = tick(param[u"excludes"]);
        if (one != nullptr && other != nullptr)
            connect(one, &QCheckBox::toggled, other, [this, other](bool on) {
                if (on && !m_loading)
                    other->setChecked(false);
            });
    }
    static_cast<QVBoxLayout*>(layout())->insertWidget(0, m_rows);
}

void
ParamEditor::setValue(const QJsonValue& record)
{
    const QScopedValueRollback loading(m_loading, true);
    QJsonObject known;
    QJsonObject others = record.toObject();
    for (const QJsonValue& param : std::as_const(m_params)) {
        const QString key = param[u"key"].toString();
        if (others.contains(key))
            known[key] = others.take(key);
    }
    m_rows->load(known);
    showDefaults();
    showLock();
    QString problem;
    if (m_others->toPlainText() == u"{}" || this->others(&problem) != others || !problem.isEmpty()) { // as it was typed
        m_others->setPlainText(others.isEmpty() ? u"{}"_s
                                                : QString::fromUtf8(QJsonDocument(others).toJson()).trimmed());
        m_more->setChecked(!others.isEmpty());
    }
}

void
ParamEditor::show(const QJsonArray& params, const QString& emptyText, const QJsonObject& record)
{
    setParams(params, emptyText);
    setValue(record);
}

QString
ParamEditor::othersText() const
{
    return m_others->toPlainText();
}

void
ParamEditor::setOthersText(const QString& text)
{
    const QScopedValueRollback loading(m_loading, true);
    m_others->setPlainText(text);
}

void
ParamEditor::setDefaults(const QJsonObject& values)
{
    m_defaults = values;
    showDefaults();
}

void
ParamEditor::showDefaults()
{
    for (const auto& [key, value] : std::as_const(m_defaults).asKeyValueRange()) {
        const auto* tick = qobject_cast<QCheckBox*>(m_rows->field(key.toString() + u'?'));
        auto* field = qobject_cast<NumberField*>(m_rows->field(key.toString()));
        if (tick == nullptr || field == nullptr || tick->isChecked())
            continue;
        const QSignalBlocker quiet(field);
        field->setValue(value.toDouble());
    }
}

void
ParamEditor::lock(const QStringList& keys, const QString& why)
{
    m_locked = keys;
    m_why = why;
    showLock();
}

void
ParamEditor::showLock()
{
    for (const QString& key : std::as_const(m_locked)) {
        auto* tick = qobject_cast<QCheckBox*>(m_rows->field(key + u'?'));
        if (tick == nullptr)
            continue;
        Form::setOffReason(tick, m_why.isEmpty(), m_why);
        Form::setOffReason(m_rows->field(key), m_why.isEmpty() && tick->isChecked(), m_why);
    }
}

QJsonObject
ParamEditor::record(QString* problem) const
{
    QJsonObject record = others(problem);
    if (m_rows != nullptr)
        for (const auto& [key, value] : m_rows->record().asKeyValueRange())
            record.insert(key.toString(), value);
    return record;
}

// The parameters without a row, as they are typed.
QJsonObject
ParamEditor::others(QString* problem) const
{
    problem->clear();
    const QByteArray text = m_others->toPlainText().trimmed().toUtf8();
    if (text.isEmpty())
        return {};
    QJsonParseError error;
    const QJsonDocument others = QJsonDocument::fromJson(text, &error);
    if (error.error != QJsonParseError::NoError)
        *problem = u"the advanced params are not valid JSON: %1 at character %2"_s.arg(error.errorString(),
                                                                                       QString::number(error.offset + 1));
    else if (!others.isObject())
        *problem = uR"(the advanced params must be a JSON object (e.g. {"noise_std": 0.01}))"_s;
    return others.object();
}

} // namespace sms
