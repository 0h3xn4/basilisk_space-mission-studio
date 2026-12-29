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
// A page of fields that show a record and tell each change of it.

#pragma once

#include "number_field.h"
#include "value_editor.h"

#include <QCheckBox>
#include <QGroupBox>
#include <QHash>
#include <QJsonObject>
#include <QLineEdit>
#include <QWidget>

#include <functional>
#include <vector>

class QFormLayout;
class QHBoxLayout;
class QLabel;
class QPushButton;
class QStackedWidget;
class QVBoxLayout;

namespace sms {

class ChoiceField;
class FormGrid;
class Readout;

/// How a field shows the record's value: as it is, a thousand, a million or a thousand million as one, radians in degrees, or a
/// fraction in percent.
enum class Scale
{
    One,
    Kilo,
    Mega,
    Giga,
    Degrees,
    Percent
};

/// What a number field takes. The unit is in the label ("Dry mass [kg]") and shown in the field.
struct Number
{
    double minimum;
    double maximum;
    int decimals = 4;
    double step = 1.0;
    double initial = 0.0; ///< what a new record has
    bool whole = false;
    QString special = {};       ///< shown in place of the lowest value ("Automatic")
    Scale scale = Scale::One;   ///< of the record's value
    bool specialIsNull = false; ///< the special text is null in the record, not the lowest value
    QJsonValue none = QJsonValue::Null; ///< in the record while a check box leaves the number out
};

struct Choice
{
    QJsonValue value;
    QString text;
    QString tip{};
};

struct Editor
{
    QJsonValue initial{};    ///< what a new record has
    bool neverEmpty = false; ///< that is shown in place of an empty list
    QString tip{};
};

/// What a field for a file offers.
struct File
{
    QString title;  ///< of the window that chooses it
    QString filter; ///< "Space weather (*.txt *.csv)"
    QString placeholder{};
};

/// A field that a number can stand for, when the choice beside it has the value.
struct Alternative
{
    QString value;
    QString text;
    QString path;
};

/// A field of a record whose fields are known only while the app runs: a parameter of a sensor, an actuator or a mode.
struct Param
{
    enum class Kind
    {
        Number,
        Yes,
        Text,
        Vector,
    };

    QString key;
    QString text;
    QString unit;
    QString tip;
    Kind kind = Kind::Number;
    bool required = true;
    bool whole = false;
    double scale = 1.0;       ///< a shown number is the record's times this
    QStringList choices{};    ///< of a text
    bool editable = false;    ///< a text that is none of the choices can be typed
    bool normalizable = true; ///< a vector that is a direction
    QJsonValue example;       ///< shown while the record has none
};

/// The record belongs to the caller, who gives it with load() and gets each change of the user as a path and its new
/// value. A part of the record that no field shows is never touched.
///
/// The fields are made from top to bottom: group() starts a new group, optional() a group that can be left out of the
/// record (null), and each number(), choice() ... adds a row to the last one.
class Form : public QWidget
{
    Q_OBJECT

  public:
    explicit Form(QWidget* parent = nullptr);

    /// `path` names the group for field(), when a group and not one of its fields shows what is there ("slosh group").
    QGroupBox* group(const QString& title, const QString& tip = {}, const QString& path = {});
    /// The fields of the record at `path`, which is null while the group is off; off, it shows its title only. A tick
    /// makes the record from what the fields hold.
    QGroupBox* optional(const QString& path, const QString& title, const QString& tip = {});
    /// The rows that follow have the wider gaps of a list of parameters.
    void
    wideGaps()
    {
        m_wide = true;
    }
    /// A heading over the rows that follow, in the quieter colour.
    void heading(const QString& text);
    /// The rows that follow stand on the page itself again.
    void plain();
    /// The rows that follow stand in a new column beside the last one, until the next group. Columns with the same
    /// `stretch` above 0 are equally wide, so those of a group line up with the ones above it.
    void column(int stretch = 0);
    /// Pages of which one shows; `path` names the stack for field().
    QStackedWidget* stack(const QString& path);
    /// The rows that follow stand on a new page of the last stack.
    void stackPage();

