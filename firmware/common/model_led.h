/* SPDX-License-Identifier: MIT */
#ifndef OF_MODEL_LED_H
#define OF_MODEL_LED_H
#include "acoustic.h"
#include "band_fit.h"

/* Boot and B1 use the same path. The model and reference stay immutable. */
int of_model_led_reset(of_acoustic_detector *d, of_band_fit *fit,
                       const of_audio_model *model, uint32_t rate);
int of_model_led_step(of_acoustic_detector *d, of_band_fit *fit,
                      const float reference[OF_BANDS], const of_features *f,
                      of_detection *out, float *adjusted_mse);
#endif
