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

#include "sms_core.h"

#include "csv_rows.h"
#include "decimation.h"
#include "orbit_elements.h"
#include "raycast.h"
#include "thermal.h"

#include <algorithm>
#include <array>
#include <exception>
#include <memory>
#include <new>
#include <optional>
#include <stdexcept>

struct sms_scene
{
    sms::Scene scene;
};

struct sms_mesh
{
    std::shared_ptr<const sms::Scene::Mesh> mesh;
};

namespace {

template<std::size_t N>
std::array<double, N>
taken(const double* from)
{
    std::array<double, N> to;
    std::copy_n(from, N, to.begin());
    return to;
}

sms::Scene::Bounds
bounds(const double* from)
{
    return {taken<3>(from), taken<3>(from + 3)};
}

/// 0, or -1 when `work` throws (no memory).
template<typename Work>
int
guarded(Work work)
{
    try {
        work();
        return 0;
    } catch (const std::exception&) {
        return -1;
    }
}

/// `count` lists of a list of lists: `make(k, from, to)` gets the first and the last item of list k.
template<typename Make>
void
eachList(int64_t count, const int64_t* start, Make make)
{
    for (int64_t k = 0; k < count; ++k) {
        if (start[k] > start[k + 1] || start[k] < 0) {
            throw std::invalid_argument("lists that do not follow one another");
        }
        make(static_cast<std::size_t>(k), start[k], start[k + 1]);
    }
}

std::size_t
nodeOf(const sms_thermal_network& given, int64_t node)
{
    if (node < 0 || node >= given.nodes) {
        throw std::out_of_range("a node that is not in the network");
    }
    return static_cast<std::size_t>(node);
}

sms::thermal::Links
links(const sms_thermal_network& given, int64_t count, const int64_t* nodes, const double* values)
{
    sms::thermal::Links to;
    for (int64_t k = 0; k < count; ++k) {
        to.i.push_back(nodeOf(given, nodes[2 * k]));
        to.j.push_back(nodeOf(given, nodes[2 * k + 1]));
        to.value.push_back(values[k]);
    }
    return to;
}

sms::thermal::Table
table(const double* rows, int64_t from, int64_t to)
{
    if (from == to) {
        throw std::invalid_argument("a table without a row");
    }
    sms::thermal::Table made;
    for (int64_t row = from; row < to; ++row) {
        made.x.push_back(rows[2 * row]);
        made.y.push_back(rows[2 * row + 1]);
    }
    return made;
}

sms::thermal::Weighted
weighted(const sms_thermal_network& given, const int64_t* nodes, const double* weights, int64_t from, int64_t to)
{
    sms::thermal::Weighted made;
    for (int64_t k = from; k < to; ++k) {
        made.nodes.push_back(nodeOf(given, nodes[k]));
        made.weights.push_back(weights[k]);
    }
    return made;
}

sms::thermal::Network
thermalNetwork(const sms_thermal_network& given)
{
    using namespace sms::thermal;
    Network made;
    made.nodes = static_cast<std::size_t>(given.nodes);
    made.dense = given.dense != 0;
    made.capacitance_j_k.assign(given.capacitance_j_k, given.capacitance_j_k + given.nodes);
    made.dissipation_w.assign(given.dissipation_w, given.dissipation_w + given.nodes);
    made.emission_w_k4.assign(given.emission_w_k4, given.emission_w_k4 + given.nodes);
    made.conductors = links(given, given.conductors, given.conductor_nodes, given.conductor_w_k);
    made.radiative = links(given, given.radiative_links, given.radiative_nodes, given.radiative_m2);
    eachList(given.conductor_tables, given.conductor_table_start, [&](std::size_t k, int64_t from, int64_t to) {
        const int64_t of = given.conductor_table_of[k];
        if (of < 0 || of >= given.conductors) {
            throw std::out_of_range("a table of no conductor");
        }
        made.conductorTables.push_back({static_cast<std::size_t>(of),
                                        given.conductor_table_factor[k],
                                        table(given.conductor_table_rows, from, to)});
    });
    for (int64_t k = 0; k < given.pipes; ++k) {
        const double* values = given.pipe_values + 4 * k;
        made.pipes.push_back({nodeOf(given, given.pipe_nodes[2 * k]),
                              nodeOf(given, given.pipe_nodes[2 * k + 1]),
                              values[0],
                              values[1],
                              values[2],
                              values[3]});
    }
    eachList(given.specific_heats, given.specific_heat_start, [&](std::size_t, int64_t from, int64_t to) {
        made.specificHeats.push_back(table(given.specific_heat_rows, from, to));
    });
    for (int64_t k = 0; k < given.capacity_tables; ++k) {
        const int64_t of = given.capacity_nodes[2 * k + 1];
        if (of < 0 || of >= given.specific_heats) {
            throw std::out_of_range("a node without its specific heat");
        }
        made.capacityTables.push_back(
            {nodeOf(given, given.capacity_nodes[2 * k]), given.capacity_mass_kg[k], static_cast<std::size_t>(of)});
    }
    made.heaters.resize(static_cast<std::size_t>(given.heaters));
    eachList(given.heaters, given.heater_target_start, [&](std::size_t k, int64_t from, int64_t to) {
        Heater& heater = made.heaters[k];
        heater.power_w = given.heater_power_w[k];
        heater.targets = weighted(given, given.heater_targets, given.heater_shares, from, to);
        const int64_t flags = given.heater_flags[k];
        heater.always = (flags & 1) != 0;
        heater.backup = (flags & 2) != 0;
        heater.failure = (flags & 4) != 0   ? Heater::Failure::StuckClosed
                         : (flags & 8) != 0 ? Heater::Failure::StuckOpen
                                            : Heater::Failure::None;
        heater.backup_on_k = given.heater_backup_k[2 * k];
        heater.backup_off_k = given.heater_backup_k[2 * k + 1];
    });
    eachList(given.heaters, given.heater_sensed_start, [&](std::size_t k, int64_t from, int64_t to) {
        made.heaters[k].sensed = weighted(given, given.heater_sensed, given.heater_weights, from, to);
    });
    return made;
}

/// The elements into their six lists of `count`; 0 without any.
uint8_t
put(const std::optional<sms::orbit::Elements>& found, double* lists, int64_t count)
{
    if (!found) {
        return 0;
    }
    const std::array values{found->a, found->e, found->i, found->raan, found->argp, found->f};
    for (std::size_t k = 0; k < values.size(); ++k) {
        lists[static_cast<int64_t>(k) * count] = values[k];
    }
    return 1;
}

} // namespace

