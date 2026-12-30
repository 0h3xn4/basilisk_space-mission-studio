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
#include "landmarks.h"

#include "numbers.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

using namespace sms::steps;

namespace {

Eigen::Vector3d three(const std::vector<double>& from, std::size_t first)
{
    return { from.at(first), from.at(first + 1), from.at(first + 2) };
}

/// The middle of the pixel that the camera rounds away from zero to.
double middle(double pixel)
{
    return pixel - 0.5 * static_cast<double>((pixel > 0.0) - (pixel < 0.0));
}

} // namespace

void CameraStates::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    const SCStatesMsgPayload state = scStateInMsg();
    const Vector r = vector(state.r_BN_N), v = vector(state.v_BN_N); // [m], [m/s]
    const Vector fromSun = times(vector(sunStateInMsg().PositionVector), -1.0);
    Vector sigma = vector(state.sigma_BN);
    if (idealPointing) {
        const Vector z = over(times(r, -1.0), norm(r));
        Vector x = cross(cross(r, v), times(z, -1.0));
        x = over(x, norm(x));
        sigma = matrixToMrp(product(transposed(mount_), Matrix{ x, cross(z, x), z }));
    }
    EphemerisMsgPayload body{};
    const Vector turned = matrixToMrp(matrix(bodyStateInMsg().J20002Pfix));
    std::copy(fromSun.begin(), fromSun.end(), body.r_BdyZero_N);
    std::copy(turned.begin(), turned.end(), body.sigma_BN);
    body.timeTag = t;
    send(ephemerisOutMsg, body, CurrentSimNanos);
    SCStatesMsgPayload spacecraft{};
    const Vector place = plus(r, fromSun);
    std::copy(place.begin(), place.end(), spacecraft.r_BN_N);
    std::copy(v.begin(), v.end(), spacecraft.v_BN_N);
    std::copy(sigma.begin(), sigma.end(), spacecraft.sigma_BN);
    send(scStateOutMsg, spacecraft, CurrentSimNanos);
    record("tLog", t);
    recordAll("truthPositionLog", r);
    recordAll("truthVelocityLog", v);
}

void LandmarkKalman::setEdges(const std::vector<double>& starts, const std::vector<double>& ends,
                              const std::vector<double>& dyads)
{
    edges_.clear();
    for (std::size_t i = 0; 3 * i < starts.size(); ++i) {
        const Eigen::Vector3d start = three(starts, 3 * i), end = three(ends, 3 * i);
        edges_.push_back({ start, end, Eigen::Map<const Square3>(&dyads.at(9 * i)), (end - start).norm() });
    }
}

void LandmarkKalman::setFacets(const std::vector<double>& corners, const std::vector<double>& normals)
{
    facets_.clear();
    for (std::size_t i = 0; 9 * i < corners.size(); ++i) {
        facets_.push_back({ three(corners, 9 * i), three(corners, 9 * i + 3), three(corners, 9 * i + 6),
                            three(normals, 3 * i) });
    }
}

void LandmarkKalman::setLandmarks(const std::vector<double>& positions)
{
    landmarks_.clear();
    for (std::size_t i = 0; i < positions.size(); i += 3) {
        landmarks_.push_back(three(positions, i));
    }
}

void LandmarkKalman::setState(const std::vector<double>& state, const std::vector<double>& covariance)
{
    state_ = Eigen::Map<const State>(&state.at(0));
    covariance_ = Eigen::Map<const Square>(&covariance.at(0));
}

/// Equations 16 and 17 of the paper.
void LandmarkKalman::gravity(const Eigen::Vector3d& point, Eigen::Vector3d& acceleration, Square3& gradient) const
{
    Eigen::Vector3d fromEdges = Eigen::Vector3d::Zero(), fromFacets = Eigen::Vector3d::Zero();
    Square3 edgeSum = Square3::Zero(), facetSum = Square3::Zero();
    for (const Edge& edge : edges_) {
        const Eigen::Vector3d toStart = edge.start - point;
        const double sides = toStart.norm() + (edge.end - point).norm();
        const double wire = std::log((sides + edge.length) / (sides - edge.length));
        fromEdges += edge.dyad * toStart * wire;
        edgeSum += edge.dyad * wire;
    }
    for (const Facet& facet : facets_) {
        const Eigen::Vector3d a = facet.a - point, b = facet.b - point, c = facet.c - point;
        const double p = a.norm(), q = b.norm(), r = c.norm();
        const double solidAngle =
          2.0 * std::atan2(a.dot(b.cross(c)), p * q * r + p * b.dot(c) + q * c.dot(a) + r * a.dot(b));
        fromFacets += facet.normal * (facet.normal.dot(a) * solidAngle);
        facetSum += facet.normal * facet.normal.transpose() * solidAngle;
    }
    acceleration = density * (fromFacets - fromEdges);
    gradient = density * (edgeSum - facetSum);
}

LandmarkKalman::Rates LandmarkKalman::rates(const State& state, const Square& transition,
                                            const Square3& attitude) const
{
    Eigen::Vector3d acceleration;
    Square3 gradient;
    gravity(attitude * state.head<3>(), acceleration, gradient);
    Rates out;
    out.state << state.tail<3>(), attitude.transpose() * acceleration;
    out.transition.topRows<3>() = transition.bottomRows<3>();
    out.transition.bottomRows<3>() = attitude.transpose() * gradient * attitude * transition.topRows<3>();
    return out;
}

