/* SPDX-License-Identifier: MIT */
#include "model_led.h"

_Static_assert(OF_FIT_WINDOWS + OF_FIT_GUARD == 436U, "Check the auto-fit wire contract");

int of_model_led_reset(of_acoustic_detector *d, of_band_fit *fit,
                       const of_audio_model *model, uint32_t rate)
{
    if (!fit || !model || rate != 15957U) return 0;
    of_acoustic_config c = of_acoustic_defaults(rate);
    /* The microphone driver already discards half a second on startup.
       460 complete windows plus that warmup take approximately 30.02 s. */
    c.settling_windows = 24U;
    c.calibration_windows = OF_FIT_WINDOWS + OF_FIT_GUARD;
    c.enter_score = 3.f;
    c.exit_score = 1.5f;
    c.enter_windows = 3U;
    c.exit_windows = 8U;
#ifdef OF_AE_V2
    /* Quiet-room candidates get a second quality check below. */
    c.max_baseline_std_db = 5.f;
#endif
    if (!of_acoustic_reset(d, &c)) return 0;
    of_fit_start(fit, model);
    return 1;
}

static int model_step(of_acoustic_detector *d, of_band_fit *fit,
                      const float reference[OF_BANDS], const of_features *f,
                      of_detection *out, float *adjusted_mse, float limit_db)
{
    if (!d || !fit || !reference || !f || !out || !adjusted_mse) return 0;
    (void)limit_db;
    *adjusted_mse = -1.f;
    if (!d->ready) {
        int collect = !d->failed && !d->settling_remaining;
        /* Reuse the level quality checks only during calibration. The 16
           guard frames overlap the last 16 level checks, not the band fit. */
        if (!of_acoustic_update(d, f, out)) return 0;
        if (collect) (void)of_fit_step(fit, reference, f, 1);
#ifdef OF_AE_V2
        if (d->ready && fit->phase == OF_FIT_READY) {
            /* A low-level reference can have more level scatter. Boot keeps its
               3 dB ceiling. Only a qualified operating fit can relax it. */
            if (d->std_db > limit_db && d->mean_db >= -65.f) {
                d->failure_reason = OF_CAL_UNSTABLE;
            } else if (fit->elevated > OF_FIT_WINDOWS/20U) {
                d->failure_reason = OF_CAL_MODEL_MISMATCH;
            }
            if (d->failure_reason != OF_CAL_OK) {
                d->ready = 0;
                d->failed = 1;
            }
        }
#endif
        if (d->failed) fit->phase = OF_FIT_REJECTED;
        if (d->ready && fit->phase != OF_FIT_READY) {
            d->ready = 0;
            d->failed = 1;
            d->failure_reason = OF_CAL_INVALID_BANDS;
        }
        return 1;
    }
    if (fit->phase != OF_FIT_READY) return 0;
    float score = of_fit_step(fit, reference, f, 1);
    /* Missing signal or clipping is not evidence of recovery. Report a
       negative diagnostic MSE and use the entry threshold as a sentinel. */
    *adjusted_mse = score;
    if (score < 0.f) score = d->config.enter_score;
    if (d->state == OF_CALIBRATING) d->state = OF_NORMAL;
    if (d->state == OF_NORMAL) {
        d->enter_streak = score >= d->config.enter_score ? d->enter_streak + 1U : 0;
        if (d->enter_streak >= d->config.enter_windows) {
            d->state = OF_ANOMALY;
            d->exit_streak = 0;
        }
    } else {
        d->exit_streak = score <= d->config.exit_score ? d->exit_streak + 1U : 0;
        if (d->exit_streak >= d->config.exit_windows) {
            d->state = OF_NORMAL;
            d->enter_streak = 0;
        }
    }
    out->state = d->state;
    out->score = score;
    return 1;
}

int of_model_led_step(of_acoustic_detector *d, of_band_fit *fit,
                      const float reference[OF_BANDS], const of_features *f,
                      of_detection *out, float *adjusted_mse)
{
    return model_step(d, fit, reference, f, out, adjusted_mse, 3.f);
}

#ifdef OF_AE_V3_D
int of_operating_step(of_acoustic_detector *d, of_band_fit *fit,
                      const float reference[OF_BANDS], const of_features *f,
                      of_detection *out, float *adjusted_mse, float limit_db)
{
    if (limit_db != 3.f && limit_db != 3.5f) return 0;
    return model_step(d, fit, reference, f, out, adjusted_mse, limit_db);
}
#endif
