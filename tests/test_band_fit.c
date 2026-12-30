/* SPDX-License-Identifier: MIT */
#include "band_fit.h"
#include "shadow_report.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed at %d\n", __LINE__); return 1; } } while (0)
static of_band_fit fit;

int main(void)
{
    of_audio_model model = {0};
    of_features f = {.rms_dbfs = -51.f};
    float reference[OF_BANDS];
    for (unsigned i = 0; i < OF_BANDS; ++i) {
        model.mean[i] = reference[i] = -70.f;
        model.inv_std[i] = 1.f;
        f.bands_dbfs[i] = -60.f;
    }
    CHECK(of_fit_step(&fit, reference, &f, 1) == -1.f && fit.phase == OF_FIT_IDLE);
    of_fit_start(&fit, &model);
    for (unsigned i = 0; i < OF_FIT_WINDOWS; ++i) {
        for (unsigned b = 0; b < OF_BANDS; ++b)
            f.bands_dbfs[b] = -60.f + (float)b + ((i & 1U) ? 0.01f : 0.f);
        if (i == 0) f.bands_dbfs[0] = -160.f;
        if (i == 1) f.bands_dbfs[0] = 0.f;
        CHECK(of_fit_step(&fit, reference, &f, 1) == -1.f);
    }
    CHECK(fit.phase == OF_FIT_GUARDING);
    for (unsigned i = 0; i < OF_FIT_GUARD; ++i) {
        f.bands_dbfs[0] = -120.f; /* Must not contaminate the prefix. */
        CHECK(of_fit_step(&fit, reference, &f, 1) == -1.f);
    }
    CHECK(fit.phase == OF_FIT_READY);
    for (unsigned b = 0; b < OF_BANDS; ++b) {
        CHECK(fabsf(fit.shifted.mean[b] - (-59.995f + (float)b)) < .00001f);
        CHECK(model.mean[b] == -70.f);
        f.bands_dbfs[b] = -60.f + (float)b;
    }
    CHECK(of_fit_step(&fit, reference, &f, 1) < .0001f);
    of_audio_model frozen = fit.shifted;
    f.bands_dbfs[0] = -10.f;
    CHECK(of_fit_step(&fit, reference, &f, 0) > 200.f);
    CHECK(!memcmp(&frozen, &fit.shifted, sizeof(frozen)));
    f.clipped_samples = 1U;
    CHECK(of_fit_step(&fit, reference, &f, 1) == -1.f && fit.phase == OF_FIT_READY);
    for (unsigned i = 0; i < 5U; ++i) {
        of_fit_start(&fit, &model);
        CHECK(fit.count == 0 && fit.phase == OF_FIT_COLLECTING);
        f.clipped_samples = (i == 0);
        f.rms_dbfs = i == 1 ? -150.f : -50.f;
        f.bands_dbfs[0] = i == 2 ? NAN : -61.f;
        if (i == 4) {
            for (unsigned n = 0; n < OF_FIT_WINDOWS; ++n)
                CHECK(of_fit_step(&fit, reference, &f, 1) == -1.f);
            CHECK(fit.phase == OF_FIT_GUARDING);
        }
        CHECK(of_fit_step(&fit, reference, &f, i < 3) == -1.f && fit.phase == OF_FIT_REJECTED);
        CHECK(of_fit_step(&fit, reference, &f, 1) == -1.f && fit.phase == OF_FIT_REJECTED);
    }
    of_fit_start(&fit, NULL);
    CHECK(fit.phase == OF_FIT_IDLE);
    of_shadow_peaks p = {.infer_us=20, .dsp_us=3300, .tx_us=16400, .loop_us=20000};
    char line[340];
    CHECK(of_shadow_report(line, sizeof(line), &p, 32U, 0U, 1.f));
    CHECK(!of_fit_append(line, sizeof(line), OF_FIT_IDLE, 1.f));
    CHECK(!of_fit_append(line, sizeof(line), OF_FIT_READY, NAN));
    CHECK(of_fit_append(line, sizeof(line), OF_FIT_READY, .125f));
    CHECK(strstr(line, "\"fit_state\":\"ready\",\"fit_milli\":125}\n"));
    CHECK(fputs(line, stdout) >= 0);
    char small[8] = "{}\n";
    CHECK(!of_fit_append(small, sizeof(small), OF_FIT_READY, 0.f) && !small[0]);
    return 0;
}
