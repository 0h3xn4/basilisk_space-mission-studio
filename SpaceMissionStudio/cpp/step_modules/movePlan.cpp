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
#include "movePlan.h"

#include <stdexcept>

namespace {

double& position(HingedRigidBodyMsgPayload& payload)
{
    return payload.theta;
}

double& position(LinearTranslationRigidBodyMsgPayload& payload)
{
    return payload.rho;
}

} // namespace

template <typename Payload> MovePlan<Payload>::~MovePlan()
{
    for (std::size_t i = 0; i < joints_.size(); ++i) {
        delete targetOutMsgs[i];
        delete latchOutMsgs[i];
        delete cellsOutMsgs[i];
    }
}

template <typename Payload>
void MovePlan<Payload>::addJoint(const std::vector<double>& starts, const std::vector<double>& targets, double start)
{
    if (joints_.size() == MAX_EFF_CNT) {
        throw std::length_error("a chain has more joints than Basilisk's message for them");
    }
    joints_.push_back({ starts, targets, start });
    targetOutMsgs.push_back(new Message<Payload>);
    latchOutMsgs.push_back(new Message<Payload>);
    cellsOutMsgs.push_back(new Message<DeviceStatusMsgPayload>);
    jointInMsgs.emplace_back();
}

template <typename Payload>
void MovePlan<Payload>::setJoint(int joint, bool held, bool covers, bool latches, double way, double reach)
{
    Joint& one = joints_.at(static_cast<std::size_t>(joint));
    one.heldFirst = one.held = held;
    one.covers = covers;
    one.latches = latches;
    one.way = way;
    one.reach = reach;
}

template <typename Payload> void MovePlan<Payload>::prepare(int, int) {}

template <typename Payload> void MovePlan<Payload>::hold(int) {}

template <typename Payload> void MovePlan<Payload>::write(Message<Payload>& message, double value, uint64_t now)
{
    Payload payload{};
    position(payload) = value;
    message.write(&payload, moduleID, now);
}

template <typename Payload> void MovePlan<Payload>::writeFlags(uint64_t now)
{
    ArrayEffectorLockMsgPayload held{};
    ArrayEffectorLockMsgPayload latched{};
    for (std::size_t i = 0; i < joints_.size(); ++i) {
        held.effectorLockFlag[i] = joints_[i].held ? 1 : 0;
        latched.effectorLockFlag[i] = joints_[i].latched ? 1 : 0;
    }
    lockOutMsg.write(&held, moduleID, now);
    latchedOutMsg.write(&latched, moduleID, now);
    for (std::size_t i = 0; i < joints_.size(); ++i) {
        DeviceStatusMsgPayload lit{};
        lit.deviceStatus = !joints_[i].covers || joints_[i].next > 0 ? deviceState::On : deviceState::Off;
        cellsOutMsgs[i]->write(&lit, moduleID, now);
    }
}

template <typename Payload> void MovePlan<Payload>::Reset(uint64_t CurrentSimNanos)
{
    for (std::size_t i = 0; i < joints_.size(); ++i) {
        joints_[i].next = 0;
        joints_[i].held = joints_[i].heldFirst;
        joints_[i].latched = false;
        write(*targetOutMsgs[i], joints_[i].start, CurrentSimNanos);
        write(*latchOutMsgs[i], joints_[i].start, CurrentSimNanos);
    }
    writeFlags(CurrentSimNanos);
}

template <typename Payload> void MovePlan<Payload>::UpdateState(uint64_t CurrentSimNanos)
{
    for (std::size_t i = 0; i < joints_.size(); ++i) {
        Joint& joint = joints_[i];
        if (joint.next < joint.starts.size() && static_cast<double>(CurrentSimNanos) >= joint.starts[joint.next]) {
            prepare(static_cast<int>(i), static_cast<int>(joint.next));
            write(*targetOutMsgs[i], joint.targets[joint.next], CurrentSimNanos);
            ++joint.next;
            joint.held = false;
        } else if (joint.next > 0 && joint.latches && !joint.latched) {
            Payload state = jointInMsgs[i]();
            if ((joint.targets[0] - position(state)) * joint.way > joint.reach) {
                continue;
            }
            write(*latchOutMsgs[i], position(state), CurrentSimNanos); // held where it is: that adds no energy
            hold(static_cast<int>(i));
            joint.latched = true;
        }
    }
    writeFlags(CurrentSimNanos);
}

template class MovePlan<HingedRigidBodyMsgPayload>;
template class MovePlan<LinearTranslationRigidBodyMsgPayload>;
