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
#include "look.h"

#include <QVariant>

#include <algorithm>

namespace sms {

Look::Look(const Sheet& sheet, const std::vector<int>& rules)
    : m_sheet(sheet)
{
    for (const int index : rules) {
        const Rule& rule = sheet.rules[static_cast<size_t>(index)];
        OnePart& part = m_parts[static_cast<size_t>(rule.part)];
        part.rules.push_back(&rule);
        part.asked |= rule.with | rule.without;
        m_asked |= rule.with;
    }
}

const Box&
Look::box(Part which, quint32 state) const
{
    const OnePart& part = m_parts[static_cast<size_t>(which)];
    state &= part.asked;
    for (const auto& [known, box] : part.boxes) {
        if (known == state) {
            return *box;
        }
    }
    auto box = std::make_unique<Box>();
    for (const Rule* rule : part.rules) {
        if ((rule->with & state) == rule->with && (rule->without & state) == 0) {
            box->any = true;
            for (const auto& set : m_sheet.blocks[static_cast<size_t>(rule->block)]) {
                set(*box);
            }
        }
    }
    for (Edge& edge : box->border) { // a side without a width has no colour either
        edge = edge.width > 0 ? edge : Edge{};
    }
    part.boxes.emplace_back(state, std::move(box));
    return *part.boxes.back().second;
}

Looks::Looks(Sheet sheet)
    : m_sheet(std::move(sheet))
{
}

std::vector<int>
Looks::typesOf(const QWidget* widget) const
{
    std::vector<int> types;
    for (const QMetaObject* meta = widget->metaObject(); meta != nullptr; meta = meta->superClass()) {
        const char* name = meta->className();
        if (qstrcmp(name, "QTipLabel") == 0) {
            name = "QToolTip";
        } else if (qstrcmp(name, "sms::NumberField") == 0) { // cpp/controls: it looks like Qt's own
            name = "QDoubleSpinBox";
        }
        if (const auto found = m_sheet.types.constFind(QByteArray::fromRawData(name, qstrlen(name)));
            found != m_sheet.types.cend()) {
            types.push_back(*found);
        }
    }
    return types;
}

const Looks::Kind&
Looks::kindOf(const std::vector<int>& types)
{
    const auto known = m_kinds.find(types);
    if (known != m_kinds.end()) {
        return known->second;
    }
    Kind kind;
    for (size_t index = 0; index < m_sheet.rules.size(); ++index) {
        const Simple& own = m_sheet.rules[index].path.back();
        if (own.type < 0 || std::find(types.begin(), types.end(), own.type) != types.end()) {
            kind.rules.push_back(static_cast<int>(index));
            for (const auto& attribute : own.attributes) {
                if (std::find(kind.attributes.begin(), kind.attributes.end(), attribute.name) ==
                    kind.attributes.end()) {
                    kind.attributes.push_back(attribute.name);
                }
            }
        }
    }
    return m_kinds.emplace(types, std::move(kind)).first->second;
}

bool
Looks::matches(const Simple& simple, const QWidget* widget, const std::vector<int>& types) const
{
    if (simple.type >= 0 && std::find(types.begin(), types.end(), simple.type) == types.end()) {
        return false;
    }
    if (!simple.id.isEmpty() && widget->objectName() != simple.id) {
        return false;
    }
    return std::all_of(simple.attributes.begin(), simple.attributes.end(), [&](const Simple::Attribute& attribute) {
        const QVariant value = widget->property(m_sheet.attributes[static_cast<size_t>(attribute.name)].constData());
        const QString text = value.toString();
        return value.isValid() && (attribute.any ? !text.isNull() : text == attribute.value);
    });
}

bool
Looks::matchesPath(const std::vector<Simple>& path, qsizetype last, const QWidget* widget) const
{
    if (last == 0) {
        return true;
    }
    const bool childOnly = path[static_cast<size_t>(last)].childOnly;
    for (const QWidget* parent = widget->parentWidget(); parent != nullptr; parent = parent->parentWidget()) {
        if (matches(path[static_cast<size_t>(last - 1)], parent, typesOf(parent)) &&
            matchesPath(path, last - 1, parent)) {
            return true;
        }
        if (childOnly) {
            return false;
        }
    }
    return false;
}

const Look*
Looks::find(const QWidget* widget)
{
    const Kind& kind = kindOf(typesOf(widget));
    const QString name = widget->objectName();
    std::vector<std::pair<int, QVariant>> values;
    values.reserve(kind.attributes.size());
    for (const int attribute : kind.attributes) {
        QVariant value = widget->property(m_sheet.attributes[static_cast<size_t>(attribute)].constData());
        if (value.isValid()) {
            values.emplace_back(attribute, value.toString());
        }
    }
    std::vector<int> rules;
    for (const int index : kind.rules) {
        const std::vector<Simple>& path = m_sheet.rules[static_cast<size_t>(index)].path;
        const Simple& own = path.back();
        if (!own.id.isEmpty() && own.id != name) {
            continue;
        }
        const bool fits =
            std::all_of(own.attributes.begin(), own.attributes.end(), [&](const Simple::Attribute& wanted) {
                return std::any_of(values.begin(), values.end(), [&](const auto& value) {
                    const QString text = value.first == wanted.name ? value.second.toString() : QString();
                    return value.first == wanted.name && (wanted.any ? !text.isNull() : text == wanted.value);
                });
            });
        if (fits && matchesPath(path, static_cast<qsizetype>(path.size()) - 1, widget)) {
            rules.push_back(index);
        }
    }
    if (rules.empty()) {
        return nullptr;
    }
    std::unique_ptr<Look>& look = m_looks[rules];
    if (!look) {
        look = std::make_unique<Look>(m_sheet, rules);
    }
    return look.get();
}

} // namespace sms
