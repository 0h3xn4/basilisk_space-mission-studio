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
#include "recorders.h"

#include "numbers.hpp"
#include "products.hpp"

#include "simulation/dynamics/_GeneralModuleFiles/dynamicEffector.h"
#include "simulation/dynamics/_GeneralModuleFiles/dynamicObject.h"

#include <cmath>

using namespace sms::steps;

void StateRecorder::Reset(uint64_t)
{
    startLogs();
}

void StateRecorder::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    if (!due(t)) {
        return;
    }
    record("tLog", t);
    for (const std::string& name : names_) {
        record(name.c_str(), spacecraft_->dynManager.getStateObject(name)->getState()(0, 0));
    }
}

void DisturbanceTorques::setBody(const std::vector<double>& inertia, const std::vector<double>& centreOfMass,
                                 const std::vector<double>& dipole)
{
    inertia_ = matrixFromPython(inertia);
    centre_ = fromPython(centreOfMass);
    dipole_ = fromPython(dipole);
}

void DisturbanceTorques::UpdateState(uint64_t CurrentSimNanos)
{
    const double t = seconds(CurrentSimNanos);
    if (!due(t)) {
        return;
    }
    const SCStatesMsgPayload state = stateInMsg();
    const Matrix dcm = mrpToMatrix(vector(state.sigma_BN));
    for (std::size_t i = 0; i < sources_.size(); ++i) {
        auto& forceInMsg = i == 0 ? airForceInMsg : sunlightForceInMsg;
        auto& torqueInMsg = i == 0 ? airTorqueInMsg : sunlightTorqueInMsg;
        const Source& source = sources_[i];
        Vector force{}, torque{}; // [N], [N*m]
        if (source.effector != nullptr) {
            force = vector(source.effector->forceExternal_B.data());
            torque = vector(source.effector->torqueExternalPntB_B.data());
        } else if (forceInMsg.isLinked()) {
            force = vector(forceInMsg().forceRequestBody);
            torque = vector(torqueInMsg().torqueRequestBody);
        }
        recordAll(source.forceLog, force);
        recordAll(source.torqueLog, minus(torque, cross(centre_, force)));
    }
    Vector r = vector(state.r_BN_N); // [m]
    if (planetInMsg.isLinked()) {
        r = minus(r, vector(planetInMsg().PositionVector));
    }
    const Vector place = product(dcm, r); // [m] in the body's axes
    recordAll("gravity_gradient", times(cross(place, product(inertia_, place)), 3.0 * mu / std::pow(norm(place), 5.0)));
    const Vector field = fieldInMsg.isLinked() ? product(dcm, vector(fieldInMsg().magField_N)) : Vector{}; // [T]
    recordAll("fieldLog", field);
    recordAll("magnetic", cross(dipole_, field));
    record("tLog", t);
}
