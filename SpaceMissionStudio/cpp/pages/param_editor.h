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
// The parameters of a device or a mode: a row for each that the app knows. The others of the file stay as they are.

#pragma once

#include "value_editor.h"

#include <QJsonArray>
#include <QJsonObject>
#include <QStringList>

class QLabel;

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
        problem->clear();
        return record();
    }
    /// The parameters as they are shown, and those of the file that have no row.
    QJsonObject record() const;
    /// What the rows that are not ticked show.
    void setDefaults(const QJsonObject& values);
    /// The rows `keys` cannot be edited; `why` says the reason, and is empty to let them go.
    void lock(const QStringList& keys, const QString& why);

  private:
    void showDefaults();
    void showLock();

    QJsonArray m_params;
    QJsonObject m_defaults;
    QStringList m_locked;
    QString m_why;
    Form* m_rows = nullptr;
    QJsonObject m_others; ///< the parameters without a row, as they came
    QLabel* m_elsewhere;  ///< names them
    bool m_loading = false;
};

} // namespace sms
