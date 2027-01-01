/* SPDX-License-Identifier: MIT
 * Native ae_v3 replay. Each process starts with empty references.
 * Input is generated from validated feature records by phase_replay.py. */
#include "phase.h"
#include "of_model_weights.h"
#include "of_phase_profiles.h"
#include <stdio.h>
#include <inttypes.h>

static of_band_fit base;
static of_acoustic_detector detector;
static of_phase_detector phase;
#ifdef OF_AE_V4
#include "temporal.h"
static of_temporal temporal;
#endif

static int reset(void)
{
    of_phase_reset(&phase);
#ifdef OF_AE_V4
    temporal = (of_temporal){0};
#endif
    return of_model_led_reset(&detector, &base, &of_local_model, 15957U);
}

int main(void)
{
    unsigned retries = 0, since_failure = 0;
    uint32_t seq, ms;
    int manual, rms;
    of_features f = {0};
    of_detection boot, result;
    char line[1024];
    float mse;
    if (!reset()) return 1;
    for (;;) {
        int n = scanf("%d%" SCNu32 "%" SCNu32 "%d%" SCNu32, &manual, &seq, &ms, &rms, &f.clipped_samples);
        if (n == EOF) return ferror(stdin) ? 2 : 0;
        if (n != 5) return 2;
        if (manual || of_retry_due(&detector, retries, since_failure)) {
            retries = manual ? 0U : retries+1U;
            since_failure = 0;
            if (!reset()) return 1;
        }
        int failed = detector.failed;
        f.rms_dbfs = (float)rms/100.f;
        for (unsigned b = 0; b < OF_BANDS; ++b) {
            int value;
            if (scanf("%d", &value) != 1) return 2;
            f.bands_dbfs[b] = (float)value/100.f;
        }
        if (!of_model_led_step(&detector, &base, of_training_median, &f, &boot, &mse) ||
            !of_phase_step(&phase, of_profiles, sizeof(of_profiles)/sizeof(of_profiles[0]),
                           &of_local_model, of_training_median, &base, &f, &boot, &result)) return 3;
        if (failed && since_failure < UINT32_MAX) ++since_failure;
#ifdef OF_AE_V4
        of_phase original = phase.phase;
        if (phase.signal_lost) temporal = (of_temporal){0};
        else phase.phase = of_temporal_step(&temporal, &f, original, &result);
#endif
        if (!of_format_event_v2(line, sizeof(line), seq, ms, 1, 15957, 0, &f, &result, &detector)
            || !of_phase_append(line, sizeof(line), &phase, &boot)) return 4;
#ifdef OF_AE_V4
        phase.phase = original;
#endif
        if (fputs(line, stdout) == EOF) return 5;
    }
}
