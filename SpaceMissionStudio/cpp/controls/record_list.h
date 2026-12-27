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
// A list of records: a table with a row for each, and under it the fields of the selected one.

#pragma once

#include "value_editor.h"

#include <QJsonObject>
#include <QStringList>

#include <functional>

class QHBoxLayout;
class QPushButton;
class QTableWidget;

namespace sms {

class Form;

class RecordList : public ListEditor
{
    Q_OBJECT

  public:
    struct Kind
    {
        QStringList headings;                                 ///< the last column takes the room that is left
        std::function<QStringList(const QJsonObject&)> row;   ///< what the table says about a record
        std::function<void(Form&)> fields;                    ///< makes the fields of a record
        std::function<QJsonObject(const RecordList&)> next;   ///< the record that Add puts after the selected one
        std::function<QJsonObject(QJsonObject)> written = {}; ///< the record for the file from the one of the fields
        QString item = {};                                    ///< "entry"
        bool ordered = false;                                 ///< with the buttons Move up and Move down
        QString orderTip = {};                                ///< what the order means
        bool keepsOne = false;                                ///< the last record cannot be removed
    };

    explicit RecordList(Kind kind, QWidget* parent = nullptr);

    /// Shows the fields of the first record.
    void setEntries(const QJsonArray& entries) override;
    QJsonArray entries(QString* problem) const override;
    const QJsonArray&
    records() const
    {
        return m_records;
    }
    /// The values of `key` that the records have.
    QStringList texts(const QString& key) const;

  private:
    void add();
    void remove();
    void move(int by);
    void select(int row);
    void showRow(int row);
    void showFields();
    int selected() const;

    Kind m_kind;
    QJsonArray m_records;
    QTableWidget* m_table;
    Form* m_fields;
    QPushButton* m_remove;
    QPushButton* m_up = nullptr;
    QPushButton* m_down = nullptr;
};

} // namespace sms
