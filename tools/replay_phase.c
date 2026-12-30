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

static int reset(void)
{
    of_phase_reset(&phase);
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
        if (manual || (detector.failed && retries < 2U && since_failure >= 32U)) {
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
        if (failed && since_failure < 32U) ++since_failure;
        if (!of_format_event_v2(line, sizeof(line), seq, ms, 1, 15957, 0, &f, &result, &detector)
            || !of_phase_append(line, sizeof(line), &phase, &boot)) return 4;
        if (fputs(line, stdout) == EOF) return 5;
    }
}
