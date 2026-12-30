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
#include "sensors.h"

#include "numbers.hpp"
#include "rotations.hpp"

#include <algorithm>
#include <cmath>
#include <iterator>
#include <limits>

using namespace sms::steps;

namespace {

constexpr double kNone = std::numeric_limits<double>::quiet_NaN();
constexpr Vector kNowhere{ kNone, kNone, kNone };

double square(double x) { return std::pow(x, 2.0); }

double angleOf(double cosine) { return std::acos(std::clamp(cosine, -1.0, 1.0)); }

bool isLit(ReadFunctor<EclipseMsgPayload>& sunlight, double umbra)
{
    return !sunlight.isLinked() || sunlight().illuminationFactor > umbra;
}

/// Python's `step * round(value / step)`: a half goes to the even number.
double rounded(double value, double step)
{
    return step <= 0.0 ? value : step * std::nearbyint(value / step);
}

/// Whether a body is nearer to the boresight than the angle beside its edge.
bool within(const Vector& boresight, const Vector& offset, double exclusion, double radius)
{
    const double distance = norm(offset);
    return distance <= radius
           || angleOf(dot(boresight, offset) / distance) < exclusion + std::asin(radius / distance);
}

/// `engine/attitude.mrp_to_dcm_one`.
Matrix attitudeMatrix(const Vector& s)
{
    const double size = dot(s, s);
    const Matrix t{ { { 0.0, -s[2], s[1] }, { s[2], 0.0, -s[0] }, { -s[1], s[0], 0.0 } } };
    Matrix eight = t;
    for (Vector& row : eight) {
        row = times(row, 8.0);
    }
    Matrix out = product(eight, t);
    for (std::size_t i = 0; i < 3; ++i) {
        for (std::size_t j = 0; j < 3; ++j) {
            out[i][j] = (i == j ? 1.0 : 0.0) + (out[i][j] - 4.0 * (1.0 - size) * t[i][j]) / square(1.0 + size);
        }
    }
    return out;
}

/// `engine/attitude.dcm_to_mrp`.
Vector attitudeParameters(const Matrix& c)
{
    const double trace = c[0][0] + c[1][1] + c[2][2];
    const std::array<double, 4> b{ trace, c[0][0], c[1][1], c[2][2] };
    const int largest = static_cast<int>(std::max_element(b.begin(), b.end()) - b.begin());
    double scalar;
    Vector q{};
    if (largest == 0) {
        scalar = 0.5 * std::sqrt(1.0 + trace);
        q = over({ c[1][2] - c[2][1], c[2][0] - c[0][2], c[0][1] - c[1][0] }, 4.0 * scalar);
    } else {
        const int i = largest - 1, j = (i + 1) % 3, m = (i + 2) % 3;
        const double root = 0.5 * std::sqrt(1.0 + 2.0 * c[i][i] - trace);
        q[i] = root;
        scalar = (c[j][m] - c[m][j]) / (4.0 * root);
        q[j] = (c[i][j] + c[j][i]) / (4.0 * root);
        q[m] = (c[m][i] + c[i][m]) / (4.0 * root);
    }
    if (scalar < 0.0) {
        scalar = -scalar;
        q = { -q[0], -q[1], -q[2] };
    }
    return over(q, 1.0 + scalar);
}

/// `engine/opnav.pointing_dcm_CN`: to the planet's centre, with x along the motion across it.
Matrix towardCentre(const Vector& r, const Vector& v)
{
    const Vector z = over(times(r, -1.0), norm(r));
    Vector x = cross(cross(r, v), r);
    if (norm(x) == 0.0) {
        Vector axis{};
        const auto least = std::min_element(z.begin(), z.end(), [](double a, double b) { return std::abs(a) < std::abs(b); });
        axis[static_cast<std::size_t>(least - z.begin())] = 1.0;
        x = cross(axis, z);
    }
    x = over(x, norm(x));
    return { x, cross(z, x), z };
}

} // namespace

std::vector<double> NoisyModule::normals(bool)
{
    return {};
}

double NoisyModule::normal()
{
    if (next_ == numbers_.size()) {
        numbers_ = normals(restart_);
        restart_ = false;
        next_ = 0;
    }
    return numbers_.at(next_++);
}

void NoisyModule::restartNoise()
{
    numbers_.clear();
    next_ = 0;
    restart_ = true;
}

void GnssReceiver::setAntenna(const std::vector<double>& direction)
{
    antenna_ = fromPython(direction);
}

void GnssReceiver::Reset(uint64_t)
{
    restartNoise();
    startLogs();
    next_.reset();
    position_ = velocity_ = kNowhere;
    valid_ = 0.0;
}

