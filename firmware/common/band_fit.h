/* SPDX-License-Identifier: MIT */
#ifndef OF_BAND_FIT_H
#define OF_BAND_FIT_H
#include "tiny_audio.h"

#ifdef OF_MODEL_LED
#define OF_FIT_WINDOWS 420U
#else
#define OF_FIT_WINDOWS 468U
#endif
#define OF_FIT_GUARD 16U
typedef enum { OF_FIT_IDLE, OF_FIT_COLLECTING, OF_FIT_GUARDING,
               OF_FIT_READY, OF_FIT_REJECTED } of_fit_phase;
typedef struct {
    int16_t bands[OF_BANDS][OF_FIT_WINDOWS];
    of_audio_model shifted;
#ifdef OF_AE_V2
    int32_t center_x2[4]; /* Twice the median in centi-dB, bands 9 through 12. */
    unsigned broad, elevated;
#endif
    unsigned count, guard;
    of_fit_phase phase;
} of_band_fit;

/* Pass NULL to idle. The application chooses when to start a fresh fit. */
void of_fit_start(of_band_fit *fit, const of_audio_model *model);
float of_fit_step(of_band_fit *fit, const float reference[OF_BANDS],
                  const of_features *features, int stable);
const char *of_fit_name(of_fit_phase phase);
int of_fit_append(char *line, size_t capacity, of_fit_phase phase, float mse);
#endif
