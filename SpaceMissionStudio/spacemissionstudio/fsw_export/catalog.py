#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#

"""The Basilisk C flight-software modules the export can package.

Each entry names a module as ``engine.fsw`` builds it (the Python module
under ``Basilisk.fswAlgorithms``), where its sources sit in the Basilisk
tree, its configuration struct and the suffix of its ``SelfInit_``,
``Reset_`` and ``Update_`` functions (``tamComm``'s are
``tamProcessTelem``). These are read from the sources of
:data:`BASILISK_REVISION`, the revision the pinned Basilisk 2.13.0 wheel
records in ``Basilisk/_buildInfoData.py``.

Pure data: no Basilisk import, so the vendoring script, the generator and
the tests can all use it.
"""

from __future__ import annotations

from dataclasses import dataclass

BASILISK_VERSION = "2.13.0"
BASILISK_REVISION = "c6470606cb74641eeec80c9bd4dae344cdaa9fd6"  # the v2.13.0 tag


@dataclass(frozen=True)
class CModule:
    """One exportable C module."""

    python_name: str  # Basilisk.fswAlgorithms.<python_name>
    source_dir: str  # relative to the Basilisk tree's src/
    file_stem: str  # <file_stem>.c / <file_stem>.h in source_dir
    config_struct: str
    function_suffix: str

    @property
    def header(self) -> str:
        return f"{self.source_dir}/{self.file_stem}.h"

    @property
    def source(self) -> str:
        return f"{self.source_dir}/{self.file_stem}.c"


_MODULES = (
    CModule("inertial3D", "fswAlgorithms/attGuidance/inertial3D", "inertial3D", "inertial3DConfig", "inertial3D"),
    CModule("hillPoint", "fswAlgorithms/attGuidance/hillPoint", "hillPoint", "hillPointConfig", "hillPoint"),
    CModule("velocityPoint", "fswAlgorithms/attGuidance/velocityPoint", "velocityPoint", "velocityPointConfig",
            "velocityPoint"),
    CModule("sunSafePoint", "fswAlgorithms/attGuidance/sunSafePoint", "sunSafePoint", "sunSafePointConfig",
            "sunSafePoint"),
    CModule("locationPointing", "fswAlgorithms/attGuidance/locationPointing", "locationPointing",
            "locationPointingConfig", "locationPointing"),
    CModule("attTrackingError", "fswAlgorithms/attGuidance/attTrackingError", "attTrackingError",
            "attTrackingErrorConfig", "attTrackingError"),
    CModule("mrpFeedback", "fswAlgorithms/attControl/mrpFeedback", "mrpFeedback", "mrpFeedbackConfig", "mrpFeedback"),
    CModule("rwMotorTorque", "fswAlgorithms/effectorInterfaces/rwMotorTorque", "rwMotorTorque", "rwMotorTorqueConfig",
            "rwMotorTorque"),
    CModule("cssWlsEst", "fswAlgorithms/attDetermination/CSSEst", "cssWlsEst", "CSSWLSConfig", "cssWlsEst"),
    CModule("tamComm", "fswAlgorithms/sensorInterfaces/TAMSensorData", "tamComm", "tamConfigData", "tamProcessTelem"),
    # The torque rods: the app's module, with the law and the names of Basilisk's mtbMomentumManagement (ROD-1).
    CModule("rodMomentumManagement", "app_modules", "rodMomentumManagement", "rodMomentumManagementConfig",
            "rodMomentumManagement"),
    CModule("thrForceMapping", "fswAlgorithms/effectorInterfaces/thrForceMapping", "thrForceMapping",
            "thrForceMappingConfig", "thrForceMapping"),
    CModule("thrFiringSchmitt", "fswAlgorithms/effectorInterfaces/thrFiringSchmitt", "thrFiringSchmitt",
            "thrFiringSchmittConfig", "thrFiringSchmitt"),
    CModule("thrMomentumManagement", "fswAlgorithms/attControl/thrMomentumManagement", "thrMomentumManagement",
            "thrMomentumManagementConfig", "thrMomentumManagement"),
    CModule("thrMomentumDumping", "fswAlgorithms/effectorInterfaces/thrMomentumDumping", "thrMomentumDumping",
            "thrMomentumDumpingConfig", "thrMomentumDumping"),
    # The modules a spacecraft's own chain can have (schema.flight_software, slice SW-22).
    CModule("eulerRotation", "fswAlgorithms/attGuidance/eulerRotation", "eulerRotation", "eulerRotationConfig",
            "eulerRotation"),
    CModule("mrpRotation", "fswAlgorithms/attGuidance/mrpRotation", "mrpRotation", "mrpRotationConfig", "mrpRotation"),
    CModule("attRefCorrection", "fswAlgorithms/attGuidance/attRefCorrection", "attRefCorrection",
            "attRefCorrectionConfig", "attRefCorrection"),
    CModule("mrpPD", "fswAlgorithms/attControl/mrpPD", "mrpPD", "MrpPDConfig", "mrpPD"),
    CModule("mrpSteering", "fswAlgorithms/attControl/mrpSteering", "mrpSteering", "mrpSteeringConfig", "mrpSteering"),
    CModule("prvSteering", "fswAlgorithms/attControl/prvSteering", "prvSteering", "PrvSteeringConfig", "prvSteering"),
    CModule("rateServoFullNonlinear", "fswAlgorithms/attControl/rateServoFullNonlinear", "rateServoFullNonlinear",
            "rateServoFullNonlinearConfig", "rateServoFullNonlinear"),
    CModule("lowPassFilterTorqueCommand", "fswAlgorithms/attControl/lowPassFilterTorqueCommand",
            "lowPassFilterTorqueCommand", "lowPassFilterTorqueCommandConfig", "lowPassFilterTorqueCommand"),
    # The user's own controller: the app's module, in the form of Basilisk's (decision CTL-7).
    CModule("designedController", "app_modules", "designedController", "designedControllerConfig",
            "designedController"),
    # The place of a control law that the user writes in C (:mod:`.own_law`, decision CTL-9). No chain has it.
    CModule("userController", "app_modules", "userController", "userControllerConfig", "userController"),
)

