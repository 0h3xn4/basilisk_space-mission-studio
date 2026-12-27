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
#include "sheet.h"

#include <QRegularExpression>

#include <algorithm>

namespace sms {

namespace {

const QHash<QString, Part>&
partNames()
{
    static const QHash<QString, Part> names{ { "add-line", Part::AddLine },
                                             { "add-page", Part::AddPage },
                                             { "branch", Part::Branch },
                                             { "chunk", Part::Chunk },
                                             { "corner", Part::Corner },
                                             { "down-arrow", Part::DownArrow },
                                             { "down-button", Part::DownButton },
                                             { "drop-down", Part::DropDown },
                                             { "handle", Part::Handle },
                                             { "icon", Part::Icon },
                                             { "indicator", Part::Indicator },
                                             { "item", Part::Item },
                                             { "menu-indicator", Part::MenuIndicator },
                                             { "pane", Part::Pane },
                                             { "section", Part::Section },
                                             { "separator", Part::Separator },
                                             { "sub-line", Part::SubLine },
                                             { "sub-page", Part::SubPage },
                                             { "tab", Part::Tab },
                                             { "title", Part::Title },
                                             { "up-arrow", Part::UpArrow },
                                             { "up-button", Part::UpButton } };
    return names;
}

const QHash<QString, quint32>&
stateNames()
{
    static const QHash<QString, quint32> names{ { "hover", Hover },
                                                { "pressed", Pressed },
                                                { "focus", Focus },
                                                { "disabled", Disabled },
                                                { "checked", Checked },
                                                { "indeterminate", Indeterminate },
                                                { "selected", Selected },
                                                { "default", Default },
                                                { "read-only", ReadOnly },
                                                { "off", Off },
                                                { "horizontal", Horizontal },
                                                { "vertical", Vertical },
                                                { "open", Open },
                                                { "closed", Closed },
                                                { "has-children", HasChildren },
                                                { "has-siblings", HasSiblings } };
    return names;
}

/// `text` cut at `separator`, but not inside brackets.
QStringList
cut(const QString& text, QChar separator)
{
    QStringList parts;
    QString part;
    int depth = 0;
    for (const QChar c : text) {
        depth += c == '(' || c == '[' ? 1 : c == ')' || c == ']' ? -1 : 0;
        if (depth == 0 && (c == separator || (separator == ' ' && c.isSpace()))) {
            if (!part.trimmed().isEmpty()) {
                parts << part.trimmed();
            }
            part.clear();
        } else {
            part += c;
        }
    }
    if (!part.trimmed().isEmpty()) {
        parts << part.trimmed();
    }
    return parts;
}

QString
unquoted(QString text)
{
    text = text.trimmed();
    return text.size() >= 2 && text.startsWith('"') && text.endsWith('"') ? text.mid(1, text.size() - 2) : text;
}

std::optional<int>
pixels(const QString& text)
{
    bool fine = false;
    const int value = (text.endsWith("px") ? text.chopped(2) : text).toInt(&fine);
    return fine ? std::optional(value) : std::nullopt;
}

std::optional<QColor>
colourOf(const QString& text)
{
    if (text == "transparent") {
        return QColor(0, 0, 0, 0);
    }
    const QColor colour = QColor::fromString(text);
    return colour.isValid() ? std::optional(colour) : std::nullopt;
}

/// `qradialgradient(cx: 0.5, ..., stop: 0 #ffffff, ...)`, over the box it fills.
std::optional<QBrush>
gradientOf(const QString& text)
{
    if (!text.startsWith("qradialgradient(") || !text.endsWith(')')) {
        return std::nullopt;
    }
    QHash<QString, double> numbers;
    QGradientStops stops;
    for (const QString& entry : cut(text.mid(16).chopped(1), ',')) {
        const QString name = entry.section(':', 0, 0).trimmed();
        const QStringList values = cut(entry.section(':', 1), ' ');
        if (name == "stop" && values.size() == 2 && colourOf(values[1])) {
            stops.append({ values[0].toDouble(), *colourOf(values[1]) });
        } else if (values.size() == 1) {
            numbers[name] = values[0].toDouble();
        } else {
            return std::nullopt;
        }
    }
    QRadialGradient gradient(numbers["cx"], numbers["cy"], numbers["radius"], numbers["fx"], numbers["fy"]);
    gradient.setCoordinateMode(QGradient::ObjectMode);
    gradient.setStops(stops);
    return QBrush(gradient);
}

std::optional<QBrush>
brushOf(const QString& text)
{
    if (const auto colour = colourOf(text)) {
        return QBrush(*colour);
    }
    return gradientOf(text);
}

/// One to four lengths, as CSS spreads them over the sides.
std::optional<QMargins>
sidesOf(const QStringList& values)
{
    std::vector<int> v;
    for (const QString& value : values) {
        const auto length = pixels(value);
        if (!length) {
            return std::nullopt;
        }
        v.push_back(*length);
    }
    switch (v.size()) {
        case 1:
            return QMargins(v[0], v[0], v[0], v[0]);
        case 2:
            return QMargins(v[1], v[0], v[1], v[0]);
        case 3:
            return QMargins(v[1], v[0], v[1], v[2]);
        case 4:
            return QMargins(v[3], v[0], v[1], v[2]);
        default:
            return std::nullopt;
    }
}

/// `1px solid #cccccc` or `none`.
std::optional<Edge>
edgeOf(const QStringList& values)
{
    if (values == QStringList{ "none" }) {
        return Edge{};
    }
    if (values.size() != 3 || values[1] != "solid" || !pixels(values[0]) || !colourOf(values[2])) {
        return std::nullopt;
    }
    return Edge{ *pixels(values[0]), *colourOf(values[2]) };
}

using Setter = std::function<void(Box&)>;

/// What `name: value` does to a box; none when it cannot be read.
Setter
setterOf(const QString& name, const QString& value)
{
    const QStringList values = cut(value, ' ');
    if (name == "border") {
        if (const auto edge = edgeOf(values)) {
            return [edge](Box& box) {
                box.border.fill(*edge);
                box.hasBorder = box.allSides = true;
            };
        }
        return {};
    }
    static const QStringList edges{ "border-left", "border-top", "border-right", "border-bottom" };
    if (const auto side = edges.indexOf(name); side >= 0) {
        if (const auto edge = edgeOf(values)) {
            return [edge, side](Box& box) {
                box.border[static_cast<size_t>(side)] = *edge;
                box.hasBorder = true;
            };
        }
        return {};
    }
    if (name == "background" || name == "background-color") {
        if (const auto brush = brushOf(value)) {
            return [brush](Box& box) {
                box.background = *brush;
                box.hasBackground = true;
            };
        }
        return {};
    }
    if (name == "margin" || name == "padding") {
        if (const auto sides = sidesOf(values)) {
            const auto which = name == "margin" ? &Box::margin : &Box::padding;
            return [sides, which](Box& box) { box.*which = *sides; };
        }
        return {};
    }
    static const QHash<QString, std::optional<QColor> Box::*> colours{ { "color", &Box::colour },
                                                                       { "selection-background-color", &Box::selection },
                                                                       { "selection-color", &Box::selectionText },
                                                                       { "gridline-color", &Box::grid } };
    if (const auto found = colours.constFind(name); found != colours.cend()) {
        if (const auto colour = colourOf(value)) {
            return [colour, which = *found](Box& box) { box.*which = colour; };
        }
        return {};
    }
    if (name == "border-color") {
        if (const auto colour = colourOf(value)) {
            return [colour](Box& box) {
                for (Edge& edge : box.border) {
                    edge.colour = *colour;
                }
            };
        }
        return {};
    }
    if (name == "alternate-background-color") { // the sheet gives the rows' own colour: nothing to draw
        return [](Box&) {};
    }
    if (name == "outline") { // "none": no style of these draws one
        return value == "none" ? Setter([](Box&) {}) : Setter();
    }
    if (name == "image") {
        if (value.startsWith("url(") && value.endsWith(')')) {
            return [file = unquoted(value.mid(4).chopped(1))](Box& box) { box.image = file; };
        }
        return {};
    }
    if (name == "font-family") {
        return [family = unquoted(value)](Box& box) { box.fontFamily = family; };
    }
    if (name == "text-decoration") {
        return value == "underline" ? Setter([](Box& box) { box.underline = true; }) : Setter();
    }
    if (name == "subcontrol-origin") {
        return value == "margin" || value == "padding"
                 ? Setter([in = value == "margin"](Box& box) { box.inMargin = in; })
                 : Setter();
    }
    if (name == "text-align" || name == "subcontrol-position") {
        static const QHash<QString, Qt::Alignment> words{ { "left", Qt::AlignLeft },     { "right", Qt::AlignRight },
                                                          { "top", Qt::AlignTop },       { "bottom", Qt::AlignBottom },
                                                          { "center", Qt::AlignCenter } };
        Qt::Alignment where;
        for (const QString& word : values) {
            if (!words.contains(word)) {
                return {};
            }
            where |= word == "center" && values.size() > 1 ? Qt::AlignVCenter : words[word];
        }
        const auto which = name == "text-align" ? &Box::textAlign : &Box::position;
        return [where, which](Box& box) { box.*which = where; };
    }
    const auto length = pixels(value);
    if (!length) {
        return {};
    }
    static const QHash<QString, void (*)(Box&, int)> lengths{
        { "border-radius", [](Box& box, int v) { box.radius = v; } },
        { "margin-top", [](Box& box, int v) { box.margin.setTop(v); } },
        { "padding-left", [](Box& box, int v) { box.padding.setLeft(v); } },
        { "padding-top", [](Box& box, int v) { box.padding.setTop(v); } },
        { "width", [](Box& box, int v) { box.size.setWidth(v); } },
        { "height", [](Box& box, int v) { box.size.setHeight(v); } },
        { "min-width", [](Box& box, int v) { box.smallest.setWidth(v); } },
        { "min-height", [](Box& box, int v) { box.smallest.setHeight(v); } },
        { "max-height", [](Box& box, int v) { box.largest.setHeight(v); } },
        { "left", [](Box& box, int v) { box.left = v; } },
        { "top", [](Box& box, int v) { box.top = v; } },
        { "right", [](Box& box, int v) { box.right = v; } },
        { "font-size", [](Box& box, int v) { box.fontPixels = v; } },
        { "font-weight", [](Box& box, int v) { box.fontWeight = v; } },
        { "spacing", [](Box& box, int v) { box.spacing = v; } },
        { "icon-size", [](Box& box, int v) { box.iconSize = v; } },
        { "combobox-popup", [](Box& box, int v) { box.popup = v; } },
        { "qproperty-indent", [](Box& box, int v) { box.indent = v; } },
    };
    if (const auto found = lengths.constFind(name); found != lengths.cend()) {
        return [set = *found, v = *length](Box& box) { set(box, v); };
    }
    return {};
}

/// Reads one selector (`QFrame#card[role="x"]::item:hover:!selected`) into `rule`; false when it cannot.
bool
readSelector(const QString& text, Sheet& sheet, Rule& rule)
{
    static const QRegularExpression simple(R"(^([A-Za-z]\w*)?((?:#[\w-]+|\[[^\]]*\])*)((?:::?!?[a-z-]+)*)$)");
    static const QRegularExpression with(R"re(#([\w-]+)|\[([\w-]+)(?:="([^"]*)")?\])re");
    bool childOnly = false;
    const QStringList words = cut(text, ' ');
    for (qsizetype index = 0; index < words.size(); ++index) {
        if (words[index] == ">") {
            childOnly = true;
            continue;
        }
        const auto match = simple.match(words[index]);
        const bool last = index + 1 == words.size();
        if (!match.hasMatch() || (!last && !match.captured(3).isEmpty())) {
            return false;
        }
        Simple part;
        part.childOnly = childOnly;
        childOnly = false;
        if (const QByteArray type = match.captured(1).toLatin1(); !type.isEmpty()) {
            part.type = sheet.types.contains(type) ? sheet.types[type] : static_cast<int>(sheet.types.size());
            sheet.types[type] = part.type;
            rule.weight += 0x1;
        }
        for (auto each = with.globalMatch(match.captured(2)); each.hasNext();) {
            const auto one = each.next();
            if (!one.captured(1).isEmpty()) {
                part.id = one.captured(1);
                rule.weight += 0x100;
                continue;
            }
            const QByteArray name = one.captured(2).toLatin1();
            const auto known = std::find(sheet.attributes.begin(), sheet.attributes.end(), name);
            part.attributes.push_back(
              { static_cast<int>(known - sheet.attributes.begin()), one.captured(3), !one.hasCaptured(3) });
            if (known == sheet.attributes.end()) {
                sheet.attributes.push_back(name);
            }
            rule.weight += 0x10;
        }
        rule.path.push_back(part);
        if (!last) {
            continue;
        }
        QString rest = match.captured(3);
        if (rest.startsWith("::")) {
            const QString name = rest.mid(2).section(':', 0, 0);
            if (!partNames().contains(name)) {
                return false;
            }
            rule.part = partNames()[name];
            rest = rest.mid(2 + name.size());
        }
        for (QString state : rest.split(':', Qt::SkipEmptyParts)) {
            const bool no = state.startsWith('!');
            state = no ? state.mid(1) : state;
            if (!stateNames().contains(state)) {
                return false;
            }
            (no ? rule.without : rule.with) |= stateNames()[state];
            rule.weight += 0x10;
        }
    }
    return !rule.path.empty();
}

} // namespace

QMargins
Box::frame() const
{
    return margin + padding + QMargins(border[0].width, border[1].width, border[2].width, border[3].width);
}

QRect
Box::paddingRect(const QRect& all) const
{
    return borderRect(all).adjusted(border[0].width, border[1].width, -border[2].width, -border[3].width);
}

QSize
Box::around(QSize contents) const
{
    contents = QSize(size.width() >= 0 ? size.width() : contents.width(),
                     size.height() >= 0 ? size.height() : contents.height())
                 .expandedTo(smallest);
    contents = QSize(largest.width() >= 0 ? std::min(largest.width(), contents.width()) : contents.width(),
                     largest.height() >= 0 ? std::min(largest.height(), contents.height()) : contents.height());
    return contents.grownBy(frame());
}

QFont
Box::font(QFont font) const
{
    if (fontPixels > 0) {
        font.setPixelSize(fontPixels);
    }
    if (fontWeight > 0) {
        font.setWeight(static_cast<QFont::Weight>(fontWeight));
    }
    if (!fontFamily.isEmpty()) {
        font.setFamilies({ fontFamily });
    }
    if (underline) {
        font.setUnderline(true);
    }
    return font;
}

Sheet
readSheet(const QString& text)
{
    Sheet sheet;
    static const QRegularExpression comments(R"(/\*.*?\*/)", QRegularExpression::DotMatchesEverythingOption);
    QString rest = text;
    rest.remove(comments);
    for (const QString& entry : rest.split('}', Qt::SkipEmptyParts)) {
        if (entry.trimmed().isEmpty()) {
            continue;
        }
        const qsizetype brace = entry.indexOf('{');
        if (brace < 0) {
            sheet.problems << entry.trimmed();
            continue;
        }
        std::vector<Setter> block;
        for (const QString& declaration : cut(entry.mid(brace + 1), ';')) {
            Setter set = setterOf(declaration.section(':', 0, 0).trimmed(), declaration.section(':', 1).simplified());
            if (set) {
                block.push_back(std::move(set));
            } else {
                sheet.problems << declaration;
            }
        }
        for (const QString& selector : cut(entry.left(brace), ',')) {
            Rule rule;
            rule.block = static_cast<int>(sheet.blocks.size());
            if (readSelector(selector.simplified(), sheet, rule)) {
                sheet.rules.push_back(std::move(rule));
            } else {
                sheet.problems << selector.simplified();
            }
        }
        sheet.blocks.push_back(std::move(block));
    }
    std::stable_sort(sheet.rules.begin(), sheet.rules.end(), [](const Rule& a, const Rule& b) { return a.weight < b.weight; });
    return sheet;
}

} // namespace sms
