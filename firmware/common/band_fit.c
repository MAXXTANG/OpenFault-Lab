/* SPDX-License-Identifier: MIT */
#include "band_fit.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

_Static_assert(OF_FIT_GUARD >= OF_BANDS, "Need one guard window per band");
_Static_assert(OF_FIT_WINDOWS % 2U == 0U, "Median uses the two middle values");

/* Bounded integer order statistic. No recursion or scratch array. */
static int select_value(const int16_t *v, unsigned rank)
{
    int lo = -16000, hi = 1;
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        unsigned count = 0;
        for (unsigned i = 0; i < OF_FIT_WINDOWS; ++i)
            if (v[i] <= mid) ++count;
        if (count > rank) hi = mid;
        else lo = mid + 1;
    }
    return lo;
}

void of_fit_start(of_band_fit *fit, const of_audio_model *model)
{
    if (!fit) return;
    fit->count = fit->guard = 0;
#ifdef OF_AE_V2
    fit->broad = fit->elevated = 0;
#endif
    fit->phase = model ? OF_FIT_COLLECTING : OF_FIT_IDLE;
    if (model) fit->shifted = *model;
}

#ifdef OF_AE_V2
_Static_assert(OF_FIT_WINDOWS == 420U && OF_FIT_GUARD == 16U, "Check ae_v2 fit scheduling");

/* Limit the influence of a noisy reference. Never shrink the original
   model scale or widen it more than 50 percent. */
static void adjust_scale(of_band_fit *fit, unsigned b, int center)
{
    float mean = 0.f, m2 = 0.f;
    for (unsigned i = 0; i < OF_FIT_WINDOWS; ++i) {
        float x = (float)fit->bands[b][i] * .01f;
        float delta = x - mean;
        mean += delta / (float)(i + 1U);
        m2 += delta * (x - mean);
    }
    float sd = sqrtf(fmaxf(0.f, m2 / (float)(OF_FIT_WINDOWS - 1U)));
    float inv = fit->shifted.inv_std[b];
    if (b >= 8U) {
        fit->center_x2[b - 8U] = center;
        if (sd * inv > 2.f) ++fit->broad;
    }
    fit->shifted.inv_std[b] = inv / fminf(1.5f, fmaxf(1.f, sd * inv));
}

static int adjusted_score(const of_band_fit *fit, const of_features *f, float *mse)
{
    if (fit->broad != 4U) return of_audio_mse(&fit->shifted, f, mse);
    /* Subtract 80% of a bounded shared high-frequency change. Use the
       middle pair so one narrow-band change cannot set the offset. */
    int lo = 40000, hi = -40000, sum = 0, x[4];
    for (unsigned j = 0; j < 4; ++j) {
        float band = f->bands_dbfs[j+8U];
        if (!isfinite(band) || band < OF_DB_MIN || band > .01f) return 0;
        x[j] = (int)lroundf(band * 100.f);
        int v = 2*x[j] - fit->center_x2[j];
        if (v < lo) lo = v;
        if (v > hi) hi = v;
        sum += v;
    }
    /* sum - lo - hi is four times the median. Round to the nearest
       centi-dB with signed integer division. Maximum removal is 9.6 dB. */
    int mid = sum - lo - hi;
    int offset = mid > 4800 ? 960 : mid < -4800 ? -960 : (mid + (mid < 0 ? -2 : 2))/5;
    of_features corrected = *f;
    for (unsigned j = 0; j < 4; ++j)
        corrected.bands_dbfs[j+8U] = fminf(0.f, fmaxf(OF_DB_MIN, (float)(x[j] - offset)*.01f));
    return of_audio_mse(&fit->shifted, &corrected, mse);
}

/* Use the last four guard windows to score the 420 centering vectors in
   order. Their scores never feed the live alarm streaks. */
