//
//  SpaceMissionStudio: the Jacchia-Roberts atmosphere, ported from GMAT
//
//  SPDX-License-Identifier: Apache-2.0
//
//  This file is a translation of GMAT's
//  src/base/solarsys/JacchiaRobertsAtmosphere.cpp (GMAT R2026a, the
//  0h3xn4/GMAT_forked repository at cecc225), by way of
//  spacemissionstudio/engine/jacchia_roberts.py:
//
//      GMAT: General Mission Analysis Tool.
//      Copyright (c) 2002-2026 United States Government as represented by the
//      Administrator of the National Aeronautics and Space Administration.
//      All Rights Reserved.
//      Licensed under the Apache License, Version 2.0. Developed jointly by
//      NASA/GSFC and Thinking Systems, Inc. under contract number NNG04CC06P.
//      Author: Waka A. Waktola.
//
//  Changed by the SpaceMissionStudio contributors (2026-12-30): a module of
//  Basilisk; the space weather comes from SpaceMissionStudio's own file; the
//  changes that jacchia_roberts.py lists. The licence text is
//  spacemissionstudio/engine/GMAT_LICENSE.txt.
//

#include "jacchiaRoberts.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <iterator>
#include <stdexcept>
#include <string>

using namespace sms::steps;

namespace {

// The constants of the model, as GMAT has them.
constexpr double rhoZero = 3.46e-9;    // [g/cm^3] density at 90 km
constexpr double tZero = 183.0;        // [K] temperature at 90 km
constexpr double gasCon = 8.31432;     // [J/(K mol)]
constexpr double avogadro = 6.022045e23;
constexpr double mZero = 28.82678;
constexpr double omega = -0.94585589;
constexpr double polarRadius = 6356.7516; // [km]
constexpr double top = 2500.0;            // [km] above it the model gives 0
constexpr double tolerance = 2.220446049250313e-16;
constexpr std::array<double, 5> conC{ -89284375.0, 3542400.0, -52687.5, 340.5, -0.8 };
constexpr std::array<double, 5> conL{ 0.1031445e5, 0.2341230e1, 0.1579202e-2, -0.1252487e-5, 0.2462708e-9 };
constexpr std::array<double, 7> mCon{ -435093.363387, 28275.5646391, -765.33466108, 11.043387545, -0.08958790995,
    0.00038737586, -0.000000697444 };
constexpr std::array<double, 6> sCon{ 3144902516.672729, -123774885.4832917, 1816141.096520398, -11403.31079489267,
    24.36498612105595, 0.008957502869707995 };
constexpr std::array<double, 6> sBeta{ -52864482.17910969, -16632.50847336828, -1.308252378125, 0.0, 0.0, 0.0 };
constexpr std::array<double, 7> zetaCon{ 0.1985549e-10, -0.1833490e-14, 0.1711735e-17, -0.1021474e-20, 0.3727894e-24,
    -0.7734110e-28, 0.7026942e-32 };
constexpr std::array<double, 6> molMass{ 28.0134, 39.948, 4.0026, 31.9988, 15.9994, 1.00797 }; // [g/mol] N2, Ar, He, O2, O, H
constexpr std::array<double, 5> numDens{ 0.78110, 0.93432e-2, 0.61471e-5, 0.161778, 0.95544e-1 };
constexpr std::array<std::array<double, 7>, 5> conDen{ {
    { 0.1093155e2, 0.1186783e-2, -0.1677341e-5, 0.1420228e-8, -0.7139785e-12, 0.1969715e-15, -0.2296182e-19 },
    { 0.8049405e1, 0.2382822e-2, -0.3391366e-5, 0.2909714e-8, -0.1481702e-11, 0.4127600e-15, -0.4837461e-19 },
    { 0.7646886e1, -0.4383486e-3, 0.4694319e-6, -0.2894886e-9, 0.9451989e-13, -0.1270838e-16, 0.0 },
    { 0.9924237e1, 0.1600311e-2, -0.2274761e-5, 0.1938454e-8, -0.9782183e-12, 0.2698450e-15, -0.3131808e-19 },
    { 0.1097083e2, 0.6118742e-4, -0.1165003e-6, 0.9239354e-10, -0.3490739e-13, 0.5116298e-17, 0.0 } } };

constexpr int64_t second = 1'000'000;                                // [us]
constexpr int64_t dayLength = 86400 * second;                        // [us]
constexpr int64_t mjdStart = 708574 * dayLength + 43200 * second;    // 5 January 1941, 12:00
constexpr int64_t j2000 = 730119 * dayLength + 43200 * second;       // 1 January 2000, 12:00
constexpr int64_t kpLag = 24120 * second;                            // 6.7 h: Jacchia's lag of the temperature

using Complex = std::complex<double>;

/// @brief A product as Python makes it.
Complex times(const Complex& a, const Complex& b)
{
    return { a.real() * b.real() - a.imag() * b.imag(), a.real() * b.imag() + a.imag() * b.real() };
}

/// @brief A quotient as Python makes it: by Smith's method.
Complex over(const Complex& a, const Complex& b)
{
    if (std::abs(b.real()) >= std::abs(b.imag())) {
        const double ratio = b.imag() / b.real();
        const double divisor = b.real() + b.imag() * ratio;
        return { (a.real() + a.imag() * ratio) / divisor, (a.imag() - a.real() * ratio) / divisor };
    }
    const double ratio = b.real() / b.imag();
    const double divisor = b.real() * ratio + b.imag();
    return { (a.real() * ratio + a.imag()) / divisor, (a.imag() * ratio - a.real()) / divisor };
}

Complex plus(const Complex& a, double b)
{
    return { a.real() + b, a.imag() };
}

/// @brief One root of a polynomial (lowest power first) by Newton's method.
Complex root(const std::vector<double>& a, Complex z)
{
    const std::size_t highest = a.size() - 1;
    for (int n = 0; n < 200; ++n) {
        Complex value(a[highest]), slope(a[highest]);
        for (std::size_t j = highest; j-- > 0;) {
            value = plus(times(z, value), a[j]);
            if (j != 0) {
                slope = times(z, slope) + value;
            }
        }
        const Complex before = z;
        z -= over(value, slope);
        double change = std::abs((before.real() - z.real()) / before.real());
        if (before.imag() != 0.0) {
            change += std::abs((before.imag() - z.imag()) / before.imag());
        }
        if (change <= 1.0e-14) {
            break;
        }
    }
    return z;
}

/// @brief The quotient of the polynomial by (z - root), by Horner's scheme.
std::vector<double> without(const std::vector<double>& polynomial, double root)
{
    std::vector<double> quotient(polynomial.size() - 1);
    quotient.back() = polynomial.back();
    for (std::size_t k = quotient.size() - 1; k > 0; --k) {
        quotient[k - 1] = polynomial[k] + root * quotient[k];
    }
    return quotient;
}

template <std::size_t N> double polynomial(const std::array<double, N>& a, double x)
{
    double total = a[N - 1];
    for (std::size_t i = N - 1; i-- > 0;) {
        total = a[i] + total * x;
    }
    return total;
}

struct Place {
    std::array<double, 2> r; // [km] or any other unit, across the pole
    Vector sun;              // a unit vector
    double sunLatitude;      // [rad]
    double latitude;         // [rad] geodetic
};

/// @brief The model at one place and time, with what GMAT keeps between its functions.
class Model {
  public:
    Model(double night, double kp, double gravity) : night_(night), kp_(kp), gravity_(gravity) {}