int
sms_core_abi(void)
{
    return 1;
}

int
sms_display_indices(const double* values, int64_t count, int64_t max_points, int64_t* indices, int64_t* kept)
{
    if (count < 0 || max_points < 1 || kept == nullptr || (count > 0 && (values == nullptr || indices == nullptr))) {
        return -1;
    }
    return guarded([&] {
        const auto keep =
            sms::displayIndices({values, static_cast<std::size_t>(count)}, static_cast<std::size_t>(max_points));
        std::copy(keep.begin(), keep.end(), indices);
        *kept = static_cast<int64_t>(keep.size());
    });
}

int
sms_orbit_elements(double mu,
                   const double* position,
                   const double* velocity,
                   int64_t count,
                   int fused,
                   double* elements,
                   uint8_t* done)
{
    if (count < 0 || (count > 0 && (!position || !velocity || !elements || !done))) {
        return -1;
    }
    for (int64_t k = 0; k < count; ++k) {
        const auto made =
            sms::orbit::fromState(mu, taken<3>(position + 3 * k), taken<3>(velocity + 3 * k), fused != 0);
        done[k] = put(made, elements + k, count);
    }
    return 0;
}

int
sms_mean_elements(double req_m, double j2, const double* osculating, int64_t count, double* mean, uint8_t* done)
{
    if (count < 0 || (count > 0 && (!osculating || !mean || !done))) {
        return -1;
    }
    for (int64_t k = 0; k < count; ++k) {
        const double* of = osculating + k;
        const sms::orbit::Elements source{
            of[0], of[count], of[2 * count], of[3 * count], of[4 * count], of[5 * count]};
        done[k] = put(sms::orbit::meanOf(req_m, j2, source), mean + k, count);
    }
    return 0;
}

sms_scene*
sms_scene_new(double epsilon)
{
    auto* made = new (std::nothrow) sms_scene;
    if (made != nullptr) {
        made->scene.setEpsilon(epsilon);
    }
    return made;
}

void
sms_scene_free(sms_scene* scene)
{
    delete scene;
}

