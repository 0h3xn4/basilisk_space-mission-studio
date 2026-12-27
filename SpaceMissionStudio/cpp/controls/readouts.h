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
// What the app worked out from the values of a page, to read only: a list of values, a table, notes.

#pragma once

#include <QJsonValue>
#include <QStringList>
#include <QWidget>

#include <functional>

class QGridLayout;
class QLabel;
class QPushButton;
class QVBoxLayout;

namespace sms {

class Readout : public QWidget
{
  public:
    using QWidget::QWidget;

    virtual void present(const QJsonValue& value) = 0;
};

/// A line for each value: [[name, value, unit, tip], ...] (gui/value_sheet.py's ValueSheet); null hides it all.
class ValueSheet : public Readout
{
  public:
    struct Look
    {
        QString title;
        QString empty{};  ///< stands there until there are rows
        QString note{};   ///< under them
        int widest = 0;   ///< [px] a longer value is cut in its middle; 0: never
    };

    explicit ValueSheet(const Look& look, QWidget* parent = nullptr);

    void present(const QJsonValue& rows) override;

  private:
    int m_widest;
    QGridLayout* m_grid;
    QLabel* m_empty;
};

/// A table of texts; without a row it is hidden, title and note as well. The first column names the row.
class ValueTable : public Readout
{
  public:
    struct Look
    {
        QString title;
        QStringList headings;
        QString note{};
        bool numbers = true; ///< in the other columns
        int wraps = -1;      ///< the column whose texts take more than one line
        /// With it each row has a button "Go to"; a row's last text, which is not shown, is what the button opens.
        std::function<void(const QString&)> open{};
    };

    explicit ValueTable(Look look, QWidget* parent = nullptr);

    void present(const QJsonValue& rows) override;

  private:
    Look m_look;
    QGridLayout* m_grid;
};

/// Notes or warnings, one in a row behind its mark; without one it takes no room.
class NoteList : public Readout
{
  public:
    enum class Kind
    {
        Note,
        Warning,
    };

    explicit NoteList(Kind kind, QWidget* parent = nullptr);

    void present(const QJsonValue& notes) override;

  private:
    void showRows(bool all);

    Kind m_kind;
    QList<QWidget*> m_rows;
    QVBoxLayout* m_lines;
    QPushButton* m_more;
};

} // namespace sms