bool GnssReceiver::hasFix(const SCStatesMsgPayload& state) const
{
    const Vector r = vector(state.r_BN_N);
    const double radius = norm(r); // [m]
    if (maxAltitude >= 0.0 && radius - earthRadius > maxAltitude) {
        return false;
    }
    const Vector zenith = product(mrpToMatrix(vector(state.sigma_BN)), over(r, radius));
    return !antenna_ || dot(*antenna_, zenith) >= std::cos(maxZenithAngle);
}

void GnssReceiver::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    if (!next_ || t >= *next_ - 1e-9) {
        next_ = t + interval;
        const SCStatesMsgPayload state = scStateInMsg();
        const bool fix = hasFix(state);
        valid_ = fix ? 1.0 : 0.0;
        position_ = fix ? plus(vector(state.r_BN_N), times(normalArray<3>(), positionNoise)) : kNowhere;
        velocity_ = fix ? plus(vector(state.v_BN_N), times(normalArray<3>(), velocityNoise)) : kNowhere;
    }
    if (due(t)) {
        record("tLog", t);
        recordAll("positionLog", position_);
        recordAll("velocityLog", velocity_);
        record("validLog", valid_);
    }
}

void FineSunSensor::setAxes(const std::vector<double>& axes)
{
    axes_ = matrixFromPython(axes);
}

void FineSunSensor::Reset(uint64_t)
{
    restartNoise();
    startLogs();
}

void FineSunSensor::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    if (!due(t)) {
        return;
    }
    const SCStatesMsgPayload state = scStateInMsg();
    Vector sun = product(mrpToMatrix(vector(state.sigma_BN)),
                         minus(vector(sunInMsg().PositionVector), vector(state.r_BN_N))); // [m]
    sun = over(sun, norm(sun));
    const double along = dot(sun, axes_[2]);
    const std::array<double, 2> noises = normalArray<2>(); // drawn each time: a steady sequence
    const bool sees = isLit(sunEclipseInMsg, umbra) && angleOf(along) <= halfFieldOfView;
    record("tLog", t);
    for (std::size_t i = 0; i < 2; ++i) {
        record("angleLog", sees ? rounded(std::atan2(dot(sun, axes_[i]), along) + noises[i] * noise, step) : kNone);
    }
    record("validLog", sees ? 1.0 : 0.0);
}

void BlindedNavigation::addTracker(const std::vector<double>& boresight, const std::vector<double>& exclusions,
                                   double atmosphere)
{
    trackers_.push_back({ fromPython(boresight), exclusions.at(0), exclusions.at(1), exclusions.at(2), atmosphere });
}

void BlindedNavigation::Reset(uint64_t CurrentSimNanos)
{
    restartNoise();
    startLogs();
    since_.reset();
    axis_ = { 1.0, 0.0, 0.0 };
    send(attOutMsg, NavAttMsgPayload{}, CurrentSimNanos);
}

bool BlindedNavigation::allBlinded(const SCStatesMsgPayload& state)
{
    const Vector r = vector(state.r_BN_N);
    const Matrix dcm = mrpToMatrix(vector(state.sigma_BN));
    const auto seen = [&](ReadFunctor<SpicePlanetStateMsgPayload>& body) {
        return body.isLinked() ? std::optional<Vector>(product(dcm, minus(vector(body().PositionVector), r)))
                               : std::nullopt;
    };
    const std::optional<Vector> sun = seen(sunInMsg), moon = seen(moonInMsg);
    const Vector central = product(dcm, times(r, -1.0)); // the run's centre is the central body
    const bool lit = isLit(sunEclipseInMsg, umbra);
    return !trackers_.empty() && std::all_of(trackers_.begin(), trackers_.end(), [&](const Tracker& one) {
        return (one.sun >= 0.0 && sun && lit && within(one.boresight, *sun, one.sun, sunRadius))
               || (one.central >= 0.0 && within(one.boresight, central, one.central, centralRadiusM + one.atmosphere))
               || (one.moon >= 0.0 && moon && within(one.boresight, *moon, one.moon, moonRadius));
    });
}

void BlindedNavigation::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    NavAttMsgPayload out = navAttInMsg();
    const bool blinded = allBlinded(scStateInMsg());
    if (!blinded) {
        since_.reset();
    } else if (!since_) {
        since_ = t;
        const Vector drawn = normalArray<3>();
        const double size = norm(drawn);
        axis_ = size > 0.0 ? over(drawn, size) : Vector{ 1.0, 0.0, 0.0 };
    }
    const double angle = blinded ? driftRadS * (t - *since_) : 0.0; // [rad]
    if (angle > 0.0) {
        const Vector error = times(axis_, std::tan(angle / 4.0)); // the estimated frame from the navigated one
        const Vector sigma = mrpAfter(vector(out.sigma_BN), error);
        const Vector sun = product(mrpToMatrix(error), vector(out.vehSunPntBdy));
        std::copy(sigma.begin(), sigma.end(), out.sigma_BN);
        std::copy(sun.begin(), sun.end(), out.vehSunPntBdy);
    }
    send(attOutMsg, out, CurrentSimNanos);
    if (due(t)) {
        record("tLog", t);
        record("blindedLog", blinded ? 1.0 : 0.0);
        record("driftLog", angle);
    }
}