    double temperature(const Place& place, double height);
    double lowDensity(double height, double temperature) const;
    double middleDensity(double height, double temperature) const;
    double highDensity(double height, double temperature, double at500, const Place& place) const;
    double correction(double height, double mjd, double latitude) const;

  private:
    struct Fractions {
        double square, x, v;
        std::array<double, 2> u, w;
    };

    Fractions fractions() const;
    void findRoots();

    double night_;   // [K] the least exospheric temperature
    double kp_;
    double gravity_; // [m/s^2]
    double hot_ = 0.0, tx_ = 0.0, sum_ = 0.0, r1_ = 0.0, r2_ = 0.0, xr_ = 0.0, yr_ = 0.0;
};

double hourAngle(const Place& place)
{
    const Vector& sun = place.sun;
    const auto& r = place.r;
    const double sunSize = std::sqrt(sun[0] * sun[0] + sun[1] * sun[1]);
    const double cross = sun[0] * r[1] - sun[1] * r[0];
    const double size = std::sqrt(r[0] * r[0] + r[1] * r[1]);
    if (sunSize < tolerance || size < tolerance) {
        return 0.0; // over a pole, or the Sun over one: no local time
    }
    const double cosine = (sun[0] * r[0] + sun[1] * r[1]) / (sunSize * size);
    if (cosine >= 1.0 - 1.0e-14) {
        return 0.0;
    }
    if (cosine <= -1.0 + 1.0e-14 || std::abs(cross) < tolerance) {
        return pi;
    }
    return std::copysign(1.0, cross) * std::acos(cosine);
}

double Model::temperature(const Place& place, double height)
{
    const double hour = hourAngle(place);
    const double theta = 0.5 * std::abs(place.latitude + place.sunLatitude);
    const double eta = 0.5 * std::abs(place.latitude - place.sunLatitude);
    double tau = hour - 0.64577182325 + 0.10471975512 * std::sin(hour + 0.75049157836);
    if (tau < -pi) {
        tau += 2.0 * pi;
    } else if (tau > pi) {
        tau -= 2.0 * pi;
    }
    const double th22 = std::pow(std::sin(theta), 2.2);
    const double t1 = night_ * (1.0 + 0.3 * (th22 + std::pow(std::cos(0.5 * tau), 3.0)
                                                        * (std::pow(std::cos(eta), 2.2) - th22)));
    const double storm = std::exp(kp_);
    hot_ = height < 200.0 ? t1 + 14.0 * kp_ + 0.02 * storm : t1 + 28.0 * kp_ + 0.03 * storm;
    tx_ = 371.6678 + 0.0518806 * hot_ - 294.3505 * std::exp(-0.00216222 * hot_);
    double found = tx_;
    if (height < 125.0) {
        sum_ = polynomial(conC, height);
        found = tx_ + (tx_ - tZero) * sum_ / 1.500625e6;
    } else if (height > 125.0) {
        sum_ = polynomial(conL, hot_);
        found = hot_ - (hot_ - tx_) * std::exp(-(tx_ - tZero) / (hot_ - tx_) * (height - 125.0) / 35.0 * sum_
                                               / (polarRadius + height));
    }
    if (height <= 125.0) {
        findRoots();
    }
    return found;
}

void Model::findRoots()
{
    std::vector<double> c(conC.begin(), conC.end());
    c[0] += 1500625.0 * tx_ / (tx_ - tZero);
    r1_ = root(c, { 125.0, 0.0 }).real();
    c = without(c, r1_);
    r2_ = root(c, { 200.0, 0.0 }).real();
    const Complex last = root(without(c, r2_), { 10.0, 125.0 });
    xr_ = last.real();
    yr_ = std::abs(last.imag());
}

Model::Fractions Model::fractions() const
{
    const double r1 = r1_, r2 = r2_, xr = xr_, rp = polarRadius;
    const double square = xr * xr + yr_ * yr_;
    const double rp2 = rp * rp;
    return { square,
             -2.0 * r1 * r2 * rp * (rp2 + 2.0 * rp * xr + square),
             (rp + r1) * (rp + r2) * (rp2 + 2.0 * rp * xr + square),
             { (r1 - r2) * (r1 + rp) * (r1 + rp) * (r1 * r1 - 2.0 * r1 * xr + square),
               (r1 - r2) * (r2 + rp) * (r2 + rp) * (r2 * r2 - 2.0 * r2 * xr + square) },
             { r1 * r2 * rp * (rp + r1) * (rp + square / r1), r1 * r2 * rp * (rp + r2) * (rp + square / r2) } };
}

double Model::lowDensity(double height, double temperature) const
{
    const double r1 = r1_, r2 = r2_, xr = xr_, yr = yr_, rp = polarRadius;
    const double rp2 = rp * rp;
    const double mass = polynomial(mCon, height);
    std::array<double, 6> b;
    for (std::size_t i = 0; i < b.size(); ++i) {
        b[i] = sCon[i] + sBeta[i] * tx_ / (tx_ - tZero);
    }
    const auto [square, x, v, u, w] = fractions();
    const double p2 = polynomial(b, r1) / u[0];
    const double p3 = -polynomial(b, r2) / u[1];
    double total = b[5];
    for (std::size_t i = 5; i-- > 0;) {
        total = -total * rp + b[i];
    }
    const double p5 = total / v;
    const double p4 = (b[0] - r1 * r2 * rp2 * (b[4] + b[5] * (2.0 * xr + r1 + r2 - rp)) + w[0] * p2 + w[1] * p3
                       - r1 * r2 * b[5] * rp * square + r1 * r2 * (rp2 - square) * p5) / x;
    const double p1 = b[5] - 2.0 * p4 - p3 - p2;
    const double p6 = b[4] + b[5] * (2.0 * xr + r1 + r2 - rp) - p5 - 2.0 * (xr + rp) * p4 - (r2 + rp) * p3
                      - (r1 + rp) * p2;
    const double logF1 = p1 * std::log((height + rp) / (90.0 + rp)) + p2 * std::log((height - r1) / (90.0 - r1))
                         + p3 * std::log((height - r2) / (90.0 - r2))
                         + p4 * std::log((height * height - 2.0 * xr * height + square) / (8100.0 - 180.0 * xr + square));
    const double f2 = (height - 90.0) * (mCon[6] + p5 / ((height + rp) * (90.0 + rp)))
                      + p6 * std::atan(yr * (height - 90.0) / (yr * yr + (height - xr) * (90.0 - xr))) / yr;
    const double factor = -gravity_ / (gasCon * (tx_ - tZero));
    return rhoZero * tZero * mass * std::exp(factor * (logF1 + f2)) / (mZero * temperature);
}

double Model::middleDensity(double height, double temperature) const
{
    const double r1 = r1_, r2 = r2_, xr = xr_, yr = yr_, rp = polarRadius;
    const double rp2 = rp * rp;
    const double prime = polynomial(zetaCon, hot_);
    const double at100 = tx_ + omega * (tx_ - tZero); // [K]
    const auto [square, x, v, u, w] = fractions();
    const double q2 = 1.0 / u[0];
    const double q3 = -1.0 / u[1];
    const double q5 = 1.0 / v;
    const double q4 = (1.0 + w[0] * q2 + w[1] * q3 + r1 * r2 * (rp2 - square) * q5) / x;
    const double q1 = -2.0 * q4 - q3 - q2;
    const double q6 = -q5 - 2.0 * (xr + rp) * q4 - (r2 + rp) * q3 - (r1 + rp) * q2;
    const double logF3 = q1 * std::log((height + rp) / (100.0 + rp)) + q2 * std::log((height - r1) / (100.0 - r1))
                         + q3 * std::log((height - r2) / (100.0 - r2))
                         + q4 * std::log((height * height - 2.0 * xr * height + square) / (1.0e4 - 200.0 * xr + square));
    const double f4 = (height - 100.0) * q5 / ((height + rp) * (100.0 + rp))
                      + q6 * std::atan(yr * (height - 100.0) / (yr * yr + (height - xr) * (100.0 - xr))) / yr;
    const double factor = -1500625.0 * gravity_ * rp2 / (gasCon * conC[4] * (tx_ - tZero));
    double total = 0.0;
    for (std::size_t i = 0; i < numDens.size(); ++i) {
        double one = molMass[i] * numDens[i] * std::exp(molMass[i] * factor * (f4 + logF3));
        if (i == 2) {
            one *= std::pow(at100 / temperature, -0.38);
        }
        total += one;
    }
    return total * prime * at100 / temperature;
}

double Model::highDensity(double height, double temperature, double at500, const Place& place) const
{
    const double rp = polarRadius;
    double total = 0.0;
    for (std::size_t i = 0; i < molMass.size(); ++i) {
        const double gamma = 35.0 * molMass[i] * gravity_ * rp * rp * (hot_ - tx_)
                             / (gasCon * sum_ * hot_ * (tx_ - tZero) * (rp + 125.0));
        double exponent = 1.0 + gamma;
        double helium = 1.0;
        if (i == 2) {
            exponent -= 0.38;
            const double sign = std::copysign(1.0, place.sunLatitude);
            helium = std::pow(10.0, 4.9914 * std::abs(place.sunLatitude)
                                        * (std::pow(std::sin(0.25 * pi - 0.5 * place.latitude * sign), 3.0) - 0.35355)
                                        / pi);
        }
        if (i < conDen.size()) {
            const double number = std::pow(10.0, polynomial(conDen[i], hot_)) / avogadro;
            total += helium * molMass[i] * number * std::pow(tx_ / temperature, exponent)
                     * std::pow((hot_ - temperature) / (hot_ - tx_), gamma);
        } else if (height > 500.0) {
            const double log500 = std::log10(at500);
            total += molMass[5] * std::pow(10.0, 73.13 - (39.4 - 5.5 * log500) * log500)
                     * std::pow(at500 / temperature, exponent)
                     * std::pow((hot_ - temperature) / (hot_ - at500), gamma) / avogadro;
        }
    }
    return total;
}

double Model::correction(double height, double mjd, double latitude) const
{
    const double storm = height < 200.0 ? 0.012 * kp_ + 0.000012 * std::exp(kp_) : 0.0;
    const double f = (5.876e-7 * std::pow(height, 2.331) + 0.06328) * std::exp(-0.002868 * height);
    const double years = (mjd - 6204.5) / 365.2422; // since 1 January 1958
    const double tausa = years + 0.09544 * (std::pow(0.5 * (1.0 + std::sin(2.0 * pi * years + 6.035)), 1.65) - 0.5);
    const double alpha = std::sin(4.0 * pi * tausa + 4.259);
    const double g = 0.02835 + (0.3817 + 0.17829 * std::sin(2.0 * pi * tausa + 4.137)) * alpha;
    const double sine = std::sin(latitude);
    const double eta = std::sin(2.0 * pi * years + 1.72) * sine * std::abs(sine);
    const double season = 0.014 * (height - 90.0) * eta * std::exp(-0.0013 * (height - 90.0) * (height - 90.0));
    return std::pow(10.0, storm + f * g + season);
}

/// @brief The density [kg/m^3] and the temperature [K] at a height [km].
AtmoPropsMsgPayload air(Model& model, const Place& place, double height, double mjd)
{
    double density = rhoZero; // [g/cm^3]
    double temperature = 0.0;
    if (height > top) {
        return {};
    }
    if (height > 125.0) {
        const double at500 = model.temperature(place, 500.0);
        temperature = model.temperature(place, height);
        density = model.highDensity(height, temperature, at500, place);
    } else if (height > 90.0) {
        temperature = model.temperature(place, height);
        density = height < 100.0 ? model.lowDensity(height, temperature) : model.middleDensity(height, temperature);
    }
    AtmoPropsMsgPayload out{};
    out.neutralDensity = 1.0e3 * density * model.correction(height, mjd, place.latitude);
    out.localTemp = temperature;
    return out;
}

/// @brief Kp for a 3-hour ap, between the standard steps.
double kpFromAp(double ap)
{
    constexpr std::array steps{ 0,  2,  3,  4,  5,  6,  7,  9,   12,  15,  18,  22,  27,  32,
                                39, 48, 56, 67, 80, 94, 111, 132, 154, 179, 207, 236, 300, 400 };
    if (ap <= 0.0) {
        return 0.0;
    }
    if (ap >= steps.back()) {
        return 9.0;
    }
    const auto k = std::upper_bound(steps.begin(), steps.end(), ap) - steps.begin() - 1;
    const double low = static_cast<double>(k) / 3.0;
    return low + (static_cast<double>(k + 1) / 3.0 - low) * (ap - steps[k]) / (steps[k + 1] - steps[k]);
}

double days(int64_t microseconds)
{
    return static_cast<double>(microseconds) / 1e6 / 86400.0;
}

/// @brief The direction of the Sun by the Astronomical Almanac's formulae of low precision.
Vector sunDirection(int64_t now)
{
    const auto radians = [](double angle) { return angle * (pi / 180.0); };
    const double n = days(now - j2000);
    const double longitude = radians(modulo(280.460 + 0.9856474 * n, 360.0));
    const double anomaly = radians(modulo(357.528 + 0.9856003 * n, 360.0));
    const double ecliptic = longitude + radians(1.915) * std::sin(anomaly) + radians(0.020) * std::sin(2.0 * anomaly);
    const double obliquity = radians(23.439 - 0.0000004 * n);
    return { std::cos(ecliptic), std::cos(obliquity) * std::sin(ecliptic), std::sin(obliquity) * std::sin(ecliptic) };
}

/// @brief The simulation time rounded to microseconds, as `datetime.timedelta` does it.
int64_t microseconds(uint64_t nanos)
{
    const double time = static_cast<double>(nanos) * 1e-9; // [s]
    const double whole = std::floor(time);
    return static_cast<int64_t>(whole) * second + std::llrint((time - whole) * 1e6);
}

} // namespace

