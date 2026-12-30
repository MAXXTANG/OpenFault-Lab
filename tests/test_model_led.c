/* SPDX-License-Identifier: MIT */
#include "model_led.h"
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed at %d\n", __LINE__); return 1; } } while (0)
#define STEP() CHECK(of_model_led_step(&d, &fit, reference, &f, &out, &mse))
static of_band_fit fit;
static of_acoustic_detector d;

int main(void)
{
    of_audio_model model = {0};
    of_features f = {.rms_dbfs = -51.f};
    of_detection out;
    float reference[OF_BANDS], mse;
    for (unsigned b = 0; b < OF_BANDS; ++b) {
        model.mean[b] = reference[b] = -70.f;
        model.inv_std[b] = 1.f;
        f.bands_dbfs[b] = -60.f;
    }
    CHECK(!of_model_led_reset(&d, &fit, &model, 16000));
    CHECK(of_model_led_reset(&d, &fit, &model, 15957));
    for (unsigned i = 0; i < 460; ++i) {
        f.bands_dbfs[0] = i < 24 || i >= 444 ? -80.f : -60.f;
        STEP();
        CHECK(out.state == OF_CALIBRATING && mse == -1.f && d.ready == (i == 459));
        if (i == 23) CHECK(!fit.count && !d.seen);
        if (i == 443) CHECK(fit.count == 420 && fit.phase == OF_FIT_GUARDING);
    }
    CHECK(d.seen == 436 && fit.phase == OF_FIT_READY && fit.shifted.mean[0] == -60.f);
    of_audio_model frozen = fit.shifted;
    f.bands_dbfs[0] = -60.f;
    f.rms_dbfs = -30.f; /* RMS alone cannot trigger this detector. */
    for (unsigned i = 0; i < 8; ++i) { STEP(); CHECK(out.state == OF_NORMAL && mse >= 0 && mse < 1e-8f); }
    f.rms_dbfs = -51.f;
    f.bands_dbfs[0] = -53.f; /* Above 3.0 MSE at unchanged RMS. */
    for (unsigned i = 0; i < 2; ++i) { STEP(); CHECK(out.state == OF_NORMAL && mse > 3.f); }
    STEP(); CHECK(out.state == OF_ANOMALY && d.state == out.state);
    f.bands_dbfs[0] = -60.f;
    for (unsigned i = 0; i < 7; ++i) { STEP(); CHECK(out.state == OF_ANOMALY); }
    f.clipped_samples = 1;
    STEP(); CHECK(out.state == OF_ANOMALY && mse < 0 && out.score == 3.f);
    f.clipped_samples = 0;
    for (unsigned i = 0; i < 7; ++i) { STEP(); CHECK(out.state == OF_ANOMALY); }
    STEP(); CHECK(out.state == OF_NORMAL);
    f.rms_dbfs = -160.f;
    for (unsigned i = 0; i < 3; ++i) { STEP(); CHECK(mse < 0); }
    CHECK(out.state == OF_ANOMALY && !memcmp(&frozen, &fit.shifted, sizeof(frozen)));
    for (unsigned attempt = 0; attempt < 4; ++attempt) {
        CHECK(of_model_led_reset(&d, &fit, &model, 15957));
        CHECK(!d.failed && !d.ready && !fit.count && d.state == OF_CALIBRATING);
        for (unsigned i = 0; i < 460; ++i) {
            f.rms_dbfs = attempt == 0 ? -160.f : (attempt == 1 && i%2) ? -31.f : -51.f;
            f.clipped_samples = (attempt == 2 && i == 459);
            STEP();
        }
        if (attempt == 3) { CHECK(d.ready && !d.failed); break; }
        CHECK(!d.ready && d.failed && fit.phase == OF_FIT_REJECTED);
        if (attempt == 0) CHECK(d.failure_reason == OF_CAL_NO_SIGNAL);
        if (attempt == 1) CHECK(d.failure_reason == OF_CAL_UNSTABLE);
        if (attempt == 2) CHECK(!strcmp(of_cal_failure_name(d.failure_reason), "invalid_band_reference"));
        STEP(); CHECK(out.state == OF_CALIBRATING && mse < 0);
    }
    STEP(); CHECK(out.state == OF_NORMAL && d.state == out.state);
#ifdef OF_AE_V2
    for (unsigned trial = 0; trial < 3; ++trial) {
        CHECK(of_model_led_reset(&d, &fit, &model, 15957));
        for (unsigned i = 0; i < 460; ++i) {
            float change = (i % 2U) ? 4.f : -4.f;
            f.rms_dbfs = (trial == 1U ? -51.f : -74.f) + change;
            for (unsigned b = 0; b < OF_BANDS; ++b)
                f.bands_dbfs[b] = -60.f + (trial == 2U ? change : b >= 8U ? change : 0.f);
            STEP();
        }
        if (trial == 0U) {
            CHECK(d.ready && fit.broad == 4U && fit.elevated == 0);
            CHECK(fit.shifted.inv_std[11] > .66f && fit.shifted.inv_std[11] < .67f);
            STEP(); CHECK(out.state == OF_NORMAL && mse < .2f);
            f.bands_dbfs[10] -= 12.f;
            for (unsigned k = 0; k < 3U; ++k) { STEP(); }
            CHECK(out.state == OF_ANOMALY);
        } else if (trial == 1U) CHECK(d.failed && d.failure_reason == OF_CAL_UNSTABLE);
        else CHECK(d.failed && d.failure_reason == OF_CAL_MODEL_MISMATCH && fit.elevated > 21U);
    }
#endif
    return 0;
}
