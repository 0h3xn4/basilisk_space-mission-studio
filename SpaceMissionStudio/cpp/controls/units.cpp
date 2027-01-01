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

#include "units.h"

#include <QHash>
#include <QRegularExpression>

#include <algorithm>
#include <array>
#include <cmath>
#include <numbers>
#include <vector>

using namespace Qt::Literals::StringLiterals;

namespace sms::units {

namespace {

// Factors are kept as whole fractions of 113 bits, so "12 mm" is the double nearest to 0.012, and pi is kept apart,
// so "180 deg" in rad is pi and "10 RPM" in °/s is 60.
__extension__ typedef __float128 Exact;

using Powers = std::array<int, 7>; // of length, mass, time, angle, temperature, current and information

struct Atom
{
    QString name;
    long long numerator;
    long long denominator;
    int pi;
    Powers powers;
};

struct Factor
{
    Exact numerator = 1;
    Exact denominator = 1;
    int pi = 0;

    void multiply(const Factor& other, int power)
    {
        for (int k = 0; k < std::abs(power); ++k) {
            numerator *= power > 0 ? other.numerator : other.denominator;
            denominator *= power > 0 ? other.denominator : other.numerator;
        }
        pi += other.pi * power;
    }
    double value() const
    {
        const double exact = static_cast<double>(numerator / denominator);
        return pi == 0 ? exact : exact * std::pow(std::numbers::pi, pi);
    }
};

struct Unit
{
    Factor factor;
    Powers powers{};
};

// The units a label may carry, and how a field shows each.
const QHash<QString, QString>&
shownUnits()
{
    static const QHash<QString, QString> units{
        { u"-"_s, u""_s },
        { u"deg"_s, u"°"_s },
        { u"deg/s"_s, u"°/s"_s },
        { u"deg/h"_s, u"°/h"_s },
        { u"rad"_s, u"rad"_s },
        { u"rad/s"_s, u"rad/s"_s },
        { u"rad/s^2"_s, u"rad/s²"_s },
        { u"m"_s, u"m"_s },
        { u"km"_s, u"km"_s },
        { u"m^2"_s, u"m²"_s },
        { u"m^3"_s, u"m³"_s },
        { u"km^2"_s, u"km²"_s },
        { u"m/s"_s, u"m/s"_s },
        { u"km/s"_s, u"km/s"_s },
        { u"m/s^2"_s, u"m/s²"_s },
        { u"km/s^2"_s, u"km/s²"_s },
        { u"m/s^1.5"_s, u"m/s^1.5"_s },
        { u"s"_s, u"s"_s },
        { u"ms"_s, u"ms"_s },
        { u"min"_s, u"min"_s },
        { u"h"_s, u"h"_s },
        { u"hr"_s, u"h"_s },
        { u"day"_s, u"days"_s },
        { u"days"_s, u"days"_s },
        { u"y"_s, u"years"_s },
        { u"kg"_s, u"kg"_s },
        { u"g"_s, u"g"_s },
        { u"kg m^2"_s, u"kg·m²"_s },
        { u"kg*m^2"_s, u"kg·m²"_s },
        { u"kg/s"_s, u"kg/s"_s },
        { u"kg*m"_s, u"kg·m"_s },
        { u"N"_s, u"N"_s },
        { u"mN"_s, u"mN"_s },
        { u"N*m"_s, u"N·m"_s },
        { u"N m"_s, u"N·m"_s },
        { u"N*m*s"_s, u"N·m·s"_s },
        { u"N*m/rad"_s, u"N·m/rad"_s },
        { u"N*m*s/rad"_s, u"N·m·s/rad"_s },
        { u"N*m/(rad*s)"_s, u"N·m/(rad·s)"_s },
        { u"deg*s"_s, u"°·s"_s },
        { u"N m s"_s, u"N·m·s"_s },
        { u"W"_s, u"W"_s },
        { u"W/m^2"_s, u"W/m²"_s },
        { u"W*hr"_s, u"Wh"_s },
        { u"W*h"_s, u"Wh"_s },
        { u"Wh"_s, u"Wh"_s },
        { u"V"_s, u"V"_s },
        { u"A"_s, u"A"_s },
        { u"A*m^2"_s, u"A·m²"_s },
        { u"A m^2"_s, u"A·m²"_s },
        { u"T"_s, u"T"_s },
        { u"nT"_s, u"nT"_s },
        { u"K"_s, u"K"_s },
        { u"degC"_s, u"°C"_s },
        { u"deg C"_s, u"°C"_s },
        { u"1/(N*m*s^2)"_s, u"1/(N·m·s²)"_s },
        { u"Hz"_s, u"Hz"_s },
        { u"GHz"_s, u"GHz"_s },
        { u"MHz"_s, u"MHz"_s },
        { u"1/s"_s, u"1/s"_s },
        { u"1/s^2"_s, u"1/s²"_s },
        { u"dB"_s, u"dB"_s },
        { u"dBi"_s, u"dBi"_s },
        { u"dBW"_s, u"dBW"_s },
        { u"dB-Hz"_s, u"dB-Hz"_s },
        { u"dBm"_s, u"dBm"_s },
        { u"bit"_s, u"bit"_s },
        { u"kbit/s"_s, u"kbit/s"_s },
        { u"Mbit/s"_s, u"Mbit/s"_s },
        { u"Gbit"_s, u"Gbit"_s },
        { u"px"_s, u"px"_s },
        { u"%"_s, u"%"_s },
        { u"RPM"_s, u"RPM"_s },
        { u"steps"_s, u"steps"_s },
        { u"m^2/s^3 per kg"_s, u"m²/s³ per kg"_s },
        { u"g/m^3"_s, u"g/m³"_s },
        { u"m per (m^2/kg)"_s, u"m per (m²/kg)"_s },
        { u"kW*h"_s, u"kWh"_s },
        { u"g*cm^2"_s, u"g·cm²"_s },
        { u"mN*m"_s, u"mN·m"_s },
        { u"mN*m*s"_s, u"mN·m·s"_s },
    };
    return units;
}

// Each unit name: its exact factor to the base units (a fraction, and a power of pi) and its base quantities.
const std::vector<Atom>&
atoms()
{
    static const std::vector<Atom> all{
        { u"m"_s, 1LL, 1LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"mm"_s, 1LL, 1000LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"cm"_s, 1LL, 100LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"km"_s, 1000LL, 1LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"um"_s, 1LL, 1000000LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"µm"_s, 1LL, 1000000LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"in"_s, 127LL, 5000LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"inch"_s, 127LL, 5000LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"ft"_s, 381LL, 1250LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"mi"_s, 201168LL, 125LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"nmi"_s, 1852LL, 1LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"au"_s, 149597870700LL, 1LL, 0, {1, 0, 0, 0, 0, 0, 0} },
        { u"kg"_s, 1LL, 1LL, 0, {0, 1, 0, 0, 0, 0, 0} },
        { u"g"_s, 1LL, 1000LL, 0, {0, 1, 0, 0, 0, 0, 0} },
        { u"mg"_s, 1LL, 1000000LL, 0, {0, 1, 0, 0, 0, 0, 0} },
        { u"t"_s, 1000LL, 1LL, 0, {0, 1, 0, 0, 0, 0, 0} },
        { u"lb"_s, 45359237LL, 100000000LL, 0, {0, 1, 0, 0, 0, 0, 0} },
        { u"s"_s, 1LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"ms"_s, 1LL, 1000LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"us"_s, 1LL, 1000000LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"µs"_s, 1LL, 1000000LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"min"_s, 60LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"h"_s, 3600LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"hr"_s, 3600LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"day"_s, 86400LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"days"_s, 86400LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"y"_s, 31557600LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"yr"_s, 31557600LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"years"_s, 31557600LL, 1LL, 0, {0, 0, 1, 0, 0, 0, 0} },
        { u"rad"_s, 1LL, 1LL, 0, {0, 0, 0, 1, 0, 0, 0} },
        { u"mrad"_s, 1LL, 1000LL, 0, {0, 0, 0, 1, 0, 0, 0} },
        { u"urad"_s, 1LL, 1000000LL, 0, {0, 0, 0, 1, 0, 0, 0} },
        { u"µrad"_s, 1LL, 1000000LL, 0, {0, 0, 0, 1, 0, 0, 0} },
        { u"deg"_s, 1LL, 180LL, 1, {0, 0, 0, 1, 0, 0, 0} },
        { u"°"_s, 1LL, 180LL, 1, {0, 0, 0, 1, 0, 0, 0} },
        { u"arcmin"_s, 1LL, 10800LL, 1, {0, 0, 0, 1, 0, 0, 0} },
        { u"arcsec"_s, 1LL, 648000LL, 1, {0, 0, 0, 1, 0, 0, 0} },
        { u"rev"_s, 2LL, 1LL, 1, {0, 0, 0, 1, 0, 0, 0} },
        { u"RPM"_s, 1LL, 30LL, 1, {0, 0, -1, 1, 0, 0, 0} },
        { u"rpm"_s, 1LL, 30LL, 1, {0, 0, -1, 1, 0, 0, 0} },
        { u"N"_s, 1LL, 1LL, 0, {1, 1, -2, 0, 0, 0, 0} },
        { u"mN"_s, 1LL, 1000LL, 0, {1, 1, -2, 0, 0, 0, 0} },
        { u"uN"_s, 1LL, 1000000LL, 0, {1, 1, -2, 0, 0, 0, 0} },
        { u"µN"_s, 1LL, 1000000LL, 0, {1, 1, -2, 0, 0, 0, 0} },
        { u"kN"_s, 1000LL, 1LL, 0, {1, 1, -2, 0, 0, 0, 0} },
        { u"lbf"_s, 8896443230521LL, 2000000000000LL, 0, {1, 1, -2, 0, 0, 0, 0} },
        { u"J"_s, 1LL, 1LL, 0, {2, 1, -2, 0, 0, 0, 0} },
        { u"kJ"_s, 1000LL, 1LL, 0, {2, 1, -2, 0, 0, 0, 0} },
        { u"Wh"_s, 3600LL, 1LL, 0, {2, 1, -2, 0, 0, 0, 0} },
        { u"kWh"_s, 3600000LL, 1LL, 0, {2, 1, -2, 0, 0, 0, 0} },
        { u"W"_s, 1LL, 1LL, 0, {2, 1, -3, 0, 0, 0, 0} },
        { u"mW"_s, 1LL, 1000LL, 0, {2, 1, -3, 0, 0, 0, 0} },
        { u"kW"_s, 1000LL, 1LL, 0, {2, 1, -3, 0, 0, 0, 0} },
        { u"Hz"_s, 1LL, 1LL, 0, {0, 0, -1, 0, 0, 0, 0} },
        { u"kHz"_s, 1000LL, 1LL, 0, {0, 0, -1, 0, 0, 0, 0} },
        { u"MHz"_s, 1000000LL, 1LL, 0, {0, 0, -1, 0, 0, 0, 0} },
        { u"GHz"_s, 1000000000LL, 1LL, 0, {0, 0, -1, 0, 0, 0, 0} },
        { u"A"_s, 1LL, 1LL, 0, {0, 0, 0, 0, 0, 1, 0} },
        { u"mA"_s, 1LL, 1000LL, 0, {0, 0, 0, 0, 0, 1, 0} },
        { u"V"_s, 1LL, 1LL, 0, {2, 1, -3, 0, 0, -1, 0} },
        { u"mV"_s, 1LL, 1000LL, 0, {2, 1, -3, 0, 0, -1, 0} },
        { u"T"_s, 1LL, 1LL, 0, {0, 1, -2, 0, 0, -1, 0} },
        { u"mT"_s, 1LL, 1000LL, 0, {0, 1, -2, 0, 0, -1, 0} },
        { u"uT"_s, 1LL, 1000000LL, 0, {0, 1, -2, 0, 0, -1, 0} },
        { u"µT"_s, 1LL, 1000000LL, 0, {0, 1, -2, 0, 0, -1, 0} },
        { u"nT"_s, 1LL, 1000000000LL, 0, {0, 1, -2, 0, 0, -1, 0} },
        { u"G"_s, 1LL, 10000LL, 0, {0, 1, -2, 0, 0, -1, 0} },
        { u"K"_s, 1LL, 1LL, 0, {0, 0, 0, 0, 1, 0, 0} },
        { u"bit"_s, 1LL, 1LL, 0, {0, 0, 0, 0, 0, 0, 1} },
        { u"kbit"_s, 1000LL, 1LL, 0, {0, 0, 0, 0, 0, 0, 1} },
        { u"Mbit"_s, 1000000LL, 1LL, 0, {0, 0, 0, 0, 0, 0, 1} },
        { u"Gbit"_s, 1000000000LL, 1LL, 0, {0, 0, 0, 0, 0, 0, 1} },
    };
    return all;
}

// What each quantity is called in a message.
QString
quantityName(const Powers& powers)
{
    static const std::vector<std::pair<Powers, QString>> names{
        { {1, 0, 0, 0, 0, 0, 0}, u"length"_s },
        { {0, 1, 0, 0, 0, 0, 0}, u"mass"_s },
        { {0, 0, 1, 0, 0, 0, 0}, u"time"_s },
        { {0, 0, 0, 1, 0, 0, 0}, u"angle"_s },
        { {0, 0, 0, 0, 1, 0, 0}, u"temperature"_s },
        { {0, 0, 0, 0, 0, 1, 0}, u"current"_s },
        { {0, 0, 0, 0, 0, 0, 1}, u"data volume"_s },
        { {2, 0, 0, 0, 0, 0, 0}, u"area"_s },
        { {3, 0, 0, 0, 0, 0, 0}, u"volume"_s },
        { {1, 0, -1, 0, 0, 0, 0}, u"speed"_s },
        { {1, 0, -2, 0, 0, 0, 0}, u"acceleration"_s },
        { {0, 0, -1, 1, 0, 0, 0}, u"angular rate"_s },
        { {0, 0, -2, 1, 0, 0, 0}, u"angular acceleration"_s },
        { {0, 0, -1, 0, 0, 0, 0}, u"frequency"_s },
        { {1, 1, -2, 0, 0, 0, 0}, u"force"_s },
        { {2, 1, -2, 0, 0, 0, 0}, u"energy or torque"_s },
        { {2, 1, -3, 0, 0, 0, 0}, u"power"_s },
        { {2, 1, 0, 0, 0, 0, 0}, u"moment of inertia"_s },
        { {1, 1, 0, 0, 0, 0, 0}, u"static imbalance"_s },
        { {0, 1, -2, 0, 0, -1, 0}, u"magnetic field"_s },
        { {0, 0, -1, 0, 0, 0, 1}, u"data rate"_s },
        { {0, 1, -3, 0, 0, 0, 0}, u"flux (power per area)"_s },
        { {0, 1, -1, 0, 0, 0, 0}, u"mass flow"_s },
        { {2, 1, -1, 0, 0, 0, 0}, u"angular momentum"_s },
        { {2, 0, 0, 0, 0, 1, 0}, u"magnetic dipole"_s },
    };
    for (const auto& [of, name] : names)
        if (of == powers)
            return name;
    return u"another quantity"_s;
}

// Temperatures with a zero of their own: read only as a unit alone ("20 °C"), never inside a compound unit.
struct Temperature
{
    QString name;
    Factor factor; // to kelvin
    Factor offset; // [K]
};

const std::vector<Temperature>&
temperatures()
{
    static const Factor one{};
    static const Factor zeroCelsius{ 27315, 100, 0 };
    static const Factor fahrenheit{ 5, 9, 0 };
    static const Factor zeroFahrenheit{ 45967, 180, 0 };
    static const std::vector<Temperature> all{ { u"°C"_s, one, zeroCelsius },
                                               { u"degC"_s, one, zeroCelsius },
                                               { u"C"_s, one, zeroCelsius },
                                               { u"°F"_s, fahrenheit, zeroFahrenheit },
                                               { u"degF"_s, fahrenheit, zeroFahrenheit } };
    return all;
}

const Temperature*
temperature(const QString& name)
{
    for (const Temperature& one : temperatures())
        if (one.name == name)
            return &one;
    return nullptr;
}

constexpr Powers kTemperature{ 0, 0, 0, 0, 1, 0, 0 };

// One unit name, also in another letter case when that names only one unit and the name has two letters or more
// ("MM" is mm, "KG" is kg; "k" is not K).
const Atom*
atomOf(const QString& name)
{
    const Atom* same = nullptr;
    int count = 0;
    for (const Atom& atom : atoms()) {
        if (atom.name == name)
            return &atom;
        if (name.size() >= 2 && atom.name.compare(name, Qt::CaseInsensitive) == 0) {
            same = &atom;
            ++count;
        }
    }
    return count == 1 ? same : nullptr;
}

QString
plain(QString unit)
{
    unit.replace(u"²"_s, u"^2"_s).replace(u"³"_s, u"^3"_s).replace(u"¹"_s, u"^1"_s).replace(u"⁻"_s, u"^-"_s);
    unit.replace(u"·"_s, u" "_s).replace(u"⋅"_s, u" "_s).replace(u'*', u' ').replace(u"μ"_s, u"µ"_s);
    return unit;
}

QStringList
words(const QString& text)
{
    return text.simplified().split(u' ', Qt::SkipEmptyParts);
}

// "m^2", "m2" or "m": the name and its power.
std::pair<QString, int>
splitPower(const QString& token)
{
    qsizetype start = token.size();
    while (start > 1 && token[start - 1] >= u'0' && token[start - 1] <= u'9')
        --start;
    int power = 1;
    if (start < token.size()) {
        if (start > 1 && token[start - 1] == u'-')
            --start;
        power = token.mid(start).toInt();
        if (start > 1 && token[start - 1] == u'^')
            --start;
    }
    return { token.left(start), power };
}

// The unit of a text as the code spells it or a field shows it ("kg*m^2", "kg·m²", "°/s"), or nothing.
std::optional<Unit>
parse(const QString& text)
{
    const QStringList terms = plain(text.trimmed()).replace(u'(', u' ').replace(u')', u' ').split(u'/');
    Unit unit;
    for (qsizetype k = 0; k < terms.size(); ++k) {
        const int sign = k == 0 ? 1 : -1;
        const QStringList tokens = words(terms[k]);
        if (sign < 0 && tokens.isEmpty())
            return std::nullopt;
        if (sign > 0 && tokens == QStringList{ u"1"_s })
            continue;
        for (const QString& token : tokens) {
            const auto [name, power] = splitPower(token);
            const Atom* atom = atomOf(name);
            if (!atom)
                return std::nullopt;
            for (size_t base = 0; base < unit.powers.size(); ++base)
                unit.powers[base] += atom->powers[base] * power * sign;
            const Factor factor{ static_cast<Exact>(atom->numerator), static_cast<Exact>(atom->denominator), atom->pi };
            unit.factor.multiply(factor, power * sign);
        }
    }
    return unit;
}

// The field's unit; a field "h LTAN" reads as its first word, "h". No unit for a word of its own ("px", "dB").
std::pair<QString, std::optional<Unit>>
fieldUnitOf(const QString& field)
{
    if (const auto unit = parse(field))
        return { field, unit };
    const QString first = words(field).value(0);
    if (const auto unit = parse(first))
        return { first, unit };
    return { field, std::nullopt };
}

// ", or in mm, cm or km": other units that a field takes.
QString
hint(const Powers& powers, const QString& fieldUnit)
{
    static const QStringList suggested{ u"m"_s,      u"mm"_s,     u"cm"_s,  u"km"_s,  u"in"_s, u"ft"_s, u"kg"_s,
                                        u"g"_s,      u"lb"_s,     u"s"_s,   u"ms"_s,  u"min"_s, u"h"_s,  u"days"_s,
                                        u"deg"_s,    u"rad"_s,    u"arcmin"_s, u"arcsec"_s, u"N"_s, u"mN"_s, u"W"_s,
                                        u"mW"_s,     u"kW"_s,     u"Wh"_s,  u"Hz"_s,  u"kHz"_s, u"MHz"_s, u"GHz"_s,
                                        u"T"_s,      u"nT"_s,     u"K"_s,   u"°C"_s,  u"bit"_s, u"kbit"_s, u"Mbit"_s };
    QStringList others;
    for (const QString& unit : suggested) {
        if (unit == fieldUnit || others.size() == 6)
            continue;
        const auto parsed = parse(unit);
        if (temperature(unit) ? powers == kTemperature : parsed && parsed->powers == powers)
            others << unit;
    }
    if (others.isEmpty())
        return {};
    const QString last = others.takeLast();
    return others.isEmpty() ? u", or in %1"_s.arg(last) : u", or in %1 or %2"_s.arg(others.join(u", "_s), last);
}

// Whether `unit` can still grow into a unit's name ("f", "de", "kg·m", "m^").
bool
stillTyping(const QString& unit)
{
    const QStringList parts = words(plain(unit).replace(u'/', u' '));
    if (parts.isEmpty() || unit.back().isSpace() || u"^/·*⋅-"_s.contains(unit.back()))
        return true;
    const QString word = parts.back().section(u'^', 0, 0);
    const auto grows = [&](const QString& name) { return name != word && name.startsWith(word, Qt::CaseInsensitive); };
    for (const Atom& atom : atoms())
        if (grows(atom.name))
            return true;
    for (const Temperature& one : temperatures())
        if (grows(one.name))
            return true;
    return false;
}

QString
temperatureName(const QString& unit)
{
    QString name = unit;
    name.remove(u' ');
    if (name == u"°C" || name == u"°F" || name == u"degC" || name == u"degF")
        return name.replace(u"deg"_s, u"°"_s);
    return unit;
}

// The number as a whole fraction.
Factor
exactNumber(QString number)
{
    number.replace(u',', u'.');
    Factor out;
    out.numerator = 0;
    bool negative = false;
    bool fraction = false;
    int exponent = 0;
    for (qsizetype k = 0; k < number.size(); ++k) {
        const QChar c = number[k];
        if (c.toLower() == u'e') {
            exponent += number.mid(k + 1).toInt();
            break;
        }
        if (c == u'-')
            negative = true;
        else if (c == u'.')
            fraction = true;
        else if (c >= u'0' && c <= u'9') {
            out.numerator = out.numerator * 10 + (c.unicode() - u'0');
            exponent -= fraction;
        }
    }
    out.multiply({ 10, 1, 0 }, std::clamp(exponent, -4000, 4000));
    if (negative)
        out.numerator = -out.numerator;
    return out;
}

double
numberValue(QString number)
{
    return number.replace(u',', u'.').toDouble();
}

Converted
refused(const QString& problem, bool typing = false)
{
    return { 0.0, problem, typing };
}

Converted
convertTemperature(const QString& number, const QString& typed, const QString& field)
{
    const auto known = [](const QString& unit) { return unit == u"K" || temperature(unit) != nullptr; };
    if (!known(typed)) {
        QStringList others{ u"K"_s, u"°C"_s, u"°F"_s };
        others.removeAll(field);
        return refused(u"%1 is not a unit of temperature: type %2 in %3, or in %4"_s.arg(
                           typed, number, field, others.join(u", "_s)),
                       stillTyping(typed));
    }
    if (!known(field)) {
        const auto unit = fieldUnitOf(field).second;
        return refused(u"%1 is a unit of temperature, not of %2: type %3 in %4"_s.arg(
          typed, unit ? quantityName(unit->powers) : u"another quantity"_s, number, field));
    }
    const Factor value = exactNumber(number);
    Exact kelvin = value.numerator / value.denominator;
    if (const Temperature* from = temperature(typed))
        kelvin = kelvin * from->factor.numerator / from->factor.denominator +
                 from->offset.numerator / from->offset.denominator;
    if (const Temperature* to = temperature(field))
        kelvin = (kelvin - to->offset.numerator / to->offset.denominator) * to->factor.denominator /
                 to->factor.numerator;
    return { static_cast<double>(kelvin), {}, false };
}

Converted
convertByFactor(const QString& number, const QString& typed, const QString& field)
{
    const auto [shown, fieldUnit] = fieldUnitOf(field);
    if (typed == shown)
        return { numberValue(number), {}, false };
    const auto unit = parse(typed);
    if (!unit)
        return refused(u"%1 is not a unit this field knows: type %2 in %3"_s.arg(typed, number, field) +
                         (fieldUnit ? hint(fieldUnit->powers, field) : QString()),
                       stillTyping(typed));
    if (!fieldUnit)
        return refused(u"this field takes %1 only: type %2 without %3"_s.arg(field, number, typed));
    if (unit->powers != fieldUnit->powers)
        return refused(u"%1 is a unit of %2, not of %3: type %4 in %5"_s.arg(typed,
                                                                             quantityName(unit->powers),
                                                                             quantityName(fieldUnit->powers),
                                                                             number,
                                                                             field) +
                         hint(fieldUnit->powers, field),
                       stillTyping(typed));
    Factor value = exactNumber(number);
    value.multiply(unit->factor, 1);
    value.multiply(fieldUnit->factor, -1);
    return { value.value(), {}, false };
}

} // namespace

std::optional<QString>
display(const QString& unit)
{
    const auto known = shownUnits().constFind(unit.trimmed());
    return known == shownUnits().cend() ? std::nullopt : std::optional(*known);
}

QString
suffix(const QString& unit)
{
    const QString shown = display(unit).value_or(unit.trimmed());
    return shown.isEmpty() || shown == u"°" || shown == u"°/s" || shown == u"%" ? shown : u' ' + shown;
}

std::pair<QString, std::optional<QString>>
splitLabel(const QString& label)
{
    static const QRegularExpression pattern(uR"(^(.*?)\s*\[([^\[\]]+)\]\s*(.*)$)"_s);
    const auto match = pattern.match(label);
    if (!match.hasMatch() || !display(match.captured(2)))
        return { label, std::nullopt };
    const QString name = match.captured(1).trimmed();
    const QString rest = match.captured(3).trimmed();
    return { rest.isEmpty() ? name : name + u' ' + rest, match.captured(2).trimmed() };
}

std::optional<Typed>
splitTyped(const QString& text)
{
    static const QRegularExpression pattern(uR"(^([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d*)?)\s*(.*?)$)"_s);
    const auto match = pattern.match(text.trimmed());
    if (!match.hasMatch())
        return std::nullopt;
    return Typed{ match.captured(1), match.captured(2).trimmed() };
}

QString
ambiguousComma(const QString& number)
{
    static const QRegularExpression pattern(QRegularExpression::anchoredPattern(u"[+-]?[1-9][0-9]{0,2},[0-9]{3}"_s));
    if (!pattern.match(number).hasMatch())
        return {};
    return u"%1 can be read as %2%3 or %2.%3: type it without the comma, or with a point as the decimal sign"_s.arg(
      number, number.section(u',', 0, 0), number.section(u',', 1));
}

std::optional<double>
cellNumber(const QString& text)
{
    bool ok = false;
    const double value = (text.count(u',') == 1 ? QString(text).replace(u',', u'.') : text).toDouble(&ok);
    return ok && std::isfinite(value) ? std::optional(value) : std::nullopt;
}

Converted
convertTyped(const QString& number, const QString& typedUnit, const QString& fieldUnit)
{
    const QString typed = typedUnit.trimmed();
    const QString field = fieldUnit.trimmed();
    if (typed.isEmpty() || typed == field)
        return { numberValue(number), {}, false };
    if (field.isEmpty() || field == u"-")
        return refused(u"this field takes a number without a unit: type %1 without %2"_s.arg(number, typed));
    const QString typedName = temperatureName(typed);
    const QString fieldName = temperatureName(field);
    if (temperature(typedName) || temperature(fieldName))
        return convertTemperature(number, typedName, fieldName);
    return convertByFactor(number, typed, field);
}

} // namespace sms::units
