/* SPDX-License-Identifier: MIT */
#include "acoustic.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static int compare_float(const void *pa, const void *pb)
{
    float a = *(const float *)pa, b = *(const float *)pb;
    return (a > b) - (a < b);
}

static float reference_median(float *values, uint32_t n)
{
    qsort(values, n, sizeof(*values), compare_float);
    return (values[n/2U] + values[(n-1U)/2U]) * 0.5f;
}

static void check_fit(uint32_t n, unsigned variant)
{
    of_acoustic_detector d;
    of_acoustic_config c = of_acoustic_defaults(15957);
    c.settling_windows = 0;
    c.calibration_windows = n < 4U ? 4U : n;
    CHECK(of_acoustic_reset(&d, &c));
    float values[OF_CAL_MAX], scratch[OF_CAL_MAX];
    uint32_t seed = n + 43434U;
    for (uint32_t i = 0; i < c.calibration_windows; ++i) {
        of_features f = {0};
        of_detection result;
        if (i < n) {
            seed = seed * 1664525U + 1013904223U;
            float x = (float)i * .01f;
            switch (variant) {
                case 0: x = -x; break;
                case 1: break;
                case 2: x = 0; break;
                case 3: x = i % 4U ? -1.5f : 0.f; break;
                case 4: x = (float)((seed >> 8) % 1001U) * .01f - 5.f; break;
                default: x = i % 7U ? (float)(i%3U) : 40.f; break;
            }
            f.rms_dbfs = -60.f + x;
            values[i] = scratch[i] = f.rms_dbfs;
        } else f.clipped_samples = 1U;
        CHECK(of_acoustic_update(&d, &f, &result));
    }
    float center = reference_median(scratch, n);
    for (uint32_t i = 0; i < n; ++i) scratch[i] = fabsf(values[i] - center);
    float limit = fmaxf(c.outlier_floor_db, c.mad_multiplier * 1.4826f * reference_median(scratch,n));
    float mean = 0, m2 = 0;
    uint32_t kept = 0;
    for (uint32_t i = 0; i < n; ++i) {
        CHECK(d.values[i] == values[i]);
        CHECK(d.scratch[i] == scratch[i]);
        if (fabsf(values[i] - center) <= limit) {
            ++kept;
            float delta = values[i] - mean;
            mean += delta / (float)kept;
            m2 += delta * (values[i] - mean);
        }
    }
    CHECK(d.accepted == kept && d.rejected_outlier == n - kept);
    CHECK(d.rejected_clipped == c.calibration_windows - n);
    CHECK(fabsf(d.mean_db - mean) < 1e-5f);
    if (kept < 4U || kept*4U < 3U*c.calibration_windows) {
        CHECK(d.failed && d.failure_reason == OF_CAL_EXCESS_REJECTION);
    } else {
        float sd = sqrtf(fmaxf(0.f, m2 / (float)(kept - 1U)));
        CHECK(fabsf(d.std_db - sd) < 1e-5f);
        CHECK(d.ready == (sd <= c.max_baseline_std_db));
    }
}

int main(void)
{
    for (uint32_t n = 1U; n <= OF_CAL_MAX; ++n)
        for (unsigned k = 0; k < 6U; ++k) check_fit(n,k);
    return 0;
}
