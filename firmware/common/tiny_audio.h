/* SPDX-License-Identifier: MIT */
#ifndef OF_TINY_AUDIO_H
#define OF_TINY_AUDIO_H
#include "openfault.h"

#define OF_HIDDEN 6U
typedef struct {
    float mean[OF_BANDS], inv_std[OF_BANDS];
    float encoder[OF_HIDDEN][OF_BANDS], enc_bias[OF_HIDDEN];
    float decoder[OF_BANDS][OF_HIDDEN], dec_bias[OF_BANDS];
} of_audio_model;

/* Experimental feature reconstruction. No classification, storage or device control. */
int of_audio_mse(const of_audio_model *model, const of_features *input, float *mse);
#endif
