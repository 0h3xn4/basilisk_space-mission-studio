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
//
// A drop-down list of a form.

#pragma once

#include "value_editor.h"

#include <QJsonObject>

#include <functional>

class QHBoxLayout;
class QPushButton;
class QTableWidget;

namespace sms {

/// A list of the record, one entry a row: a table of texts with the buttons Add and Remove. A cell that does not read
/// as what its column takes is named when the list is read; the text stays as typed. The object names of the parts
/// ("table", "add_button" ...) find them from outside.
///
/// A cell shows a number with a few digits. Until the user changes the cell, the record keeps the number that it had.
class TableEditor : public ListEditor
{
    Q_OBJECT

  public:
    enum class Takes
    {
        Text,
        Number,
        NumberOrNone, ///< an empty cell is null
        YesNo,
        Vector, ///< "x, y, z"
        Matrix, ///< nine numbers, row by row; "xx, yy, zz" when the others are zero
        Moves,  ///< a list of [time, target]: "time: target; time: target"
        Word,   ///< one of `words`, chosen from a list
    };
    struct Column
    {
        QString heading;
        QString key; ///< the path of the value in the entry: "name", "normal_b[0]", "[1]" of a list
        Takes takes = Takes::Number;
        double scale = 1.0;                         ///< a shown number is the record's times this
        QList<std::pair<QString, QString>> words{}; ///< what the record has, and what the cell says
    };
    struct Kind
    {
        QString what; ///< names a row in a problem: "Slosh" row 2
        QList<Column> columns;
        /// The record that Add appends, after those there are now.
        std::function<QJsonValue(const TableEditor&)> next;
        QString tip;
        int digits = 6;            ///< of a shown number
        bool rightAligned = false; ///< the numbers and their headings
    };

    explicit TableEditor(Kind kind, QWidget* parent = nullptr);

    void setEntries(const QJsonArray& entries) override;
    /// `problem` names the first cell that does not read.
    QJsonArray entries(QString* problem) const override;
    /// Adds a row at the end, as the user.
    void append(const QJsonValue& entry);
    /// One more button beside Add and Remove; `name` finds it.
    QPushButton* addButton(const QString& name, const QString& text, const QString& tip = {});

    int rowCount() const;
    QString cell(int row, int column) const;
    /// The value of a cell; `problem` says why it has none.
    QJsonValue cellValue(int row, int column, QString* problem) const;
    /// The number of a cell; `otherwise` when it is none.
    double number(int row, int column, double otherwise) const;

    QTableWidget*
    table() const
    {
        return m_table;
    }

  private:
    void show(const QJsonValue& entry);
    void remove();

    Kind m_kind;
    QTableWidget* m_table;
    QHBoxLayout* m_buttons;
    bool m_loading = false;
};

} // namespace sms
