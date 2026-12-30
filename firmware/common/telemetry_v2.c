/* SPDX-License-Identifier: MIT */
#include "acoustic.h"
#include <inttypes.h>
#include <math.h>
#include <stdio.h>

int of_format_event_v2(char *b, size_t cap, uint32_t seq, uint32_t ms, unsigned source,
                       uint32_t rate, uint32_t overruns, const of_features *f,
                       const of_detection *d, const of_acoustic_detector *a)
{
    if (!b || !cap) return 0;
    b[0] = '\0';
    if (!f || !d || !a || source > 1U || rate < 15000U || rate > 17000U ||
        (unsigned)d->state > (unsigned)OF_ANOMALY || !isfinite(f->rms_dbfs) ||
        f->rms_dbfs < OF_DB_MIN || f->rms_dbfs > 0.01f || !isfinite(f->ac_rms) ||
        f->ac_rms < 0 || f->ac_rms > 1 || !isfinite(f->dominant_hz) ||
        f->dominant_hz < 0 || f->dominant_hz > (float)rate/2 ||
        !isfinite(d->score) || d->score < 0 || d->score > 1000000 ||
        f->clipped_samples > OF_WINDOW) return 0;
    const char *states[] = {"calibrating", "normal", "anomaly"};
    int n = snprintf(b, cap,
        "{\"v\":2,\"source\":\"%s\",\"seq\":%" PRIu32 ",\"uptime_ms\":%" PRIu32
        ",\"state\":\"%s\",\"rms_dbfs_centi\":%ld,\"rms_ppb\":%" PRIu32
        ",\"dominant_hz\":%" PRIu32 ",\"score_milli\":%" PRIu32 ",\"clipped\":%" PRIu32
        ",\"sample_rate_hz\":%" PRIu32 ",\"overruns\":%" PRIu32
        ",\"cal_seen\":%" PRIu32 ",\"cal_target\":%" PRIu32 ",\"cal_accepted\":%" PRIu32
        ",\"cal_rejected\":%" PRIu32 ",\"settling\":%s,\"bands_dbfs_centi\":[",
        source ? "microphone" : "synthetic", seq, ms, states[d->state],
        lroundf(f->rms_dbfs*100.0f), (uint32_t)(f->ac_rms*1.0e9f),
        (uint32_t)f->dominant_hz, (uint32_t)(d->score*1000.0f), f->clipped_samples,
        rate, overruns, a->seen, a->config.calibration_windows, a->accepted,
        a->rejected_clipped+a->rejected_outlier, a->settling_remaining ? "true" : "false");
    if (n < 0 || (size_t)n >= cap) goto invalid;
    size_t used = (size_t)n;
    for (unsigned i = 0; i < OF_BANDS; ++i) {
        if (!isfinite(f->bands_dbfs[i]) || f->bands_dbfs[i] < OF_DB_MIN || f->bands_dbfs[i] > 0.01f) goto invalid;
        n = snprintf(b+used, cap-used, "%s%ld", i ? "," : "", lroundf(f->bands_dbfs[i]*100.0f));
        if (n < 0 || (size_t)n >= cap-used) goto invalid;
        used += (size_t)n;
    }
    n = snprintf(b+used, cap-used, "]}\n");
    if (n < 0 || (size_t)n >= cap-used) goto invalid;
    return (int)(used+(size_t)n);
invalid:
    b[0] = '\0'; return 0;
}