MODULES: dict[str, CModule] = {m.python_name: m for m in _MODULES}

#: Where the class of a module comes from: Basilisk, the app's extension
#: (``engine.controller_extension.PACKAGE``), or the app's own in Python.
_PACKAGES = ("Basilisk.fswAlgorithms", "_sms_native_controller")
_IN_PYTHON = {("spacemissionstudio.engine.rod_momentum", "rodMomentumManagement")}


def python_name(cls: type) -> str:
    """The flight software module that ``cls`` is, by the last part of its
    Python module's name (a key of :data:`MODULES` when it can be exported);
    "" for a class that is no flight software in C."""
    place, name = getattr(cls, "__module__", ""), getattr(cls, "__name__", "")
    package, _, last = place.rpartition(".")
    if (place, name) in _IN_PYTHON:
        return name
    return last if package in _PACKAGES else ""

# Files the generator needs besides the modules' include closures: the
# templates Basilisk's CMake fills in for the C message interface
# (architecture/messaging/cMsgCInterface/CMakeLists.txt), the message
# header they include, and Basilisk's licence. And the sensors' messages.
EXTRA_FILES = (
    "architecture/messaging/cMsgCInterface/msg_C.h.in",
    "architecture/messaging/cMsgCInterface/msg_C.cpp.in",
    "architecture/messaging/msgHeader.h",
    "architecture/utilities/bskLogging.h",
    "architecture/utilities/bsk_Print.h",
    # The messages of the sensors that only a program of the user's reads (capture.SENSOR_OUTPUTS).
    "architecture/msgPayloadDefC/CSSRawDataMsgPayload.h",
    "architecture/msgPayloadDefC/IMUSensorMsgPayload.h",
    "architecture/msgPayloadDefC/NavTransMsgPayload.h",
    "architecture/msgPayloadDefC/STSensorMsgPayload.h",
    "architecture/msgPayloadDefC/TAMSensorMsgPayload.h",
)
LICENSE_FILE = "LICENSE"  # at the top of the Basilisk tree

# Flight software the tool runs that is not one of the C modules above,
# and so is not exported (listed in the ICD). Keyed by the Python class or
# module that implements it.
NOT_EXPORTED = {
    "ModeManager": "pointing mode switch (engine.mode_manager)",
    "_CommsPointingArbitrator": "comms-pointing mode switch (engine.fsw)",
    "StationKeepingController": "station keeping (engine.orbit_maintenance)",
    "PhasingKeepingController": "phasing keeping (engine.orbit_maintenance)",
    "ConstantFrameThrustController": "constant thrust (engine.orbit_maintenance)",
    "GeoStationKeepingController": "GEO station keeping (engine.geo_station_keeping)",
    "LibrationStationKeepingController": "libration station keeping (engine.libration_station_keeping)",
    "FormationControlBridge": "formation control bridge (engine.formation_control)",
    "_DownlinkGate": "downlink link gate (engine.data_handling)",
    "_DataLedger": "data ledger (engine.data_handling)",
}
