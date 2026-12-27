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
// A list of numbers, each in a field of its own.

#pragma once

#include "value_editor.h"

#include <QStringList>

class QFormLayout;
class QLabel;
class QPushButton;

namespace sms {

class NumberField;

/// Either as many as the user adds ("Stage 1", "Stage 2" ..., at least one), or one for each of the names that the app
/// gives (one a wheel).
class NumberList : public ListEditor
{
    Q_OBJECT

  public:
    struct Kind
    {
        QString unit; ///< as the code spells it
        double minimum = -1e9;
        double maximum = 1e9;
        int decimals = 3;
        double initial = 0.0;
        QString item = {};   ///< "Stage": the user adds and removes them; empty: setNames() says which there are
        QString nothing = {}; ///< shown while there are no names
    };

    explicit NumberList(Kind kind, QWidget* parent = nullptr);

    void setEntries(const QJsonArray& entries) override;
    QJsonArray entries(QString* problem) const override;
    /// edited() stays silent.
    void setValues(const QList<double>& values);
    QList<double> values() const;
    QList<NumberField*> fields() const;
    /// One number for each; the numbers that there are stay, in their order.
    void setNames(const QStringList& names);
    QStringList
    names() const
    {
        return m_names;
    }

  private:
    void addRow();
    void build(const QStringList& names, QList<double> values);

    Kind m_kind;
    QStringList m_names;
    bool m_loading = false;
    QList<NumberField*> m_fields; ///< of every row, the hidden ones at the end too
    QList<QPushButton*> m_removes;
    QFormLayout* m_rows;
    QLabel* m_nothing;
};

} // namespace sms
