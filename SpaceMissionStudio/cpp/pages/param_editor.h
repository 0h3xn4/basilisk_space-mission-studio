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
// The parameters of a device or a mode: a row for each that the app knows, and a text for the others.

#pragma once

#include "value_editor.h"

#include <QJsonArray>
#include <QJsonObject>
#include <QStringList>

class QPlainTextEdit;
class QToolButton;

namespace sms {

class Form;

class ParamEditor : public ValueEditor
{
    Q_OBJECT

  public:
    explicit ParamEditor(QWidget* parent = nullptr);

    /// The rows, as gui/param_form.py's _native_row describes each.
    void setParams(const QJsonArray& params, const QString& emptyText);
    /// The same, with the values of `record`.
    void show(const QJsonArray& params, const QString& emptyText, const QJsonObject& record);
    void setValue(const QJsonValue& record) override;
    QJsonValue
    value(QString* problem) const override
    {
        return record(problem);
    }
    /// The parameters as they are shown; `problem` says why the text for the others does not read.
    QJsonObject record(QString* problem) const;
    /// The text for the parameters without a row, as the user typed it (1.0 is not 1 there).
    QString othersText() const;
    void setOthersText(const QString& text);
    /// What the rows that are not ticked show.
    void setDefaults(const QJsonObject& values);
    /// The rows `keys` cannot be edited; `why` says the reason, and is empty to let them go.
    void lock(const QStringList& keys, const QString& why);

  private:
    QJsonObject others(QString* problem) const;
    void showDefaults();
    void showLock();

    QJsonArray m_params;
    QJsonObject m_defaults;
    QStringList m_locked;
    QString m_why;
    Form* m_rows = nullptr;
    QToolButton* m_more;
    QPlainTextEdit* m_others;
    bool m_loading = false;
};

} // namespace sms
