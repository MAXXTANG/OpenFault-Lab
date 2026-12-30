/* SPDX-License-Identifier: MIT */
#include "tiny_audio.h"
#include <math.h>

_Static_assert(OF_BANDS == 12U && OF_HIDDEN == 6U, "Retrain if model dimensions change");
_Static_assert(sizeof(of_audio_model) == 744U, "Unexpected model layout");

int of_audio_mse(const of_audio_model *m, const of_features *f, float *mse)
{
    if (!m || !f || !mse || f->clipped_samples ||
        !isfinite(f->rms_dbfs) || f->rms_dbfs < -120.0f || f->rms_dbfs > 0.01f) return 0;
    float x[OF_BANDS], hidden[OF_HIDDEN];
    for (unsigned i = 0; i < OF_BANDS; i++) {
        float band = f->bands_dbfs[i];
        if (!isfinite(band) || band < OF_DB_MIN || band > 0.01f ||
            !isfinite(m->inv_std[i]) || m->inv_std[i] <= 0.0f) return 0;
        /* Match the centi-dBFS resolution in the training journal. */
        x[i] = ((float)lroundf(band * 100.0f) * 0.01f - m->mean[i]) * m->inv_std[i];
    }
    for (unsigned h = 0; h < OF_HIDDEN; h++) {
        float v = m->enc_bias[h];
        for (unsigned i = 0; i < OF_BANDS; i++) v += m->encoder[h][i] * x[i];
        if (!isfinite(v)) return 0;
        hidden[h] = v > 0.0f ? v : 0.0f;
    }
    float err = 0.0f;
    for (unsigned i = 0; i < OF_BANDS; i++) {
        float v = m->dec_bias[i];
        for (unsigned h = 0; h < OF_HIDDEN; h++) v += m->decoder[i][h] * hidden[h];
        float residual = v - x[i];
        err += residual * residual;
    }
    if (!isfinite(err)) return 0;
    *mse = err / (float)OF_BANDS;
    return 1;
}
