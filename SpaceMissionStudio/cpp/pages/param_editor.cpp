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
#include <QLabel>
#include <QScopedValueRollback>
#include <QVBoxLayout>

using namespace Qt::Literals::StringLiterals;

namespace sms {

ParamEditor::ParamEditor(QWidget* parent)
    : ValueEditor(parent)
    , m_elsewhere(Form::quiet(new QLabel))
{
    auto* all = new QVBoxLayout(this);
    all->setContentsMargins(0, 0, 0, 0);
    all->setSpacing(kSpaceMedium);
    m_elsewhere->setObjectName(u"elsewhere_label"_s);
    m_elsewhere->setWordWrap(true);
    m_elsewhere->hide();
    all->addWidget(m_elsewhere);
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
    m_others = record.toObject();
    for (const QJsonValue& param : std::as_const(m_params)) {
        const QString key = param[u"key"].toString();
        if (m_others.contains(key))
            known[key] = m_others.take(key);
    }
    m_rows->load(known);
    showDefaults();
    showLock();
    m_elsewhere->setText(u"Also set in the scenario file: %1. Change this under JSON, at the top of the Scenario page."_s.arg(
        m_others.keys().join(u", "_s)));
    m_elsewhere->setHidden(m_others.isEmpty());
}

void
ParamEditor::show(const QJsonArray& params, const QString& emptyText, const QJsonObject& record)
{
    setParams(params, emptyText);
    setValue(record);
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
ParamEditor::record() const
{
    QJsonObject record = m_others;
    if (m_rows != nullptr)
        for (const auto& [key, value] : m_rows->record().asKeyValueRange())
            record.insert(key.toString(), value);
    return record;
}

} // namespace sms