static int check_slice(of_band_fit *fit, unsigned block)
{
    of_features v = {.rms_dbfs = -60.f};
    for (unsigned i = block*105U; i < (block+1U)*105U; ++i) {
        for (unsigned b = 0; b < OF_BANDS; ++b)
            v.bands_dbfs[b] = (float)fit->bands[b][i] * .01f;
        float mse;
        if (!adjusted_score(fit, &v, &mse)) return 0;
        if (mse >= 3.f) ++fit->elevated;
    }
    return 1;
}
#endif

float of_fit_step(of_band_fit *fit, const float reference[OF_BANDS],
                  const of_features *f, int stable)
{
    if (!fit || !reference || !f) return -1.f;
    if (fit->phase == OF_FIT_READY) {
        float mse;
#ifdef OF_AE_V2
        return adjusted_score(fit, f, &mse) ? mse : -1.f;
#else
        return of_audio_mse(&fit->shifted, f, &mse) ? mse : -1.f;
#endif
    }
    if (fit->phase != OF_FIT_COLLECTING && fit->phase != OF_FIT_GUARDING) return -1.f;
    if (!stable || f->clipped_samples || !isfinite(f->rms_dbfs) ||
        f->rms_dbfs < -120.f || f->rms_dbfs > .01f) goto reject;
    for (unsigned b = 0; b < OF_BANDS; ++b) {
        float x = f->bands_dbfs[b];
        if (!isfinite(x) || x < OF_DB_MIN || x > .01f ||
            !isfinite(reference[b]) || reference[b] < OF_DB_MIN || reference[b] > .01f) goto reject;
        if (fit->phase == OF_FIT_COLLECTING)
            fit->bands[b][fit->count] = (int16_t)lroundf(x * 100.f);
    }
    if (fit->phase == OF_FIT_COLLECTING) {
        if (++fit->count == OF_FIT_WINDOWS) fit->phase = OF_FIT_GUARDING;
    } else {
        /* Spread median computation over the first twelve guard windows. */
        unsigned b = fit->guard;
        if (b < OF_BANDS) {
            const int16_t *v = fit->bands[b];
            int sum = select_value(v, OF_FIT_WINDOWS/2U - 1U) + select_value(v, OF_FIT_WINDOWS/2U);
            fit->shifted.mean[b] += (float)sum * .005f - reference[b];
#ifdef OF_AE_V2
            adjust_scale(fit, b, sum);
        } else if (!check_slice(fit, b - OF_BANDS)) {
            goto reject;
#endif
        }
        if (++fit->guard == OF_FIT_GUARD) fit->phase = OF_FIT_READY;
    }
    return -1.f;
reject:
    fit->phase = OF_FIT_REJECTED;
    return -1.f;
}

const char *of_fit_name(of_fit_phase phase)
{
    switch (phase) {
    case OF_FIT_IDLE: return "idle";
    case OF_FIT_COLLECTING: return "collecting";
    case OF_FIT_GUARDING: return "guard";
    case OF_FIT_READY: return "ready";
    case OF_FIT_REJECTED: return "rejected";
    default: return NULL;
    }
}

int of_fit_append(char *line, size_t cap, of_fit_phase phase, float mse)
{
    const char *name = of_fit_name(phase);
    if (!line || !cap || !name || !isfinite(mse) || mse > 2000000.f ||
        (mse != -1.f && (phase != OF_FIT_READY || mse < 0.f))) return 0;
    const char *end = memchr(line, 0, cap);
    if (!end || end - line < 2 || end[-2] != '}' || end[-1] != '\n') return 0;
    size_t at = (size_t)(end - line) - 2U;
    int n = snprintf(line + at, cap - at, ",\"fit_state\":\"%s\",\"fit_milli\":%ld}\n",
                     name, mse < 0.f ? -1L : lroundf(mse * 1000.f));
    if (n < 0 || (size_t)n >= cap - at) { line[0] = '\0'; return 0; }
    return 1;
}
