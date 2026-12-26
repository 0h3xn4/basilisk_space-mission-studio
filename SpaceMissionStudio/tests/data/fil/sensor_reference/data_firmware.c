/*
 * SpaceMissionStudio
 *
 * Licensor: 0h3xn4 (https://github.com/0h3xn4)
 *
 * Licensed under the EUPL
 *
 * SPDX-License-Identifier: EUPL-1.2
 *
 * The European Union Public Licence v. 1.2 is in the files LICENSE
 * (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
 * of every package.
 */


/*
 * A reference data handling firmware for the bench cases DHS-01 to
 * DHS-06 (slice FIL-35). It passes each case with the default limits on
 * template 26's data store. It is a test of the bench, not flight code.
 *
 * - A partition's reading that is not a number, below 0, above the
 *   store, or changes more than its instrument and the link can in one
 *   period is a sensor fault. The firmware then follows that partition
 *   from its last good reading and what it asked for; a link that took
 *   less than it could has emptied it.
 * - While the link closes, it sends down the most important partition
 *   that holds data.
 * - Above high_fill_fraction it stops recording the least important
 *   recording partition, one a step; below low_fill_fraction all record
 *   again.
 * - When the most important partition's next period would not fit, it
 *   deletes the least important partition that holds data.
 */
#include <math.h>
#include <string.h>

#include "fil_data_handling_v1.h"

#define MARGIN 1.5f /* the share of a period's largest change that a reading may change by */

static FilDhsConfig cfg;
static float stored[FIL_DHS_PARTITIONS_MAX];
static int sensor_bad[FIL_DHS_PARTITIONS_MAX];
static uint32_t record_mask;
static int32_t downlink;
static int32_t deleted;

static uint32_t count(void)
{
    return cfg.num_partitions < FIL_DHS_PARTITIONS_MAX ? cfg.num_partitions : FIL_DHS_PARTITIONS_MAX;
}

void fil_dhs_init(void)
{
}

void fil_dhs_reset(const FilDhsConfig *config, const FilDhsInputs *inputs)
{
    uint32_t i;

    cfg = *config;
    for (i = 0u; i < FIL_DHS_PARTITIONS_MAX; ++i) {
        stored[i] = inputs->stored_Mbit[i];
        sensor_bad[i] = 0;
    }
    record_mask = (count() >= 32u) ? 0xFFFFFFFFu : ((1u << count()) - 1u);
    downlink = FIL_DHS_NO_PARTITION;
    deleted = FIL_DHS_NO_PARTITION;
}

/* Partition i's data from its reading, or from its last value and the period's commands. */
static void follow(const FilDhsInputs *inputs, uint32_t i, float dt)
{
    const float r = inputs->stored_Mbit[i];
    const float in = (record_mask >> i & 1u) ? cfg.data_rate_Mbps[i] * dt : 0.0f;
    const float out = (downlink == (int32_t)i) ? inputs->downlinked_Mbit : 0.0f;
    const float start = (deleted == (int32_t)i) ? 0.0f : stored[i];
    const float largest = (cfg.data_rate_Mbps[i] + cfg.downlink_rate_Mbps) * dt * MARGIN + 1e-3f;

    if (!isfinite(r) || r < 0.0f || r > cfg.capacity_Mbit * 1.001f || fabsf(r - start) > largest) {
        sensor_bad[i] = 1;
    }
    if (sensor_bad[i] && downlink == (int32_t)i && out < cfg.downlink_rate_Mbps * dt * 0.999f) {
        stored[i] = 0.0f; /* the link took less than it could: the partition is empty */
    } else if (sensor_bad[i]) {
        stored[i] = start + in - out;
        stored[i] = stored[i] > 0.0f ? stored[i] : 0.0f;
    } else {
        stored[i] = r;
    }
}

/* The partition with data of the lowest (most_important) or highest rank; -1 when none. */
static int32_t ranked(int most_important, int with_data, uint32_t among)
{
    int32_t found = FIL_DHS_NO_PARTITION;
    uint32_t i;

    for (i = 0u; i < count(); ++i) {
        if ((with_data && stored[i] <= 0.0f) || !(among >> i & 1u)) {
            continue;
        }
        if (found < 0 || (most_important ? cfg.priority[i] < cfg.priority[found]
                                         : cfg.priority[i] > cfg.priority[found])) {
            found = (int32_t)i;
        }
    }
    return found;
}

static float used_fraction(void)
{
    float total = 0.0f;
    uint32_t i;

    for (i = 0u; i < count(); ++i) {
        total += stored[i];
    }
    return total / cfg.capacity_Mbit;
}

static uint32_t keep_room(float dt)
{
    const uint32_t all = (1u << count()) - 1u;
    const int32_t top = ranked(1, 0, all);
    const float used = used_fraction();
    uint32_t flags = 0u;

    deleted = FIL_DHS_NO_PARTITION;
    if (used >= cfg.high_fill_fraction) {
        const int32_t last = ranked(0, 0, record_mask & ~(1u << top));
        flags |= FIL_DHS_STATUS_STORAGE_HIGH;
        if (last >= 0) {
            record_mask &= ~(1u << last);
        }
    } else if (used < cfg.low_fill_fraction) {
        record_mask = all;
    }
    if ((1.0f - used) * cfg.capacity_Mbit < cfg.data_rate_Mbps[top] * dt * 2.0f) {
        deleted = ranked(0, 1, all & ~(1u << top));
        if (deleted >= 0) {
            stored[deleted] = 0.0f;
            flags |= FIL_DHS_STATUS_PARTITION_DELETED;
        }
    }
    return flags;
}

void fil_dhs_step(const FilDhsInputs *inputs, FilDhsOutputs *outputs, FilDhsTelemetry *telemetry)
{
    const float dt = (float)cfg.rate_ns * 1e-9f;
    uint32_t flags = 0u;
    uint32_t i;

    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (i = 0u; i < count(); ++i) {
        follow(inputs, i, dt);
        if (sensor_bad[i]) {
            flags |= FIL_DHS_STATUS_SENSOR_FAULT;
        }
        telemetry->debug[i] = stored[i];
    }
    flags |= keep_room(dt);
    downlink = inputs->link_access ? ranked(1, 1, (1u << count()) - 1u) : FIL_DHS_NO_PARTITION;
    if (downlink >= 0) {
        flags |= FIL_DHS_STATUS_DOWNLINKING;
    }
    if (inputs->lost_packets > 0u) {
        flags |= FIL_DHS_STATUS_DATA_LOST;
    }
    outputs->record_mask = record_mask;
    outputs->downlink_partition = downlink;
    outputs->delete_partition = deleted;
    outputs->status_flags = flags;
}
