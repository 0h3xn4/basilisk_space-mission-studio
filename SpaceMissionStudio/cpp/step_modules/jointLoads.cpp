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
#include "jointLoads.h"

using namespace sms::steps;

void JointLoads::addSegment(double mass, const double inertia[3][3], const double point[3], const double origin[3])
{
    segments_.push_back({ mass, { vector(inertia[0]), vector(inertia[1]), vector(inertia[2]) }, vector(point),
                          vector(origin) });
    segmentInMsgs.emplace_back();
}

void JointLoads::addPort(int segment)
{
    ports_.push_back(segment);
    gripInMsgs.emplace_back();
    joinedInMsgs.emplace_back();
}

void JointLoads::Reset(uint64_t)
{
    times_.clear();
    forces_.clear();
    torques_.clear();
    before_.reset();
    last_.reset();
}

JointLoads::State JointLoads::read(uint64_t now)
{
    const SCStatesMsgPayload body = scInMsg();
    State state{ now, vector(body.v_CN_N), vector(body.TotalAccumDV_CN_N), {}, {} };
    for (std::size_t k = 0; k < segments_.size(); ++k) {
        const SCStatesMsgPayload part = segmentInMsgs[k]();
        const Matrix turn = mrpToMatrix(vector(part.sigma_BN));
        state.parts.push_back({ turn, minus(vector(part.r_BN_N), vector(body.r_CN_N)), vector(part.v_BN_N),
                                transposedProduct(turn, product(segments_[k].inertia, vector(part.omega_BN_B))) });
    }
    for (std::size_t k = 0; k < ports_.size(); ++k) {
        Grip grip; // nothing while the port is open
        if (joinedInMsgs[k]().deviceStatus != 0) {
            const ConstDynEffectorMsgPayload port = gripInMsgs[k](); // Fc_N is the force on the other spacecraft
            grip.force = { -port.Fc_N[0], -port.Fc_N[1], -port.Fc_N[2] };
            grip.torque = transposedProduct(state.parts[ports_[k]].turn, vector(port.L1_B1));
        }
        state.grips.push_back(grip);
    }
    return state;
}

void JointLoads::load(const State& before, const State& after, std::vector<double>& forces,
                      std::vector<double>& torques) const
{
    struct Load {
        Vector place, force, torque;
        int segment;
    };
    const double dt = static_cast<double>(after.now - before.now) * 1.0e-9; // [s]
    const Vector gravity = minus(minus(after.speed, before.speed), minus(after.pushed, before.pushed));
    const int count = static_cast<int>(segments_.size());
    const auto middle = [&](int k, const Vector& offset) {
        const Part& one = before.parts[k];
        const Part& two = after.parts[k];
        return over(plus(plus(plus(one.center, transposedProduct(one.turn, offset)), two.center),
                         transposedProduct(two.turn, offset)), 2.0);
    };
    std::vector<Load> loads;
    for (std::size_t k = 0; k < ports_.size(); ++k) {
        const Vector force = plus(before.grips[k].force, after.grips[k].force);
        const Vector torque = plus(before.grips[k].torque, after.grips[k].torque);
        loads.push_back({ middle(ports_[k], segments_[ports_[k]].origin), over(times(force, -1.0), 2.0),
                          over(times(torque, -1.0), 2.0), ports_[k] });
    }
    for (int k = 0; k < count; ++k) {
        const Vector change = minus(minus(after.parts[k].speed, before.parts[k].speed), gravity);
        loads.push_back({ middle(k, {}), over(times(change, segments_[k].mass), dt),
                          over(minus(after.parts[k].spin, before.parts[k].spin), dt), k });
    }
    for (int joint = 0; joint < count; ++joint) {
        const Vector about = middle(joint, segments_[joint].point);
        Vector force{}, torque{};
        for (const Load& load : loads) {
            if (load.segment >= joint) {
                force = plus(force, load.force);
                torque = plus(torque, plus(cross(minus(load.place, about), load.force), load.torque));
            }
        }
        Matrix turn;
        for (int i = 0; i < 3; ++i) {
            turn[i] = over(plus(before.parts[joint].turn[i], after.parts[joint].turn[i]), 2.0);
        }
        const Vector ownForce = product(turn, force);
        const Vector ownTorque = product(turn, torque);
        forces.insert(forces.end(), ownForce.begin(), ownForce.end());
        torques.insert(torques.end(), ownTorque.begin(), ownTorque.end());
    }
}

void JointLoads::keep(uint64_t now, const std::vector<double>& forces, const std::vector<double>& torques)
{
    times_.push_back(static_cast<double>(now) * 1.0e-9);
    forces_.insert(forces_.end(), forces.begin(), forces.end());
    torques_.insert(torques_.end(), torques.begin(), torques.end());
}

bool JointLoads::due(uint64_t now) const
{
    return static_cast<double>(now) >= (times_.back() + logInterval - 1.0e-6) * 1.0e9;
}

void JointLoads::UpdateState(uint64_t CurrentSimNanos)
{
    const uint64_t step = last_ ? CurrentSimNanos - *last_ : 0; // [ns]
    last_ = CurrentSimNanos;
    if (before_ && (times_.empty() || due(CurrentSimNanos))) {
        State state = read(CurrentSimNanos);
        std::vector<double> forces, torques;
        load(*before_, state, forces, torques);
        if (times_.empty()) { // the first record has the loads of the first step
            keep(before_->now, forces, torques);
        }
        if (due(CurrentSimNanos)) {
            keep(CurrentSimNanos, forces, torques);
        }
        before_ = std::move(state);
    }
    if (times_.empty() || due(CurrentSimNanos + step)) { // the next step ends at a record time
        if (!before_ || before_->now != CurrentSimNanos) {
            before_ = read(CurrentSimNanos);
        }
    }
}
