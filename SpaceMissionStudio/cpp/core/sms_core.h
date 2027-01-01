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

// The calculations as a library with a C interface (decision CPP-3): today's Python app calls it with ctypes,
// which lets go of the interpreter lock for the whole call. A C interface does not depend on the compiler or the
// Python version. Functions return 0, or -1 for arguments they refuse; they never throw.

#pragma once

#include <stdint.h>

#if defined(_WIN32)
#if defined(SMS_CORE_BUILD)
#define SMS_CORE_API __declspec(dllexport)
#else
#define SMS_CORE_API __declspec(dllimport)
#endif
#else
#define SMS_CORE_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C"
{
#endif

    /// Goes up when a function below changes its meaning or its arguments.
    SMS_CORE_API int sms_core_abi(void);

    /// sms::displayIndices of `count` values into `indices` (room for `count` of them); `*kept` is how many.
    SMS_CORE_API int
    sms_display_indices(const double* values, int64_t count, int64_t max_points, int64_t* indices, int64_t* kept);

    /// The orbital elements of `count` states about a body of `mu` [m^3/s^2]: `position` [m] and `velocity` [m/s] are
    /// three numbers each. `elements` takes a, e, i, the node, the perigee and the true anomaly of each state, one list
    /// after the other ([m], [-], [rad]); `done` is 0 for a state that the caller has to work out (sms::orbit).
    /// `fused`: 1 to round the scalar products as numpy does with AVX-512, 0 as it does elsewhere.
    SMS_CORE_API int sms_orbit_elements(double mu,
                                        const double* position,
                                        const double* velocity,
                                        int64_t count,
                                        int fused,
                                        double* elements,
                                        uint8_t* done);
    /// The mean elements (sms::orbit::meanOf) of `count` osculating ones, both as sms_orbit_elements gives them.
    SMS_CORE_API int sms_mean_elements(double req_m,
                                       double j2,
                                       const double* osculating,
                                       int64_t count,
                                       double* mean,
                                       uint8_t* done);

    /// The parts of a 3D model, ready for rays (sms::Scene). Parts count from 0 in the order they are added; a
    /// rotation is nine numbers row by row, bounds are the body-frame corners. A scene that rays meet does not
    /// change, so several threads may ask it at once.
    typedef struct sms_scene sms_scene;
    SMS_CORE_API sms_scene* sms_scene_new(double epsilon);
    SMS_CORE_API void sms_scene_free(sms_scene* scene);
    SMS_CORE_API int sms_scene_add_planes(sms_scene* scene,
                                          const double* bounds,
                                          const double* rotation,
                                          const double* position,
                                          const double* normals,
                                          const double* offsets,
                                          int64_t count);
    /// `shape`: 1 a cylinder, 2 a cone, 3 a sphere (its height is not used).
    SMS_CORE_API int sms_scene_add_curved(sms_scene* scene,
                                          const double* bounds,
                                          const double* rotation,
                                          const double* position,
                                          int shape,
                                          double radius_m,
                                          double height_m);
    /// A mesh that several scenes can hold; `corners` is nine body-frame numbers for each of `triangles`. Free it
    /// at any time: a scene keeps what it holds.
    typedef struct sms_mesh sms_mesh;
    SMS_CORE_API sms_mesh* sms_mesh_new(const double* corners, int64_t triangles);
    SMS_CORE_API void sms_mesh_free(sms_mesh* mesh);
    SMS_CORE_API int sms_scene_add_mesh(sms_scene* scene, const double* bounds, const sms_mesh* mesh);
    /// The first part each of `rays` meets: its distance (infinity for none) and its number (-1 for none).
    /// `skip` is null, or one byte for each part: not 0 leaves the part out.
    SMS_CORE_API int sms_scene_nearest(const sms_scene* scene,
                                       const double* origins,
                                       const double* directions,
                                       int64_t rays,
                                       const uint8_t* skip,
                                       double* distances,
                                       int64_t* parts);

    /// A nodal thermal network (sms::thermal::Network). A list of lists is given as its items in one array and where
    /// each list starts, with one start more for the end.
    typedef struct sms_thermal_network
    {
        int64_t nodes;
        int64_t dense; // not 0: solve with the full matrix
        const double* capacitance_j_k;
        const double* dissipation_w;
        const double* emission_w_k4;
        int64_t conductors;
        const int64_t* conductor_nodes; // i, j for each
        const double* conductor_w_k;
        int64_t conductor_tables;
        const int64_t* conductor_table_of; // the conductor each belongs to
        const double* conductor_table_factor;
        const int64_t* conductor_table_start; // in rows
        const double* conductor_table_rows;   // [degC], [W/(m*K)]
        int64_t pipes;
        const int64_t* pipe_nodes; // i, j for each
        const double* pipe_values; // on, off [W/K], low, high [K] for each
        int64_t radiative_links;
        const int64_t* radiative_nodes; // i, j for each
        const double* radiative_m2;
        int64_t specific_heats;
        const int64_t* specific_heat_start; // in rows
        const double* specific_heat_rows;   // [K], [J/(kg*K)]
        int64_t capacity_tables;
        const int64_t* capacity_nodes; // node, specific heat for each
        const double* capacity_mass_kg;
        int64_t heaters;
        const double* heater_power_w;
        const int64_t* heater_flags; // for each: 1 always on, 2 a backup, 4 stuck closed, 8 stuck open
        const double* heater_backup_k; // on, off for each
        const int64_t* heater_target_start;
        const int64_t* heater_targets;
        const double* heater_shares;
        const int64_t* heater_sensed_start;
        const int64_t* heater_sensed;
        const double* heater_weights;
    } sms_thermal_network;

    /// sms::thermal::integrate over `times` times; the arrays are those of sms::thermal::Course and History, `on`
    /// and `before_k` may be null. The result is sms::thermal::Outcome (0: solved), `*step` where it stopped.
    SMS_CORE_API int sms_thermal_integrate(const sms_thermal_network* network,
                                           int64_t times,
                                           const double* time_s,
                                           const double* absorbed_w,
                                           const double* set_points_k,
                                           const double* start_k,
                                           const uint8_t* on,
                                           const double* before_k,
                                           double before_s,
                                           double* temperature_k,
                                           uint8_t* heater_on,
                                           uint8_t* pipe_on,
                                           int64_t* step);

    /// sms::csvRows: the text of `rows` rows with a time and `columns` values into `to`, which has `room` characters
    /// (18 for each number). Returns the number of characters, or -1.
    SMS_CORE_API int64_t
    sms_csv_rows(const double* time_s, const double* values, int64_t rows, int64_t columns, char* to, int64_t room);

#ifdef __cplusplus
}
#endif