JacchiaRoberts::~JacchiaRoberts()
{
    for (Message<AtmoPropsMsgPayload>* message : envOutMsgs) {
        delete message;
    }
}

void JacchiaRoberts::addDay(int64_t day, const std::vector<double>& ap, double f107, double mean)
{
    days_[day] = { ap, f107, mean };
}

void JacchiaRoberts::addSpacecraft()
{
    scStateInMsgs.emplace_back();
    envOutMsgs.push_back(new Message<AtmoPropsMsgPayload>);
}

const JacchiaRoberts::Day& JacchiaRoberts::day(int64_t microseconds) const
{
    const auto found = days_.find(microseconds / dayLength);
    if (found == days_.end()) {
        throw std::out_of_range("the space-weather file has no record for the day "
                                + std::to_string(days(microseconds - mjdStart)) + " after 5 January 1941");
    }
    return found->second;
}

JacchiaRoberts::Weather JacchiaRoberts::weather(int64_t microseconds) const
{
    const int64_t lagged = microseconds - kpLag;
    const auto part = static_cast<std::size_t>(lagged % dayLength / (3 * 3600 * second));
    return { day(microseconds - dayLength).f107, day(microseconds).mean, kpFromAp(day(lagged).ap.at(part)) };
}

void JacchiaRoberts::Reset(uint64_t CurrentSimNanos)
{
    if (std::all_of(scStateInMsgs.begin(), scStateInMsgs.end(), [](auto& reader) { return reader.isWritten(); })) {
        UpdateState(CurrentSimNanos);
    }
}