    NumberField* number(const QString& path, const QString& label, const Number& takes, const QString& tip = {});
    /// The numbers path[0], path[1] ... side by side, one for each of `initial` (what a new record has).
    QList<NumberField*> numbers(const QString& path,
                                const QString& label,
                                const Number& takes,
                                const QList<double>& initial,
                                const QString& tip = {});
    QCheckBox* check(const QString& path, const QString& text, const QString& tip = {}, bool initial = false);
    ChoiceField* choice(const QString& path,
                        const QString& label,
                        const QList<Choice>& choices,
                        const QString& tip = {});
    /// One number that stands for one of several fields of the record; the choice at `path`, in place of its label, says
    /// for which. The others are null.
    NumberField* numberOf(const QString& path,
                          const QList<Alternative>& fields,
                          const QString& tip,
                          const QString& unit,
                          const Number& takes,
                          const QString& numberTip);
    /// The row of a parameter. An optional one has a check box as its label; not ticked, the record does not have the
    /// key (edited() tells null). A vector's numbers stand on a line of their own.
    void param(const Param& of);
    /// What the choice at `path` offers from now on. The value in the record stays while it is one of them, else the first
    /// takes its place; only a record that is just loaded keeps one that is not there any more, and says so.
    void offer(const QString& path, const QList<Choice>& choices);
    /// The name of another item of the scenario, one of `names`. A name that is not there any more stays, and says so;
    /// `none` stands there when there is no item to name.
    ChoiceField* name(const QString& path,
                      const QString& label,
                      const QList<Choice>& items,
                      const QString& tip = {});
    ChoiceField* name(const QString& path,
                      const QString& label,
                      const QStringList& names,
                      const QString& none,
                      const QString& tip = {});
    QLineEdit* text(const QString& path, const QString& label, const QString& tip = {});
    /// The path of a file, or null; it can be typed or chosen. "path browse" is the button.
    QLineEdit* file(const QString& path, const QString& label, const File& takes, const QString& tip = {});
    /// A number that can be left out of the record (`takes.none`) with the check box above it, or in place of its label
    /// where `label` has only the unit ("[kg]") or nothing.
    NumberField* optionalNumber(const QString& path,
                                const QString& checkText,
                                const QString& label,
                                const Number& takes,
                                const QString& tip = {});
    /// A number that is in the record while `tick`, the check box of another one, is set.
    NumberField* numberWhile(QCheckBox* tick,
                             const QString& path,
                             const QString& label,
                             const Number& takes,
                             const QString& tip = {});
    /// A number, unless the check box before it on the same line is ticked: null then ("from the last run").
    NumberField* numberUnless(const QString& path,
                              const QString& label,
                              const QString& checkText,
                              const Number& takes,
                              const QString& tip = {});
    /// The same for numbers side by side. With `ticked` false, the tick leaves them out ("use the usual axis").
    QList<NumberField*> optionalNumbers(const QString& path,
                                        const QString& checkText,
                                        const QString& checkTip,
                                        bool ticked,
                                        const QString& label,
                                        const Number& takes,
                                        const QList<double>& initial,
                                        const QString& tip = {});
    /// A value with an editor of its own. While something in it does not read, the record keeps the last value that
    /// did, and edited() tells that one.
    void edit(const QString& path, const QString& label, ValueEditor* editor, const Editor& takes);
    void
    edit(const QString& path, const QString& label, ValueEditor* editor)
    {
        edit(path, label, editor, Editor{});
    }
    /// A number without a row, for the caller to place; `name` says what it is where no label does.
    NumberField* loose(const QString& path,
                       const QString& name,
                       const QString& unit,
                       const Number& takes,
                       const QString& tip = {});
    /// What the record holds, to read only: a number, or how many entries a list has.
    QLabel* count(const QString& path, const QString& label, const QString& none = QStringLiteral("0"));
    /// A text to read beside a label; `path` names it for field().
    QLabel* fact(const QString& label, const QString& text, const QString& tip = {}, const QString& path = {});
    /// A button in a row of its own, with a field beside it that is not in the record; `path` names it for field().
    QPushButton* button(const QString& path, const QString& text, const QString& tip, QWidget* beside = nullptr);
    /// `path` names the label for field(), when its text changes ("rf_link.antenna_pattern hint").
    QLabel* note(const QString& text, const QString& path = {});
    /// A note in the quieter colour.
    QLabel*
    hint(const QString& text, const QString& path = {})
    {
        return quiet(note(text, path));
    }
    static QLabel* quiet(QLabel* label);
    /// What the app says under `name` below a field, in the colour `tone` ("caution"); without a text it takes no room.
    QLabel* told(const QString& name, const QString& tone);
    /// Turns `field` on or off; off, its tip starts with the reason (gui/widgets.py's set_off_reason).
    static void setOffReason(QWidget* field, bool on, const QString& reason);
    /// The tip that setOffReason() keeps.
    static void setOwnTip(QWidget* field, const QString& tip);
    /// Lets field() find a widget that shows nothing of the record.
    void give(const QString& path, QWidget* widget);
    /// A widget of its own across the whole row.
    void row(QWidget* widget);
    /// The same, beside a label.
    void row(const QString& label, QWidget* widget);
    /// `widget` stands on the line of the field at `path`, after it, and takes the room that is left.
    void beside(const QString& path, QWidget* widget);
    /// Changes the text in front of the field at `path`.
    void setLabel(const QString& path, const QString& text);
    /// The place of a field that the caller makes (a table of a kind that the form does not know), with put().
    QWidget* slot(const QString& path, const QString& label = {});
    void put(const QString& path, QWidget* widget);
    /// Room under the last group.
    void finish();