void DiskCamera::setMount(const std::vector<double>& sigma)
{
    sigma_ = fromPython(sigma);
    mount_ = attitudeMatrix(sigma_);
}

void DiskCamera::writeCamera(uint64_t now)
{
    CameraConfigMsgPayload payload{};
    payload.cameraID = 1;
    payload.isOn = 1;
    payload.fieldOfView = fovRad;
    payload.resolution[0] = width;
    payload.resolution[1] = height;
    std::copy(sigma_.begin(), sigma_.end(), payload.sigma_CB);
    payload.renderRate = static_cast<uint64_t>(imageNanos);
    send(cameraConfigOutMsg, payload, now);
}

void DiskCamera::Reset(uint64_t CurrentSimNanos)
{
    writeCamera(CurrentSimNanos);
}

/// `engine/opnav.project_body`.
DiskCamera::Disk DiskCamera::project(const Vector& r, const Matrix& attitude) const
{
    const double distance = norm(r); // [m]
    if (distance <= bodyRadiusM) {
        return { Inside, kNone, kNone, kNone };
    }
    const Vector body = product(attitude, times(r, -1.0)); // [m]
    if (body[2] <= 0.0) {
        return { Behind, kNone, kNone, kNone };
    }
    const double x = 2.0 * std::tan(fovRad * width / height / 2.0) / width; // of a pixel at the distance 1
    const double y = 2.0 * std::tan(fovRad / 2.0) / height;
    Disk disk;
    disk.pixel = body[0] / body[2] / x + width / 2.0 - 0.5;
    disk.line = body[1] / body[2] / y + height / 2.0 - 0.5;
    disk.radius = std::tan(std::asin(bodyRadiusM / distance)) / x;
    if (disk.radius < minRadius) {
        disk.state = TooSmall;
    } else if (disk.pixel - disk.radius < -0.5 || disk.pixel + disk.radius > width - 0.5
               || disk.line - disk.radius < -0.5 || disk.line + disk.radius > height - 0.5) {
        disk.state = OffImage;
    }
    return disk;
}

void DiskCamera::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const SCStatesMsgPayload state = scStateInMsg();
    const Vector r = vector(state.r_BN_N), v = vector(state.v_BN_N); // [m], [m/s]
    Vector sigma = vector(state.sigma_BN);
    Matrix attitude;
    if (idealPointing) {
        attitude = towardCentre(r, v);
        sigma = attitudeParameters(product(transposed(mount_), attitude));
    } else {
        attitude = product(mount_, attitudeMatrix(sigma));
    }
    Disk disk = project(r, attitude);
    double phase = kNone; // [rad]
    const bool inView = disk.state == Valid;
    if (sunStateInMsg.isLinked()) {
        const Vector sun = vector(sunStateInMsg().PositionVector);
        phase = angleOf(dot(r, sun) / (norm(r) * norm(sun)));
        if (inView && phase > maxPhaseRad) {
            disk.state = NightSide;
        }
    }
    if (inView) { // the noise is drawn on the night side too
        if (centreNoise > 0.0) {
            disk.pixel += centreNoise * normal();
            disk.line += centreNoise * normal();
        }
        disk.radius = std::max(disk.radius + (radiusNoise > 0.0 ? radiusNoise * normal() : 0.0), 1e-6);
    }
    const bool valid = disk.state == Valid;

    OpNavCirclesMsgPayload circles{};
    circles.timeTag = CurrentSimNanos;
    circles.cameraID = 1;
    circles.valid = valid ? 1 : 0;
    circles.planetIds[0] = bodyId;
    if (valid) {
        circles.circlesCenters[0] = disk.pixel;
        circles.circlesCenters[1] = disk.line;
        circles.circlesRadii[0] = disk.radius;
    }
    circles.uncertainty[0] = circles.uncertainty[4] = square(std::max(centreNoise, leastSigma)); // [px^2]
    circles.uncertainty[8] = square(std::max(radiusNoise, leastSigma));
    send(circlesOutMsg, circles, CurrentSimNanos);
    writeCamera(CurrentSimNanos);
    NavAttMsgPayload out{};
    out.timeTag = t;
    std::copy(sigma.begin(), sigma.end(), out.sigma_BN);
    send(attOutMsg, out, CurrentSimNanos);

    record("tLog", t);
    recordAll("truthPositionLog", r);
    recordAll("truthVelocityLog", v);
    recordAll("measurementLog", valid ? Vector{ disk.pixel, disk.line, disk.radius } : kNowhere);
    record("stateLog", disk.state);
    record("phaseAngleLog", phase);
}