void JacchiaRoberts::UpdateState(uint64_t CurrentSimNanos)
{
    const int64_t now = start_ + microseconds(CurrentSimNanos);
    Vector planet{};
    Matrix turn{ { { 1.0, 0.0, 0.0 }, { 0.0, 1.0, 0.0 }, { 0.0, 0.0, 1.0 } } };
    if (planetPosInMsg.isLinked() && planetPosInMsg.isWritten()) {
        const SpicePlanetStateMsgPayload earth = planetPosInMsg();
        planet = vector(earth.PositionVector);
        const auto* first = &earth.J20002Pfix[0][0];
        if (std::any_of(first, first + 9, [](double x) { return x != 0.0; })) {
            turn = matrix(earth.J20002Pfix);
        }
    }
    const bool ephemeris = sunPosInMsg.isLinked() && sunPosInMsg.isWritten();
    Vector sun = product(turn, ephemeris ? minus(vector(sunPosInMsg().PositionVector), planet) : sunDirection(now));
    sun = sms::steps::over(sun, hypot(sun));
    const Weather found = weather(now);
    const double mjd = days(now - mjdStart);
    for (std::size_t i = 0; i < envOutMsgs.size(); ++i) {
        const Vector r = product(turn, minus(vector(scStateInMsgs[i]().r_BN_N), planet)); // [m]
        const double radius = hypot(r);
        const Place place{ { r[0], r[1] }, sun, std::atan2(sun[2], std::sqrt(sun[0] * sun[0] + sun[1] * sun[1])),
                           std::asin(std::max(-1.0, std::min(1.0, r[2] / radius))) };
        Model model(379.0 + 3.24 * found.mean + 1.3 * (found.f107 - found.mean), found.kp, gravity);
        AtmoPropsMsgPayload out = air(model, place, (radius - planetRadius) / 1e3, mjd);
        envOutMsgs[i]->write(&out, moduleID, CurrentSimNanos);
    }
}