    /// Shows `record`; edited() stays silent.
    void load(const QJsonObject& record);
    /// Changes one value as the app, not the user.
    void set(const QString& path, const QJsonValue& value);
    /// The same, but where the record that `path` is in is left out (null), it stays so; the field has the value then.
    void fill(const QString& path, const QJsonValue& value);
    const QJsonObject&
    record() const
    {
        return m_record;
    }

    /// The field of `path`, its group for a record, or nullptr. "path?" is the check box that takes or leaves out what
    /// is at the path, "path[]" the row of the numbers at the path.
    QWidget*
    field(const QString& path) const
    {
        return m_fields.value(path);
    }
    QStringList
    paths() const
    {
        return m_fields.keys();
    }
    /// Calls `follow` with the value at `path` now, and after each change of it, the user's or the app's.
    void on(const QString& path, std::function<void(const QJsonValue&)> follow);
    /// Calls `take` each time the app tells what it worked out under `name`.
    void hear(const QString& name, std::function<void(const QJsonValue&)> take);
    /// What the app worked out under `name`, across the whole row.
    void readout(const QString& name, Readout* shown);
    void tell(const QJsonObject& values);
    /// Asks the app for something that is not a change of the record: "download", "show field" ...
    void
    ask(const QString& what, const QJsonValue& of = {})
    {
        emit asked(what, of);
    }
    /// Hides or shows the whole row of a field.
    void setRowVisible(const QString& path, bool visible);

  signals:
    void edited(const QString& path, const QJsonValue& value);
    void asked(const QString& what, const QJsonValue& of);

  protected:
    void showEvent(QShowEvent* event) override;

  private:
    struct Bound
    {
        QString path;
        std::function<void(const QJsonValue&)> show; ///< undefined: what a new record has
        std::function<QJsonValue()> read;
    };

    QFormLayout* rows();
    QVBoxLayout* lines();
    void across(QWidget* widget);
    void add(const QString& label, const QString& path, QWidget* field, const QString& tip);
    void bind(const QString& path,
              QWidget* field,
              std::function<void(const QJsonValue&)> show,
              std::function<QJsonValue()> read);
    NumberField* newNumber(const QString& path,
                           const QString& label,
                           const Number& takes,
                           const QString& tip,
                           int width);
    QWidget* newNumbers(const QString& path,
                        const QString& label,
                        const Number& takes,
                        const QList<double>& initial,
                        const QString& tip,
                        QList<NumberField*>& fields);
    void bindTick(QCheckBox* tick, NumberField* field, const QString& path, bool ticked, const QJsonValue& none);
    QCheckBox* newTick(const QString& path, const QString& text, const QString& tip);
    void change(const QString& path, const QJsonValue& value);
    void showAll(const QString& under);
    QJsonValue readAll(const QString& path) const;
    void follow(const QString& path);

    QVBoxLayout* m_page;
    QWidget* m_group = nullptr; ///< holds the rows that are added now
    QFormLayout* m_rows = nullptr;
    QHBoxLayout* m_columns = nullptr;
    QStackedWidget* m_stack = nullptr;
    FormGrid* m_grid;
    QHash<QString, QWidget*> m_fields;
    std::vector<Bound> m_bound;
    std::vector<std::pair<QString, std::function<void(const QJsonValue&)>>> m_followers;
    std::vector<std::pair<QString, std::function<void(const QJsonValue&)>>> m_hearers;
    QHash<QString, QJsonValue> m_left; ///< the records that were ticked off, with what no field shows
    QJsonObject m_record;
    int m_stretch = 0; ///< of the column that is filled now
    int m_told = 0; ///< how often the app has told
    bool m_loading = false;
    bool m_fresh = false; ///< what follows a value hears it for the first time
    bool m_wide = false;
};

} // namespace sms