int
sms_scene_add_planes(sms_scene* scene,
                     const double* box,
                     const double* rotation,
                     const double* position,
                     const double* normals,
                     const double* offsets,
                     int64_t count)
{
    if (!scene || !box || !rotation || !position || !normals || !offsets || count < 1) {
        return -1;
    }
    const auto n = static_cast<std::size_t>(count);
    return guarded([&] {
        scene->scene.addPlanes(bounds(box), taken<9>(rotation), taken<3>(position), {normals, 3 * n}, {offsets, n});
    });
}

int
sms_scene_add_curved(sms_scene* scene,
                     const double* box,
                     const double* rotation,
                     const double* position,
                     int shape,
                     double radius_m,
                     double height_m)
{
    if (!scene || !box || !rotation || !position || shape < 1 || shape > 3) {
        return -1;
    }
    return guarded([&] {
        scene->scene.addCurved(bounds(box),
                               taken<9>(rotation),
                               taken<3>(position),
                               static_cast<sms::Scene::Shape>(shape),
                               radius_m,
                               height_m);
    });
}

sms_mesh*
sms_mesh_new(const double* corners, int64_t triangles)
{
    if (triangles < 0 || (triangles > 0 && !corners)) {
        return nullptr;
    }
    sms_mesh* made = nullptr;
    guarded([&] {
        const std::span all{corners, 9 * static_cast<std::size_t>(triangles)};
        made = new sms_mesh{std::make_shared<const sms::Scene::Mesh>(all)};
    });
    return made;
}

void
sms_mesh_free(sms_mesh* mesh)
{
    delete mesh;
}

int
sms_scene_add_mesh(sms_scene* scene, const double* box, const sms_mesh* mesh)
{
    if (!scene || !box || !mesh) {
        return -1;
    }
    return guarded([&] { scene->scene.addMesh(bounds(box), mesh->mesh); });
}

int
sms_scene_nearest(const sms_scene* scene,
                  const double* origins,
                  const double* directions,
                  int64_t rays,
                  const uint8_t* skip,
                  double* distances,
                  int64_t* parts)
{
    if (!scene || rays < 0 || (rays > 0 && (!origins || !directions || !distances || !parts))) {
        return -1;
    }
    const std::span<const uint8_t> skipped = skip ? std::span{skip, scene->scene.size()} : std::span<const uint8_t>{};
    for (int64_t i = 0; i < rays; ++i) {
        const auto hit = scene->scene.nearest(taken<3>(origins + 3 * i), taken<3>(directions + 3 * i), skipped);
        distances[i] = hit.distance;
        parts[i] = hit.part;
    }
    return 0;
}

int64_t
sms_csv_rows(const double* time_s, const double* values, int64_t rows, int64_t columns, char* to, int64_t room)
{
    if (rows < 0 || columns < 0 || room < 0 || (rows > 0 && (!time_s || !to || (columns > 0 && !values)))) {
        return -1;
    }
    std::size_t written = 0;
    const int failed = guarded([&] {
        const auto n = static_cast<std::size_t>(rows);
        written = sms::csvRows({time_s, n},
                               {values, n * static_cast<std::size_t>(columns)},
                               {to, static_cast<std::size_t>(room)});
    });
    return failed != 0 ? -1 : static_cast<int64_t>(written);
}

int
sms_thermal_integrate(const sms_thermal_network* network,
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
                      int64_t* step)
{
    if (!network || network->nodes < 1 || times < 1 || !time_s || !absorbed_w || !start_k || !temperature_k || !step) {
        return -1;
    }
    int outcome = -1;
    const int failed = guarded([&] {
        const sms::thermal::Network net = thermalNetwork(*network);
        const auto n = static_cast<std::size_t>(times);
        const std::size_t m = net.nodes, h = net.heaters.size(), p = net.pipes.size();
        const sms::thermal::Course course{.time_s = {time_s, n},
                                          .absorbed_w = {absorbed_w, n * m},
                                          .set_points_k = {set_points_k, n * h * 2},
                                          .start_k = {start_k, m},
                                          .on = {on, on ? h : 0},
                                          .before_k = {before_k, before_k ? m : 0},
                                          .before_s = before_s};
        const auto report = sms::thermal::integrate(
            net, course, {{temperature_k, n * m}, {heater_on, n * h}, {pipe_on, n * p}});
        outcome = static_cast<int>(report.outcome);
        *step = static_cast<int64_t>(report.step);
    });
    return failed != 0 ? -1 : outcome;
}