/// Runge and Kutta's method of the fourth order, with the body's turn.
void LandmarkKalman::propagate(double duration, const Square3& attitude)
{
    if (duration <= 0.0) {
        return;
    }
    const int steps = std::max(1, static_cast<int>(std::ceil(duration / longestStep)));
    const double h = duration / steps;
    const auto turned = [&](double t) -> Square3 {
        const double c = std::cos(spin * t), s = std::sin(spin * t);
        Square3 turn;
        turn << c, s, 0.0, -s, c, 0.0, 0.0, 0.0, 1.0;
        return turn * attitude;
    };
    State x = state_;
    Square phi = Square::Identity();
    for (int k = 0; k < steps; ++k) {
        const double start = k * h;
        const Square3 half = turned(start + 0.5 * h);
        const Rates a = rates(x, phi, turned(start));
        const Rates b = rates(x + 0.5 * h * a.state, phi + 0.5 * h * a.transition, half);
        const Rates c = rates(x + 0.5 * h * b.state, phi + 0.5 * h * b.transition, half);
        const Rates d = rates(x + h * c.state, phi + h * c.transition, turned(start + h));
        x += h / 6.0 * (a.state + 2.0 * b.state + 2.0 * c.state + d.state);
        phi += h / 6.0 * (a.transition + 2.0 * b.transition + 2.0 * c.transition + d.transition);
    }
    Square noise = Square::Zero();
    noise.topLeftCorner<3, 3>().diagonal().setConstant(processNoise * duration * duration * duration / 3.0);
    noise.topRightCorner<3, 3>().diagonal().setConstant(processNoise * duration * duration / 2.0);
    noise.bottomLeftCorner<3, 3>().diagonal().setConstant(processNoise * duration * duration / 2.0);
    noise.bottomRightCorner<3, 3>().diagonal().setConstant(processNoise * duration);
    state_ = x;
    const Square next = phi * covariance_ * phi.transpose() + noise;
    covariance_ = 0.5 * (next + next.transpose());
}

void LandmarkKalman::update(const Square3& body, const Square3& camera)
{
    std::vector<std::size_t> seen;
    std::vector<double> pixels;
    for (std::size_t i = 0; i < landmarkInMsgs.size(); ++i) {
        const LandmarkMsgPayload landmark = landmarkInMsgs[i]();
        if (landmark.isVisible != 0) {
            seen.push_back(i);
            pixels.insert(pixels.end(), { static_cast<double>(landmark.pL[0]), static_cast<double>(landmark.pL[1]) });
        }
    }
    record("seenLog", static_cast<double>(seen.size()));
    if (seen.empty()) {
        record("residualLog", std::numeric_limits<double>::quiet_NaN());
        return;
    }
    if (pixelNoise > 0.0) {
        for (double& pixel : pixels) {
            pixel += pixelNoise * normal();
        }
    }
    const Eigen::Index rows = static_cast<Eigen::Index>(pixels.size());
    Eigen::VectorXd residual(rows);
    Eigen::Matrix<double, Eigen::Dynamic, 6> h = Eigen::Matrix<double, Eigen::Dynamic, 6>::Zero(rows, 6);
    for (Eigen::Index i = 0; i < rows; i += 2) {
        const std::size_t one = static_cast<std::size_t>(i);
        const Eigen::Vector3d d = camera * (body.transpose() * landmarks_[seen[one / 2]] - state_.head<3>()); // [m]
        residual[i] = middle(pixels[one]) - focalLength * d[0] / d[2];
        residual[i + 1] = middle(pixels[one + 1]) - focalLength * d[1] / d[2];
        Eigen::Matrix<double, 2, 3> slope;
        slope << 1.0 / d[2], 0.0, -d[0] / (d[2] * d[2]), 0.0, 1.0 / d[2], -d[1] / (d[2] * d[2]);
        h.block<2, 3>(i, 0) = -focalLength * slope * camera;
    }
    record("residualLog", std::sqrt(residual.squaredNorm() / static_cast<double>(rows)));
    const Eigen::MatrixXd crossed = h * covariance_;
    Eigen::MatrixXd s = crossed * h.transpose();
    s.diagonal().array() += pixelVariance;
    const Eigen::MatrixXd gain = s.partialPivLu().solve(crossed).transpose();
    state_ += gain * residual;
    const Square joseph = Square::Identity() - gain * h;
    const Square next = joseph * covariance_ * joseph.transpose() + gain * gain.transpose() * pixelVariance;
    covariance_ = 0.5 * (next + next.transpose());
}

void LandmarkKalman::Reset(uint64_t)
{
    last_.reset();
}

void LandmarkKalman::UpdateState(uint64_t CurrentSimNanos)
{
    const SpicePlanetStateMsgPayload planet = bodyStateInMsg();
    const Square3 body = Eigen::Map<const Square3>(&planet.J20002Pfix[0][0]);
    if (last_) {
        propagate(seconds(CurrentSimNanos - *last_), lastAttitude_);
    }
    last_ = CurrentSimNanos;
    lastAttitude_ = body;
    const Matrix camera = product(mount_, mrpToMatrix(vector(attitudeInMsg().sigma_BN)));
    update(body, Eigen::Map<const Square3>(&camera[0][0]));
    record("tLog", seconds(CurrentSimNanos));
    recordAll("estimateLog", std::vector<double>(state_.data(), state_.data() + 6));
    std::vector<double> sigma;
    for (Eigen::Index i = 0; i < 6; ++i) {
        sigma.push_back(std::sqrt(std::max(covariance_(i, i), 0.0)));
    }
    recordAll("sigmaLog", sigma);
}
