/* SPDX-License-Identifier: MIT */
#include "acoustic.h"
#include <math.h>
#include <string.h>

of_acoustic_config of_acoustic_defaults(uint32_t rate)
{
    of_acoustic_config c = {0};
    c.settling_windows = (2U * rate + OF_WINDOW-1U)/OF_WINDOW;
    c.calibration_windows = (30U * rate + OF_WINDOW-1U)/OF_WINDOW;
    c.enter_windows = 3; c.exit_windows = 8;
    c.std_floor_db = 0.5f; c.enter_score = 6.0f; c.exit_score = 3.0f;
    c.mad_multiplier = 3.0f; c.outlier_floor_db = 1.5f;
    c.min_signal_dbfs = -120.0f; /* Conservative no-signal guard; see official-source rationale. */
    c.max_baseline_std_db = 3.0f; /* Provisional limit on retained scatter, before the scoring floor. */
    return c;
}
int of_acoustic_reset(of_acoustic_detector *d, const of_acoustic_config *c)
{
    if (!d || !c || c->calibration_windows < 4U || c->calibration_windows > OF_CAL_MAX ||
        !c->enter_windows || !c->exit_windows || !isfinite(c->std_floor_db) || c->std_floor_db <= 0 ||
        !isfinite(c->max_baseline_std_db) || c->max_baseline_std_db < c->std_floor_db ||
        !isfinite(c->enter_score) || !isfinite(c->exit_score) ||
        c->exit_score < 0 || c->enter_score <= c->exit_score ||
        !isfinite(c->mad_multiplier) || c->mad_multiplier <= 0 ||
        !isfinite(c->outlier_floor_db) || c->outlier_floor_db <= 0 ||
        !isfinite(c->min_signal_dbfs) || c->min_signal_dbfs < OF_DB_MIN || c->min_signal_dbfs >= 0) return 0;
    of_acoustic_config copy = *c; /* Allow reset with &d->config. */
    memset(d, 0, sizeof(*d)); d->config = copy;
    d->settling_remaining = c->settling_windows;
    d->state = OF_CALIBRATING;
    return 1;
}
static float median(float *v, uint32_t n)
{
    for (uint32_t i = 1; i < n; ++i) {
        float value = v[i]; uint32_t j = i;
        while (j && v[j-1U] > value) { v[j] = v[j-1U]; --j; }
        v[j] = value;
    }
    return n % 2U ? v[n/2U] : (v[n/2U-1U]+v[n/2U])*0.5f;
}
const char *of_cal_failure_name(of_cal_failure reason)
{
    switch (reason) {
        case OF_CAL_OK: return "none";
        case OF_CAL_NO_SIGNAL: return "no_signal";
        case OF_CAL_UNSTABLE: return "unstable_baseline";
        default: return "excess_rejection";
    }
}
static void finish(of_acoustic_detector *d)
{
    if (!d->candidates) { d->failed = 1; d->failure_reason = OF_CAL_EXCESS_REJECTION; return; }
    memcpy(d->scratch, d->values, d->candidates*sizeof(float));
    float center = median(d->scratch, d->candidates);
    for (uint32_t i = 0; i < d->candidates; ++i) d->scratch[i] = fabsf(d->values[i]-center);
    float mad = median(d->scratch, d->candidates);
    float limit = fmaxf(d->config.outlier_floor_db, d->config.mad_multiplier*1.4826f*mad);
    float m2 = 0;
    for (uint32_t i = 0; i < d->candidates; ++i) {
        if (fabsf(d->values[i]-center) > limit) { ++d->rejected_outlier; continue; }
        ++d->accepted;
        float delta = d->values[i]-d->mean_db;
        d->mean_db += delta/(float)d->accepted;
        m2 += delta*(d->values[i]-d->mean_db);
    }
    /* Fail closed if more than 25% of the complete 30 s collection is unusable. */
    if (d->accepted < 4U || d->accepted*4U < d->seen*3U) {
        d->failed = 1; d->failure_reason = OF_CAL_EXCESS_REJECTION; return;
    }
    d->std_db = sqrtf(fmaxf(0.0f, m2/(float)(d->accepted-1U)));
    if (d->mean_db < d->config.min_signal_dbfs) {
        d->failed = 1; d->failure_reason = OF_CAL_NO_SIGNAL; return;
    }
    /* Two alternating levels can both pass MAD filtering. Reject the fit
       instead of widening the alarm threshold or clipping the deviation. */
    if (d->std_db > d->config.max_baseline_std_db) {
        d->failed = 1; d->failure_reason = OF_CAL_UNSTABLE; return;
    }
    d->ready = 1;
}
int of_acoustic_update(of_acoustic_detector *d, const of_features *f, of_detection *out)
{
    if (!d || !f || !out || !isfinite(f->rms_dbfs) ||
        f->rms_dbfs < OF_DB_MIN || f->rms_dbfs > 0.01f || f->clipped_samples > OF_WINDOW) return 0;
    of_detection result = {OF_CALIBRATING, 0};
    if (d->failed) { *out = result; return 1; } /* Continue telemetry; B1 can restart calibration. */
    if (d->settling_remaining) { --d->settling_remaining; }
    else if (!d->ready) {
        ++d->seen; d->clipped_samples += f->clipped_samples;
        if (f->clipped_samples) ++d->rejected_clipped;
        else d->values[d->candidates++] = f->rms_dbfs;
        if (d->seen == d->config.calibration_windows) finish(d);
    } else {
        if (d->state == OF_CALIBRATING) d->state = OF_NORMAL;
        result.score = fabsf(f->rms_dbfs-d->mean_db)/fmaxf(d->std_db, d->config.std_floor_db);
        if (d->state == OF_NORMAL) {
            d->enter_streak = result.score >= d->config.enter_score ? d->enter_streak+1U : 0;
            if (d->enter_streak >= d->config.enter_windows) { d->state = OF_ANOMALY; d->exit_streak = 0; }
        } else {
            d->exit_streak = !f->clipped_samples && result.score <= d->config.exit_score ? d->exit_streak+1U : 0;
            if (d->exit_streak >= d->config.exit_windows) { d->state = OF_NORMAL; d->enter_streak = 0; }
        }
        result.state = d->state;
    }
    *out = result;
    return 1;
}
