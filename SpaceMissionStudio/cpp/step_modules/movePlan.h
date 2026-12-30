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
/// The moves of the joints of an arm or a boom: `engine/arms.py` says when a
/// joint moves, is held and latches (decisions MB-13 to MB-24).

#pragma once

#include "architecture/_GeneralModuleFiles/sys_model.h"
#include "architecture/messaging/messaging.h"
#include "architecture/msgPayloadDefC/ArrayEffectorLockMsgPayload.h"
#include "architecture/msgPayloadDefC/DeviceStatusMsgPayload.h"
#include "architecture/msgPayloadDefC/HingedRigidBodyMsgPayload.h"
#include "architecture/msgPayloadDefC/LinearTranslationRigidBodyMsgPayload.h"

#include <cstdint>
#include <vector>

/// @brief The moves of one chain. The two events that change other modules are
/// calls to Python (a SWIG director): no other step runs Python.
/// @tparam Payload the position of a joint, an angle or a way
template <typename Payload> class MovePlan : public SysModel {
  public:
    MovePlan() = default;
    ~MovePlan() override;

    /// @brief Adds the next joint, from the body outward.
    /// @param starts of its moves, in ns
    /// @param targets of its moves, in rad or m
    /// @param start its position at the start of the run, in rad or m
    void addJoint(const std::vector<double>& starts, const std::vector<double>& targets, double start);

    /// @brief How a joint waits and ends.
    /// @param joint which one
    /// @param held until its first move
    /// @param covers its segment's cells until then
    /// @param latches at the target of its first move
    /// @param way of that move, 1 or -1
    /// @param reach within which it latches, in rad or m
    void setJoint(int joint, bool held, bool covers, bool latches, double way, double reach);

    /// @brief Prepares the profiler of a joint, called at the start of a move.
    /// @param joint which one
    /// @param move which one of its moves
    virtual void prepare(int joint, int move);

    /// @brief Holds a joint where it latched, called once for it.
    /// @param joint which one
    virtual void hold(int joint);

    /// @brief Every joint at its start.
    /// @param CurrentSimNanos the time in ns
    void Reset(uint64_t CurrentSimNanos) override;

    /// @brief Starts the moves that are due, and latches.
    /// @param CurrentSimNanos the time in ns
    void UpdateState(uint64_t CurrentSimNanos) override;

    std::vector<Message<Payload>*> targetOutMsgs;               //!< each joint's target
    std::vector<Message<Payload>*> latchOutMsgs;                //!< where each joint latched
    std::vector<ReadFunctor<Payload>> jointInMsgs;              //!< each joint's position, linked where one latches
    std::vector<Message<DeviceStatusMsgPayload>*> cellsOutMsgs; //!< whether each segment's cells are uncovered
    Message<ArrayEffectorLockMsgPayload> lockOutMsg;            //!< the joints held for their move
    Message<ArrayEffectorLockMsgPayload> latchedOutMsg;         //!< the joints that have latched

#ifndef SWIG
  private:
    struct Joint {
        std::vector<double> starts, targets;
        double start;
        bool heldFirst = false, covers = false, latches = false;
        double way = 1.0, reach = 0.0;
        std::size_t next = 0;
        bool held = false, latched = false;
    };

    void write(Message<Payload>& message, double position, uint64_t now);
    void writeFlags(uint64_t now);

    std::vector<Joint> joints_;
#endif
};
