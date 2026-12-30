/* SPDX-License-Identifier: MIT */
#include "tiny_audio.h"
#include <math.h>
#include <stdio.h>
#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "Failure at %d\n", __LINE__); return 1; } } while (0)

int main(void)
{
    of_audio_model m = {0};
    of_features f = {0};
    f.rms_dbfs = -50.f;
    float mse = -1.f;
    for (unsigned i = 0; i < OF_BANDS; ++i) {
        f.bands_dbfs[i] = -50.f;
        m.mean[i] = -52.f;
        m.inv_std[i] = 0.5f;
    }
    CHECK(of_audio_mse(&m, &f, &mse) && fabsf(mse - 1.f) < 1.e-5f);
    m.encoder[0][0] = 1.f;
    m.encoder[1][1] = -1.f;
    for (unsigned i = 0; i < OF_BANDS; ++i) {
        m.decoder[i][0] = 1.f;
        m.decoder[i][1] = 1.f;
    }
    CHECK(of_audio_mse(&m, &f, &mse) && mse >= 0.f && mse < 1.e-10f);
    f.clipped_samples = 1;
    CHECK(!of_audio_mse(&m, &f, &mse));
    f.clipped_samples = 0;
    f.rms_dbfs = -150.f;
    CHECK(!of_audio_mse(&m, &f, &mse));
    f.rms_dbfs = -50.f;
    f.bands_dbfs[3] = NAN;
    CHECK(!of_audio_mse(&m, &f, &mse));
    f.bands_dbfs[3] = -50.f;
    m.inv_std[0] = 0.f;
    CHECK(!of_audio_mse(&m, &f, &mse));
    m.inv_std[0] = 1.f;
    m.decoder[3][1] = NAN;
    CHECK(!of_audio_mse(&m, &f, &mse));
    CHECK(!of_audio_mse(NULL, &f, &mse));
    CHECK(!of_audio_mse(&m, NULL, &mse));
    CHECK(!of_audio_mse(&m, &f, NULL));
    return 0;
}
